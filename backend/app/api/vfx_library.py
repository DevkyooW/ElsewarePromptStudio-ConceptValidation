"""Optional VFX reference library catalog and asset serving."""

import mimetypes

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from ..core.auth import CurrentUser, get_current_user
from ..services.vfx_library_service import vfx_library_service

router = APIRouter(prefix="/api/vfx-library", tags=["vfx-library"])


@router.get("/catalog")
async def get_catalog(_: CurrentUser = Depends(get_current_user)):
    """Return the verified VFX reference catalog (empty when the library is absent)."""
    return vfx_library_service.catalog()


@router.get("/asset")
async def get_asset(
    path: str = Query(..., min_length=1),
    _: CurrentUser = Depends(get_current_user),
):
    """Serve a verified library image; the path must stay inside the library root."""
    resolved = vfx_library_service.asset_file(path)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    media_type = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
    return FileResponse(resolved, media_type=media_type)
