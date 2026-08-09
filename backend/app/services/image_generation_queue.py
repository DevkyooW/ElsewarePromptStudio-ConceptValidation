"""Resident image-generation queue with a global concurrency limit."""
from __future__ import annotations

import asyncio
from pathlib import Path

from .image_task_service import image_task_service
from .imagegen_hub_service import imagegen_hub_service


class ImageGenerationQueue:
    def __init__(self, concurrency: int = 3) -> None:
        self.semaphore = asyncio.Semaphore(concurrency)
        self.running: dict[str, asyncio.Task] = {}

    def enqueue(self, task_id: str) -> None:
        existing = self.running.get(task_id)
        if existing and not existing.done():
            return
        self.running[task_id] = asyncio.get_running_loop().create_task(self._run(task_id))

    async def _run(self, task_id: str) -> None:
        try:
            async with self.semaphore:
                task = image_task_service.get_by_id(task_id)
                if not task:
                    return
                image_task_service.update(task_id, status="running", progress=10, error=None)
                settings = task.get("settings", {})
                references = [Path(item["path"]) for item in task.get("references", []) if item.get("path")]
                results = await imagegen_hub_service.generate(
                    settings["provider_id"], settings["model_id"], task.get("prompt", ""),
                    negative_prompt=settings.get("negative_prompt", ""), reference_images=references,
                    size=settings.get("size", "2K"), n=int(settings.get("n", 1)),
                    enable_web_search=bool(settings.get("enable_web_search", False)),
                    sequential_image_generation=bool(settings.get("sequential_image_generation", False)),
                )
                image_task_service.update(task_id, progress=90)
                outputs = []
                for result in results:
                    path = imagegen_hub_service.save_result(result)
                    outputs.append({"name": path.name, "path": str(path), "media_type": result.media_type, "size_bytes": len(result.data), "revised_prompt": result.revised_prompt})
                image_task_service.complete(task_id, outputs)
        except asyncio.CancelledError:
            image_task_service.update(task_id, status="queued", progress=0)
            raise
        except Exception as error:  # keep worker alive and expose provider errors
            image_task_service.update(task_id, status="failed", progress=100, error=str(error))
        finally:
            self.running.pop(task_id, None)

    def recover(self) -> None:
        for task in image_task_service.pending():
            image_task_service.update(task["task_id"], status="queued", progress=0)
            self.enqueue(task["task_id"])

    async def stop(self) -> None:
        tasks = list(self.running.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


image_generation_queue = ImageGenerationQueue(concurrency=3)
