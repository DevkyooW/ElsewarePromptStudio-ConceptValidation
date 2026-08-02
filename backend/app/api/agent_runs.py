"""Authenticated global Agent task and conversation views."""

from fastapi import APIRouter, Depends, HTTPException, Query

from ..core.auth import CurrentUser, get_current_user
from ..services.project_agent_service import project_agent_service

router = APIRouter(prefix="/api/agent-runs", tags=["agent-runs"])


@router.get("")
async def list_agent_runs(
    limit: int = Query(default=100, ge=1, le=200),
    current_user: CurrentUser = Depends(get_current_user),
):
    return {
        "runs": project_agent_service.list_runs_for_user(
            current_user.user_id,
            current_user.is_admin(),
            limit=limit,
        )
    }


@router.get("/{project_id}/{run_id}")
async def get_agent_run(
    project_id: str,
    run_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    run = project_agent_service.get_run_for_user(
        project_id,
        run_id,
        current_user.user_id,
        current_user.is_admin(),
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run": run}


@router.post("/{project_id}/{run_id}/cancel")
async def cancel_agent_run(
    project_id: str,
    run_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    run = project_agent_service.get_run_for_user(
        project_id, run_id, current_user.user_id, current_user.is_admin()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return {"run": project_agent_service.cancel_run(project_id, run_id)}


@router.delete("/{project_id}/{run_id}")
async def delete_agent_run(
    project_id: str,
    run_id: str,
    current_user: CurrentUser = Depends(get_current_user),
):
    run = project_agent_service.get_run_for_user(
        project_id, run_id, current_user.user_id, current_user.is_admin()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    project_agent_service.delete_run(project_id, run_id)
    return {"status": "deleted"}
