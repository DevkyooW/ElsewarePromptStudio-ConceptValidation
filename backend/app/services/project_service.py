"""File-backed project service with team membership checks."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
import shutil
from typing import Optional

from ..core.config import settings
from ..core.config_manager import config_manager
from ..core.project_presets import project_config_with_defaults
from ..models.project import Project, ProjectCapability, ProjectMember, ProjectMemberRole
from ..models.user import UserRole
from .user_service import user_service


class ProjectService:
    def __init__(self, data_dir: str | None = None):
        self.data_dir = Path(data_dir or settings.DATA_DIR)
        self.projects_dir = self.data_dir / "projects"
        self.index_file = self.projects_dir / "_index" / "projects.json"

    def _load_projects(self) -> dict[str, Project]:
        if not self.index_file.exists():
            return {}
        with self.index_file.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        projects = {
            project_id: Project.from_dict(data)
            for project_id, data in raw.items()
        }
        accounts = user_service.list_users()
        by_id = {account.user_id: account for account in accounts}
        by_email = {account.email.casefold(): account for account in accounts}
        changed = False
        for project in projects.values():
            normalized_members: dict[str, ProjectMember] = {}
            aliases: dict[str, str] = {}
            for stored_id, member in project.members.items():
                account = by_id.get(member.user_id) or by_id.get(stored_id) or by_email.get(member.user_id.casefold()) or by_email.get(stored_id.casefold())
                account_uuid = account.user_id if account else member.user_id or stored_id
                member.user_id = account_uuid
                normalized_members[account_uuid] = member
                aliases[stored_id] = account_uuid
                changed = changed or stored_id != account_uuid
            next_owner = aliases.get(project.owner_id, project.owner_id)
            owner_account = by_id.get(next_owner) or by_email.get(next_owner.casefold())
            next_owner = owner_account.user_id if owner_account else next_owner
            changed = changed or project.owner_id != next_owner
            project.owner_id = next_owner
            project.members = normalized_members
        if changed:
            self._save_projects(projects)
        return projects

    def _save_projects(self, projects: dict[str, Project]) -> None:
        self.index_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            project_id: project.to_dict()
            for project_id, project in projects.items()
        }
        with self.index_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def list_for_user(self, user_id: str, user_role: UserRole) -> list[Project]:
        projects = self._load_projects()
        if user_role == UserRole.ADMIN:
            return sorted(projects.values(), key=lambda p: p.created_at)
        return sorted(
            [p for p in projects.values() if user_id in p.members],
            key=lambda p: p.created_at,
        )

    @staticmethod
    def participation_limit() -> int:
        """Read the configurable member-project limit with a safe default."""
        try:
            value = int(config_manager.load_section("global").get("frontend_max_projects", 10))
            return max(1, value)
        except (TypeError, ValueError):
            return 10

    def participation_count(self, user_id: str) -> int:
        return sum(user_id in project.members for project in self._load_projects().values())

    def _ensure_participation_capacity(
        self,
        projects: dict[str, Project],
        user_id: str,
        user_role: UserRole,
    ) -> None:
        if user_role == UserRole.ADMIN:
            return
        limit = self.participation_limit()
        count = sum(user_id in project.members for project in projects.values())
        if count >= limit:
            raise ValueError(f"project participation limit reached ({limit} projects)")

    def get_project(self, project_id: str) -> Optional[Project]:
        return self._load_projects().get(project_id)

    def storage_bytes(self, project_id: str) -> int:
        """Return the real on-disk footprint of a project's isolated workspace."""
        project_dir = self.projects_dir / project_id
        if not project_dir.exists():
            return 0
        total = 0
        for path in project_dir.rglob("*"):
            if path.is_file():
                try:
                    total += path.stat().st_size
                except OSError:
                    # A concurrently replaced upload should not break the overview.
                    continue
        return total

    def can_view(self, project: Project, user_id: str, user_role: UserRole) -> bool:
        return user_role == UserRole.ADMIN or user_id in project.members

    def can_edit(self, project: Project, user_id: str, user_role: UserRole) -> bool:
        if user_role == UserRole.ADMIN:
            return True
        member = project.members.get(user_id)
        return bool(member and member.role in {
            ProjectMemberRole.OWNER,
            ProjectMemberRole.EDITOR,
        })

    def capabilities_for(self, project: Project, user_id: str, user_role: UserRole) -> set[str]:
        if user_role == UserRole.ADMIN:
            return {capability.value for capability in ProjectCapability}
        member = project.members.get(user_id)
        return member.effective_capabilities() if member else set()

    def has_capability(self, project: Project, user_id: str, user_role: UserRole, capability: ProjectCapability) -> bool:
        return capability.value in self.capabilities_for(project, user_id, user_role)

    def can_manage_members(self, project: Project, user_id: str, user_role: UserRole) -> bool:
        return user_role == UserRole.ADMIN or project.owner_id == user_id

    def create_project(
        self,
        *,
        name: str,
        project_type: str,
        description: str,
        owner_id: str,
        owner_role: UserRole,
        config: dict | None = None,
        start_date: date | None = None,
        target_end_date: date | None = None,
    ) -> Project:
        if not name.strip():
            raise ValueError("project name is required")
        if start_date and target_end_date and target_end_date < start_date:
            raise ValueError("target end date cannot be before start date")
        projects = self._load_projects()
        self._ensure_participation_capacity(projects, owner_id, owner_role)
        now = datetime.now(timezone.utc)
        project = Project(
            name=name.strip(),
            project_type=project_type,
            description=description.strip(),
            owner_id=owner_id,
            config=project_config_with_defaults(config, project_type),
            created_at=now,
            start_date=start_date,
            target_end_date=target_end_date,
            updated_at=now,
        )
        project.members[owner_id] = ProjectMember(
            user_id=owner_id,
            role=ProjectMemberRole.OWNER,
        )
        projects[project.project_id] = project
        self._save_projects(projects)

        (self.projects_dir / project.project_id / "prompts").mkdir(
            parents=True,
            exist_ok=True,
        )
        (self.projects_dir / project.project_id / "assets").mkdir(
            parents=True,
            exist_ok=True,
        )
        (self.projects_dir / project.project_id / "knowledge").mkdir(
            parents=True,
            exist_ok=True,
        )
        return project

    def update_project(
        self,
        project_id: str,
        *,
        name: str,
        project_type: str,
        description: str,
        config: dict | None,
        start_date: date | None,
        target_end_date: date | None,
    ) -> Optional[Project]:
        if not name.strip():
            raise ValueError("project name is required")
        if start_date and target_end_date and target_end_date < start_date:
            raise ValueError("target end date cannot be before start date")
        projects = self._load_projects()
        project = projects.get(project_id)
        if not project:
            return None
        project.name = name.strip()
        project.project_type = project_type
        project.description = description.strip()
        if config is not None:
            project.config = project_config_with_defaults(config, project_type)
        project.start_date = start_date
        project.target_end_date = target_end_date
        project.updated_at = datetime.now(timezone.utc)
        projects[project_id] = project
        self._save_projects(projects)
        return project

    def delete_project(self, project_id: str) -> bool:
        projects = self._load_projects()
        if project_id not in projects:
            return False
        del projects[project_id]
        self._save_projects(projects)
        shutil.rmtree(self.projects_dir / project_id, ignore_errors=True)
        return True

    def add_member(
        self,
        project_id: str,
        *,
        email: str,
        role: ProjectMemberRole,
        capabilities: list[ProjectCapability] | None = None,
    ) -> Optional[Project]:
        projects = self._load_projects()
        project = projects.get(project_id)
        target = user_service.get_by_email(email)
        if not project or not target:
            return None
        if target.user_id not in project.members:
            self._ensure_participation_capacity(projects, target.user_id, target.role)

        project.members[target.user_id] = ProjectMember(
            user_id=target.user_id,
            role=role,
            capabilities={capability.value for capability in capabilities or []},
        )
        project.updated_at = datetime.now(timezone.utc)
        projects[project_id] = project
        self._save_projects(projects)
        return project

    def update_member(
        self,
        project_id: str,
        *,
        user_id: str,
        role: ProjectMemberRole,
        capabilities: list[ProjectCapability] | None = None,
    ) -> Optional[Project]:
        projects = self._load_projects()
        project = projects.get(project_id)
        if not project or user_id not in project.members:
            return None
        if user_id == project.owner_id:
            role = ProjectMemberRole.OWNER
        project.members[user_id].role = role
        project.members[user_id].capabilities = {capability.value for capability in capabilities or []}
        project.updated_at = datetime.now(timezone.utc)
        projects[project_id] = project
        self._save_projects(projects)
        return project

    def remove_member(self, project_id: str, user_id: str) -> Optional[Project]:
        projects = self._load_projects()
        project = projects.get(project_id)
        if not project or user_id not in project.members:
            return None
        if user_id == project.owner_id:
            raise ValueError("owner cannot be removed")
        del project.members[user_id]
        project.updated_at = datetime.now(timezone.utc)
        projects[project_id] = project
        self._save_projects(projects)
        return project


project_service = ProjectService()
