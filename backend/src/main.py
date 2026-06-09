from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.csrf import CsrfMiddleware
from src.adapters.postgres.connection import get_engine
from src.adapters.postgres.tasks import PostgresTaskRepository
from src.adapters.telegram.listener import run_telegram_listener
from src.adapters.telegram.transport import HttpTelegramTransport
from src.adapters.in_memory_event_bus import InMemoryEventBus
from src.dependencies import build_monitoring_service, get_notification_service
from src.workers.entity_links_self_heal import EntityLinksSelfHealWorker
from src.workers.monitoring_sampler import MonitoringSampler
from src.workers.task_scheduler import TaskScheduler
from src.api.errors import register_error_handlers
from src.api.v1.agent import router as agent_router
from src.api.v1.auth_routes import router as auth_router
from src.api.v1.dashboard import router as dashboard_router
from src.api.v1.experiments import router as experiments_router
from src.api.v1.files import router as files_router
from src.api.v1.inventory import router as inventory_router
from src.api.v1.operations import router as operations_router
from src.api.v1.plasmids import router as plasmids_router
from src.api.v1.primers import router as primers_router
from src.api.v1.protocols import router as protocols_router
from src.api.v1.barcode import router as barcode_router
from src.api.v1.budget import router as budget_router
from src.api.v1.calendar import router as calendar_router
from src.api.v1.projects import router as projects_router
from src.api.v1.onboarding import router as onboarding_router
from src.api.v1.notifications import router as notifications_router
from src.api.v1.ordering import router as ordering_router
from src.api.v1.purchasing import router as purchasing_router
from src.api.v1.references import router as references_router
from src.api.v1.journal import router as journal_router
from src.api.v1.telegram import router as telegram_router
from src.api.v1.admin import router as admin_router
from src.api.v1.boards import router as boards_router
from src.api.v1.tasks import router as tasks_router
from src.api.v1.wiki import router as wiki_router
from src.api.v1.ws_notifications import router as ws_notifications_router
from src.config import settings, validate_settings_for_environment

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # First-run admin bootstrap. Creates one admin from BOOTSTRAP_ADMIN_* env
    # vars when the user table is empty; otherwise a no-op. Never breaks boot.
    try:
        from src.adapters.postgres.people import PostgresUserRepository
        from src.api.auth import hash_password
        from src.domain.people.services import bootstrap_first_admin

        _bootstrap_engine = await get_engine()
        _user_repo = PostgresUserRepository(_bootstrap_engine)
        if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
            _admin = await bootstrap_first_admin(
                _user_repo,
                hash_password,
                settings.bootstrap_admin_email,
                settings.bootstrap_admin_name,
                settings.bootstrap_admin_password,
            )
            if _admin is not None:
                logger.info("Bootstrapped first admin user: %s", _admin.email)
        elif await _user_repo.count_users() == 0:
            logger.warning(
                "No users found. Set BOOTSTRAP_ADMIN_EMAIL / _NAME / _PASSWORD "
                "to create the first admin, then log in and create others."
            )
    except Exception:  # pragma: no cover — bootstrap must never break boot
        logger.warning("First-run admin bootstrap check failed; continuing.")

    # F-02-03b non-fatal warning: if the legacy shared key is disabled but no
    # active per-agent credentials exist, every API-key request will 401.
    # Warn loudly (don't hard-fail) so the operator can mint a key.
    if not settings.agent_shared_key_enabled:
        try:
            import sqlalchemy as sa

            from src.adapters.postgres.tables import agent_credentials

            warn_engine = await get_engine()
            async with warn_engine.connect() as conn:
                active = await conn.scalar(
                    sa.select(sa.func.count())
                    .select_from(agent_credentials)
                    .where(agent_credentials.c.revoked_at.is_(None))
                )
            if not active:
                logger.warning(
                    "Agent auth: AGENT_SHARED_KEY_ENABLED is false but there are "
                    "zero active agent_credentials rows. All X-API-Key requests "
                    "will be rejected until an admin mints a per-agent key."
                )
        except Exception:  # pragma: no cover — warning must never break boot
            logger.warning(
                "Agent auth: could not verify active agent_credentials at startup."
            )

    transport = HttpTelegramTransport(settings.telegram_bot_token)
    listener_task: asyncio.Task | None = None
    if transport.is_configured:
        engine = await get_engine()
        listener_task = asyncio.create_task(
            run_telegram_listener(engine, transport)
        )

    sampler_task: asyncio.Task | None = None
    sampler: MonitoringSampler | None = None
    if settings.monitoring_enabled:
        engine = await get_engine()
        service = build_monitoring_service(engine)
        sampler = MonitoringSampler(
            service=service,
            interval_seconds=settings.monitoring_sample_interval_seconds,
        )
        app.state.monitoring_sampler = sampler
        sampler_task = asyncio.create_task(sampler.run())

    # Task scheduler — runs every task_scheduler_interval_seconds and emits
    # due-soon / overdue events. Uses its own singleton bus + handlers so it
    # operates independently of the per-request buses created in get_task_service().
    engine = await get_engine()
    task_event_bus = InMemoryEventBus()
    notification_svc = await get_notification_service(engine)
    from src.domain.tasks.events import (
        TaskAssignedEvent,
        TaskCommentMentionEvent,
        TaskDueSoonEvent,
        TaskOverdueEvent,
    )
    from src.domain.notifications.task_handlers import TaskNotificationHandlers
    task_repo = PostgresTaskRepository(engine)
    _task_handlers = TaskNotificationHandlers(notification_svc, task_repo)
    task_event_bus.subscribe(TaskAssignedEvent, _task_handlers.on_assigned)
    task_event_bus.subscribe(TaskDueSoonEvent, _task_handlers.on_due_soon)
    task_event_bus.subscribe(TaskOverdueEvent, _task_handlers.on_overdue)
    task_event_bus.subscribe(TaskCommentMentionEvent, _task_handlers.on_mention)

    task_scheduler = TaskScheduler(
        task_repo,
        task_event_bus,
        interval_seconds=settings.task_scheduler_interval_seconds,
    )
    task_scheduler_task = asyncio.create_task(task_scheduler.run())

    # Entity-links self-heal — nightly re-sync of entity_links from markdown.
    self_heal_engine = await get_engine()
    self_heal_worker = EntityLinksSelfHealWorker(
        self_heal_engine,
        interval_seconds=settings.entity_links_self_heal_interval_seconds,
    )
    self_heal_task = asyncio.create_task(self_heal_worker.run())

    try:
        yield
    finally:
        if listener_task is not None:
            listener_task.cancel()
            try:
                await listener_task
            except (asyncio.CancelledError, Exception):
                pass
        if sampler is not None:
            sampler.stop()
        if sampler_task is not None:
            try:
                await sampler_task
            except (asyncio.CancelledError, Exception):
                pass
        task_scheduler.stop()
        task_scheduler_task.cancel()
        try:
            await task_scheduler_task
        except (asyncio.CancelledError, Exception):
            pass
        self_heal_worker.stop()
        self_heal_task.cancel()
        try:
            await self_heal_task
        except (asyncio.CancelledError, Exception):
            pass


