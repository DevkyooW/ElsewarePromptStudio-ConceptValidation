"""
Elseware Prompt Studio - Comparison Background Tasks
Async tasks for running AI comparisons when system has spare capacity.
"""

import asyncio
import logging
from typing import Optional

from ..core.config import settings
from ..models.annotation import ComparisonStatus, PromptAnnotation
from ..services.annotation_service import AnnotationService
from ..services.comparison_engine import comparison_engine

logger = logging.getLogger(__name__)


class ComparisonTaskManager:
    """
    Manages background comparison tasks.
    Uses simple asyncio queue for now; can be upgraded to Celery later.
    """

    def __init__(self, max_concurrent: int = 3):
        self.annotation_service = AnnotationService()
        self.max_concurrent = max_concurrent
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._queue: asyncio.Queue = None  # Will be initialized lazily
        self._running = False
        self._stats = {
            "total_queued": 0,
            "total_completed": 0,
            "total_failed": 0,
        }

    async def start(self) -> None:
        """Start the task manager."""
        if self._running:
            return

        self._running = True
        self._semaphore = asyncio.Semaphore(self.max_concurrent)
        self._queue = asyncio.Queue()

        # Start worker tasks
        for i in range(self.max_concurrent):
            asyncio.create_task(self._worker(f"worker-{i}"))

        logger.info(f"Comparison task manager started with {self.max_concurrent} workers")

    async def stop(self) -> None:
        """Stop the task manager."""
        self._running = False
        logger.info("Comparison task manager stopped")

    async def enqueue(
        self, project_id: str, annotation_id: str, force: bool = False
    ) -> dict:
        """
        Enqueue a comparison task.
        Returns immediately with task info; result available later.
        """
        annotation = self.annotation_service.get_annotation_by_id(project_id, annotation_id)
        if not annotation:
            return {"status": "error", "message": "Annotation not found"}

        if not annotation.has_manual_edit:
            return {"status": "error", "message": "No manual edit to compare"}

        if annotation.comparison_status == ComparisonStatus.COMPLETED and not force:
            return {"status": "already_completed", "annotation_id": annotation_id}

        # Mark as queued
        annotation.comparison_status = ComparisonStatus.PENDING
        self.annotation_service._save_annotation(annotation)

        # Queue the task
        await self._queue.put((project_id, annotation_id))

        self._stats["total_queued"] += 1
        logger.info(f"Enqueued comparison: {annotation_id}")

        return {
            "status": "queued",
            "annotation_id": annotation_id,
            "position": self._queue.qsize(),
        }

    async def _worker(self, name: str) -> None:
        """Worker that processes comparison tasks from the queue."""
        while self._running:
            try:
                # Wait for a task with timeout so we can check _running
                try:
                    project_id, annotation_id = await asyncio.wait_for(
                        self._queue.get(), timeout=5.0
                    )
                except asyncio.TimeoutError:
                    continue

                async with self._semaphore:
                    await self._process_one(project_id, annotation_id, name)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {name} error: {e}", exc_info=True)

    async def _process_one(
        self, project_id: str, annotation_id: str, worker_name: str
    ) -> None:
        """Process a single comparison task."""
        annotation = self.annotation_service.get_annotation_by_id(project_id, annotation_id)
        if not annotation:
            logger.warning(f"Annotation {annotation_id} not found")
            return

        # Mark as comparing
        annotation.comparison_status = ComparisonStatus.COMPARING
        self.annotation_service._save_annotation(annotation)

        logger.info(f"[{worker_name}] Comparing {annotation_id}...")

        try:
            # Run comparison
            result = await comparison_engine.compare(annotation)

            # Update annotation
            annotation.comparison_result = result
            annotation.comparison_status = ComparisonStatus.COMPLETED
            annotation.quality_score = result.quality_score
            annotation.quality_reason = result.quality_reason
            annotation.scored_at = result.compared_at

            self.annotation_service._save_annotation(annotation)

            # Update statistics
            if result.quality_score is not None:
                self.annotation_service._update_statistics(
                    project_id,
                    result.quality_score,
                    result.quality_reason or "",
                    result.improvement_suggestions,
                )

            self._stats["total_completed"] += 1
            logger.info(
                f"[{worker_name}] Completed {annotation_id} "
                f"(score={result.quality_score})"
            )

        except Exception as e:
            logger.error(f"[{worker_name}] Comparison failed for {annotation_id}: {e}")
            annotation.comparison_status = ComparisonStatus.FAILED
            self.annotation_service._save_annotation(annotation)
            self._stats["total_failed"] += 1

    def get_stats(self) -> dict:
        """Get task manager statistics."""
        return {
            "running": self._running,
            "queue_size": self._queue.qsize() if self._queue else 0,
            "max_concurrent": self.max_concurrent,
            **self._stats,
        }


# Global singleton
task_manager = ComparisonTaskManager(
    max_concurrent=getattr(settings, "COMPARISON_MAX_CONCURRENT", 3)
)
