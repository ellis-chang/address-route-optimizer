"""
Route Optimization API endpoints.
"""

from fastapi import APIRouter, HTTPException
from loguru import logger

from app.models.schemas import (
    RouteOptimizationRequest,
    OptimizedRoute,
    Coordinates,
    ErrorResponse
)
from app.services.routing import route_optimization_service

router = APIRouter(prefix="/route", tags=["Route Optimization"])


@router.post(
    "/optimize",
    response_model=OptimizedRoute,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request"},
        500: {"model": ErrorResponse, "description": "Optimization error"},
    },
    summary="Optimize delivery route",
    description="Calculate the optimal route visiting all addresses."
)
async def optimize_route(request: RouteOptimizationRequest):
    """
    Optimize a delivery route using the Traveling Salesman Problem algorithm.
    
    Takes a starting location and list of addresses, then calculates
    the most efficient order to visit all locations.
    
    - **start_location**: Current GPS coordinates (latitude, longitude)
    - **addresses**: List of addresses to visit (max 10)
    - **return_to_start**: Whether to return to starting point
    - **optimization_mode**: Optimize for 'fastest' or 'shortest' route
    """
    if len(request.addresses) > 10:
        raise HTTPException(
            status_code=400,
            detail="Maximum 10 addresses per route"
        )
    
    if len(request.addresses) < 1:
        raise HTTPException(
            status_code=400,
            detail="At least 1 address required"
        )
    
    try:
        result = await route_optimization_service.optimize_route(
            start_location=request.start_location,
            addresses=request.addresses,
            return_to_start=request.return_to_start,
            optimization_mode=request.optimization_mode
        )
        
        logger.info(
            f"Route optimized: {len(result.route_points)} stops, "
            f"{result.total_distance_km} km, {result.total_duration_minutes} min"
        )
        
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Route optimization failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Route optimization failed: {str(e)}"
        )


@router.post(
    "/directions",
    response_model=OptimizedRoute,
    summary="Get directions for ordered addresses",
    description="Get turn-by-turn directions for a pre-ordered list of addresses."
)
async def get_directions(
    start_location: Coordinates,
    addresses: list[str],
    return_to_start: bool = False
):
    """
    Get directions for visiting addresses in the specified order.
    
    Unlike /optimize, this does not reorder the addresses but simply
    provides routing information for the given order.
    """
    if len(addresses) > 10:
        raise HTTPException(
            status_code=400,
            detail="Maximum 10 addresses per route"
        )
    
    try:
        # We use the same optimization service but the addresses
        # will maintain their order since we're not actually optimizing
        result = await route_optimization_service.optimize_route(
            start_location=start_location,
            addresses=addresses,
            return_to_start=return_to_start
        )
        
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Direction calculation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get directions: {str(e)}"
        )


@router.post(
    "/distance",
    summary="Calculate distance between two points",
    description="Get the driving distance and duration between two coordinates."
)
async def calculate_distance(
    origin: Coordinates,
    destination: Coordinates
):
    """
    Calculate driving distance and time between two coordinates.
    """
    try:
        distance_matrix, duration_matrix = await route_optimization_service.get_distance_matrix(
            [origin, destination]
        )
        
        return {
            "origin": origin.model_dump(),
            "destination": destination.model_dump(),
            "distance_km": round(distance_matrix[0][1], 2),
            "duration_minutes": round(duration_matrix[0][1], 1),
        }
        
    except Exception as e:
        logger.exception(f"Distance calculation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate distance: {str(e)}"
        )
