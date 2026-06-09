from __future__ import annotations

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncEngine

from src.adapters.filesystem.storage import LocalFileStorage
from src.adapters.noop_event_bus import NoOpEventBus
from src.adapters.in_memory_event_bus import InMemoryEventBus
from src.adapters.postgres.connection import get_engine
from src.adapters.postgres.dashboard import PostgresDashboardQuery
from src.adapters.postgres.experiments import PostgresExperimentRepository
from src.adapters.postgres.files import PostgresFileRepository, PostgresFolderRepository
from src.adapters.postgres.inventory import (
    PostgresInventoryRepository,
    PostgresLocationRepository,
)
from src.adapters.postgres.people import PostgresUserRepository
from src.adapters.postgres.refresh_tokens import PostgresRefreshTokenRepository
from src.adapters.postgres.agent_credentials import PostgresAgentCredentialRepository
from src.adapters.filesystem.sequences import FilesystemSequenceStore
from src.adapters.postgres.plasmids import PostgresPlasmidRepository, PostgresPrimerRepository
from src.adapters.postgres.operations import (
    PostgresChoreRepository,
    PostgresEquipmentRepository,
)
from src.adapters.postgres.protocols import PostgresProtocolRepository
from src.adapters.postgres.budget import PostgresBudgetRepository
from src.adapters.postgres.calendar import PostgresCalendarRepository
from src.adapters.postgres.projects import PostgresProjectRepository
from src.adapters.postgres.purchasing import PostgresPurchaseRepository
from src.adapters.postgres.references import (
    PostgresCollectionRepository,
    PostgresReferenceRepository,
)
from src.config import settings
from src.domain.calendar.services import CalendarService
from src.domain.common.dashboard import DashboardQuery
from src.domain.experiments.services import ExperimentService
from src.domain.files.services import FileService
from src.domain.inventory.services import InventoryService
from src.domain.operations.services import OperationsService
from src.domain.people.ports import (
    AgentCredentialRepository,
    RefreshTokenRepository,
    UserRepository,
)
from src.domain.plasmids.services import PlasmidService
from src.domain.projects.services import ProjectService
from src.domain.protocols.services import ProtocolService
from src.adapters.postgres.onboarding import PostgresOnboardingRepository
from src.adapters.postgres.ordering import PostgresOrderingRepository
from src.adapters.postgres.notifications import PostgresNotificationRepository
from src.adapters.postgres.telegram import PostgresTelegramBindingRepository
from src.adapters.telegram.transport import HttpTelegramTransport
from src.domain.onboarding.services import OnboardingService
from src.domain.notifications.services import NotificationService
from src.domain.purchasing.ordering_service import OrderingService
from src.domain.telegram.service import TelegramService
from src.domain.purchasing.services import BudgetService, PurchasingService
from src.domain.references.services import ReferenceService
from src.domain.journal.services import JournalService
from src.domain.wiki.services import WikiService
from src.adapters.postgres.monitoring import (
    PostgresDatabaseInspector,
    PostgresSampleRepository,
)
from src.adapters.system.docker_stats import DockerContainerMetricsReader
from src.adapters.system.psutil_host import PsutilHostMetricsReader
from src.adapters.system.storage_inspector import LocalFilesystemInspector
from src.domain.monitoring.services import MonitoringService


async def get_db_engine() -> AsyncEngine:
    return await get_engine()


async def get_inventory_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> InventoryService:
    from src.domain.notifications.low_stock_handler import LowStockNotificationHandler
    from src.domain.inventory.services import LowStockAlert

    repo = PostgresInventoryRepository(engine)
    location_repo = PostgresLocationRepository(engine)
    bus = InMemoryEventBus()
    notification_svc = await get_notification_service(engine)
    handler = LowStockNotificationHandler(notification_svc)
    bus.subscribe(LowStockAlert, handler.on_low_stock)
    return InventoryService(repo, location_repo, bus)