def _is_demo_mode() -> bool:
    return settings.app_env == "demo"


def create_app() -> FastAPI:
    # F-02-03 fail-fast: refuse to boot a misconfigured prod (no agent auth).
    validate_settings_for_environment(settings)

    app = FastAPI(
        title="BenchBuddy API",
        description="Laboratory management platform for the Example Lab",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(CsrfMiddleware)

    register_error_handlers(app)
    app.include_router(agent_router)
    app.include_router(barcode_router)
    app.include_router(inventory_router)
    app.include_router(purchasing_router)
    app.include_router(experiments_router)
    app.include_router(operations_router)
    app.include_router(plasmids_router)
    app.include_router(protocols_router)
    app.include_router(auth_router)
    app.include_router(dashboard_router)
    app.include_router(primers_router)
    app.include_router(projects_router)
    app.include_router(budget_router)
    app.include_router(calendar_router)
    app.include_router(onboarding_router)
    app.include_router(notifications_router)
    app.include_router(ordering_router)
    app.include_router(telegram_router)
    app.include_router(ws_notifications_router)
    app.include_router(references_router)
    app.include_router(files_router)
    app.include_router(journal_router)
    app.include_router(boards_router)
    app.include_router(tasks_router)
    app.include_router(wiki_router)
    app.include_router(admin_router)

    @app.get("/api/v1/health")
    async def health_check():
        return {"status": "healthy", "demo_mode": _is_demo_mode()}

    return app


app = create_app()
