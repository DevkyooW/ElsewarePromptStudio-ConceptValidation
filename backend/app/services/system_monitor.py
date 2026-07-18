"""Lightweight host resource monitoring for the application status indicator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time

import psutil

from ..core.config import settings


CPU_LIMIT_PERCENT = 85.0
MEMORY_LIMIT_PERCENT = 85.0
DISK_LIMIT_PERCENT = 90.0
DISK_IO_LIMIT_PERCENT = 85.0


class SystemMonitor:
    """Sample host resources without retaining sensitive system information."""

    def __init__(self) -> None:
        self._last_io = None
        self._last_sample_at: float | None = None
        # Prime psutil's non-blocking CPU sampler during process startup.
        psutil.cpu_percent(interval=None)

    def snapshot(self) -> dict:
        cpu_percent = round(psutil.cpu_percent(interval=0.1), 1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(str(Path(settings.DATA_DIR).resolve()))
        io = psutil.disk_io_counters()
        now = time.monotonic()

        read_bytes_per_second = 0.0
        write_bytes_per_second = 0.0
        disk_io_busy_percent = 0.0
        if io and self._last_io and self._last_sample_at:
            elapsed = max(now - self._last_sample_at, 0.001)
            read_bytes_per_second = max(0, io.read_bytes - self._last_io.read_bytes) / elapsed
            write_bytes_per_second = max(0, io.write_bytes - self._last_io.write_bytes) / elapsed
            busy_delta = max(0, getattr(io, "busy_time", 0) - getattr(self._last_io, "busy_time", 0))
            disk_io_busy_percent = min(100.0, busy_delta / (elapsed * 10))
        self._last_io = io
        self._last_sample_at = now

        reasons = []
        if cpu_percent >= CPU_LIMIT_PERCENT:
            reasons.append("cpu")
        if memory.percent >= MEMORY_LIMIT_PERCENT:
            reasons.append("memory")
        if disk.percent >= DISK_LIMIT_PERCENT:
            reasons.append("disk")
        if disk_io_busy_percent >= DISK_IO_LIMIT_PERCENT:
            reasons.append("disk_io")

        return {
            "status": "performance_limited" if reasons else "ready",
            "limited_resources": reasons,
            "sampled_at": datetime.now(timezone.utc).isoformat(),
            "resources": {
                "cpu_percent": cpu_percent,
                "memory_percent": round(memory.percent, 1),
                "memory_used_bytes": memory.used,
                "memory_total_bytes": memory.total,
                "disk_percent": round(disk.percent, 1),
                "disk_used_bytes": disk.used,
                "disk_total_bytes": disk.total,
                "disk_read_bytes_per_second": round(read_bytes_per_second),
                "disk_write_bytes_per_second": round(write_bytes_per_second),
                "disk_io_busy_percent": round(disk_io_busy_percent, 1),
            },
            "thresholds": {
                "cpu_percent": CPU_LIMIT_PERCENT,
                "memory_percent": MEMORY_LIMIT_PERCENT,
                "disk_percent": DISK_LIMIT_PERCENT,
                "disk_io_busy_percent": DISK_IO_LIMIT_PERCENT,
            },
        }


system_monitor = SystemMonitor()
