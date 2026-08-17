"""Project management endpoints."""

import asyncio
import shutil
import zipfile

import httpx

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pathlib import Path
import tempfile
from uuid import UUID

from ..core.auth import CurrentUser, get_current_user
from ..models.project import ProjectCapability, ProjectMemberRole
from ..models.user import UserRole
from ..schemas.project import (
    ProjectCreateRequest,
    ProjectUpdateRequest,
    ProjectMemberAddRequest,
    ProjectMemberUpdateRequest,
    ScriptUpdateRequest,
    ScriptAnalysisRequest,
    ScriptRevisionActivateRequest,
    AgentRunApplyRequest,
    SceneAnalysisUpdateRequest,
    AgentSceneRunRequest,
    AgentShotDesignRequest,
    AgentPromptGenerationRequest,
    AgentMessageRequest,
    KnowledgeCreateRequest,
    PromptGenerateRequest,
    AssetDownloadRequest,
    AssetAssociationRequest,
    ScopeDownloadRequest,
)
from ..services.project_service import project_service
from ..services.user_service import user_service
from ..services.workspace_service import BreakdownConfirmationRequired, workspace_service
from ..services.annotation_service import annotation_service
from ..services.project_agent_service import AgentProviderError, project_agent_service

# ==================== VFX knowledge-base import limits ====================
_VFX_ZIP_MAX_BYTES = 200 * 1024 * 1024
_VFX_ZIP_MAX_MEMBERS = 2000
_VFX_ZIP_MAX_IMAGES = 300
_VFX_ZIP_MAX_IMAGE_BYTES = 30 * 1024 * 1024
_VFX_ZIP_MAX_DOCS = 50
_VFX_ZIP_MAX_DOC_BYTES = 512 * 1024
_VFX_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
_VFX_DOC_EXTENSIONS = {".md", ".txt", ".markdown"}


def _extract_vfx_archive(zip_path: Path, destination: Path) -> tuple[list[dict], list[dict]]:
    """Safely extract a VFX knowledge-base archive into image manifest + documents."""
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    manifest: list[dict] = []
    documents: list[dict] = []
    with zipfile.ZipFile(zip_path) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        if len(members) > _VFX_ZIP_MAX_MEMBERS:
            raise ValueError("Archive has too many files")
        for info in members:
            name = info.filename.replace("\\", "/")
            parts = name.split("/")
            if name.startswith("/") or ".." in parts or not name:
                raise ValueError("Archive contains an unsafe path")
            suffix = Path(name).suffix.lower()
            if suffix in _VFX_IMAGE_EXTENSIONS:
                if info.file_size > _VFX_ZIP_MAX_IMAGE_BYTES or len(manifest) >= _VFX_ZIP_MAX_IMAGES:
                    continue
            elif suffix in _VFX_DOC_EXTENSIONS:
                if info.file_size > _VFX_ZIP_MAX_DOC_BYTES or len(documents) >= _VFX_ZIP_MAX_DOCS:
                    continue
            else:
                continue
            target = (destination / name).resolve()
            if root not in target.parents and target != root:
                raise ValueError("Archive contains an unsafe path")
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as out:
                shutil.copyfileobj(source, out)
            if suffix in _VFX_IMAGE_EXTENSIONS:
                manifest.append({"file": name, "size_bytes": info.file_size})
            else:
                documents.append({"path": name, "content": target.read_text(encoding="utf-8", errors="replace")})
    return manifest, documents


router = APIRouter(prefix="/api/projects", tags=["projects"])


def _role(user: CurrentUser) -> UserRole:
    return UserRole(user.role.value)


def _serialize_project(project):
    data = project.to_dict()
    data["storage_bytes"] = project_service.storage_bytes(project.project_id)
    data["member_profiles"] = {
        user_id: {
            "user_id": account.user_id,
            "username": account.username,
            "nickname": account.nickname,
            "email": account.email,
        }
        for user_id in project.members
        if (account := user_service.get_by_id(user_id))
    }
    return data


def _get_visible_project(project_id: str, user: CurrentUser):
    project = project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project_service.can_view(project, user.user_id, _role(user)):
        raise HTTPException(status_code=403, detail="Forbidden")
    return project


