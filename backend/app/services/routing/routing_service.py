"""
Route Optimization Service.
Solves the Traveling Salesman Problem (TSP) for optimal delivery routes.
Uses Google OR-Tools for optimization and OSRM for real routing.
"""

import asyncio
import time
from typing import Optional
from math import radians, sin, cos, sqrt, atan2
import httpx
from loguru import logger
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

from app.core.config import settings
from app.models.schemas import (
    Coordinates,
    GeocodedAddress,
    RoutePoint,
    RouteSegment,
    OptimizedRoute,
    RouteOptimizationMode
)
from app.services.geocoding import geocoding_service


class RouteOptimizationService:
    """Service for route optimization using TSP algorithms."""
    
    def __init__(self):
        """Initialize the route optimization service."""
        self.osrm_url = settings.osrm_url
        self.timeout = settings.routing_timeout
        logger.info(f"Route Optimization Service initialized with OSRM: {self.osrm_url}")
    
    @staticmethod
    def haversine_distance(
        coord1: Coordinates,
        coord2: Coordinates
    ) -> float:
        """
        Calculate the great-circle distance between two points.
        
        Args:
            coord1: First coordinate
            coord2: Second coordinate
            
        Returns:
            Distance in kilometers
        """
        R = 6371  # Earth's radius in kilometers
        
        lat1, lon1 = radians(coord1.latitude), radians(coord1.longitude)
        lat2, lon2 = radians(coord2.latitude), radians(coord2.longitude)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        
        return R * c
    
    async def get_osrm_route(
        self,
        coordinates: list[Coordinates],
        overview: str = "full"
    ) -> Optional[dict]:
        """
        Get route from OSRM.
        
        Args:
            coordinates: List of coordinates in order
            overview: Level of detail for geometry
            
        Returns:
            OSRM route response
        """
        # Build coordinates string
        coords_str = ";".join(
            f"{c.longitude},{c.latitude}" for c in coordinates
        )
        
        url = f"{self.osrm_url}/route/v1/driving/{coords_str}"
        params = {
            "overview": overview,
            "geometries": "polyline",
            "steps": "true",
            "annotations": "true"
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, params=params, timeout=self.timeout)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"OSRM request failed: {e}")
            return None
    
    async def get_distance_matrix(
        self,
        coordinates: list[Coordinates]
    ) -> tuple[list[list[float]], list[list[float]]]:
        """
        Get distance and duration matrix using OSRM Table service.
        
        Args:
            coordinates: List of coordinates
            
        Returns:
            Tuple of (distance_matrix, duration_matrix) in km and minutes
        """
        n = len(coordinates)
        
        # Build coordinates string
        coords_str = ";".join(
            f"{c.longitude},{c.latitude}" for c in coordinates
        )
        
        url = f"{self.osrm_url}/table/v1/driving/{coords_str}"
        params = {
            "annotations": "distance,duration"
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, params=params, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                
                if data.get("code") != "Ok":
                    raise ValueError(f"OSRM error: {data.get('message')}")
                
                # Convert to km and minutes
                distances = data.get("distances", [])
                durations = data.get("durations", [])
                
                # Convert meters to km, seconds to minutes
                distance_matrix = [
                    [d / 1000 if d else float('inf') for d in row]
                    for row in distances
                ]
                duration_matrix = [
                    [d / 60 if d else float('inf') for d in row]
                    for row in durations
                ]
                
                return distance_matrix, duration_matrix
                
        except Exception as e:
            logger.warning(f"OSRM table failed, using haversine: {e}")
            
            # Fallback to haversine distances
            distance_matrix = []
            for i in range(n):
                row = []
                for j in range(n):
                    if i == j:
                        row.append(0)
                    else:
                        dist = self.haversine_distance(coordinates[i], coordinates[j])
                        row.append(dist)
                distance_matrix.append(row)
            
            # Estimate duration assuming average 40 km/h
            duration_matrix = [
                [d * 60 / 40 for d in row]  # Convert to minutes
                for row in distance_matrix
            ]
            
            return distance_matrix, duration_matrix
    
    def solve_tsp(
        self,
        distance_matrix: list[list[float]],
        depot: int = 0,
        return_to_start: bool = False
    ) -> list[int]:
        """
        Solve the Traveling Salesman Problem using OR-Tools.
        
        Args:
            distance_matrix: Matrix of distances between points
            depot: Starting point index
            return_to_start: Whether to return to starting point
            
        Returns:
            Optimal order of indices
        """
        n = len(distance_matrix)
        
        if n <= 2:
            return list(range(n))
        
        # Create the routing index manager
        manager = pywrapcp.RoutingIndexManager(n, 1, depot)
        
        # Create routing model
        routing = pywrapcp.RoutingModel(manager)
        
        # Create distance callback
        def distance_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            # Convert to integers (OR-Tools requires integers)
            return int(distance_matrix[from_node][to_node] * 1000)
        
        transit_callback_index = routing.RegisterTransitCallback(distance_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
        
        # Set search parameters
        search_parameters = pywrapcp.DefaultRoutingSearchParameters()
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        search_parameters.time_limit.seconds = 5  # Max 5 seconds
        
        # Solve
        solution = routing.SolveWithParameters(search_parameters)
        
        if not solution:
            logger.warning("TSP solver found no solution, returning original order")
            return list(range(n))
        
        # Extract route
        route = []
        index = routing.Start(0)
        
        while not routing.IsEnd(index):
            route.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))
        
        if return_to_start:
            route.append(depot)
        
        return route
    
    async def optimize_route(
        self,
        start_location: Coordinates,
        addresses: list[str],
        return_to_start: bool = False,
        optimization_mode: RouteOptimizationMode = RouteOptimizationMode.FASTEST
    ) -> OptimizedRoute:
        """
        Optimize a delivery route.
        
        Args:
            start_location: Starting GPS coordinates
            addresses: List of addresses to visit
            return_to_start: Whether to return to start
            optimization_mode: Optimize for time or distance
            
        Returns:
            Optimized route
        """
        start_time = time.time()
        
        # Geocode all addresses
        geocode_result = await geocoding_service.batch_geocode(addresses)
        
        if not geocode_result.geocoded_addresses:
            raise ValueError("No addresses could be geocoded")
        
        # Build list of coordinates (start + all addresses)
        all_coordinates = [start_location]
        address_map = {0: "Start Location"}
        
        for i, geocoded in enumerate(geocode_result.geocoded_addresses):
            all_coordinates.append(geocoded.coordinates)
            address_map[i + 1] = geocoded.original_address
        
        # Get distance/duration matrix
        distance_matrix, duration_matrix = await self.get_distance_matrix(all_coordinates)
        
        # Choose matrix based on optimization mode
        if optimization_mode == RouteOptimizationMode.FASTEST:
            optimization_matrix = duration_matrix
        else:
            optimization_matrix = distance_matrix
        
        # Solve TSP
        optimal_order = self.solve_tsp(
            optimization_matrix,
            depot=0,
            return_to_start=return_to_start
        )
        
        # Calculate naive route for comparison
        naive_distance = sum(
            distance_matrix[i][i + 1] 
            for i in range(len(all_coordinates) - 1)
        )
        naive_duration = sum(
            duration_matrix[i][i + 1]
            for i in range(len(all_coordinates) - 1)
        )
        
        # Build route points and segments
        route_points = []
        segments = []
        total_distance = 0
        total_duration = 0
        
        ordered_coords = [all_coordinates[i] for i in optimal_order]
        
        for order, idx in enumerate(optimal_order):
            coord = all_coordinates[idx]
            address = address_map[idx]
            
            # Calculate cumulative time/distance
            arrival_time = total_duration
            dist_from_prev = 0
            
            if order > 0:
                prev_idx = optimal_order[order - 1]
                dist_from_prev = distance_matrix[prev_idx][idx]
                dur_from_prev = duration_matrix[prev_idx][idx]
                total_distance += dist_from_prev
                total_duration += dur_from_prev
                arrival_time = total_duration
            
            route_points.append(RoutePoint(
                address=address,
                coordinates=coord,
                order=order,
                arrival_time_minutes=round(arrival_time, 1),
                distance_from_previous_km=round(dist_from_prev, 2)
            ))
        
        # Get detailed route segments from OSRM
        osrm_route = await self.get_osrm_route(ordered_coords)
        
        if osrm_route and osrm_route.get("code") == "Ok":
            route_data = osrm_route["routes"][0]
            legs = route_data.get("legs", [])
            
            for i, leg in enumerate(legs):
                if i >= len(route_points) - 1:
                    break
                
                # Extract turn-by-turn instructions
                instructions = []
                for step in leg.get("steps", []):
                    maneuver = step.get("maneuver", {})
                    instruction = maneuver.get("instruction", "")
                    if instruction:
                        instructions.append(instruction)
                
                segments.append(RouteSegment(
                    from_point=route_points[i],
                    to_point=route_points[i + 1],
                    distance_km=round(leg["distance"] / 1000, 2),
                    duration_minutes=round(leg["duration"] / 60, 1),
                    instructions=instructions,
                    geometry=route_data.get("geometry")
                ))
        else:
            # Create basic segments without detailed directions
            for i in range(len(route_points) - 1):
                from_idx = optimal_order[i]
                to_idx = optimal_order[i + 1]
                
                segments.append(RouteSegment(
                    from_point=route_points[i],
                    to_point=route_points[i + 1],
                    distance_km=round(distance_matrix[from_idx][to_idx], 2),
                    duration_minutes=round(duration_matrix[from_idx][to_idx], 1),
                    instructions=[f"Navigate to {route_points[i + 1].address}"],
                    geometry=None
                ))
        
        # Calculate savings
        optimized_distance = total_distance
        optimized_duration = total_duration
        
        savings = {
            "distance_saved_km": round(naive_distance - optimized_distance, 2),
            "time_saved_minutes": round(naive_duration - optimized_duration, 1),
            "distance_saved_percent": round(
                (naive_distance - optimized_distance) / naive_distance * 100
                if naive_distance > 0 else 0, 1
            ),
            "time_saved_percent": round(
                (naive_duration - optimized_duration) / naive_duration * 100
                if naive_duration > 0 else 0, 1
            ),
        }
        
        processing_time = (time.time() - start_time) * 1000
        
        return OptimizedRoute(
            route_points=route_points,
            segments=segments,
            total_distance_km=round(total_distance, 2),
            total_duration_minutes=round(total_duration, 1),
            optimization_savings=savings,
            processing_time_ms=round(processing_time, 2)
        )


# Singleton instance
route_optimization_service = RouteOptimizationService()
