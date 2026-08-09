"""
Elseware Prompt Studio - Core Configuration
Loads settings from YAML config files via ConfigManager.
Falls back to environment variables for secrets.
"""

import logging
import os
import json
from typing import Optional

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Application settings.
    Loaded from YAML config files (config/*.yaml) via ConfigManager.
    Environment variables and .env are used for secrets only.
    """

    # ==================== Application ====================
    APP_NAME: str = "Elseware Prompt Studio"
    # Runtime value is required from config/global.yaml; never duplicate it here.
    APP_VERSION: str = ""
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    IMAGE_TASK_RETENTION_PER_USER: int = 25

    # ==================== Database ====================
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/elseware"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # ==================== Redis ====================
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PASSWORD: str = ""

    # ==================== File Storage ====================
    DATA_DIR: str = "./data"
    ASSETS_DIR: str = "./data/assets"
    TEMP_DIR: str = "./data/temp"

    # ==================== Security - JWT ====================
    JWT_SECRET_KEY: str = ""  # MUST be set in .env or config/security.yaml
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ==================== Security - CORS ====================
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    CORS_ALLOW_HEADERS: list[str] = ["*"]

    # ==================== Security - HTTPS / TLS ====================
    SSL_ENABLED: bool = False
    SSL_CERTFILE: Optional[str] = None
    SSL_KEYFILE: Optional[str] = None

    # ==================== Security - Rate Limiting ====================
    RATE_LIMIT_DEFAULT: str = "60/minute"
    RATE_LIMIT_AUTH: str = "10/minute"
    RATE_LIMIT_AI: str = "10/minute"

    # ==================== Security - Headers ====================
    HSTS_MAX_AGE: int = 31536000
    CSP_POLICY: str = (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
        "font-src 'self'; connect-src 'self'"
    )

    # ==================== Security - Trusted Hosts ====================
    TRUSTED_HOSTS: list[str] = ["localhost", "127.0.0.1", "*.elseware.studio"]

    # ==================== AI - 9router ====================
    ROUTER_ENABLED: bool = True
    ROUTER_PROTOCOL: str = "openai"
    ROUTER_ENDPOINT: str = "http://localhost:20128/v1"
    ROUTER_API_KEY: Optional[str] = None

    # ==================== AI - Direct API (fallback) ====================
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_BASE_URL: str = "https://api.anthropic.com"
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # ==================== AI - Model Tiers ====================
    TIER_1_MODEL: str = "claude-haiku-4-5-20251001"
    TIER_1_MAX_TOKENS: int = 4096
    TIER_2_MODEL: str = "claude-sonnet-4-5-20250514"
    TIER_2_MAX_TOKENS: int = 8192
    TIER_3_MODEL: str = "claude-opus-4-5-20250514"
    TIER_3_MAX_TOKENS: int = 16384

    # ==================== AI - Agent ====================
    AGENT_TOOL: str = "claude-code"
    AGENT_TIMEOUT: int = 300

    # ==================== AI - Claude Agent SDK ====================
    AGENT_SDK_ENABLED: bool = True
    AGENT_SDK_MAX_CONCURRENT: int = 4
    AGENT_SDK_DEFAULT_MODEL: str = "claude-sonnet-4-6"
    AGENT_SDK_MAX_TURNS: int = 20
    AGENT_SDK_PER_SESSION_TIMEOUT: int = 600
    AGENT_SDK_CWD_ROOT: str = "./data/agent_sessions"
    AGENT_SDK_ISOLATED: bool = True
    AGENT_SDK_PERMISSION_MODE: str = "acceptEdits"
    AGENT_SDK_ALLOWED_TOOLS: list[str] = ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


def load_settings_from_yaml() -> Settings:
    """
    Load settings from YAML config files.
    YAML values are used; .env provides secrets that override empty values.
    """
    try:
        from .config_manager import config_manager

        # Load all YAML configs
        all_config = config_manager.load_all()

        # Map YAML sections to Settings fields
        overrides = {}

        # Global
        if "global" in all_config:
            g = all_config["global"]
            overrides["APP_NAME"] = g.get("app_name", "Elseware Prompt Studio")
            overrides["APP_VERSION"] = str(g["version"])
            overrides["DEBUG"] = g.get("debug", False)
            overrides["LOG_LEVEL"] = g.get("log_level", "INFO")
            overrides["IMAGE_TASK_RETENTION_PER_USER"] = g.get("image_task_retention_per_user", 25)

        # Database
        if "database" in all_config:
            d = all_config["database"]
            overrides["DATABASE_URL"] = d.get("url", overrides.get("DATABASE_URL"))
            overrides["DB_POOL_SIZE"] = d.get("pool_size", 10)
            overrides["DB_MAX_OVERFLOW"] = d.get("max_overflow", 20)

        # Redis
        if "redis" in all_config:
            r = all_config["redis"]
            overrides["REDIS_URL"] = r.get("url", overrides.get("REDIS_URL"))
            overrides["REDIS_PASSWORD"] = r.get("password", "")

        # Security
        if "security" in all_config:
            s = all_config["security"]

            if "jwt" in s:
                jwt = s["jwt"]
                overrides["JWT_SECRET_KEY"] = jwt.get("secret_key", "")
                overrides["JWT_ALGORITHM"] = jwt.get("algorithm", "HS256")
                overrides["ACCESS_TOKEN_EXPIRE_MINUTES"] = jwt.get(
                    "access_token_expire_minutes", 10080
                )
                overrides["REFRESH_TOKEN_EXPIRE_DAYS"] = jwt.get(
                    "refresh_token_expire_days", 30
                )

            if "cors" in s:
                cors = s["cors"]
                overrides["CORS_ORIGINS"] = cors.get("origins", [])
                overrides["CORS_ALLOW_CREDENTIALS"] = cors.get("allow_credentials", True)
                overrides["CORS_ALLOW_METHODS"] = cors.get("allow_methods", [])
                overrides["CORS_ALLOW_HEADERS"] = cors.get("allow_headers", ["*"])

            if "rate_limiting" in s:
                rl = s["rate_limiting"]
                overrides["RATE_LIMIT_DEFAULT"] = rl.get("default", "60/minute")
                overrides["RATE_LIMIT_AUTH"] = rl.get("auth", "10/minute")
                overrides["RATE_LIMIT_AI"] = rl.get("ai", "10/minute")

            if "ssl" in s:
                ssl = s["ssl"]
                overrides["SSL_ENABLED"] = ssl.get("enabled", False)
                overrides["SSL_CERTFILE"] = ssl.get("certfile") or None
                overrides["SSL_KEYFILE"] = ssl.get("keyfile") or None

            if "headers" in s:
                h = s["headers"]
                overrides["HSTS_MAX_AGE"] = h.get("hsts_max_age", 31536000)
                overrides["CSP_POLICY"] = h.get("csp_policy", overrides.get("CSP_POLICY"))

            overrides["TRUSTED_HOSTS"] = s.get("trusted_hosts", ["localhost", "127.0.0.1"])

        # AI model connection. Agent engines are loaded separately below.
        if "ai" in all_config:
            a = all_config["ai"]

            connection = a.get("model_connection") or a.get("router", {})
            overrides["ROUTER_ENABLED"] = True
            overrides["ROUTER_PROTOCOL"] = connection.get("protocol", "openai")
            overrides["ROUTER_ENDPOINT"] = connection.get("endpoint", "http://localhost:20128/v1")
            overrides["ROUTER_API_KEY"] = connection.get("api_key") or None

            if "model_tiers" in a:
                mt = a["model_tiers"]
                for tier_num in [1, 2, 3]:
                    tier_key = f"tier_{tier_num}"
                    if tier_key in mt:
                        tier = mt[tier_key]
                        overrides[f"TIER_{tier_num}_MODEL"] = tier.get("model", "")
                        overrides[f"TIER_{tier_num}_MAX_TOKENS"] = tier.get("max_tokens", 4096)

            # Legacy ai.yaml agent_sdk remains readable for older deployments.
            if "agent_sdk" in a:
                asd = a["agent_sdk"]
                overrides["AGENT_SDK_ENABLED"] = asd.get("enabled", True)
                overrides["AGENT_SDK_MAX_CONCURRENT"] = asd.get("max_concurrent_sessions", 4)
                overrides["AGENT_SDK_DEFAULT_MODEL"] = asd.get("default_model", "claude-sonnet-4-6")
                overrides["AGENT_SDK_MAX_TURNS"] = asd.get("max_turns", 20)
                overrides["AGENT_SDK_PER_SESSION_TIMEOUT"] = asd.get("per_session_timeout_seconds", 600)
                overrides["AGENT_SDK_CWD_ROOT"] = asd.get("cwd_root", "./data/agent_sessions")
                overrides["AGENT_SDK_ISOLATED"] = asd.get("isolated", True)
                overrides["AGENT_SDK_PERMISSION_MODE"] = asd.get("permission_mode", "acceptEdits")
                overrides["AGENT_SDK_ALLOWED_TOOLS"] = asd.get("allowed_tools", ["Read", "Edit", "Write", "Glob", "Grep", "Bash"])

        if "agents" in all_config:
            agents = all_config["agents"]
            claude_code = agents.get("claude_code", {})
            if claude_code:
                overrides["AGENT_SDK_ENABLED"] = claude_code.get("enabled", False)
                overrides["AGENT_SDK_MAX_CONCURRENT"] = claude_code.get(
                    "max_concurrent_sessions", 4
                )
                overrides["AGENT_SDK_MAX_TURNS"] = claude_code.get("max_turns", 20)
                overrides["AGENT_SDK_PER_SESSION_TIMEOUT"] = claude_code.get(
                    "per_session_timeout_seconds", 600
                )
                overrides["AGENT_SDK_CWD_ROOT"] = claude_code.get(
                    "cwd_root", "./data/agent_sessions"
                )
                overrides["AGENT_SDK_ISOLATED"] = claude_code.get("isolated", True)
                overrides["AGENT_SDK_PERMISSION_MODE"] = claude_code.get(
                    "permission_mode", "acceptEdits"
                )
                overrides["AGENT_SDK_ALLOWED_TOOLS"] = claude_code.get(
                    "allowed_tools", ["Read", "Edit", "Write", "Glob", "Grep"]
                )


        # Storage
        if "storage" in all_config:
            st = all_config["storage"]
            overrides["DATA_DIR"] = st.get("data_dir", "./data")
            overrides["ASSETS_DIR"] = st.get("assets_dir", "./data/assets")
            overrides["TEMP_DIR"] = st.get("temp_dir", "./data/temp")

        # Let deployment environment variables override YAML. This is important
        # inside Docker where service hostnames differ from local config files.
        for key in Settings.model_fields:
            raw = os.getenv(key)
            if raw is None or raw == "":
                continue
            field = Settings.model_fields[key]
            annotation = field.annotation
            try:
                if annotation is bool:
                    overrides[key] = raw.lower() in {"1", "true", "yes", "on"}
                elif annotation is int:
                    overrides[key] = int(raw)
                elif annotation == list[str]:
                    overrides[key] = json.loads(raw) if raw.startswith("[") else [
                        item.strip() for item in raw.split(",") if item.strip()
                    ]
                else:
                    overrides[key] = raw
            except Exception:
                overrides[key] = raw

        # Create settings with overrides.
        settings = Settings(**{k: v for k, v in overrides.items() if v is not None})

        logger.info("Settings loaded from YAML config files")
        return settings

    except Exception as e:
        logger.warning(f"Failed to load YAML config, using defaults+env: {e}")
        return Settings()


# Global singleton - loaded at import time
settings = load_settings_from_yaml()