def _require_project_editor(project_id: str, user: CurrentUser):
    project = _get_visible_project(project_id, user)
    if not project_service.can_edit(project, user.user_id, _role(user)):
        raise HTTPException(status_code=403, detail="Editor access required")
    return project


def _require_capability(project_id: str, user: CurrentUser, capability: ProjectCapability):
    project = _get_visible_project(project_id, user)
    if not project_service.has_capability(project, user.user_id, _role(user), capability):
        raise HTTPException(status_code=403, detail=f"Missing project permission: {capability.value}")
    return project


@router.get("/")
async def list_projects(current_user: CurrentUser = Depends(get_current_user)):
    projects = project_service.list_for_user(current_user.user_id, _role(current_user))
    return {"projects": [_serialize_project(project) for project in projects]}


@router.post("/")
async def create_project(
    request: ProjectCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    try:
        project = project_service.create_project(
            name=request.name,
            project_type=request.project_type,
            description=request.description,
            owner_id=current_user.user_id,
            owner_role=_role(current_user),
            config=request.config.model_dump(exclude_none=True, exclude_unset=True),
            start_date=request.start_date,
            target_end_date=request.target_end_date,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "created", "project": _serialize_project(project)}


@router.put("/{project_id}")
async def update_project(
    project_id: str,
    request: ProjectUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = _get_visible_project(project_id, current_user)
    if not project_service.can_manage_members(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Only project owners can edit project settings")
    try:
        updated = project_service.update_project(
            project_id,
            name=request.name,
            project_type=request.project_type,
            description=request.description,
            config=request.config.model_dump(exclude_none=True, exclude_unset=True),
            start_date=request.start_date,
            target_end_date=request.target_end_date,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"status": "updated", "project": _serialize_project(updated)}


@router.delete("/{project_id}")
async def delete_project(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    project = _get_visible_project(project_id, current_user)
    if not project_service.can_manage_members(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Only project owners can delete projects")
    project_service.delete_project(project_id)
    return {"status": "deleted"}


@router.get("/{project_id}")
async def get_project(
    project_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = _get_visible_project(project_id, current_user)
    return {"project": _serialize_project(project)}


@router.post("/{project_id}/members")
async def add_member(
    project_id: str,
    request: ProjectMemberAddRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = _get_visible_project(project_id, current_user)
    if not project_service.can_manage_members(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Only project owners can manage members")
    updated = project_service.add_member(
        project_id,
        email=request.email,
        role=request.role,
        capabilities=request.capabilities,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Target user not found")
    return {"status": "member_added", "project": _serialize_project(updated)}


@router.put("/{project_id}/members/{user_id}")
async def update_member(
    project_id: str,
    user_id: UUID,
    request: ProjectMemberUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = _get_visible_project(project_id, current_user)
    if not project_service.can_manage_members(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Only project owners can manage members")
    updated = project_service.update_member(project_id, user_id=str(user_id), role=request.role, capabilities=request.capabilities)
    if not updated:
        raise HTTPException(status_code=404, detail="Member not found")
    return {"status": "member_updated", "project": _serialize_project(updated)}


@router.delete("/{project_id}/members/{user_id}")
async def remove_member(
    project_id: str,
    user_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = _get_visible_project(project_id, current_user)
    if not project_service.can_manage_members(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Only project owners can manage members")
    try:
        updated = project_service.remove_member(project_id, str(user_id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Member not found")
    return {"status": "member_removed", "project": _serialize_project(updated)}


@router.get("/{project_id}/workspace")
async def get_workspace(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    project = _get_visible_project(project_id, current_user)
    capabilities = project_service.capabilities_for(project, current_user.user_id, _role(current_user))
    workspace = workspace_service.filtered_for_capabilities(workspace_service.load(project_id), capabilities)
    workspace["agent_runs"] = [
        run for run in project_agent_service._all_runs(project_id)
        if project_agent_service.can_view_run(run, current_user.user_id, current_user.is_admin())
    ] if ProjectCapability.AGENT_RUN.value in capabilities else []
    return {"workspace": workspace, "capabilities": sorted(capabilities)}


@router.get("/{project_id}/contract")
async def get_project_contract(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    from ..services.project_contract_service import project_contract_service
    return {"contract": project_contract_service.build(project_id)}


@router.put("/{project_id}/script")
async def save_script(project_id: str, request: ScriptUpdateRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    try:
        return {"workspace": workspace_service.update_script(project_id, request.title, request.content)}
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/{project_id}/script/versions")
async def create_script_version(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    try:
        return {"workspace": workspace_service.create_script_draft(project_id)}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/{project_id}/script/versions/compare")
async def compare_script_versions(project_id: str, left: str, right: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    try:
        return workspace_service.compare_script_revisions(project_id, left, right)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/{project_id}/script/versions/{revision_id}/activate")
async def activate_script_version(project_id: str, revision_id: str, request: ScriptRevisionActivateRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    try:
        return {"workspace": workspace_service.activate_script_revision(project_id, revision_id, rollback_downstream=request.rollback_downstream)}
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/{project_id}/script/import")
async def import_script(project_id: str, file: UploadFile = File(...), current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    if not file.filename:
        raise HTTPException(status_code=400, detail="File name is required")
    suffix = Path(file.filename).suffix.lower()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temporary:
        temporary.write(await file.read())
        temp_path = Path(temporary.name)
    try:
        workspace = workspace_service.import_script(project_id, temp_path, file.filename)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))
    finally:
        temp_path.unlink(missing_ok=True)
    return {"workspace": workspace}


@router.get("/{project_id}/script/download")
async def download_script(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    script = workspace_service.load(project_id)["script"]
    filename = f"{workspace_service._safe_name(script.get('title') or 'script')}.md"
    return Response(
        content=workspace_service.script_markdown(project_id),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{project_id}/script/analyze")
async def analyze_script(project_id: str, request: ScriptAnalysisRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    try:
        if request.use_ai:
            raise ValueError("AI analysis now creates a reviewable Agent draft. Use the Script Analysis Agent workflow.")
        return {"workspace": workspace_service.analyze_script(project_id, confirm_large_repairs=request.confirm_large_repairs), "model_used": "local-rules"}
    except BreakdownConfirmationRequired as error:
        raise HTTPException(status_code=409, detail={"code": "breakdown_confirmation_required", "diagnostics": error.diagnostics}) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))


@router.delete("/{project_id}/script/analysis")
async def clear_script_analysis(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    return {"workspace": workspace_service.clear_scene_analysis(project_id)}


@router.delete("/{project_id}/script/scene-summaries")
async def clear_script_scene_summaries(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    return {"workspace": workspace_service.clear_scene_summaries(project_id)}


@router.delete("/{project_id}/script/scenes")
async def delete_script_scenes(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    return {"workspace": workspace_service.delete_all_scenes(project_id)}


@router.put("/{project_id}/scenes/{scene_id}/analysis")
async def update_scene_analysis(
    project_id: str,
    scene_id: str,
    request: SceneAnalysisUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    try:
        return {"workspace": workspace_service.update_scene_analysis(project_id, scene_id, request.model_dump())}
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{project_id}/knowledge")
async def create_knowledge(project_id: str, request: KnowledgeCreateRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.KNOWLEDGE_WRITE)
    return {"knowledge": workspace_service.add_knowledge(project_id, request.title, request.content, request.tags, request.kind, request.asset_ids)}


@router.get("/{project_id}/knowledge/download")
async def download_knowledge(project_id: str, ids: str = "", current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.KNOWLEDGE_READ)
    selected = {item for item in ids.split(",") if item} or None
    return Response(
        content=workspace_service.knowledge_markdown(project_id, selected),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="knowledge-base.md"'},
    )


@router.post("/{project_id}/assets")
async def upload_asset(project_id: str, file: UploadFile = File(...), current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if not file.filename:
        raise HTTPException(status_code=400, detail="File name is required")
    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temporary:
        temporary.write(await file.read())
        temp_path = Path(temporary.name)
    try:
        asset = workspace_service.add_asset(project_id, temp_path, file.filename, file.content_type or "application/octet-stream")
    finally:
        temp_path.unlink(missing_ok=True)
    return {"asset": asset}


@router.get("/{project_id}/assets/catalog")
async def get_asset_catalog(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    return workspace_service.asset_catalog(project_id)


@router.post("/{project_id}/assets/{asset_id}/associations")
async def add_asset_association(project_id: str, asset_id: str, request: AssetAssociationRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    try:
        return {"association": workspace_service.add_asset_association(project_id, asset_id, request.model_dump())}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.delete("/{project_id}/assets/{asset_id}/associations/{association_id}")
async def remove_asset_association(project_id: str, asset_id: str, association_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    try:
        workspace_service.remove_asset_association(project_id, asset_id, association_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return {"status": "removed"}


@router.put("/{project_id}/assets/{asset_id}/associations/{association_id}")
async def update_asset_association(project_id: str, asset_id: str, association_id: str, request: AssetAssociationRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    try:
        return {"association": workspace_service.update_asset_association(project_id, asset_id, association_id, request.model_dump())}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/{project_id}/assets/{asset_id}/download")
async def download_asset(project_id: str, asset_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    result = workspace_service.get_asset_path(project_id, asset_id)
    if not result:
        raise HTTPException(status_code=404, detail="Asset not found")
    asset, path = result
    return FileResponse(path, media_type=asset["media_type"], filename=asset["filename"])


@router.post("/{project_id}/assets/download")
async def download_assets(project_id: str, request: AssetDownloadRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    archive = workspace_service.create_assets_archive(project_id, set(request.asset_ids))
    return FileResponse(archive, media_type="application/zip", filename="assets.zip")


@router.post("/{project_id}/download/scope")
async def download_project_scope(project_id: str, request: ScopeDownloadRequest, current_user: CurrentUser = Depends(get_current_user)):
    project = _get_visible_project(project_id, current_user)
    capabilities = project_service.capabilities_for(project, current_user.user_id, _role(current_user))
    required = {ProjectCapability.SCRIPT_READ, ProjectCapability.KNOWLEDGE_READ, ProjectCapability.ASSETS_READ, ProjectCapability.PROMPTS_READ}
    if not required.issubset(capabilities):
        raise HTTPException(status_code=403, detail="Scoped project download requires read permission for scripts, knowledge, assets, and prompts")
    if not request.episode_numbers and not request.scene_ids:
        raise HTTPException(status_code=400, detail="Select at least one episode or scene")
    try:
        archive = workspace_service.create_scope_archive(project_id, project.name, set(request.episode_numbers), set(request.scene_ids))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return FileResponse(archive, media_type="application/zip", filename="selected-project-materials.zip")


# ==================== VFX Reference Library ====================


@router.get("/{project_id}/vfx-references")
async def list_vfx_references(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    return {"references": workspace_service.list_vfx_references(project_id)}


@router.post("/{project_id}/vfx-references")
async def create_vfx_reference(
    project_id: str,
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str = Form(""),
    fx_family: str = Form(""),
    category: str = Form("custom"),
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if not file.filename:
        raise HTTPException(status_code=400, detail="File name is required")
    suffix = Path(file.filename).suffix.lower()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temporary:
        temporary.write(await file.read())
        temp_path = Path(temporary.name)
    try:
        reference = workspace_service.add_vfx_reference(
            project_id,
            temp_path,
            file.filename,
            file.content_type or "application/octet-stream",
            name,
            description,
            fx_family=fx_family,
            category=category,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    finally:
        temp_path.unlink(missing_ok=True)
    return {"reference": reference}


@router.delete("/{project_id}/vfx-references/{reference_id}")
async def delete_vfx_reference(
    project_id: str, reference_id: str, current_user: CurrentUser = Depends(get_current_user)
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    if not workspace_service.delete_vfx_reference(project_id, reference_id):
        raise HTTPException(status_code=404, detail="Reference not found")
    return {"status": "deleted"}


@router.get("/{project_id}/vfx-references/{reference_id}/file")
async def download_vfx_reference(
    project_id: str, reference_id: str, current_user: CurrentUser = Depends(get_current_user)
):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_READ)
    found = workspace_service.get_vfx_reference_path(project_id, reference_id)
    if not found:
        raise HTTPException(status_code=404, detail="Reference not found")
    reference, path = found
    return FileResponse(
        path, media_type=reference.get("media_type") or "application/octet-stream", filename=reference.get("filename")
    )


@router.post("/{project_id}/vfx-references/import")
async def import_vfx_library(project_id: str, file: UploadFile = File(...), current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    if not file.filename or Path(file.filename).suffix.lower() != ".zip":
        raise HTTPException(status_code=400, detail="A .zip archive is required")
    content = await file.read()
    if len(content) > _VFX_ZIP_MAX_BYTES:
        raise HTTPException(status_code=413, detail="Archive is too large (limit 200MB)")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as temporary:
        temporary.write(content)
        temp_path = Path(temporary.name)
    try:
        try:
            run = project_agent_service.start_run(
                project_id,
                current_user.user_id,
                skill_id="vfx-import",
                stage="vfx_import",
                run_type="vfx_import",
            )
        except AgentProviderError as error:
            raise HTTPException(status_code=503, detail=str(error))
        destination = workspace_service.vfx_import_dir(project_id, run["run_id"])
        try:
            manifest, documents = _extract_vfx_archive(temp_path, destination)
        except ValueError as error:
            project_agent_service.delete_run(project_id, run["run_id"])
            raise HTTPException(status_code=400, detail=str(error))
        if not manifest:
            project_agent_service.delete_run(project_id, run["run_id"])
            raise HTTPException(status_code=400, detail="The archive contains no usable images (PNG/JPG/WEBP)")
    finally:
        temp_path.unlink(missing_ok=True)

    async def execute() -> None:
        try:
            result = await project_agent_service.run_vfx_import(
                project_id,
                manifest=manifest,
                documents=documents,
                on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                skill_context=run.get("skill_context_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                run_id=run["run_id"],
            )
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/prompts/generate")
async def generate_prompt(project_id: str, request: PromptGenerateRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.PROMPTS_WRITE)
    try:
        prompt = workspace_service.generate_prompt(project_id, request.scene_id, request.shot_id)
        if request.use_ai:
            content, model = await project_agent_service.refine_prompt(project_id, prompt["content"])
            workspace_service.replace_prompt_content(project_id, prompt["prompt_id"], content, model)
            prompt["content"] = content
            prompt["model_used"] = model
        annotation = annotation_service.create_annotation(
            project_id=project_id,
            episode=prompt["episode"],
            batch_id=f"prompt-{prompt['prompt_id']}",
            batch_index=prompt["batch_index"],
            original_prompt=prompt["content"],
            generation_count=prompt["generation_count"],
            model_used=prompt["model_used"],
        )
        workspace_service.attach_annotation(project_id, prompt["prompt_id"], annotation.annotation_id)
        prompt["annotation_id"] = annotation.annotation_id
        return {"prompt": prompt, "annotation": annotation.to_dict()}
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/{project_id}/prompts/download")
async def download_prompts(project_id: str, ids: str = "", current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.PROMPTS_READ)
    selected = {item for item in ids.split(",") if item} or None
    return Response(
        content=workspace_service.prompts_markdown(project_id, selected),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="generated-prompts.md"'},
    )


@router.get("/{project_id}/download")
async def download_project(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    project = _get_visible_project(project_id, current_user)
    capabilities = project_service.capabilities_for(project, current_user.user_id, _role(current_user))
    required = {ProjectCapability.SCRIPT_READ, ProjectCapability.KNOWLEDGE_READ, ProjectCapability.ASSETS_READ, ProjectCapability.PROMPTS_READ}
    if not required.issubset(capabilities):
        raise HTTPException(status_code=403, detail="Full project download requires read permission for scripts, knowledge, assets, and prompts")
    archive = workspace_service.create_project_archive(project_id, project.name)
    return FileResponse(archive, media_type="application/zip", filename=f"{workspace_service._safe_name(project.name)}-project.zip")


@router.get("/{project_id}/agents/skills")
async def list_agent_skills(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    return {"skills": project_agent_service.list_skills()}


@router.post("/{project_id}/agents/script-analysis")
async def run_script_analysis_agent(project_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    try:
        run = project_agent_service.start_run(project_id, current_user.user_id, run_type="semantic_breakdown")
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))

    async def execute() -> None:
        try:
            result = await project_agent_service.run_script_analysis(
                project_id,
                on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                script_revision_id=run.get("script_revision_id"),
                skill_context=run.get("skill_context_snapshot"),
                contract_text=run.get("contract_text_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                run_id=run["run_id"],
                semantic_breakdown=True,
            )
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/agents/scene-analysis")
async def run_scene_analysis_agent(
    project_id: str,
    request: AgentSceneRunRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    try:
        run = project_agent_service.start_run(
            project_id,
            current_user.user_id,
            scene_numbers=request.scene_numbers,
            manual_conversation=request.manual_conversation,
            prompt=request.prompt,
        )
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))

    async def execute() -> None:
        try:
            result = await project_agent_service.run_script_analysis(
                project_id,
                on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                script_revision_id=run.get("script_revision_id"),
                skill_context=run.get("skill_context_snapshot"),
                contract_text=run.get("contract_text_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                scene_numbers=run.get("scene_numbers"),
                user_instruction=request.prompt,
                run_id=run["run_id"],
            )
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/agents/script-revision-edit")
async def run_script_revision_edit_agent(project_id: str, request: AgentMessageRequest, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
    run = project_agent_service.start_run(project_id, current_user.user_id, run_type="script_revision_edit", manual_conversation=True, prompt=request.prompt)

    async def execute() -> None:
        try:
            result = await project_agent_service.run_script_analysis(
                project_id, on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                script_revision_id=run.get("script_revision_id"), user_instruction=request.prompt, run_id=run["run_id"], script_revision_edit=True,
            )
            account = user_service.get_by_id(current_user.user_id)
            workspace_service.apply_agent_script_draft(project_id, result["result"], auto_activate=bool(account and account.preferences.get("agent_yolo_mode")))
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/agents/shot-design")
async def run_shot_design_agent(
    project_id: str,
    request: AgentShotDesignRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    try:
        run = project_agent_service.start_run(
            project_id,
            current_user.user_id,
            skill_id="shot-design",
            stage="shot_design",
            run_type="shot_design",
            scene_ids=request.scene_ids,
        )
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))

    async def execute() -> None:
        try:
            result = await project_agent_service.run_shot_design(
                project_id,
                on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                skill_context=run.get("skill_context_snapshot"),
                contract_text=run.get("contract_text_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                scene_ids=run.get("scene_ids"),
                run_id=run["run_id"],
            )
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/agents/prompt-generation")
async def run_prompt_generation_agent(
    project_id: str,
    request: AgentPromptGenerationRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    _require_capability(project_id, current_user, ProjectCapability.SCRIPT_READ)
    try:
        run = project_agent_service.start_run(
            project_id,
            current_user.user_id,
            skill_id="prompt-generation",
            stage="prompt_generation",
            run_type="prompt_generation",
            scene_ids=request.scene_ids,
        )
    except AgentProviderError as error:
        raise HTTPException(status_code=503, detail=str(error))

    async def execute() -> None:
        try:
            result = await project_agent_service.run_prompt_generation(
                project_id,
                on_output=lambda content: project_agent_service.append_output(project_id, run["run_id"], content),
                skill_context=run.get("skill_context_snapshot"),
                contract_text=run.get("contract_text_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                scene_ids=run.get("scene_ids"),
                run_id=run["run_id"],
            )
            project_agent_service.finish_run(project_id, run["run_id"], result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run["run_id"], error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run["run_id"], task)
    return {"run": run}


@router.post("/{project_id}/agents/runs/{run_id}/messages")
async def continue_agent_conversation(
    project_id: str,
    run_id: str,
    request: AgentMessageRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    run = project_agent_service.get_run_for_user(project_id, run_id, current_user.user_id, current_user.is_admin())
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    try:
        run = project_agent_service.continue_conversation(project_id, run_id, request.prompt)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))

    async def execute() -> None:
        try:
            history = run.get("conversation_messages", [])[:-1]
            result = await project_agent_service.run_script_analysis(
                project_id,
                on_output=lambda content: project_agent_service.append_output(project_id, run_id, content),
                script_revision_id=run.get("script_revision_id"),
                skill_context=run.get("skill_context_snapshot"),
                contract_text=run.get("contract_text_snapshot"),
                working_language=run.get("contract_snapshot", {}).get("working_language"),
                scene_numbers=run.get("scene_numbers"),
                user_instruction=request.prompt,
                conversation_history=history,
                run_id=run_id,
                script_revision_edit=run.get("run_type") == "script_revision_edit",
            )
            if run.get("run_type") == "script_revision_edit":
                account = user_service.get_by_id(current_user.user_id)
                workspace_service.apply_agent_script_draft(project_id, result["result"], auto_activate=bool(account and account.preferences.get("agent_yolo_mode")))
            project_agent_service.finish_run(project_id, run_id, result=result["result"])
        except asyncio.CancelledError:
            return
        except (ValueError, AgentProviderError, httpx.HTTPError) as error:
            project_agent_service.finish_run(project_id, run_id, error=str(error))

    task = asyncio.create_task(execute())
    project_agent_service.register_task(project_id, run_id, task)
    return {"run": run}


@router.get("/{project_id}/agents/runs/{run_id}")
async def get_agent_run(project_id: str, run_id: str, current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    run = project_agent_service.get_run_for_user(
        project_id,
        run_id,
        current_user.user_id,
        current_user.is_admin(),
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run": run}


@router.post("/{project_id}/agents/runs/{run_id}/apply")
async def apply_agent_run(project_id: str, run_id: str, request: AgentRunApplyRequest = AgentRunApplyRequest(), current_user: CurrentUser = Depends(get_current_user)):
    _require_capability(project_id, current_user, ProjectCapability.AGENT_RUN)
    run = project_agent_service.get_run_for_user(
        project_id, run_id, current_user.user_id, current_user.is_admin()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    if run.get("status") != "completed" or not isinstance(run.get("result"), dict):
        raise HTTPException(status_code=409, detail="Only a completed Agent draft can be applied")
    if run.get("applied_at"):
        return {"status": "already_applied", "workspace": workspace_service.load(project_id), "run": run}
    run_type = run.get("run_type", "scene_analysis")
    if run_type == "shot_design":
        _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
        workspace = workspace_service.apply_shot_design(project_id, run["result"], source_run_id=run_id)
    elif run_type == "prompt_generation":
        _require_capability(project_id, current_user, ProjectCapability.PROMPTS_WRITE)
        workspace = workspace_service.apply_batch_prompts(
            project_id, run["result"], source_run_id=run_id, model=run.get("model") or "agent"
        )
    elif run_type == "vfx_import":
        _require_capability(project_id, current_user, ProjectCapability.ASSETS_WRITE)
        workspace = workspace_service.apply_vfx_import(project_id, run["result"], source_run_id=run_id)
    elif run_type == "semantic_breakdown":
        _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
        workspace = workspace_service.load(project_id)
        if run.get("script_revision_id") and run["script_revision_id"] != workspace.get("active_script_revision_id"):
            raise HTTPException(status_code=409, detail="The active script changed after this draft was created. Start a new breakdown run.")
        try:
            workspace = workspace_service.apply_semantic_breakdown(project_id, run["result"], source_run_id=run_id, confirm_large_repairs=request.confirm_large_repairs)
        except BreakdownConfirmationRequired as error:
            raise HTTPException(status_code=409, detail={"code": "breakdown_confirmation_required", "diagnostics": error.diagnostics}) from error
    else:
        _require_capability(project_id, current_user, ProjectCapability.SCRIPT_WRITE)
        workspace = workspace_service.load(project_id)
        if run.get("script_revision_id") and run["script_revision_id"] != workspace.get("active_script_revision_id"):
            raise HTTPException(
                status_code=409,
                detail="The active script changed after this draft was created. Start a new analysis run.",
            )
        if run["result"].get("knowledge"):
            _require_capability(project_id, current_user, ProjectCapability.KNOWLEDGE_WRITE)
        workspace = workspace_service.apply_ai_analysis(project_id, run["result"], source_run_id=run_id)
    applied_run = project_agent_service.mark_applied(project_id, run_id, current_user.user_id) or run
    return {"status": "applied", "workspace": workspace, "run": applied_run}
