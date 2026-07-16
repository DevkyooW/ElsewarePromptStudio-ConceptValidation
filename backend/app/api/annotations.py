"""
Elseware Prompt Studio - Annotation API
REST endpoints for prompt annotation, comparison, and export.
"""

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from ..core.auth import get_current_user
from ..models.annotation import ExportFormat, ExportRange
from ..schemas.annotation import (
    AnnotationCreateRequest,
    AnnotationListResponse,
    AnnotationResponse,
    AnnotationUpdateRequest,
    ComparisonRequest,
    ComparisonResponse,
    ExportRequest,
    ExportResponse,
    QualityStatsResponse,
)
from ..services.annotation_service import annotation_service
from ..services.export_service import export_service
from ..tasks.comparison_task import task_manager

router = APIRouter(
    prefix="/api/annotations",
    tags=["annotations"],
    dependencies=[Depends(get_current_user)],
)


# ==================== CRUD ====================


@router.post("/")
async def create_annotation(request: AnnotationCreateRequest):
    """Create a new annotation for a batch."""
    try:
        annotation = annotation_service.create_annotation(
            project_id=request.project_id,
            episode=request.episode,
            batch_id=request.batch_id,
            batch_index=request.batch_index,
            original_prompt=request.original_prompt,
            generation_count=request.generation_count,
            model_used=request.model_used,
            annotation_notes=request.annotation_notes,
        )
        return {"status": "created", "annotation": annotation.to_dict()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{project_id}/{batch_id}")
async def get_annotation(project_id: str, batch_id: str):
    """Get an annotation by project_id and batch_id."""
    annotation = annotation_service.get_annotation(project_id, batch_id)
    if not annotation:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {batch_id}",
        )
    return {"annotation": annotation.to_dict()}


@router.get("/{project_id}/by-id/{annotation_id}")
async def get_annotation_by_id(project_id: str, annotation_id: str):
    """Get an annotation by its UUID."""
    annotation = annotation_service.get_annotation_by_id(project_id, annotation_id)
    if not annotation:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {annotation_id}",
        )
    return {"annotation": annotation.to_dict()}


@router.put("/{project_id}/{annotation_id}")
async def update_annotation(
    project_id: str,
    annotation_id: str,
    request: AnnotationUpdateRequest,
    background_tasks: BackgroundTasks,
):
    """
    Update an annotation.
    If manual_prompt is provided, triggers background comparison.
    """
    annotation = annotation_service.update_annotation(
        project_id=project_id,
        annotation_id=annotation_id,
        manual_prompt=request.manual_prompt,
        annotation_notes=request.annotation_notes,
        generation_count=request.generation_count,
        quality_score=request.quality_score,
        quality_reason=request.quality_reason,
    )

    if not annotation:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {annotation_id}",
        )

    # Auto-trigger comparison if manual_prompt was uploaded
    if request.manual_prompt is not None:
        background_tasks.add_task(
            trigger_background_comparison,
            project_id,
            annotation_id,
        )

    return {"status": "updated", "annotation": annotation.to_dict()}


@router.delete("/{project_id}/{annotation_id}")
async def delete_annotation(project_id: str, annotation_id: str):
    """Delete an annotation."""
    success = annotation_service.delete_annotation(project_id, annotation_id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {annotation_id}",
        )
    return {"status": "deleted"}


@router.get("/list/{project_id}")
async def list_annotations(
    project_id: str,
    episode: Optional[int] = Query(default=None, ge=1),
    only_with_edits: bool = Query(default=False),
    only_with_comparisons: bool = Query(default=False),
):
    """List annotations for a project with optional filters."""
    annotations = annotation_service.list_annotations(
        project_id=project_id,
        episode=episode,
        only_with_edits=only_with_edits,
        only_with_comparisons=only_with_comparisons,
    )

    return {
        "annotations": [a.to_dict() for a in annotations],
        "total": len(annotations),
        "filters": {
            "project_id": project_id,
            "episode": episode,
            "only_with_edits": only_with_edits,
            "only_with_comparisons": only_with_comparisons,
        },
    }


# ==================== Comparison ====================


