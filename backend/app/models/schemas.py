"""
Pydantic models for request/response validation.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from enum import Enum


# ============== Enums ==============

class ImageFormat(str, Enum):
    """Supported image formats."""
    JPG = "jpg"
    JPEG = "jpeg"
    PNG = "png"
    BMP = "bmp"
    TIFF = "tiff"


class ConfidenceLevel(str, Enum):
    """Confidence level categories."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RouteOptimizationMode(str, Enum):
    """Route optimization modes."""
    FASTEST = "fastest"
    SHORTEST = "shortest"


# ============== Address Models ==============

class Coordinates(BaseModel):
    """Geographic coordinates."""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude")


class ExtractedAddress(BaseModel):
    """Address extracted from OCR."""
    raw_text: str = Field(..., description="Raw text extracted from image")
    parsed_address: Optional[str] = Field(None, description="Cleaned/parsed address")
    confidence: float = Field(..., ge=0, le=1, description="OCR confidence score")
    confidence_level: ConfidenceLevel = Field(..., description="Confidence category")
    bounding_box: Optional[dict] = Field(None, description="Location in image")
    
    @field_validator("confidence_level", mode="before")
    @classmethod
    def set_confidence_level(cls, v, info):
        """Auto-set confidence level based on score."""
        if v is not None:
            return v
        confidence = info.data.get("confidence", 0)
        if confidence >= 0.8:
            return ConfidenceLevel.HIGH
        elif confidence >= 0.6:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW


class GeocodedAddress(BaseModel):
    """Address with geocoded coordinates."""
    original_address: str = Field(..., description="Original address string")
    formatted_address: str = Field(..., description="Formatted/normalized address")
    coordinates: Coordinates = Field(..., description="Geographic coordinates")
    confidence: float = Field(..., ge=0, le=1, description="Geocoding confidence")
    place_id: Optional[str] = Field(None, description="Unique place identifier")
    address_components: Optional[dict] = Field(None, description="Parsed address parts")


class AddressValidation(BaseModel):
    """Address validation result."""
    is_valid: bool = Field(..., description="Whether address is valid")
    original: str = Field(..., description="Original address")
    normalized: Optional[str] = Field(None, description="Normalized address")
    issues: list[str] = Field(default_factory=list, description="Validation issues")
    suggestions: list[str] = Field(default_factory=list, description="Suggested corrections")


# ============== OCR Models ==============

class OCRRequest(BaseModel):
    """Request for OCR processing."""
    preprocess: bool = Field(True, description="Apply image preprocessing")
    language: str = Field("eng", description="OCR language code")
    detect_orientation: bool = Field(True, description="Auto-detect text orientation")


class OCRResult(BaseModel):
    """Result of OCR processing."""
    addresses: list[ExtractedAddress] = Field(..., description="Extracted addresses")
    total_found: int = Field(..., description="Total addresses found")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    image_info: dict = Field(..., description="Image metadata")
    warnings: list[str] = Field(default_factory=list, description="Processing warnings")


# ============== Geocoding Models ==============

class GeocodeRequest(BaseModel):
    """Request for geocoding."""
    address: str = Field(..., min_length=5, description="Address to geocode")
    country_code: Optional[str] = Field(None, description="Country code hint (e.g., 'us')")


class BatchGeocodeRequest(BaseModel):
    """Request for batch geocoding."""
    addresses: list[str] = Field(..., min_length=1, max_length=10, description="Addresses")
    country_code: Optional[str] = Field(None, description="Country code hint")


class GeocodeResult(BaseModel):
    """Result of geocoding."""
    geocoded_addresses: list[GeocodedAddress] = Field(..., description="Geocoded addresses")
    failed_addresses: list[dict] = Field(default_factory=list, description="Failed geocoding")
    processing_time_ms: float = Field(..., description="Processing time")


# ============== Route Models ==============

class RoutePoint(BaseModel):
    """A point in the route."""
    address: str = Field(..., description="Address")
    coordinates: Coordinates = Field(..., description="Coordinates")
    order: int = Field(..., ge=0, description="Order in route")
    arrival_time_minutes: Optional[float] = Field(None, description="Estimated arrival time")
    distance_from_previous_km: Optional[float] = Field(None, description="Distance from previous")


class RouteSegment(BaseModel):
    """A segment between two points."""
    from_point: RoutePoint = Field(..., description="Starting point")
    to_point: RoutePoint = Field(..., description="Ending point")
    distance_km: float = Field(..., description="Distance in kilometers")
    duration_minutes: float = Field(..., description="Duration in minutes")
    instructions: list[str] = Field(default_factory=list, description="Navigation instructions")
    geometry: Optional[str] = Field(None, description="Encoded polyline geometry")


class RouteOptimizationRequest(BaseModel):
    """Request for route optimization."""
    start_location: Coordinates = Field(..., description="Starting GPS coordinates")
    addresses: list[str] = Field(..., min_length=1, max_length=10, description="Addresses to visit")
    return_to_start: bool = Field(False, description="Return to starting point")
    optimization_mode: RouteOptimizationMode = Field(
        RouteOptimizationMode.FASTEST,
        description="Optimization mode"
    )


class OptimizedRoute(BaseModel):
    """Optimized route result."""
    route_points: list[RoutePoint] = Field(..., description="Ordered route points")
    segments: list[RouteSegment] = Field(..., description="Route segments")
    total_distance_km: float = Field(..., description="Total route distance")
    total_duration_minutes: float = Field(..., description="Total route duration")
    optimization_savings: Optional[dict] = Field(None, description="Savings vs naive route")
    processing_time_ms: float = Field(..., description="Processing time")


# ============== Health Check ==============

class HealthCheck(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    services: dict = Field(..., description="Status of dependent services")


# ============== Error Models ==============

class ErrorResponse(BaseModel):
    """Error response model."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[dict] = Field(None, description="Additional details")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
