"""
Elseware Prompt Studio - FastAPI Application Entry Point
"""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .core.middleware import setup_middleware
from .core.onboard_manager import onboard_manager
from .services.system_monitor import system_monitor

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
    openapi_url="/api/openapi.json" if settings.DEBUG else None,
)

# ==================== Middleware ====================
# Order matters: first added = outermost (executes first on request)

# 1. Trusted Host (prevent Host header attacks)
if not settings.DEBUG:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.TRUSTED_HOSTS,
    )

# 2. CORS (restrict to known origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
    expose_headers=["X-Request-ID"],
)

# 3. Security headers, rate limiting, request ID, HTTPS redirect
setup_middleware(app)

# ==================== API Routers ====================

# Config management (always available)
from .api.auth import router as auth_router
from .api.config import router as config_router
from .api.onboard import router as onboard_router
from .api.projects import router as projects_router
from .api.users import router as users_router
from .api.system import router as system_router
from .api.agent_runs import router as agent_runs_router
from .api.vfx_library import router as vfx_library_router
from .api.vfx_drafts import router as vfx_drafts_router
from .api.imagegen_hub import router as imagegen_hub_router
from .api.image_tasks import router as image_tasks_router
from .api.image_quotas import router as image_quotas_router

app.include_router(auth_router)
app.include_router(config_router)
app.include_router(onboard_router)
app.include_router(projects_router)
app.include_router(users_router)
app.include_router(system_router)
app.include_router(agent_runs_router)
app.include_router(vfx_library_router)
app.include_router(vfx_drafts_router)
app.include_router(imagegen_hub_router)
app.include_router(image_tasks_router)
app.include_router(image_quotas_router)

# Annotation module
from .api.annotations import router as annotations_router

app.include_router(annotations_router)

# Claude Agent SDK host
from .api.agent import router as agent_router
from .services.agent_service import agent_service

app.include_router(agent_router)

# Business routers (uncomment as implemented)
# from .api import knowledge_base, prompts, assets
# app.include_router(knowledge_base.router, prefix="/api/knowledge-base", tags=["knowledge-base"])
# app.include_router(prompts.router, prefix="/api/prompts", tags=["prompts"])
# app.include_router(assets.router, prefix="/api/assets", tags=["assets"])


# ==================== Startup Events ====================


@app.on_event("startup")
async def startup_event():
    """Run on application startup."""
    # Check onboarding status
    if not onboard_manager.is_onboarded():
        logger.warning(
            "Onboarding not completed. "
            "Access /api/onboard/status to begin setup wizard."
        )
    else:
        logger.info("Onboarding completed. Application ready.")

    try:
        from .services.project_agent_service import project_agent_service
        recovered = project_agent_service.recover_interrupted_runs()
        from .services.vfx_draft_service import vfx_draft_service
        vfx_draft_service.recover_interrupted()
        if recovered:
            logger.warning("Recovered %d interrupted project Agent run(s)", recovered)
    except Exception as e:
        logger.warning(f"Failed to recover persisted project Agent runs: {e}")

    try:
        from .services.image_generation_queue import image_generation_queue
        image_generation_queue.recover()
        logger.info("Image generation queue recovered (max_concurrent=3)")
    except Exception as e:
        logger.warning(f"Failed to recover image generation queue: {e}")

    # Start background comparison task manager
    try:
        from .tasks.comparison_task import task_manager
        await task_manager.start()
        logger.info("Comparison task manager started")
    except Exception as e:
        logger.warning(f"Failed to start comparison task manager: {e}")

    # Start Claude Agent SDK service
    try:
        await agent_service.start()
        if agent_service.enabled:
            logger.info(
                "Agent SDK service started (max_concurrent=%d)",
                agent_service.max_concurrent,
            )
    except Exception as e:
        logger.warning(f"Failed to start Agent SDK service: {e}")

    # Log config source
    logger.info(f"Configuration loaded from: config/ directory")
    logger.info(f"Debug mode: {settings.DEBUG}")
    logger.info(f"Log level: {settings.LOG_LEVEL}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cancel in-flight agent sessions on shutdown."""
    try:
        await agent_service.stop()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Error during Agent SDK shutdown: {e}")
    try:
        from .services.image_generation_queue import image_generation_queue
        await image_generation_queue.stop()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Error during image generation queue shutdown: {e}")


# ==================== Health & Root ====================


@app.get("/")
async def root():
    """Root endpoint - returns application info."""
    onboarded = onboard_manager.is_onboarded()
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "onboarded": onboarded,
        "docs": "/api/docs" if settings.DEBUG else None,
    }


@app.get("/health")
async def health():
    """
    Health check endpoint.
    Used by nginx and Docker health checks.
    """
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "onboarded": onboard_manager.is_onboarded(),
        "system_status": system_monitor.snapshot()["status"],
    }


# ==================== Exception Handlers ====================


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

