"""
Elseware Prompt Studio - Annotation Data Models
Data classes for prompt annotation, comparison, and quality scoring.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
import uuid


class ComparisonStatus(str, Enum):
    """Status of a comparison task."""
    PENDING = "pending"
    COMPARING = "comparing"
    COMPLETED = "completed"
    FAILED = "failed"


class ExportFormat(str, Enum):
    """Export format options."""
    JSON = "json"
    JSONL = "jsonl"
    MARKDOWN = "markdown"


class ExportRange(str, Enum):
    """Export range options."""
    BATCH = "batch"
    EPISODE = "episode"
    PROJECT = "project"
    CUSTOM = "custom"


@dataclass
class ComparisonDimension:
    """A single dimension of comparison between original and modified prompt."""
    dimension: str                  # e.g., "art_description"
    dimension_label: str            # e.g., "基础美术描述"
    summary: str                    # Brief summary of differences
    original_detail: str            # What original had
    modified_detail: str            # What user changed
    improvement_direction: str      # Suggested improvement


@dataclass
class ComparisonResult:
    """Result of AI comparison between original and modified prompts."""
    comparison_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    annotation_id: str = ""
    compared_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
    dimensions: list[ComparisonDimension] = field(default_factory=list)
    overall_summary: str = ""
    improvement_suggestions: list[str] = field(default_factory=list)
    quality_score: Optional[float] = None  # 0-5
    quality_reason: Optional[str] = None
    raw_response: str = ""

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "comparison_id": self.comparison_id,
            "annotation_id": self.annotation_id,
            "compared_at": self.compared_at.isoformat(),
            "model_used": self.model_used,
            "dimensions": [
                {
                    "dimension": d.dimension,
                    "dimension_label": d.dimension_label,
                    "summary": d.summary,
                    "original_detail": d.original_detail,
                    "modified_detail": d.modified_detail,
                    "improvement_direction": d.improvement_direction,
                }
                for d in self.dimensions
            ],
            "overall_summary": self.overall_summary,
            "improvement_suggestions": self.improvement_suggestions,
            "quality_score": self.quality_score,
            "quality_reason": self.quality_reason,
        }


@dataclass
class PromptAnnotation:
    """Annotation metadata for a single batch of prompts."""
    annotation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    episode: int = 0
    batch_id: str = ""              # e.g., "ep1-batch-3"
    batch_index: int = 0            # Order in episode

    # Original generated prompt
    original_prompt: str = ""
    generation_count: int = 1       # How many times regenerated
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""

    # User annotation
    has_manual_edit: bool = False
    manual_prompt: Optional[str] = None
    annotated_at: Optional[datetime] = None
    annotation_notes: Optional[str] = None

    # Comparison result
    comparison_status: ComparisonStatus = ComparisonStatus.PENDING
    comparison_result: Optional[ComparisonResult] = None

    # Quality score (from comparison or manual)
    quality_score: Optional[float] = None
    quality_reason: Optional[str] = None
    scored_at: Optional[datetime] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "annotation_id": self.annotation_id,
            "project_id": self.project_id,
            "episode": self.episode,
            "batch_id": self.batch_id,
            "batch_index": self.batch_index,
            "original_prompt": self.original_prompt,
            "generation_count": self.generation_count,
            "generated_at": self.generated_at.isoformat(),
            "model_used": self.model_used,
            "has_manual_edit": self.has_manual_edit,
            "manual_prompt": self.manual_prompt,
            "annotated_at": self.annotated_at.isoformat() if self.annotated_at else None,
            "annotation_notes": self.annotation_notes,
            "comparison_status": self.comparison_status.value,
            "comparison_result": self.comparison_result.to_dict() if self.comparison_result else None,
            "quality_score": self.quality_score,
            "quality_reason": self.quality_reason,
            "scored_at": self.scored_at.isoformat() if self.scored_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PromptAnnotation":
        """Create from dictionary (loaded from JSON)."""
        annotation = cls()
        annotation.annotation_id = data.get("annotation_id", annotation.annotation_id)
        annotation.project_id = data.get("project_id", "")
        annotation.episode = data.get("episode", 0)
        annotation.batch_id = data.get("batch_id", "")
        annotation.batch_index = data.get("batch_index", 0)
        annotation.original_prompt = data.get("original_prompt", "")
        annotation.generation_count = data.get("generation_count", 1)
        annotation.generated_at = datetime.fromisoformat(data["generated_at"]) if data.get("generated_at") else datetime.now(timezone.utc)
        annotation.model_used = data.get("model_used", "")
        annotation.has_manual_edit = data.get("has_manual_edit", False)
        annotation.manual_prompt = data.get("manual_prompt")
        annotation.annotated_at = datetime.fromisoformat(data["annotated_at"]) if data.get("annotated_at") else None
        annotation.annotation_notes = data.get("annotation_notes")
        annotation.comparison_status = ComparisonStatus(data.get("comparison_status", "pending"))
        annotation.quality_score = data.get("quality_score")
        annotation.quality_reason = data.get("quality_reason")
        annotation.scored_at = datetime.fromisoformat(data["scored_at"]) if data.get("scored_at") else None

        # Parse comparison result if present
        if data.get("comparison_result"):
            cr = data["comparison_result"]
            annotation.comparison_result = ComparisonResult(
                comparison_id=cr.get("comparison_id", ""),
                annotation_id=cr.get("annotation_id", ""),
                compared_at=datetime.fromisoformat(cr["compared_at"]) if cr.get("compared_at") else datetime.now(timezone.utc),
                model_used=cr.get("model_used", ""),
                dimensions=[
                    ComparisonDimension(**d) for d in cr.get("dimensions", [])
                ],
                overall_summary=cr.get("overall_summary", ""),
                improvement_suggestions=cr.get("improvement_suggestions", []),
                quality_score=cr.get("quality_score"),
                quality_reason=cr.get("quality_reason"),
                raw_response=cr.get("raw_response", ""),
            )

        return annotation


@dataclass
class QualityStatistics:
    """Accumulated quality statistics across all annotations."""
    total_samples: int = 0
    average_score: float = 0.0
    score_distribution: dict = field(default_factory=lambda: {str(i): 0 for i in range(6)})
    common_improvements: list[str] = field(default_factory=list)
    scoring_criteria: str = "Initial scoring based on prompt completeness, structure, and alignment with 7 core rules."

    def to_dict(self) -> dict:
        return {
            "total_samples": self.total_samples,
            "average_score": self.average_score,
            "score_distribution": self.score_distribution,
            "common_improvements": self.common_improvements,
            "scoring_criteria": self.scoring_criteria,
        }

    def update_with_score(self, score: float, reason: str, improvements: list[str]) -> None:
        """Update statistics with a new score."""
        self.total_samples += 1

        # Update running average
        self.average_score = (
            (self.average_score * (self.total_samples - 1) + score) / self.total_samples
        )

        # Update distribution
        bucket = str(int(score))
        if bucket in self.score_distribution:
            self.score_distribution[bucket] += 1

        # Update common improvements (keep top 10)
        for imp in improvements:
            if imp not in self.common_improvements:
                self.common_improvements.append(imp)
        self.common_improvements = self.common_improvements[:10]

        # Update scoring criteria based on sample count
        if self.total_samples >= 10 and self.total_samples % 10 == 0:
            self._update_criteria()

    def _update_criteria(self) -> None:
        """Evolve scoring criteria based on accumulated data."""
        # This would ideally call AI to analyze patterns
        # For now, use rule-based updates
        if self.average_score < 2.0:
            self.scoring_criteria = (
                "Focus on basic structure: ensure all 5 modules present, "
                "batch duration within limits, proper shot formatting."
            )
        elif self.average_score < 3.5:
            self.scoring_criteria = (
                "Focus on quality: emotional arc clarity, camera movement purpose, "
                "dialogue pacing accuracy, reaction shot coverage."
            )
        else:
            self.scoring_criteria = (
                "Focus on refinement: creative staging, nuanced performance direction, "
                "sophisticated transitions, layered emotional beats."
            )
