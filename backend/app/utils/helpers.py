"""
Utility functions for the application.
"""

import base64
from io import BytesIO
from typing import Optional
from PIL import Image
from loguru import logger

from app.core.config import settings


def validate_image_format(filename: str) -> bool:
    """
    Validate if the file has a supported image format.
    
    Args:
        filename: Name of the file
        
    Returns:
        True if format is supported
    """
    if not filename:
        return False
    
    ext = filename.lower().split('.')[-1]
    return ext in settings.supported_formats


def validate_image_size(file_size: int) -> bool:
    """
    Validate if the file size is within limits.
    
    Args:
        file_size: Size in bytes
        
    Returns:
        True if size is acceptable
    """
    max_size = settings.max_image_size_mb * 1024 * 1024
    return file_size <= max_size


def decode_base64_image(base64_string: str) -> bytes:
    """
    Decode a base64-encoded image string.
    
    Args:
        base64_string: Base64-encoded image data
        
    Returns:
        Raw image bytes
    """
    # Remove data URL prefix if present
    if "base64," in base64_string:
        base64_string = base64_string.split("base64,")[1]
    
    return base64.b64decode(base64_string)


def encode_image_base64(image_bytes: bytes, format: str = "PNG") -> str:
    """
    Encode image bytes to base64 string.
    
    Args:
        image_bytes: Raw image bytes
        format: Image format
        
    Returns:
        Base64-encoded string with data URL prefix
    """
    encoded = base64.b64encode(image_bytes).decode('utf-8')
    mime_type = f"image/{format.lower()}"
    return f"data:{mime_type};base64,{encoded}"


def resize_image_if_needed(
    image_bytes: bytes,
    max_dimension: int = 2000
) -> bytes:
    """
    Resize image if it exceeds maximum dimension.
    
    Args:
        image_bytes: Raw image bytes
        max_dimension: Maximum width or height
        
    Returns:
        Potentially resized image bytes
    """
    try:
        img = Image.open(BytesIO(image_bytes))
        
        width, height = img.size
        
        if width <= max_dimension and height <= max_dimension:
            return image_bytes
        
        # Calculate new size maintaining aspect ratio
        if width > height:
            new_width = max_dimension
            new_height = int(height * max_dimension / width)
        else:
            new_height = max_dimension
            new_width = int(width * max_dimension / height)
        
        resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Save to bytes
        buffer = BytesIO()
        resized.save(buffer, format=img.format or 'PNG')
        
        logger.info(f"Resized image from {width}x{height} to {new_width}x{new_height}")
        
        return buffer.getvalue()
        
    except Exception as e:
        logger.warning(f"Failed to resize image: {e}")
        return image_bytes


def format_duration(minutes: float) -> str:
    """
    Format duration in minutes to human-readable string.
    
    Args:
        minutes: Duration in minutes
        
    Returns:
        Formatted string (e.g., "1h 30min")
    """
    if minutes < 60:
        return f"{int(minutes)} min"
    
    hours = int(minutes // 60)
    mins = int(minutes % 60)
    
    if mins == 0:
        return f"{hours}h"
    
    return f"{hours}h {mins}min"


def format_distance(km: float) -> str:
    """
    Format distance in km to human-readable string.
    
    Args:
        km: Distance in kilometers
        
    Returns:
        Formatted string (e.g., "5.2 km" or "800 m")
    """
    if km < 1:
        return f"{int(km * 1000)} m"
    
    return f"{km:.1f} km"
