"""Project data model for team collaboration."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
import uuid

from ..core.project_presets import project_config_with_defaults


class ProjectMemberRole(str, Enum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class ProjectCapability(str, Enum):
    SCRIPT_READ = "script:read"
    SCRIPT_WRITE = "script:write"
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"
    ASSETS_READ = "assets:read"
    ASSETS_WRITE = "assets:write"
    PROMPTS_READ = "prompts:read"
    PROMPTS_WRITE = "prompts:write"
    ANNOTATIONS_READ = "annotations:read"
    ANNOTATIONS_WRITE = "annotations:write"
    AGENT_RUN = "agent:run"


ALL_CAPABILITIES = {capability.value for capability in ProjectCapability}
VIEW_CAPABILITIES = {
    ProjectCapability.SCRIPT_READ.value,
    ProjectCapability.KNOWLEDGE_READ.value,
    ProjectCapability.ASSETS_READ.value,
    ProjectCapability.PROMPTS_READ.value,
    ProjectCapability.ANNOTATIONS_READ.value,
}


@dataclass
class ProjectMember:
    user_id: str
    role: ProjectMemberRole = ProjectMemberRole.VIEWER
    capabilities: set[str] = field(default_factory=set)
    added_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "role": self.role.value,
            "capabilities": sorted(self.capabilities),
            "added_at": self.added_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectMember":
        return cls(
            user_id=data.get("user_id", ""),
            role=ProjectMemberRole(data.get("role", ProjectMemberRole.VIEWER.value)),
            capabilities=set(data.get("capabilities", [])),
            added_at=datetime.fromisoformat(data["added_at"])
            if data.get("added_at")
            else datetime.now(timezone.utc),
        )

    def effective_capabilities(self) -> set[str]:
        """Keep existing projects compatible while allowing explicit grants."""
        if self.role == ProjectMemberRole.OWNER:
            return set(ALL_CAPABILITIES)
        if self.capabilities:
            return set(self.capabilities)
        if self.role == ProjectMemberRole.EDITOR:
            return set(ALL_CAPABILITIES)
        return set(VIEW_CAPABILITIES)


@dataclass
class Project:
    project_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    project_type: str = "vertical_drama"
    description: str = ""
    owner_id: str = ""
    members: dict[str, ProjectMember] = field(default_factory=dict)
    config: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    start_date: date | None = None
    target_end_date: date | None = None
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "project_type": self.project_type,
            "description": self.description,
            "owner_id": self.owner_id,
            "members": {uid: member.to_dict() for uid, member in self.members.items()},
            "config": self.config,
            "created_at": self.created_at.isoformat(),
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "target_end_date": self.target_end_date.isoformat() if self.target_end_date else None,
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        members: dict[str, ProjectMember] = {}
        member_aliases: dict[str, str] = {}
        for stored_key, raw_member in data.get("members", {}).items():
            member = ProjectMember.from_dict(raw_member)
            # Some legacy project files keyed members by email or another
            # mutable display value while keeping the account UUID inside the
            # member. The immutable UUID is authoritative.
            account_id = member.user_id or stored_key
            member.user_id = account_id
            members[account_id] = member
            member_aliases[stored_key] = account_id
        owner_id = member_aliases.get(data.get("owner_id", ""), data.get("owner_id", ""))
        return cls(
            project_id=data.get("project_id") or str(uuid.uuid4()),
            name=data.get("name", ""),
            project_type=data.get("project_type", "vertical_drama"),
            description=data.get("description", ""),
            owner_id=owner_id,
            members=members,
            config=project_config_with_defaults(data.get("config"), data.get("project_type", "vertical_drama")),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(timezone.utc),
            start_date=date.fromisoformat(data["start_date"])
            if data.get("start_date")
            else None,
            target_end_date=date.fromisoformat(data["target_end_date"])
            if data.get("target_end_date")
            else None,
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else datetime.now(timezone.utc),
        )
