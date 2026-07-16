"""
Elseware Prompt Studio - Annotation API Schemas
Pydantic models for API request/response validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from ..models.annotation import ComparisonStatus, ExportFormat, ExportRange


# ==================== Annotation CRUD ====================


class AnnotationCreateRequest(BaseModel):
    """Request to create a new annotation."""

    project_id: str
    episode: int = Field(ge=1)
    batch_id: str
    batch_index: int = Field(ge=0)
    original_prompt: str
    generation_count: int = Field(default=1, ge=1)
    model_used: str = ""
    annotation_notes: Optional[str] = None


class AnnotationUpdateRequest(BaseModel):
    """Request to update an existing annotation."""

    manual_prompt: Optional[str] = None
    annotation_notes: Optional[str] = None
    generation_count: Optional[int] = Field(default=None, ge=1)
    quality_score: Optional[float] = Field(default=None, ge=0, le=5)
    quality_reason: Optional[str] = None


class AnnotationResponse(BaseModel):
    """Response with annotation data."""

    annotation_id: str
    project_id: str
    episode: int
    batch_id: str
    batch_index: int
    original_prompt: str
    generation_count: int
    generated_at: str
    model_used: str
    has_manual_edit: bool
    manual_prompt: Optional[str] = None
    annotated_at: Optional[str] = None
    annotation_notes: Optional[str] = None
    comparison_status: str
    comparison_result: Optional[dict] = None
    quality_score: Optional[float] = None
    quality_reason: Optional[str] = None
    scored_at: Optional[str] = None


class AnnotationListResponse(BaseModel):
    """List of annotations with metadata."""

    annotations: list[dict]
    total: int
    filters: dict


# ==================== Comparison ====================


class ComparisonRequest(BaseModel):
    """Request to trigger comparison."""

    annotation_id: str
    force: bool = False  # Re-compare even if already done


class ComparisonResponse(BaseModel):
    """Response with comparison results."""

    comparison_id: str
    annotation_id: str
    status: str  # pending / comparing / completed / failed
    dimensions: list[dict]
    overall_summary: str
    improvement_suggestions: list[str]
    quality_score: Optional[float] = None
    quality_reason: Optional[str] = None
    compared_at: Optional[str] = None


# ==================== Statistics ====================


class QualityStatsResponse(BaseModel):
    """Quality statistics across all annotations."""

    total_samples: int
    average_score: float
    score_distribution: dict
    common_improvements: list[str]
    scoring_criteria: str


# ==================== Export ====================


class ExportRequest(BaseModel):
    """Request to export data."""

    range_type: ExportRange  # batch / episode / project / custom
    format: ExportFormat = ExportFormat.JSON

    # For range_type=batch
    batch_ids: list[str] = []

    # For range_type=episode
    episodes: list[int] = []

    # For range_type=project
    project_ids: list[str] = []

    # For range_type=custom
    custom_annotation_ids: list[str] = []

    # Include options
    include_original: bool = True
    include_modified: bool = True
    include_comparison: bool = True
    include_statistics: bool = True


class ExportResponse(BaseModel):
    """Response with export data."""

    export_id: str
    format: str
    total_samples: int
    data: str  # JSON string, JSONL, or markdown
    filename: str
