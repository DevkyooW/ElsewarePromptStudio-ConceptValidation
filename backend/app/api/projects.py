"""Project management endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from ..core.auth import CurrentUser, get_current_user
from ..models.project import ProjectMemberRole
from ..models.user import UserRole
from ..schemas.project import (
    ProjectCreateRequest,
    ProjectMemberAddRequest,
    ProjectMemberUpdateRequest,
)
from ..services.project_service import project_service

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _role(user: CurrentUser) -> UserRole:
    return UserRole(user.role.value)


@router.get("/")
async def list_projects(current_user: CurrentUser = Depends(get_current_user)):
    projects = project_service.list_for_user(current_user.user_id, _role(current_user))
    return {"projects": [project.to_dict() for project in projects]}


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
            config=request.config,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "created", "project": project.to_dict()}


@router.get("/{project_id}")
async def get_project(
    project_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project_service.can_view(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Forbidden")
    return {"project": project.to_dict()}


@router.post("/{project_id}/members")
async def add_member(
    project_id: str,
    request: ProjectMemberAddRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project_service.can_edit(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Forbidden")
    updated = project_service.add_member(
        project_id,
        email=request.email,
        role=request.role,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Target user not found")
    return {"status": "member_added", "project": updated.to_dict()}


@router.put("/{project_id}/members/{user_id}")
async def update_member(
    project_id: str,
    user_id: str,
    request: ProjectMemberUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project_service.can_edit(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Forbidden")
    updated = project_service.update_member(project_id, user_id=user_id, role=request.role)
    if not updated:
        raise HTTPException(status_code=404, detail="Member not found")
    return {"status": "member_updated", "project": updated.to_dict()}


@router.delete("/{project_id}/members/{user_id}")
async def remove_member(
    project_id: str,
    user_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    project = project_service.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not project_service.can_edit(project, current_user.user_id, _role(current_user)):
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        updated = project_service.remove_member(project_id, user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not updated:
        raise HTTPException(status_code=404, detail="Member not found")
    return {"status": "member_removed", "project": updated.to_dict()}
