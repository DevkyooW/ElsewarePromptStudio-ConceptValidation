"""Project API schemas."""

from pydantic import BaseModel, Field

from ..models.project import ProjectMemberRole


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    project_type: str = Field(default="vertical_drama", max_length=80)
    description: str = Field(default="", max_length=2000)
    config: dict = {}


class ProjectMemberAddRequest(BaseModel):
    email: str
    role: ProjectMemberRole = ProjectMemberRole.EDITOR


class ProjectMemberUpdateRequest(BaseModel):
    role: ProjectMemberRole


class ScriptUpdateRequest(BaseModel):
    title: str = Field(default="", max_length=180)
    content: str = Field(min_length=1, max_length=200000)


class KnowledgeCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    content: str = Field(min_length=1, max_length=20000)
    tags: list[str] = Field(default_factory=list)


class PromptGenerateRequest(BaseModel):
    scene_id: str
    shot_id: str | None = None
