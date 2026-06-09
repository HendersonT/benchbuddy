from __future__ import annotations

import json
from typing import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response

from src.api.auth import AuthUser, get_current_user, require_writer
from src.api.utils.http import content_disposition
from src.api.schemas import (
    ApiResponse,
    FileUpdate,
    FileMoveRequest,
    FolderContentsResponse,
    FolderCreate,
    FolderResponse,
    FolderUpdate,
    LabFileResponse,
    Meta,
)
from src.config import settings
from src.dependencies import get_file_service, get_wiki_service
from src.domain.wiki.services import WikiService
from src.domain.files.errors import FileNotFoundError_, FileTooLargeError, FolderNotFoundError
from src.domain.files.mime import normalize_mime_type
from src.domain.files.services import FileService

router = APIRouter(prefix="/api/v1", tags=["files"])

UPLOAD_CHUNK_SIZE = 1024 * 1024  # 1 MiB per chunk


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------


@router.get("/files/config")
async def get_file_upload_config(
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    """Expose server-enforced upload limits so the UI doesn't have to guess."""
    return ApiResponse(
        data={
            "max_upload_size": settings.max_upload_size,
        }
    )


@router.get("/files/tags")
async def list_file_tags(
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[str]]:
    tags = await service.get_all_tags()
    return ApiResponse(data=tags)


@router.get("/files")
async def list_files(
    folder_id: UUID | None = None,
    search: str | None = None,
    mime_type: str | None = None,
    tag: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[LabFileResponse]]:
    files, total = await service.list_files(
        folder_id=folder_id,
        search=search,
        mime_type=mime_type,
        tag=tag,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        data=[LabFileResponse.model_validate(f, from_attributes=True) for f in files],
        meta=Meta(total=total, has_more=(offset + limit) < total),
    )


@router.get("/files/{file_id}")
async def get_file(
    file_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[LabFileResponse]:
    lab_file = await service.get_file(file_id)
    if lab_file is None:
        raise HTTPException(status_code=404, detail="File not found")
    return ApiResponse(
        data=LabFileResponse.model_validate(lab_file, from_attributes=True),
    )


@router.get("/files/{file_id}/download")
async def download_file(
    file_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> Response:
    try:
        content, lab_file = await service.download_file(file_id)
    except FileNotFoundError_:
        raise HTTPException(status_code=404, detail="File not found")
    return Response(
        content=content,
        media_type=lab_file.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": content_disposition(lab_file.filename),
        },
    )


@router.post("/files/upload", status_code=201)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    folder_id: UUID | None = Form(default=None),
    description: str = Form(default=""),
    tags: str = Form(default="[]"),
    service: FileService = Depends(get_file_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[LabFileResponse]:
    # Cheap pre-check: if the client advertises a Content-Length larger than
    # the cap, reject before reading any bytes. (Multipart Content-Length
    # includes form overhead so this is approximate, but anything within
    # ~1KB of the cap will still be caught by the streaming check below.)
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit():
        if int(content_length) > settings.max_upload_size + 4096:
            raise HTTPException(
                status_code=413, detail="File exceeds maximum upload size"
            )

    try:
        parsed_tags = json.loads(tags)
    except (json.JSONDecodeError, TypeError):
        parsed_tags = []

    async def chunks() -> AsyncIterator[bytes]:
        while True:
            chunk = await file.read(UPLOAD_CHUNK_SIZE)
            if not chunk:
                break
            yield chunk

    safe_filename = file.filename or "unnamed"
    # F-04-05: optional extension whitelist
    if settings.allowed_upload_extensions:
        from pathlib import PurePosixPath  # noqa: PLC0415 — local import is fine here
        ext = PurePosixPath(safe_filename).suffix.lower()
        allowed = settings.allowed_upload_extensions
        if ext not in allowed:
            allowed_display = ", ".join(sorted(allowed))
            raise HTTPException(
                status_code=422,
                detail=(
                    f"File extension '{ext}' is not allowed. "
                    f"Allowed extensions: {allowed_display}"
                ),
            )
    mime_type = normalize_mime_type(safe_filename, file.content_type or "")

    try:
        lab_file = await service.upload_file_stream(
            filename=safe_filename,
            chunks=chunks(),
            mime_type=mime_type,
            folder_id=folder_id,
            description=description,
            tags=parsed_tags,
            created_by=str(user.id),
            max_bytes=settings.max_upload_size,
        )
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Folder not found")
    except FileTooLargeError:
        raise HTTPException(
            status_code=413, detail="File exceeds maximum upload size"
        )
    await wiki.sync_links_from_markdown("file", lab_file.id, lab_file.description or "")
    return ApiResponse(
        data=LabFileResponse.model_validate(lab_file, from_attributes=True),
    )


@router.patch("/files/{file_id}")
async def update_file(
    file_id: UUID,
    body: FileUpdate,
    service: FileService = Depends(get_file_service),
    wiki: WikiService = Depends(get_wiki_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[LabFileResponse]:
    updates = body.model_dump(exclude_unset=True)
    try:
        lab_file = await service.update_file(
            file_id,
            updated_by=str(user.id),
            **updates,
        )
    except FileNotFoundError_:
        raise HTTPException(status_code=404, detail="File not found")
    if "description" in updates:
        await wiki.sync_links_from_markdown(
            "file", lab_file.id, lab_file.description or ""
        )
    return ApiResponse(
        data=LabFileResponse.model_validate(lab_file, from_attributes=True),
    )


@router.delete("/files/{file_id}")
async def delete_file(
    file_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    try:
        await service.delete_file(file_id)
    except FileNotFoundError_:
        raise HTTPException(status_code=404, detail="File not found")
    return ApiResponse(data={"archived": True})


@router.post("/files/{file_id}/move")
async def move_file(
    file_id: UUID,
    body: FileMoveRequest,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[LabFileResponse]:
    try:
        lab_file = await service.move_file(file_id, body.folder_id, updated_by=str(user.id))
    except FileNotFoundError_:
        raise HTTPException(status_code=404, detail="File not found")
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Folder not found")
    return ApiResponse(
        data=LabFileResponse.model_validate(lab_file, from_attributes=True),
    )


# ---------------------------------------------------------------------------
# Folders
# ---------------------------------------------------------------------------


@router.get("/folders")
async def list_folders(
    parent_id: UUID | None = None,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[FolderResponse]]:
    folder_list = await service.list_folders(parent_id=parent_id)
    return ApiResponse(
        data=[
            FolderResponse.model_validate(f, from_attributes=True)
            for f in folder_list
        ],
    )


@router.get("/folders/{folder_id}")
async def get_folder_contents(
    folder_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[FolderContentsResponse]:
    folder = await service.get_folder(folder_id)
    if folder is None:
        raise HTTPException(status_code=404, detail="Folder not found")
    try:
        subfolders, files = await service.get_folder_contents(folder_id)
        breadcrumbs = await service.get_breadcrumbs(folder_id)
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Folder not found")
    return ApiResponse(
        data=FolderContentsResponse(
            folder=FolderResponse.model_validate(folder, from_attributes=True),
            subfolders=[
                FolderResponse.model_validate(f, from_attributes=True) for f in subfolders
            ],
            files=[
                LabFileResponse.model_validate(f, from_attributes=True) for f in files
            ],
            breadcrumbs=[
                FolderResponse.model_validate(f, from_attributes=True) for f in breadcrumbs
            ],
        ),
    )


@router.post("/folders", status_code=201)
async def create_folder(
    body: FolderCreate,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[FolderResponse]:
    try:
        folder = await service.create_folder(
            name=body.name,
            parent_id=body.parent_id,
            description=body.description,
            created_by=str(user.id),
        )
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Parent folder not found")
    return ApiResponse(
        data=FolderResponse.model_validate(folder, from_attributes=True),
    )


@router.patch("/folders/{folder_id}")
async def update_folder(
    folder_id: UUID,
    body: FolderUpdate,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[FolderResponse]:
    try:
        folder = await service.update_folder(
            folder_id,
            updated_by=str(user.id),
            **body.model_dump(exclude_unset=True),
        )
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Folder not found")
    return ApiResponse(
        data=FolderResponse.model_validate(folder, from_attributes=True),
    )


@router.delete("/folders/{folder_id}")
async def delete_folder(
    folder_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    try:
        await service.delete_folder(folder_id)
    except FolderNotFoundError:
        raise HTTPException(status_code=404, detail="Folder not found")
    return ApiResponse(data={"archived": True})


@router.get("/folders/{folder_id}/breadcrumbs")
async def get_folder_breadcrumbs(
    folder_id: UUID,
    service: FileService = Depends(get_file_service),
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[list[FolderResponse]]:
    breadcrumbs = await service.get_breadcrumbs(folder_id)
    return ApiResponse(
        data=[
            FolderResponse.model_validate(f, from_attributes=True)
            for f in breadcrumbs
        ],
    )
