"""
Elseware Prompt Studio - Configuration Schemas
Pydantic models for validating config file contents.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class GlobalConfig(BaseModel):
    """Global application settings."""

    app_name: str = "Elseware Prompt Studio"
    version: str = "0.1.0"
    debug: bool = False
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")


class DatabaseConfig(BaseModel):
    """PostgreSQL connection settings."""

    url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/elseware"
    pool_size: int = Field(default=10, ge=1, le=100)
    max_overflow: int = Field(default=20, ge=0, le=200)
    pool_timeout: int = Field(default=30, ge=1, le=300)
    pool_recycle: int = Field(default=1800, ge=60, le=86400)
    echo_sql: bool = False


class RedisConfig(BaseModel):
    """Redis connection settings."""

    url: str = "redis://localhost:6379/0"
    password: str = ""
    max_connections: int = Field(default=10, ge=1, le=100)
    socket_timeout: int = Field(default=5, ge=1, le=60)
    decode_responses: bool = True


class JWTConfig(BaseModel):
    """JWT token settings."""

    secret_key: str = ""
    algorithm: str = Field(default="HS256", pattern="^(HS256|HS384|HS512|RS256|RS384|RS512)$")
    access_token_expire_minutes: int = Field(default=10080, ge=5, le=43200)
    refresh_token_expire_days: int = Field(default=30, ge=1, le=365)


class CORSConfig(BaseModel):
    """CORS settings."""

    origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    allow_credentials: bool = True
    allow_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    allow_headers: list[str] = ["*"]
    expose_headers: list[str] = ["X-Request-ID"]


class RateLimitConfig(BaseModel):
    """Rate limiting settings."""

    default: str = "60/minute"
    auth: str = "10/minute"
    ai: str = "10/minute"
    burst_api: int = Field(default=20, ge=0, le=100)
    burst_auth: int = Field(default=5, ge=0, le=50)
    burst_ai: int = Field(default=5, ge=0, le=50)


class SSLConfig(BaseModel):
    """SSL/TLS settings."""

    enabled: bool = False
    certfile: str = ""
    keyfile: str = ""


class HeadersConfig(BaseModel):
    """Security headers settings."""

    hsts_max_age: int = Field(default=31536000, ge=0)
    csp_policy: str = (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "font-src 'self'; connect-src 'self'"
    )


class SecurityConfig(BaseModel):
    """Combined security settings."""

    jwt: JWTConfig = JWTConfig()
    cors: CORSConfig = CORSConfig()
    rate_limiting: RateLimitConfig = RateLimitConfig()
    ssl: SSLConfig = SSLConfig()
    headers: HeadersConfig = HeadersConfig()
    trusted_hosts: list[str] = ["localhost", "127.0.0.1", "*.elseware.studio"]


class AIRouterConfig(BaseModel):
    """Default system model connection; 9router uses OpenAI compatibility."""

    enabled: bool = True
    protocol: Literal["openai", "anthropic"] = "openai"
    endpoint: str = "http://localhost:20128/v1"
    api_key: str = ""


class DirectAPIProviderConfig(BaseModel):
    """Direct API provider settings."""

    api_key: str = ""
    base_url: str = ""


class DirectAPIConfig(BaseModel):
    """Direct API fallback settings."""

    anthropic: DirectAPIProviderConfig = DirectAPIProviderConfig(
        base_url="https://api.anthropic.com"
    )
    openai: DirectAPIProviderConfig = DirectAPIProviderConfig(
        base_url="https://api.openai.com/v1"
    )


class ModelTierConfig(BaseModel):
    """Single model tier settings."""

    model: str = ""
    max_tokens: int = Field(default=4096, ge=256, le=131072)
    description: str = ""


class ModelTiersConfig(BaseModel):
    """All model tier settings."""

    tier_1: ModelTierConfig = ModelTierConfig(
        model="claude-haiku-4-5-20251001",
        max_tokens=4096,
        description="Cheap/fast",
    )
    tier_2: ModelTierConfig = ModelTierConfig(
        model="claude-sonnet-4-5-20250514",
        max_tokens=8192,
        description="Balanced",
    )
    tier_3: ModelTierConfig = ModelTierConfig(
        model="claude-opus-4-5-20250514",
        max_tokens=16384,
        description="Premium",
    )


class AgentConfig(BaseModel):
    """Agent tool settings."""

    tool: str = Field(default="claude-code", pattern="^(claude-code|mimo-code|hermes-code)$")
    timeout: int = Field(default=300, ge=30, le=3600)


class AgentProviderConfig(BaseModel):
    """An OpenAI-compatible model endpoint available to project agents."""

    id: str = Field(min_length=1, max_length=80)
    protocol: Literal["openai", "anthropic"] = "openai"
    base_url: str = ""
    model: str = ""
    api_key_env: str = ""
    enabled: bool = True


class AgentRuntimeConfig(BaseModel):
    enabled: bool = True
    default_provider: str = "router"
    max_tokens: int = Field(default=4096, ge=256, le=32768)
    engines: list[str] = Field(default_factory=lambda: ["native"])
    opencode_server_url_template: str = ""
    providers: list[AgentProviderConfig] = Field(default_factory=list)


class AIConfig(BaseModel):
    """Combined AI settings."""

    router: AIRouterConfig = AIRouterConfig()
    direct_api: DirectAPIConfig = DirectAPIConfig()
    model_tiers: ModelTiersConfig = ModelTiersConfig()
    agent: AgentConfig = AgentConfig()
    agent_runtime: AgentRuntimeConfig = AgentRuntimeConfig()


class UploadsConfig(BaseModel):
    """Upload settings."""

    max_size_mb: int = Field(default=50, ge=1, le=500)
    allowed_image_types: list[str] = [
        "image/jpeg", "image/png", "image/webp", "image/gif",
    ]
    allowed_video_types: list[str] = ["video/mp4", "video/webm"]
    allowed_document_types: list[str] = [
        "application/pdf", "text/plain", "text/markdown",
    ]


class BackupConfig(BaseModel):
    """Backup settings."""

    enabled: bool = True
    max_backups: int = Field(default=3, ge=0, le=20)
    backup_dir: str = "./data/backups"


class StorageConfig(BaseModel):
    """Combined storage settings."""

    data_dir: str = "./data"
    assets_dir: str = "./data/assets"
    temp_dir: str = "./data/temp"
    uploads: UploadsConfig = UploadsConfig()
    backup: BackupConfig = BackupConfig()


class PromptBatchConfig(BaseModel):
    """Prompt batch settings."""

    max_duration_seconds: int = Field(default=15, ge=5, le=60)
    min_shot_duration_seconds: int = Field(default=2, ge=1, le=10)
    max_shots_per_batch: int = Field(default=8, ge=1, le=20)
    include_breathing_room: bool = True


class PromptDialogueConfig(BaseModel):
    """Prompt dialogue settings."""

    english_words_per_second: float = Field(default=2.5, ge=1.0, le=5.0)
    chinese_chars_per_second: float = Field(default=5.0, ge=2.0, le=10.0)
    min_shot_for_dialogue_seconds: int = Field(default=2, ge=1, le=5)


class PromptCameraConfig(BaseModel):
    """Prompt camera settings."""

    default_movement_level: int = Field(default=2, ge=1, le=5)
    require_movement_justification_above_level: int = Field(default=3, ge=1, le=5)


class PromptOutputConfig(BaseModel):
    """Prompt output settings."""

    format: str = Field(default="markdown", pattern="^(markdown|json|text)$")
    include_metadata: bool = True
    include_self_check: bool = True
    auto_filename: bool = True


class PromptValidationConfig(BaseModel):
    """Prompt validation settings."""

    enforce_5_modules: bool = True
    enforce_batch_limit: bool = True
    enforce_shot_duration: bool = True
    warn_on_static_dialogue: bool = True


class PromptsModuleConfig(BaseModel):
    """Prompts module configuration."""

    batch: PromptBatchConfig = PromptBatchConfig()
    dialogue: PromptDialogueConfig = PromptDialogueConfig()
    camera: PromptCameraConfig = PromptCameraConfig()
    output: PromptOutputConfig = PromptOutputConfig()
    validation: PromptValidationConfig = PromptValidationConfig()


class KBExtractionConfig(BaseModel):
    """Knowledge base extraction settings."""

    auto_extract_characters: bool = True
    auto_extract_relationships: bool = True
    auto_extract_scenes: bool = True
    auto_extract_worldview: bool = True
    auto_extract_props: bool = True
    auto_extract_abilities: bool = True


class KBEpisodeScopingConfig(BaseModel):
    """Knowledge base episode scoping settings."""

    enabled: bool = True
    prevent_cross_stage_conflicts: bool = True


class KBOutputConfig(BaseModel):
    """Knowledge base output settings."""

    generate_markdown: bool = True
    generate_database_entries: bool = True
    auto_update_on_script_change: bool = True


class KnowledgeBaseModuleConfig(BaseModel):
    """Knowledge base module configuration."""

    extraction: KBExtractionConfig = KBExtractionConfig()
    chapters: list[str] = [
        "basic_info", "worldview", "characters", "relationships",
        "plot_timeline", "key_events", "abilities", "props",
        "scenes", "dialogues", "visual_settings", "prompt_index",
    ]
    episode_scoping: KBEpisodeScopingConfig = KBEpisodeScopingConfig()
    output: KBOutputConfig = KBOutputConfig()


class OnboardingState(BaseModel):
    """Onboarding state tracking."""

    completed: bool = False
    completed_at: Optional[str] = None
    completed_steps: list[str] = []
    current_step: Optional[str] = None


class AnnotationComparisonConfig(BaseModel):
    """Annotation comparison settings."""

    auto_trigger: bool = True
    model_tier: str = Field(default="tier_2", pattern="^(tier_1|tier_2|tier_3)$")
    max_concurrent: int = Field(default=3, ge=1, le=20)
    timeout_seconds: int = Field(default=120, ge=30, le=600)


class AnnotationScoringConfig(BaseModel):
    """Annotation scoring settings."""

    auto_score: bool = True
    score_model_tier: str = Field(default="tier_2", pattern="^(tier_1|tier_2|tier_3)$")
    min_samples_for_criteria: int = Field(default=10, ge=1, le=100)
    initial_criteria: str = (
        "Initial scoring based on prompt completeness, structure, "
        "and alignment with 7 core rules."
    )


class AnnotationExportConfig(BaseModel):
    """Annotation export settings."""

    include_original: bool = True
    include_modified: bool = True
    include_comparison: bool = True
    include_statistics: bool = True
    default_format: str = Field(default="json", pattern="^(json|jsonl|markdown)$")
    auto_save: bool = False


class AnnotationStorageConfig(BaseModel):
    """Annotation storage settings."""

    base_dir: str = "./data"
    projects_subdir: str = "projects"
    prompts_subdir: str = "prompts"
    statistics_subdir: str = "statistics"


class AnnotationUIConfig(BaseModel):
    """Annotation UI settings."""

    show_dimension_details: bool = True
    show_improvement_suggestions: bool = True
    allow_manual_score_override: bool = True
    default_view: str = Field(default="by_batch", pattern="^(by_batch|by_episode|by_project)$")


class AnnotationModuleConfig(BaseModel):
    """Annotation module configuration."""

    comparison: AnnotationComparisonConfig = AnnotationComparisonConfig()
    scoring: AnnotationScoringConfig = AnnotationScoringConfig()
    export: AnnotationExportConfig = AnnotationExportConfig()
    storage: AnnotationStorageConfig = AnnotationStorageConfig()
    ui: AnnotationUIConfig = AnnotationUIConfig()


# Schema registry: maps section name → schema class
SCHEMA_REGISTRY: dict[str, type[BaseModel]] = {
    "global": GlobalConfig,
    "database": DatabaseConfig,
    "redis": RedisConfig,
    "security": SecurityConfig,
    "ai": AIConfig,
    "storage": StorageConfig,
    "onboarding": OnboardingState,
}

# Module schema registry: maps module name → schema class
MODULE_SCHEMA_REGISTRY: dict[str, type[BaseModel]] = {
    "prompts": PromptsModuleConfig,
    "knowledge-base": KnowledgeBaseModuleConfig,
    "annotation": AnnotationModuleConfig,
}
