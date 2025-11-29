"""
Geocoding API endpoints.
"""

from fastapi import APIRouter, HTTPException
from loguru import logger

from app.models.schemas import (
    GeocodeRequest,
    BatchGeocodeRequest,
    GeocodedAddress,
    GeocodeResult,
    AddressValidation,
    ErrorResponse
)
from app.services.geocoding import geocoding_service

router = APIRouter(prefix="/geocode", tags=["Geocoding"])


@router.post(
    "/address",
    response_model=GeocodedAddress,
    responses={
        404: {"model": ErrorResponse, "description": "Address not found"},
        500: {"model": ErrorResponse, "description": "Geocoding error"},
    },
    summary="Geocode a single address",
    description="Convert an address to geographic coordinates."
)
async def geocode_address(request: GeocodeRequest):
    """
    Geocode a single address to coordinates.
    
    Uses OpenStreetMap Nominatim for geocoding.
    """
    try:
        result = await geocoding_service.geocode_address(
            address=request.address,
            country_code=request.country_code
        )
        
        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"Address not found: {request.address}"
            )
        
        logger.info(
            f"Geocoded '{request.address}' to "
            f"({result.coordinates.latitude}, {result.coordinates.longitude})"
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Geocoding failed: {e}")
        raise HTTPException(status_code=500, detail=f"Geocoding failed: {str(e)}")


@router.post(
    "/batch",
    response_model=GeocodeResult,
    summary="Geocode multiple addresses",
    description="Convert multiple addresses to geographic coordinates."
)
async def batch_geocode(request: BatchGeocodeRequest):
    """
    Geocode multiple addresses at once.
    
    Maximum 10 addresses per batch.
    Returns successfully geocoded addresses and failures separately.
    """
    if len(request.addresses) > 10:
        raise HTTPException(
            status_code=400,
            detail="Maximum 10 addresses per batch"
        )
    
    try:
        result = await geocoding_service.batch_geocode(
            addresses=request.addresses,
            country_code=request.country_code
        )
        
        logger.info(
            f"Batch geocoding: {len(result.geocoded_addresses)} success, "
            f"{len(result.failed_addresses)} failed"
        )
        
        return result
        
    except Exception as e:
        logger.exception(f"Batch geocoding failed: {e}")
        raise HTTPException(status_code=500, detail=f"Geocoding failed: {str(e)}")


@router.post(
    "/validate",
    response_model=AddressValidation,
    summary="Validate an address",
    description="Check if an address is valid and can be geocoded."
)
async def validate_address(request: GeocodeRequest):
    """
    Validate an address by attempting to geocode it.
    
    Returns validation status, normalized address, and any issues found.
    """
    try:
        result = await geocoding_service.validate_address(
            address=request.address,
            country_code=request.country_code
        )
        
        logger.info(f"Validated '{request.address}': {result.is_valid}")
        
        return result
        
    except Exception as e:
        logger.exception(f"Address validation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")
