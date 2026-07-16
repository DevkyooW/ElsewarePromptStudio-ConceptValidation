"""
Elseware Prompt Studio - Export Service
Export annotations and comparisons for model fine-tuning data accumulation.
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..models.annotation import (
    ExportFormat,
    ExportRange,
    PromptAnnotation,
)
from .annotation_service import AnnotationService

logger = logging.getLogger(__name__)


class ExportService:
    """Service for exporting annotations in various formats."""

    def __init__(self, data_dir: str = "./data"):
        self.data_dir = Path(data_dir)
        self.annotation_service = AnnotationService(data_dir)
        self.exports_dir = self.data_dir / "exports"

    def export(
        self,
        project_ids: list[str],
        range_type: ExportRange,
        format: ExportFormat = ExportFormat.JSON,
        episodes: Optional[list[int]] = None,
        batch_ids: Optional[list[str]] = None,
        custom_annotation_ids: Optional[list[str]] = None,
        include_original: bool = True,
        include_modified: bool = True,
        include_comparison: bool = True,
        include_statistics: bool = True,
    ) -> dict:
        """
        Export annotations based on range selection.

        Returns:
            dict with keys: export_id, format, total_samples, data, filename
        """
        # Collect annotations based on range
        annotations = self._collect_annotations(
            project_ids=project_ids,
            range_type=range_type,
            episodes=episodes,
            batch_ids=batch_ids,
            custom_annotation_ids=custom_annotation_ids,
        )

        if not annotations:
            return {
                "export_id": str(uuid.uuid4()),
                "format": format.value,
                "total_samples": 0,
                "data": "",
                "filename": self._generate_filename(range_type, format),
            }

        # Get statistics if requested
        statistics = None
        if include_statistics and len(project_ids) == 1:
            statistics = self.annotation_service.get_statistics(project_ids[0])

        # Build export data
        export_data = self._build_export_data(
            annotations=annotations,
            project_ids=project_ids,
            include_original=include_original,
            include_modified=include_modified,
            include_comparison=include_comparison,
            statistics=statistics,
        )

        # Serialize based on format
        if format == ExportFormat.JSON:
            output = json.dumps(export_data, ensure_ascii=False, indent=2)
            extension = "json"
        elif format == ExportFormat.JSONL:
            output = self._to_jsonl(export_data)
            extension = "jsonl"
        elif format == ExportFormat.MARKDOWN:
            output = self._to_markdown(export_data)
            extension = "md"
        else:
            output = json.dumps(export_data, ensure_ascii=False, indent=2)
            extension = "json"

        export_id = str(uuid.uuid4())
        filename = self._generate_filename(range_type, format, export_id)

        return {
            "export_id": export_id,
            "format": format.value,
            "total_samples": len(annotations),
            "data": output,
            "filename": filename,
        }

    def save_to_file(self, export_result: dict) -> str:
        """Save export result to file. Returns file path."""
        self.exports_dir.mkdir(parents=True, exist_ok=True)

        # Add timestamp to filename
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        filename = f"{timestamp}-{export_result['filename']}"
        filepath = self.exports_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(export_result["data"])

        logger.info(f"Saved export: {filepath}")
        return str(filepath)

    def _collect_annotations(
        self,
        project_ids: list[str],
        range_type: ExportRange,
        episodes: Optional[list[int]],
        batch_ids: Optional[list[str]],
        custom_annotation_ids: Optional[list[str]],
    ) -> list[PromptAnnotation]:
        """Collect annotations based on range type."""
        annotations = []

        if range_type == ExportRange.BATCH:
            if not batch_ids:
                return []
            for project_id in project_ids:
                for batch_id in batch_ids:
                    ann = self.annotation_service.get_annotation(project_id, batch_id)
                    if ann:
                        annotations.append(ann)

        elif range_type == ExportRange.EPISODE:
            if not episodes:
                return []
            for project_id in project_ids:
                for episode in episodes:
                    annotations.extend(
                        self.annotation_service.list_annotations(project_id, episode=episode)
                    )

        elif range_type == ExportRange.PROJECT:
            for project_id in project_ids:
                annotations.extend(
                    self.annotation_service.list_annotations(project_id)
                )

        elif range_type == ExportRange.CUSTOM:
            if not custom_annotation_ids:
                return []
            for project_id in project_ids:
                for ann_id in custom_annotation_ids:
                    ann = self.annotation_service.get_annotation_by_id(project_id, ann_id)
                    if ann:
                        annotations.append(ann)

        return annotations

    def _build_export_data(
        self,
        annotations: list[PromptAnnotation],
        project_ids: list[str],
        include_original: bool,
        include_modified: bool,
        include_comparison: bool,
        statistics=None,
    ) -> dict:
        """Build the export data structure."""
        samples = []

        for ann in annotations:
            sample = {
                "id": ann.batch_id,
                "annotation_id": ann.annotation_id,
                "project_id": ann.project_id,
                "episode": ann.episode,
                "batch_index": ann.batch_index,
                "generation_count": ann.generation_count,
                "model_used": ann.model_used,
                "generated_at": ann.generated_at.isoformat(),
                "annotation_notes": ann.annotation_notes,
                "has_manual_edit": ann.has_manual_edit,
            }

            if include_original:
                sample["original_prompt"] = ann.original_prompt

            if include_modified:
                sample["modified_prompt"] = ann.manual_prompt

            if include_comparison and ann.comparison_result:
                sample["comparison"] = ann.comparison_result.to_dict()
                sample["quality_score"] = ann.comparison_result.quality_score
                sample["quality_reason"] = ann.comparison_result.quality_reason

            if ann.quality_score is not None:
                sample["manual_score"] = ann.quality_score
                sample["manual_score_reason"] = ann.quality_reason

            samples.append(sample)

        result = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "export_version": "1.0",
            "project_ids": project_ids,
            "total_samples": len(samples),
            "annotated_samples": sum(1 for s in samples if s.get("modified_prompt")),
            "compared_samples": sum(1 for s in samples if "comparison" in s),
            "samples": samples,
        }

        if statistics:
            result["statistics"] = statistics.to_dict()

        return result

    def _to_jsonl(self, export_data: dict) -> str:
        """Convert to JSONL format (one JSON object per line)."""
        lines = []
        for sample in export_data.get("samples", []):
            # Flatten into training-friendly format
            training_sample = {
                "prompt": sample.get("modified_prompt") or sample.get("original_prompt"),
                "original_prompt": sample.get("original_prompt"),
                "modified_prompt": sample.get("modified_prompt"),
                "quality_score": sample.get("quality_score") or sample.get("manual_score"),
                "improvements": sample.get("comparison", {}).get("improvement_suggestions", []),
                "context": {
                    "episode": sample.get("episode"),
                    "batch_index": sample.get("batch_index"),
                    "generation_count": sample.get("generation_count"),
                },
            }
            lines.append(json.dumps(training_sample, ensure_ascii=False))

        return "\n".join(lines)

    def _to_markdown(self, export_data: dict) -> str:
        """Convert to readable Markdown format."""
        lines = [
            "# Prompt Annotation Export",
            "",
            f"**Exported**: {export_data.get('exported_at', 'unknown')}",
            f"**Projects**: {', '.join(export_data.get('project_ids', []))}",
            f"**Total Samples**: {export_data.get('total_samples', 0)}",
            f"**Annotated**: {export_data.get('annotated_samples', 0)}",
            f"**Compared**: {export_data.get('compared_samples', 0)}",
            "",
        ]

        if "statistics" in export_data:
            stats = export_data["statistics"]
            lines.extend([
                "## Statistics",
                "",
                f"- Average Score: {stats.get('average_score', 0):.2f}",
                f"- Total Samples: {stats.get('total_samples', 0)}",
                "",
                "### Score Distribution",
                "",
            ])
            for score, count in stats.get("score_distribution", {}).items():
                lines.append(f"- Score {score}: {count} samples")
            lines.append("")

            if stats.get("common_improvements"):
                lines.extend([
                    "### Common Improvements",
                    "",
                ])
                for imp in stats["common_improvements"][:10]:
                    lines.append(f"- {imp}")
                lines.append("")

        lines.append("## Samples")
        lines.append("")

        for i, sample in enumerate(export_data.get("samples", []), 1):
            lines.extend([
                f"### {i}. {sample.get('id', 'unknown')}",
                "",
                f"- **Episode**: {sample.get('episode')}",
                f"- **Generation Count**: {sample.get('generation_count')}",
                f"- **Has Manual Edit**: {'Yes' if sample.get('has_manual_edit') else 'No'}",
            ])

            if sample.get("quality_score"):
                lines.append(f"- **Quality Score**: {sample['quality_score']}/5")
                if sample.get("quality_reason"):
                    lines.append(f"  - Reason: {sample['quality_reason']}")

            lines.extend([
                "",
                "**Original Prompt**:",
                "```",
                sample.get("original_prompt", ""),
                "```",
                "",
            ])

            if sample.get("modified_prompt"):
                lines.extend([
                    "**Modified Prompt**:",
                    "```",
                    sample["modified_prompt"],
                    "```",
                    "",
                ])

            if "comparison" in sample:
                comp = sample["comparison"]
                lines.append("**Comparison Analysis**:")
                lines.append(f"> {comp.get('overall_summary', '')}")
                lines.append("")

                if comp.get("dimensions"):
                    lines.append("**Differences by Dimension**:")
                    for dim in comp["dimensions"]:
                        lines.append(f"- **{dim.get('dimension_label', dim.get('dimension'))}**: {dim.get('summary', '')}")
                    lines.append("")

                if comp.get("improvement_suggestions"):
                    lines.append("**Improvement Suggestions**:")
                    for sug in comp["improvement_suggestions"]:
                        lines.append(f"- {sug}")
                    lines.append("")

            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def _generate_filename(
        self, range_type: ExportRange, format: ExportFormat, export_id: str = ""
    ) -> str:
        """Generate a filename for the export."""
        ext_map = {
            ExportFormat.JSON: "json",
            ExportFormat.JSONL: "jsonl",
            ExportFormat.MARKDOWN: "md",
        }
        ext = ext_map.get(format, "json")

        if export_id:
            return f"export-{export_id[:8]}.{ext}"

        return f"export-{range_type.value}.{ext}"


# Global singleton
export_service = ExportService()