async def get_purchasing_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> PurchasingService:
    repo = PostgresPurchaseRepository(engine)
    budget_repo = PostgresBudgetRepository(engine)
    return PurchasingService(repo, budget_repo)


async def get_po_csv_importer(
    engine: AsyncEngine = Depends(get_db_engine),
):
    from src.domain.purchasing.po_csv_import import PoCsvImporter

    purchase_repo = PostgresPurchaseRepository(engine)
    inventory_repo = PostgresInventoryRepository(engine)
    return PoCsvImporter(purchase_repo, inventory_repo)


async def get_dashboard_query(
    engine: AsyncEngine = Depends(get_db_engine),
) -> DashboardQuery:
    return PostgresDashboardQuery(engine)


async def get_plasmid_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> PlasmidService:
    plasmid_repo = PostgresPlasmidRepository(engine)
    primer_repo = PostgresPrimerRepository(engine)
    sequence_store = FilesystemSequenceStore()
    return PlasmidService(plasmid_repo, primer_repo, sequence_store)


async def get_user_repository(
    engine: AsyncEngine = Depends(get_db_engine),
) -> UserRepository:
    return PostgresUserRepository(engine)


async def get_refresh_token_repository(
    engine: AsyncEngine = Depends(get_db_engine),
) -> RefreshTokenRepository:
    return PostgresRefreshTokenRepository(engine)


async def get_experiment_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> ExperimentService:
    from src.domain.notifications.low_stock_handler import LowStockNotificationHandler
    from src.domain.inventory.services import LowStockAlert

    experiment_repo = PostgresExperimentRepository(engine)
    inventory_repo = PostgresInventoryRepository(engine)
    location_repo = PostgresLocationRepository(engine)
    inv_bus = InMemoryEventBus()
    notification_svc = await get_notification_service(engine)
    inv_handler = LowStockNotificationHandler(notification_svc)
    inv_bus.subscribe(LowStockAlert, inv_handler.on_low_stock)
    inventory_service = InventoryService(inventory_repo, location_repo, inv_bus)
    exp_bus = NoOpEventBus()
    return ExperimentService(experiment_repo, inventory_service, exp_bus)


async def get_protocol_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> ProtocolService:
    repo = PostgresProtocolRepository(engine)
    return ProtocolService(repo)


async def get_operations_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> OperationsService:
    chore_repo = PostgresChoreRepository(engine)
    equipment_repo = PostgresEquipmentRepository(engine)
    event_bus = NoOpEventBus()
    return OperationsService(chore_repo, equipment_repo, event_bus)


async def get_project_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> ProjectService:
    repo = PostgresProjectRepository(engine)
    event_bus = NoOpEventBus()
    return ProjectService(repo, event_bus)


async def get_budget_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> BudgetService:
    repo = PostgresBudgetRepository(engine)
    return BudgetService(repo)


async def get_calendar_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> CalendarService:
    return CalendarService(
        repo=PostgresCalendarRepository(engine),
        chore_repo=PostgresChoreRepository(engine),
        project_repo=PostgresProjectRepository(engine),
        experiment_repo=PostgresExperimentRepository(engine),
        equipment_repo=PostgresEquipmentRepository(engine),
    )


async def get_onboarding_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> OnboardingService:
    repo = PostgresOnboardingRepository(engine)
    return OnboardingService(repo)


async def get_ordering_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> OrderingService:
    ordering_repo = PostgresOrderingRepository(engine)
    purchase_repo = PostgresPurchaseRepository(engine)
    notifications = await get_notification_service(engine)
    return OrderingService(ordering_repo, purchase_repo, notifications)


async def get_telegram_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> TelegramService:
    repo = PostgresTelegramBindingRepository(engine)
    transport = HttpTelegramTransport(settings.telegram_bot_token)
    return TelegramService(repo, transport)


async def get_notification_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> NotificationService:
    from src.api.v1.ws_notifications import ws_manager
    repo = PostgresNotificationRepository(engine)
    telegram = await get_telegram_service(engine)
    return NotificationService(
        repo,
        ws_push=ws_manager.broadcast_to_user,
        telegram_service=telegram,
    )


