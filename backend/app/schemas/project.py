"""Project API schemas."""

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.project import ProjectCapability, ProjectMemberRole


class ProjectProductionConfig(BaseModel):
    """Optional creative constraints exposed to project Skills and Agents."""

    model_config = ConfigDict(extra="allow")

    preset_id: str = Field(default="", max_length=80)
    genres: list[str] = Field(default_factory=list, max_length=30)
    seedance_version: str = Field(default="", max_length=40)
    aspect_ratio: str = Field(default="", max_length=40)
    frame_rate: str = Field(default="", max_length=40)
    dialogue_language: str = Field(default="", max_length=80)
    camera_body: str = Field(default="", max_length=180)
    lens_package: str = Field(default="", max_length=180)
    media_type: str = Field(default="", max_length=80)
    color_style: str = Field(default="", max_length=500)
    tonal_style: str = Field(default="", max_length=500)
    sound_direction: str = Field(default="", max_length=500)
    reference_works: list[str] = Field(default_factory=list, max_length=30)
    negative_directions: list[str] = Field(default_factory=list, max_length=100)


class ProjectConfig(BaseModel):
    """Project language and production context exposed to Skills and Agents."""

    model_config = ConfigDict(extra="allow")

    working_language: str = Field(default="zh-CN", pattern="^(zh-CN|en)$")
    production: ProjectProductionConfig | None = None


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    project_type: str = Field(default="vertical_drama", max_length=80)
    description: str = Field(default="", max_length=2000)
    config: ProjectConfig = Field(default_factory=ProjectConfig)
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
    config: ProjectConfig = Field(default_factory=ProjectConfig)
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


class ScriptRevisionActivateRequest(BaseModel):
    rollback_downstream: bool = False


class ScriptAnalysisRequest(BaseModel):
    use_ai: bool = True
    confirm_large_repairs: bool = False


class AgentRunApplyRequest(BaseModel):
    confirm_large_repairs: bool = False


class SceneAnalysisUpdateRequest(BaseModel):
    resolved_title: str = Field(default="", max_length=300)
    summary: str = Field(default="", max_length=10000)
    narrative_goal: str = Field(default="", max_length=5000)
    conflict: str = Field(default="", max_length=5000)
    emotional_shift: str = Field(default="", max_length=5000)
    continuity_notes: str = Field(default="", max_length=10000)
    characters: list[str] = Field(default_factory=list, max_length=200)
    props: list[str] = Field(default_factory=list, max_length=200)
    special_terms: list[str] = Field(default_factory=list, max_length=200)


class AgentSceneRunRequest(BaseModel):
    scene_numbers: list[int] = Field(default_factory=list, max_length=100)
    prompt: str = Field(default="", max_length=20000)
    manual_conversation: bool = False


class AgentShotDesignRequest(BaseModel):
    scene_ids: list[str] = Field(default_factory=list, max_length=100)


class AgentPromptGenerationRequest(BaseModel):
    scene_ids: list[str] = Field(default_factory=list, max_length=100)


class VfxDraftCreateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    title: str = Field(default="", max_length=180)
    negative_prompt: str = Field(default="", max_length=4000)
    reference_ids: list[str] = Field(default_factory=list, max_length=4)
    images_per_request: int = Field(default=1, ge=1, le=4)
    auto_generate: bool = True
    provider_id: str = Field(default="", max_length=128)
    model_id: str = Field(default="", max_length=256)
    size: str = Field(default="1024x1024", max_length=32)
    enable_web_search: bool = False
    sequential_image_generation: bool = False


class VfxDraftUpdateRequest(BaseModel):
    prompt: Optional[str] = Field(default=None, min_length=1, max_length=16000)
    title: Optional[str] = Field(default=None, max_length=180)
    negative_prompt: Optional[str] = Field(default=None, max_length=4000)
    reference_ids: Optional[list[str]] = Field(default=None, max_length=4)
    images_per_request: Optional[int] = Field(default=None, ge=1, le=4)
    auto_generate: Optional[bool] = None
    provider_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    model_id: Optional[str] = Field(default=None, min_length=1, max_length=256)
    size: Optional[str] = Field(default=None, max_length=32)
    enable_web_search: Optional[bool] = None
    sequential_image_generation: Optional[bool] = None


class VfxDraftConfirmRequest(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=20000)
    fx_family: str = Field(default="", max_length=180)
    category: str = Field(default="custom", max_length=180)


class AgentMessageRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)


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
