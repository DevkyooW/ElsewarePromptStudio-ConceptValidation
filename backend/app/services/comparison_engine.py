"""
Elseware Prompt Studio - Comparison Engine
AI-powered comparison of original vs modified prompts across 7 dimensions.
"""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Optional

from ..ai.service import AIService, AIRequest, TaskType, ModelTier
from ..models.annotation import (
    ComparisonDimension,
    ComparisonResult,
    PromptAnnotation,
)

logger = logging.getLogger(__name__)


# The 7 dimensions to compare
COMPARISON_DIMENSIONS = [
    {
        "id": "art_description",
        "label": "基础美术描述",
        "label_en": "Art Description",
        "description": "Visual elements, lighting, color, atmosphere descriptions",
    },
    {
        "id": "staging_diagram",
        "label": "站位图",
        "label_en": "Staging Diagram",
        "description": "Character positioning, blocking, spatial relationships",
    },
    {
        "id": "shot_count",
        "label": "镜头数量",
        "label_en": "Shot Count",
        "description": "Total number of shots, additions/removals",
    },
    {
        "id": "shot_framing",
        "label": "镜头景别",
        "label_en": "Shot Framing",
        "description": "Shot types (wide/medium/close-up) and composition",
    },
    {
        "id": "performance_design",
        "label": "镜头表演",
        "label_en": "Performance Design",
        "description": "Character actions, expressions, micro-movements",
    },
    {
        "id": "emotional_design",
        "label": "情绪设计",
        "label_en": "Emotional Design",
        "description": "Emotional arc, tone, beats, intensity",
    },
    {
        "id": "time_description",
        "label": "时间描述",
        "label_en": "Time Description",
        "description": "Timing, pacing, duration, rhythm notes",
    },
]


class ComparisonEngine:
    """
    Engine for comparing original vs modified prompts.
    Uses AI service to perform structured analysis.
    """

    def __init__(self):
        self.ai_service = AIService()

    def _build_comparison_prompt(self, annotation: PromptAnnotation) -> str:
        """Build the AI prompt for comparison."""
        dim_list = "\n".join([
            f"{i+1}. **{d['label']} ({d['label_en']})**: {d['description']}"
            for i, d in enumerate(COMPARISON_DIMENSIONS)
        ])

        prompt = f"""You are analyzing two versions of a video generation prompt for Seedance2.

## ORIGINAL (AI-generated)
```
{annotation.original_prompt}
```

## MODIFIED (Human-edited)
```
{annotation.manual_prompt or "(not modified)"}
```

## Your Task

Compare these two versions across these 7 dimensions:

{dim_list}

For EACH dimension, provide:
- `summary`: Brief 1-2 sentence summary of the differences
- `original_detail`: What the original version had
- `modified_detail`: What the human changed
- `improvement_direction`: Specific suggestion for future improvement

Also provide:
- `overall_summary`: 2-3 sentence overall comparison
- `improvement_suggestions`: Array of 3-5 actionable improvement suggestions
- `quality_score`: Number 0-5 (0=poor, 5=excellent) for the original prompt quality
- `quality_reason`: Brief 1-sentence reason for the score

## Output Format

Respond with ONLY valid JSON in this exact structure:
```json
{{
  "dimensions": [
    {{
      "dimension": "art_description",
      "summary": "...",
      "original_detail": "...",
      "modified_detail": "...",
      "improvement_direction": "..."
    }},
    ... (one entry per dimension)
  ],
  "overall_summary": "...",
  "improvement_suggestions": ["...", "...", "..."],
  "quality_score": 4.0,
  "quality_reason": "..."
}}
```

Be specific and actionable. Focus on differences that would help improve future prompt generation.
"""
        return prompt

    def _parse_comparison_response(
        self,
        annotation: PromptAnnotation,
        raw_response: str,
        model_used: str,
    ) -> ComparisonResult:
        """Parse AI response into ComparisonResult."""
        # Try to extract JSON from response
        json_str = self._extract_json(raw_response)

        result = ComparisonResult(
            annotation_id=annotation.annotation_id,
            model_used=model_used,
            raw_response=raw_response,
        )

        if not json_str:
            logger.warning(f"Failed to extract JSON from comparison response")
            result.overall_summary = "Failed to parse AI response"
            return result

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            result.overall_summary = "Failed to decode AI response"
            return result

        # Map dimensions
        dim_map = {d["id"]: d for d in COMPARISON_DIMENSIONS}
        for dim_data in data.get("dimensions", []):
            dim_id = dim_data.get("dimension", "")
            dim_info = dim_map.get(dim_id, {"label": dim_id, "label_en": dim_id})

            result.dimensions.append(ComparisonDimension(
                dimension=dim_id,
                dimension_label=dim_info.get("label", dim_id),
                summary=dim_data.get("summary", ""),
                original_detail=dim_data.get("original_detail", ""),
                modified_detail=dim_data.get("modified_detail", ""),
                improvement_direction=dim_data.get("improvement_direction", ""),
            ))

        result.overall_summary = data.get("overall_summary", "")
        result.improvement_suggestions = data.get("improvement_suggestions", [])

        # Parse quality score
        score = data.get("quality_score")
        if isinstance(score, (int, float)):
            result.quality_score = max(0.0, min(5.0, float(score)))
        result.quality_reason = data.get("quality_reason", "")

        return result

    def _extract_json(self, text: str) -> Optional[str]:
        """Extract JSON from text that may contain markdown fences."""
        # Try to find JSON in markdown code blocks
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if json_match:
            return json_match.group(1)

        # Try to find raw JSON
        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            return json_match.group(0)

        return None

    async def compare(
        self, annotation: PromptAnnotation
    ) -> ComparisonResult:
        """
        Compare original vs modified prompt using AI.
        Returns ComparisonResult with 7-dimension analysis.
        """
        if not annotation.has_manual_edit or not annotation.manual_prompt:
            raise ValueError("Cannot compare: annotation has no manual edit")

        # Build prompt
        prompt = self._build_comparison_prompt(annotation)

        # Call AI service
        request = AIRequest(
            prompt=prompt,
            task_type=TaskType.COMPLEX_REASONING,
            context_length=len(annotation.original_prompt) + len(annotation.manual_prompt or ""),
            system_prompt=(
                "You are an expert at analyzing video generation prompts. "
                "Compare prompts precisely and provide actionable feedback."
            ),
            max_tokens=4096,
            temperature=0.3,  # Lower temperature for more consistent analysis
        )

        try:
            response = await self.ai_service.generate(request)

            # Parse response
            result = self._parse_comparison_response(
                annotation,
                response.content,
                response.model,
            )
            result.compared_at = datetime.now(timezone.utc)

            return result

        except Exception as e:
            logger.error(f"Comparison failed for {annotation.annotation_id}: {e}")
            return ComparisonResult(
                annotation_id=annotation.annotation_id,
                model_used="error",
                overall_summary=f"Comparison failed: {str(e)}",
            )


# Global singleton
comparison_engine = ComparisonEngine()
