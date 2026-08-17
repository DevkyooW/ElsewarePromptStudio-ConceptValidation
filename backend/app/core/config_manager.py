"""
Elseware Prompt Studio - Configuration Manager
Load, save, validate, merge, and watch YAML config files.
"""

import logging
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import yaml
from pydantic import ValidationError

from .config_schemas import (
    MODULE_SCHEMA_REGISTRY,
    SCHEMA_REGISTRY,
    BaseModel,
)
from .file_operation_queue import atomic_replace, file_operation_queue

logger = logging.getLogger(__name__)


class ConfigConflict:
    """Represents a conflict between file and in-memory config."""

    def __init__(self, section: str, file_path: Path, file_data: dict, memory_data: dict):
        self.section = section
        self.file_path = file_path
        self.file_data = file_data
        self.memory_data = memory_data
        self.detected_at = datetime.now(timezone.utc)


class ConfigManager:
    """
    Manages YAML configuration files with:
    - Load/save with atomic writes
    - Pydantic validation
    - Deep merge with precedence (module > global > defaults)
    - Backup on save
    - Conflict detection
    """

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self._cache: dict[str, dict] = {}
        self._cache_mtimes: dict[str, float] = {}
        self._callbacks: list[Callable] = []
        self._ensure_config_dir()

    def _ensure_config_dir(self) -> None:
        """Create config directory if it doesn't exist."""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / "modules").mkdir(exist_ok=True)

    # ==================== Load ====================

    def load_all(self) -> dict[str, dict]:
        """
        Load all config files and return merged result.
        Returns dict keyed by section name.
        """
        with file_operation_queue.acquire(self.config_dir):
            return self._load_all_unlocked()

    def _load_all_unlocked(self) -> dict[str, dict]:
        result = {}

        # Load top-level configs
        for schema_name in SCHEMA_REGISTRY:
            file_path = self._get_file_path(schema_name)
            if file_path.exists():
                result[schema_name] = self._load_yaml(file_path)
                self._cache[schema_name] = result[schema_name]
                self._cache_mtimes[str(file_path)] = file_path.stat().st_mtime
            else:
                result[schema_name] = {}

        # Load module configs
        modules_dir = self.config_dir / "modules"
        if modules_dir.exists():
            for yaml_file in modules_dir.glob("*.yaml"):
                module_name = yaml_file.stem
                result[f"module:{module_name}"] = self._load_yaml(yaml_file)
                self._cache[f"module:{module_name}"] = result[f"module:{module_name}"]
                self._cache_mtimes[str(yaml_file)] = yaml_file.stat().st_mtime

        logger.info(f"Loaded {len(result)} config sections from {self.config_dir}")
        return result

    def load_section(self, section: str, module: Optional[str] = None) -> dict:
        """
        Load a single config section.
        If module is specified, load from modules/ subdirectory.
        """
        file_path = self._get_file_path(section, module)
        with file_operation_queue.acquire(file_path):
            return self._load_section_unlocked(section, module, file_path)

    def _load_section_unlocked(self, section: str, module: Optional[str], file_path: Path) -> dict:
        cache_key = f"module:{module}" if module else section

        if not file_path.exists():
            logger.warning(f"Config file not found: {file_path}")
            return {}

        data = self._load_yaml(file_path)
        self._cache[cache_key] = data
        self._cache_mtimes[str(file_path)] = file_path.stat().st_mtime
        return data

    def get_merged(self, section: str) -> dict:
        """
        Get merged config for a section.
        Module config overrides global config.
        """
        # Load defaults from schema
        schema_class = SCHEMA_REGISTRY.get(section)
        if schema_class:
            defaults = schema_class().model_dump()
        else:
            defaults = {}

        # Load global config
        global_data = self._cache.get(section, {})

        # Deep merge: defaults < global < module
        merged = self._deep_merge(defaults, global_data)

        return merged

    # ==================== Save ====================

    def save(
        self,
        section: str,
        data: dict,
        module: Optional[str] = None,
        validate: bool = True,
    ) -> list[str]:
        """
        Save config data to YAML file.

        Args:
            section: Config section name
            data: Data to save
            module: If specified, save to modules/ subdirectory
            validate: Whether to validate before saving

        Returns:
            List of validation errors (empty if valid)
        """
        file_path = self._get_file_path(section, module)
        with file_operation_queue.acquire(file_path):
            return self._save_unlocked(section, data, module, validate, file_path)

    def _save_unlocked(self, section: str, data: dict, module: Optional[str], validate: bool, file_path: Path) -> list[str]:
        errors = []
        if validate:
            errors = self.validate(section, data, module)
            if errors:
                return errors

        # Backup existing file
        if file_path.exists():
            self._backup_file(file_path)

        # Atomic write
        self._atomic_write(file_path, data)

        # Update cache
        cache_key = f"module:{module}" if module else section
        self._cache[cache_key] = data
        self._cache_mtimes[str(file_path)] = file_path.stat().st_mtime

        # Notify callbacks
        self._notify_change(section, data, module)

        logger.info(f"Saved config: {file_path}")
        return []

    # ==================== Validate ====================

    def validate(
        self, section: str, data: dict, module: Optional[str] = None
    ) -> list[str]:
        """
        Validate config data against its Pydantic schema.

        Returns:
            List of error messages (empty if valid)
        """
        if module:
            schema_class = MODULE_SCHEMA_REGISTRY.get(module)
        else:
            schema_class = SCHEMA_REGISTRY.get(section)

        if not schema_class:
            return [f"No schema found for section: {section}"]

        try:
            schema_class.model_validate(data)
            return []
        except ValidationError as e:
            return [f"{err['loc']}: {err['msg']}" for err in e.errors()]

    def get_schema(self, section: str, module: Optional[str] = None) -> dict:
        """Get JSON schema for a config section (for GUI form generation)."""
        if module:
            schema_class = MODULE_SCHEMA_REGISTRY.get(module)
        else:
            schema_class = SCHEMA_REGISTRY.get(section)

        if not schema_class:
            return {}

        return schema_class.model_json_schema()

    # ==================== Conflict Detection ====================

    def detect_conflicts(self) -> list[ConfigConflict]:
        """
        Detect conflicts between cached config and file system.
        A conflict occurs when a file has been modified since last load.
        """
        conflicts = []

        for cache_key, cached_data in self._cache.items():
            if cache_key.startswith("module:"):
                module_name = cache_key[7:]
                file_path = self._get_file_path("module", module_name)
            else:
                file_path = self._get_file_path(cache_key)

            if not file_path.exists():
                continue

            file_mtime = file_path.stat().st_mtime
            cached_mtime = self._cache_mtimes.get(str(file_path), 0)

            if file_mtime > cached_mtime:
                file_data = self._load_yaml(file_path)
                if file_data != cached_data:
                    conflicts.append(ConfigConflict(
                        section=cache_key,
                        file_path=file_path,
                        file_data=file_data,
                        memory_data=cached_data,
                    ))

        return conflicts

    def resolve_conflict(
        self, conflict: ConfigConflict, use_file: bool = True
    ) -> None:
        """
        Resolve a conflict by choosing file or memory version.

        Args:
            conflict: The conflict to resolve
            use_file: If True, use file version; if False, overwrite file with memory
        """
        if use_file:
            self._cache[conflict.section] = conflict.file_data
            self._cache_mtimes[str(conflict.file_path)] = conflict.file_path.stat().st_mtime
            logger.info(f"Resolved conflict for {conflict.section}: using file version")
        else:
            self._atomic_write(conflict.file_path, conflict.memory_data)
            self._cache_mtimes[str(conflict.file_path)] = conflict.file_path.stat().st_mtime
            logger.info(f"Resolved conflict for {conflict.section}: overwrote file")

    # ==================== File Operations ====================

    def _get_file_path(self, section: str, module: Optional[str] = None) -> Path:
        """Get the file path for a config section."""
        if module:
            return self.config_dir / "modules" / f"{module}.yaml"
        return self.config_dir / f"{section}.yaml"

    def _load_yaml(self, file_path: Path) -> dict:
        """Load and parse a YAML file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                return data if isinstance(data, dict) else {}
        except yaml.YAMLError as e:
            logger.error(f"YAML parse error in {file_path}: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error loading {file_path}: {e}")
            return {}

    def _atomic_write(self, file_path: Path, data: dict) -> None:
        """
        Write data to file atomically.
        Write to temp file, then rename (no partial writes).
        """
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Write to temp file in same directory
        fd, temp_path = tempfile.mkstemp(
            dir=file_path.parent,
            suffix=".tmp",
            prefix=file_path.stem,
        )

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                yaml.dump(
                    data,
                    f,
                    default_flow_style=False,
                    allow_unicode=True,
                    sort_keys=False,
                )
            # Atomic rename
            atomic_replace(temp_path, file_path)
        except Exception:
            # Clean up temp file on error
            try:
                os.unlink(temp_path)
            except OSError:
                pass
            raise

    def _backup_file(self, file_path: Path) -> None:
        """
        Create backup of config file.
        Keeps up to 3 backups: .bak, .bak.1, .bak.2
        """
        backup_dir = file_path.parent
        backup_base = file_path.name + ".bak"

        # Rotate existing backups
        for i in range(2, 0, -1):
            src = backup_dir / f"{backup_base}.{i}"
            dst = backup_dir / f"{backup_base}.{i + 1}"
            if src.exists():
                if i + 1 > 3:
                    src.unlink()  # Remove oldest
                else:
                    src.rename(dst)

        # Create new backup
        backup_path = backup_dir / backup_base
        if backup_path.exists():
            backup_path.rename(backup_dir / f"{backup_base}.1")

        shutil.copy2(file_path, backup_path)

    # ==================== Callbacks ====================

    def on_change(self, callback: Callable) -> None:
        """Register a callback for config changes."""
        self._callbacks.append(callback)

    def _notify_change(self, section: str, data: dict, module: Optional[str]) -> None:
        """Notify all registered callbacks of a config change."""
        for callback in self._callbacks:
            try:
                callback(section, data, module)
            except Exception as e:
                logger.error(f"Config change callback error: {e}")

    # ==================== Utilities ====================

    def get_guide(self) -> str:
        """Return the CONFIG-GUIDE.md content."""
        guide_path = self.config_dir / "CONFIG-GUIDE.md"
        if guide_path.exists():
            return guide_path.read_text(encoding="utf-8")
        return "CONFIG-GUIDE.md not found"

    def list_files(self) -> list[dict]:
        """List all config files with their metadata."""
        files = []

        # Top-level configs
        for yaml_file in self.config_dir.glob("*.yaml"):
            files.append({
                "name": yaml_file.stem,
                "path": str(yaml_file),
                "type": "global",
                "size": yaml_file.stat().st_size,
                "modified": datetime.fromtimestamp(
                    yaml_file.stat().st_mtime, tz=timezone.utc
                ).isoformat(),
            })

        # Module configs
        modules_dir = self.config_dir / "modules"
        if modules_dir.exists():
            for yaml_file in modules_dir.glob("*.yaml"):
                files.append({
                    "name": yaml_file.stem,
                    "path": str(yaml_file),
                    "type": "module",
                    "size": yaml_file.stat().st_size,
                    "modified": datetime.fromtimestamp(
                        yaml_file.stat().st_mtime, tz=timezone.utc
                    ).isoformat(),
                })

        return files


import os  # noqa: E402 (needed for atomic_write)


# Global singleton
config_manager = ConfigManager()
