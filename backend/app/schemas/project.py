"""Project API schemas."""

from datetime import date

from pydantic import BaseModel, Field, field_validator

from ..models.project import ProjectCapability, ProjectMemberRole


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    project_type: str = Field(default="vertical_drama", max_length=80)
    description: str = Field(default="", max_length=2000)
    config: dict = {}
    start_date: date | None = None
    target_end_date: date | None = None

    @field_validator("start_date", "target_end_date", mode="before")
    @classmethod
    def blank_dates_are_unset(cls, value):
        return None if value == "" else value


class ProjectUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    project_type: str = Field(default="vertical_drama", max_length=80)
    description: str = Field(default="", max_length=2000)
    start_date: date | None = None
    target_end_date: date | None = None

    @field_validator("start_date", "target_end_date", mode="before")
    @classmethod
    def blank_dates_are_unset(cls, value):
        return None if value == "" else value


class ProjectMemberAddRequest(BaseModel):
    email: str
    role: ProjectMemberRole = ProjectMemberRole.EDITOR
    capabilities: list[ProjectCapability] = Field(default_factory=list)


class ProjectMemberUpdateRequest(BaseModel):
    role: ProjectMemberRole
    capabilities: list[ProjectCapability] = Field(default_factory=list)


class ScriptUpdateRequest(BaseModel):
    title: str = Field(default="", max_length=180)
    content: str = Field(min_length=1, max_length=200000)


class ScriptAnalysisRequest(BaseModel):
    use_ai: bool = True


class KnowledgeCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    content: str = Field(min_length=1, max_length=20000)
    kind: str = Field(default="general", pattern="^(general|character|relationship|plot|asset|setting|style)$")
    tags: list[str] = Field(default_factory=list)
    asset_ids: list[str] = Field(default_factory=list, max_length=100)


class PromptGenerateRequest(BaseModel):
    scene_id: str
    shot_id: str | None = None
    use_ai: bool = True


class AgentRunRequest(BaseModel):
    engine: str = Field(default="native", pattern="^(native|opencode|claude-code)$")


class AssetDownloadRequest(BaseModel):
    asset_ids: list[str] = Field(min_length=1, max_length=100)


class AssetAssociationRequest(BaseModel):
    episode_start: int | None = Field(default=None, ge=1)
    episode_end: int | None = Field(default=None, ge=1)
    scene_id: str | None = None
    knowledge_id: str | None = None
    entity_type: str = Field(default="asset", pattern="^(character|scene|prop|voice_reference|asset)$")
    entity_title: str = Field(default="", max_length=180)


class ScopeDownloadRequest(BaseModel):
    episode_numbers: list[int] = Field(default_factory=list, max_length=100)
    scene_ids: list[str] = Field(default_factory=list, max_length=500)
