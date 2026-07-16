"""Project data model for team collaboration."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import uuid


class ProjectMemberRole(str, Enum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


@dataclass
class ProjectMember:
    user_id: str
    role: ProjectMemberRole = ProjectMemberRole.VIEWER
    added_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "role": self.role.value,
            "added_at": self.added_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ProjectMember":
        return cls(
            user_id=data.get("user_id", ""),
            role=ProjectMemberRole(data.get("role", ProjectMemberRole.VIEWER.value)),
            added_at=datetime.fromisoformat(data["added_at"])
            if data.get("added_at")
            else datetime.now(timezone.utc),
        )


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
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        return cls(
            project_id=data.get("project_id") or str(uuid.uuid4()),
            name=data.get("name", ""),
            project_type=data.get("project_type", "vertical_drama"),
            description=data.get("description", ""),
            owner_id=data.get("owner_id", ""),
            members={
                uid: ProjectMember.from_dict(member)
                for uid, member in data.get("members", {}).items()
            },
            config=data.get("config", {}),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(timezone.utc),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else datetime.now(timezone.utc),
        )
