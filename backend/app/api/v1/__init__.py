"""
API v1 router - combines all endpoint routers.
"""

from fastapi import APIRouter

from .ocr import router as ocr_router
from .geocode import router as geocode_router
from .route import router as route_router

api_router = APIRouter(prefix="/api/v1")

# Include all routers
api_router.include_router(ocr_router)
api_router.include_router(geocode_router)
api_router.include_router(route_router)