async def get_reference_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> ReferenceService:
    ref_repo = PostgresReferenceRepository(engine)
    collection_repo = PostgresCollectionRepository(engine)
    return ReferenceService(ref_repo, collection_repo)


async def get_journal_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> JournalService:
    from src.adapters.postgres.journal import PostgresJournalRepository
    repo = PostgresJournalRepository(engine)
    return JournalService(repo)


async def get_file_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> FileService:
    file_repo = PostgresFileRepository(engine)
    folder_repo = PostgresFolderRepository(engine)
    storage = LocalFileStorage(base_dir=settings.upload_dir)
    return FileService(file_repo, folder_repo, storage)


async def get_wiki_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> WikiService:
    from src.adapters.postgres.wiki import (
        PostgresEntityLinkRepository,
        PostgresWikiSearch,
    )
    return WikiService(
        search=PostgresWikiSearch(engine),
        links=PostgresEntityLinkRepository(engine),
    )


def build_monitoring_service(engine: AsyncEngine) -> MonitoringService:
    """Construct a MonitoringService with all real adapters wired in.

    Called from both the FastAPI dependency below and the worker startup
    in main.py — same instance pattern as the rest of the app.
    """
    host = PsutilHostMetricsReader(
        host_proc=settings.monitoring_host_proc,
        host_sys=settings.monitoring_host_sys,
    )
    container = DockerContainerMetricsReader()
    fs = LocalFilesystemInspector(
        storage_paths_spec=settings.monitoring_storage_paths,
        cache_seconds=settings.monitoring_storage_du_cache_seconds,
    )
    db = PostgresDatabaseInspector(engine)
    repo = PostgresSampleRepository(engine)
    names = [s.strip() for s in settings.monitoring_container_names.split(",") if s.strip()]
    return MonitoringService(
        host_reader=host,
        container_reader=container,
        fs_inspector=fs,
        db_inspector=db,
        sample_repo=repo,
        container_names=names,
        retention_days=settings.monitoring_retention_days,
    )


async def get_monitoring_service(
    engine: AsyncEngine = Depends(get_db_engine),
) -> MonitoringService:
    return build_monitoring_service(engine)


async def get_task_service(
    engine: AsyncEngine = Depends(get_db_engine),
):
    from src.adapters.postgres.tasks import PostgresTaskRepository
    from src.domain.tasks.events import (
        TaskAssignedEvent,
        TaskCommentMentionEvent,
        TaskDueSoonEvent,
        TaskOverdueEvent,
    )
    from src.domain.notifications.task_handlers import TaskNotificationHandlers
    from src.domain.tasks.services import TaskService

    task_repo = PostgresTaskRepository(engine)
    bus = InMemoryEventBus()

    # Wire task-notification handlers so task events create in-app notifications.
    notification_svc = await get_notification_service(engine)
    handlers = TaskNotificationHandlers(notification_svc, task_repo)
    bus.subscribe(TaskAssignedEvent, handlers.on_assigned)
    bus.subscribe(TaskDueSoonEvent, handlers.on_due_soon)
    bus.subscribe(TaskOverdueEvent, handlers.on_overdue)
    bus.subscribe(TaskCommentMentionEvent, handlers.on_mention)

    return TaskService(task_repo, bus)


async def get_board_service(
    engine: AsyncEngine = Depends(get_db_engine),
):
    from src.adapters.postgres.boards import PostgresBoardRepository
    from src.domain.tasks.services import BoardService

    return BoardService(PostgresBoardRepository(engine))


async def get_agent_credential_service(
    engine: AsyncEngine = Depends(get_db_engine),
):
    from src.api.auth import hash_password, verify_password
    from src.domain.people.services import AgentCredentialService

    repo = PostgresAgentCredentialRepository(engine)
    return AgentCredentialService(
        repo, hash_fn=hash_password, verify_fn=verify_password
    )
