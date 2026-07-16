"""
Elseware Prompt Studio - Annotation Service
CRUD operations for prompt annotations and quality statistics.
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..models.annotation import (
    ComparisonStatus,
    PromptAnnotation,
    QualityStatistics,
)

logger = logging.getLogger(__name__)


class AnnotationService:
    """
    Service for managing prompt annotations.
    Uses JSON file storage in data/projects/{project_id}/prompts/ directory.
    """

    def __init__(self, data_dir: str = "./data"):
        self.data_dir = Path(data_dir)
        self._stats_cache: dict[str, QualityStatistics] = {}

    def _get_project_dir(self, project_id: str) -> Path:
        """Get the project's prompts directory."""
        return self.data_dir / "projects" / project_id / "prompts"

    def _get_annotation_path(self, annotation: PromptAnnotation) -> Path:
        """Get the JSON file path for an annotation."""
        project_dir = self._get_project_dir(annotation.project_id)
        episode_dir = project_dir / f"ep{annotation.episode}"
        episode_dir.mkdir(parents=True, exist_ok=True)
        return episode_dir / f"{annotation.batch_id}-annotation.json"

    def _get_original_prompt_path(self, annotation: PromptAnnotation) -> Path:
        """Get the path for the original generated prompt markdown."""
        project_dir = self._get_project_dir(annotation.project_id)
        episode_dir = project_dir / f"ep{annotation.episode}"
        episode_dir.mkdir(parents=True, exist_ok=True)
        return episode_dir / f"{annotation.batch_id}.md"

    def _get_modified_prompt_path(self, annotation: PromptAnnotation) -> Path:
        """Get the path for the user's modified prompt markdown."""
        project_dir = self._get_project_dir(annotation.project_id)
        episode_dir = project_dir / f"ep{annotation.episode}"
        episode_dir.mkdir(parents=True, exist_ok=True)
        return episode_dir / f"{annotation.batch_id}-modified.md"

    # ==================== CRUD ====================

    def create_annotation(
        self,
        project_id: str,
        episode: int,
        batch_id: str,
        batch_index: int,
        original_prompt: str,
        generation_count: int = 1,
        model_used: str = "",
        annotation_notes: Optional[str] = None,
    ) -> PromptAnnotation:
        """Create a new annotation and save it."""
        annotation = PromptAnnotation(
            project_id=project_id,
            episode=episode,
            batch_id=batch_id,
            batch_index=batch_index,
            original_prompt=original_prompt,
            generation_count=generation_count,
            model_used=model_used,
            annotation_notes=annotation_notes,
        )

        # Save the original prompt as markdown
        self._save_original_prompt(annotation)

        # Save the annotation metadata
        self._save_annotation(annotation)

        logger.info(f"Created annotation: {annotation.annotation_id} for {batch_id}")
        return annotation

    def get_annotation(
        self, project_id: str, batch_id: str
    ) -> Optional[PromptAnnotation]:
        """Get a single annotation by batch_id."""
        # Try to find it in any episode
        project_dir = self._get_project_dir(project_id)
        if not project_dir.exists():
            return None

        for episode_dir in project_dir.iterdir():
            if not episode_dir.is_dir():
                continue
            annotation_file = episode_dir / f"{batch_id}-annotation.json"
            if annotation_file.exists():
                return self._load_annotation(annotation_file)

        return None

    def get_annotation_by_id(
        self, project_id: str, annotation_id: str
    ) -> Optional[PromptAnnotation]:
        """Get annotation by its UUID."""
        project_dir = self._get_project_dir(project_id)
        if not project_dir.exists():
            return None

        for episode_dir in project_dir.iterdir():
            if not episode_dir.is_dir():
                continue
            for annotation_file in episode_dir.glob("*-annotation.json"):
                annotation = self._load_annotation(annotation_file)
                if annotation and annotation.annotation_id == annotation_id:
                    return annotation

        return None

    def update_annotation(
        self,
        project_id: str,
        annotation_id: str,
        manual_prompt: Optional[str] = None,
        annotation_notes: Optional[str] = None,
        generation_count: Optional[int] = None,
        quality_score: Optional[float] = None,
        quality_reason: Optional[str] = None,
    ) -> Optional[PromptAnnotation]:
        """Update an existing annotation."""
        annotation = self.get_annotation_by_id(project_id, annotation_id)
        if not annotation:
            return None

        if manual_prompt is not None:
            annotation.manual_prompt = manual_prompt
            annotation.has_manual_edit = True
            annotation.annotated_at = datetime.now(timezone.utc)
            # Save modified prompt as separate markdown
            self._save_modified_prompt(annotation)

        if annotation_notes is not None:
            annotation.annotation_notes = annotation_notes

        if generation_count is not None:
            annotation.generation_count = generation_count

        if quality_score is not None:
            annotation.quality_score = quality_score
            annotation.quality_reason = quality_reason
            annotation.scored_at = datetime.now(timezone.utc)
            # Update statistics
            self._update_statistics(
                project_id,
                quality_score,
                quality_reason or "",
                annotation.comparison_result.improvement_suggestions if annotation.comparison_result else [],
            )

        self._save_annotation(annotation)
        logger.info(f"Updated annotation: {annotation_id}")
        return annotation

    def delete_annotation(self, project_id: str, annotation_id: str) -> bool:
        """Delete an annotation."""
        annotation = self.get_annotation_by_id(project_id, annotation_id)
        if not annotation:
            return False

        annotation_path = self._get_annotation_path(annotation)
        if annotation_path.exists():
            annotation_path.unlink()

        # Also clean up prompt files
        original_path = self._get_original_prompt_path(annotation)
        if original_path.exists():
            original_path.unlink()

        modified_path = self._get_modified_prompt_path(annotation)
        if modified_path.exists():
            modified_path.unlink()

        logger.info(f"Deleted annotation: {annotation_id}")
        return True

    def list_annotations(
        self,
        project_id: str,
        episode: Optional[int] = None,
        only_with_edits: bool = False,
        only_with_comparisons: bool = False,
    ) -> list[PromptAnnotation]:
        """List annotations with optional filters."""
        project_dir = self._get_project_dir(project_id)
        if not project_dir.exists():
            return []

        annotations = []

        episode_dirs = (
            [project_dir / f"ep{episode}"] if episode
            else sorted(project_dir.iterdir())
        )

        for episode_dir in episode_dirs:
            if not episode_dir.is_dir():
                continue
            for annotation_file in sorted(episode_dir.glob("*-annotation.json")):
                annotation = self._load_annotation(annotation_file)
                if not annotation:
                    continue

                # Apply filters
                if only_with_edits and not annotation.has_manual_edit:
                    continue
                if only_with_comparisons and annotation.comparison_status != ComparisonStatus.COMPLETED:
                    continue

                annotations.append(annotation)

        # Sort by episode and batch_index
        annotations.sort(key=lambda a: (a.episode, a.batch_index))
        return annotations

    # ==================== Statistics ====================

    def get_statistics(self, project_id: str) -> QualityStatistics:
        """Get accumulated quality statistics."""
        cache_key = f"stats:{project_id}"
        if cache_key in self._stats_cache:
            return self._stats_cache[cache_key]

        stats_file = self.data_dir / "projects" / project_id / "statistics" / "quality-stats.json"

        if stats_file.exists():
            try:
                with open(stats_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    stats = QualityStatistics(
                        total_samples=data.get("total_samples", 0),
                        average_score=data.get("average_score", 0.0),
                        score_distribution=data.get("score_distribution", {str(i): 0 for i in range(6)}),
                        common_improvements=data.get("common_improvements", []),
                        scoring_criteria=data.get("scoring_criteria", "Initial scoring criteria."),
                    )
            except Exception as e:
                logger.error(f"Failed to load statistics: {e}")
                stats = QualityStatistics()
        else:
            stats = QualityStatistics()

        self._stats_cache[cache_key] = stats
        return stats

    def _update_statistics(
        self,
        project_id: str,
        score: float,
        reason: str,
        improvements: list[str],
    ) -> None:
        """Update statistics with a new score."""
        stats = self.get_statistics(project_id)
        stats.update_with_score(score, reason, improvements)
        self._save_statistics(project_id, stats)
        self._stats_cache[f"stats:{project_id}"] = stats

    def _save_statistics(self, project_id: str, stats: QualityStatistics) -> None:
        """Save statistics to file."""
        stats_dir = self.data_dir / "projects" / project_id / "statistics"
        stats_dir.mkdir(parents=True, exist_ok=True)
        stats_file = stats_dir / "quality-stats.json"

        with open(stats_file, "w", encoding="utf-8") as f:
            json.dump(stats.to_dict(), f, ensure_ascii=False, indent=2)

    # ==================== Internal ====================

    def _save_annotation(self, annotation: PromptAnnotation) -> None:
        """Save annotation to JSON file."""
        annotation_path = self._get_annotation_path(annotation)
        annotation_path.parent.mkdir(parents=True, exist_ok=True)

        with open(annotation_path, "w", encoding="utf-8") as f:
            json.dump(annotation.to_dict(), f, ensure_ascii=False, indent=2)

    def _load_annotation(self, file_path: Path) -> Optional[PromptAnnotation]:
        """Load annotation from JSON file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return PromptAnnotation.from_dict(data)
        except Exception as e:
            logger.error(f"Failed to load annotation from {file_path}: {e}")
            return None

    def _save_original_prompt(self, annotation: PromptAnnotation) -> None:
        """Save original prompt as markdown file."""
        prompt_path = self._get_original_prompt_path(annotation)
        prompt_path.parent.mkdir(parents=True, exist_ok=True)

        with open(prompt_path, "w", encoding="utf-8") as f:
            f.write(annotation.original_prompt)

    def _save_modified_prompt(self, annotation: PromptAnnotation) -> None:
        """Save modified prompt as markdown file."""
        if not annotation.manual_prompt:
            return
        prompt_path = self._get_modified_prompt_path(annotation)
        prompt_path.parent.mkdir(parents=True, exist_ok=True)

        with open(prompt_path, "w", encoding="utf-8") as f:
            f.write(annotation.manual_prompt)


# Global singleton
annotation_service = AnnotationService()