@router.post("/compare")
async def trigger_comparison(
    request: ComparisonRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger comparison for an annotation.
    Comparison runs in the background.
    """
    annotation = annotation_service.get_annotation_by_id(
        request.annotation_id.split(":")[0] if ":" in request.annotation_id else "",
        request.annotation_id,
    )

    # Try to find the annotation in any project
    if not annotation:
        # Search all projects (simple approach for now)
        for project_dir in (annotation_service.data_dir / "projects").iterdir():
            if not project_dir.is_dir():
                continue
            annotation = annotation_service.get_annotation_by_id(
                project_dir.name, request.annotation_id
            )
            if annotation:
                break

    if not annotation:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {request.annotation_id}",
        )

    # Queue the comparison task
    background_tasks.add_task(
        trigger_background_comparison,
        annotation.project_id,
        annotation.annotation_id,
        request.force,
    )

    return {
        "status": "queued",
        "annotation_id": annotation.annotation_id,
        "message": "Comparison queued for background processing",
    }


@router.get("/{project_id}/{annotation_id}/comparison")
async def get_comparison_result(project_id: str, annotation_id: str):
    """Get the comparison result for an annotation."""
    annotation = annotation_service.get_annotation_by_id(project_id, annotation_id)
    if not annotation:
        raise HTTPException(
            status_code=404,
            detail=f"Annotation not found: {annotation_id}",
        )

    if not annotation.comparison_result:
        return {
            "status": annotation.comparison_status.value,
            "message": "Comparison not yet completed",
        }

    return {
        "status": "completed",
        "comparison": annotation.comparison_result.to_dict(),
    }


async def trigger_background_comparison(
    project_id: str, annotation_id: str, force: bool = False
):
    """Helper to enqueue a comparison in the background."""
    if not task_manager._running:
        await task_manager.start()
    await task_manager.enqueue(project_id, annotation_id, force=force)


# ==================== Statistics ====================


@router.get("/statistics/{project_id}")
async def get_statistics(project_id: str):
    """Get accumulated quality statistics for a project."""
    stats = annotation_service.get_statistics(project_id)
    return {"statistics": stats.to_dict()}


@router.get("/task-stats")
async def get_task_stats():
    """Get background task manager statistics."""
    return {"stats": task_manager.get_stats()}


# ==================== Export ====================


@router.post("/export")
async def export_annotations(request: ExportRequest):
    """
    Export annotations in selected format and range.
    """
    try:
        project_ids = request.project_ids or []

        # Extract project_ids from episode/batch if not specified
        if not project_ids:
            # Default: search all projects
            projects_dir = annotation_service.data_dir / "projects"
            if projects_dir.exists():
                project_ids = [p.name for p in projects_dir.iterdir() if p.is_dir()]

        result = export_service.export(
            project_ids=project_ids,
            range_type=request.range_type,
            format=request.format,
            episodes=request.episodes,
            batch_ids=request.batch_ids,
            custom_annotation_ids=request.custom_annotation_ids,
            include_original=request.include_original,
            include_modified=request.include_modified,
            include_comparison=request.include_comparison,
            include_statistics=request.include_statistics,
        )

        return {
            "export_id": result["export_id"],
            "format": result["format"],
            "total_samples": result["total_samples"],
            "filename": result["filename"],
            "data": result["data"],
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export/save")
async def export_and_save(request: ExportRequest):
    """Export annotations and save to file."""
    try:
        project_ids = request.project_ids or []

        if not project_ids:
            projects_dir = annotation_service.data_dir / "projects"
            if projects_dir.exists():
                project_ids = [p.name for p in projects_dir.iterdir() if p.is_dir()]

        result = export_service.export(
            project_ids=project_ids,
            range_type=request.range_type,
            format=request.format,
            episodes=request.episodes,
            batch_ids=request.batch_ids,
            custom_annotation_ids=request.custom_annotation_ids,
        )

        filepath = export_service.save_to_file(result)

        return {
            "export_id": result["export_id"],
            "filepath": filepath,
            "total_samples": result["total_samples"],
            "size_bytes": len(result["data"]),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
