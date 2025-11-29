"""
Geocoding Service using OpenStreetMap Nominatim.
Converts addresses to geographic coordinates.
"""

import asyncio
import time
from typing import Optional
import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.models.schemas import (
    Coordinates,
    GeocodedAddress,
    GeocodeResult,
    AddressValidation
)


class GeocodingService:
    """Service for geocoding addresses using OpenStreetMap Nominatim."""
    
    def __init__(self):
        """Initialize the geocoding service."""
        self.base_url = settings.nominatim_url
        self.user_agent = settings.nominatim_user_agent
        self.timeout = settings.geocoding_timeout
        
        # Rate limiting (Nominatim requires max 1 request/second)
        self._last_request_time = 0
        self._min_request_interval = 1.1  # seconds
        
        logger.info(f"Geocoding Service initialized with URL: {self.base_url}")
    
    async def _rate_limit(self):
        """Ensure we don't exceed rate limits."""
        current_time = time.time()
        elapsed = current_time - self._last_request_time
        
        if elapsed < self._min_request_interval:
            await asyncio.sleep(self._min_request_interval - elapsed)
        
        self._last_request_time = time.time()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def _make_request(
        self,
        endpoint: str,
        params: dict
    ) -> dict:
        """
        Make a request to Nominatim API.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            
        Returns:
            API response as dict
        """
        await self._rate_limit()
        
        url = f"{self.base_url}/{endpoint}"
        headers = {"User-Agent": self.user_agent}
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                params=params,
                headers=headers,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
    
    async def geocode_address(
        self,
        address: str,
        country_code: Optional[str] = None
    ) -> Optional[GeocodedAddress]:
        """
        Geocode a single address.
        
        Args:
            address: Address string to geocode
            country_code: Optional country code to narrow search
            
        Returns:
            GeocodedAddress if successful, None otherwise
        """
        params = {
            "q": address,
            "format": "json",
            "addressdetails": 1,
            "limit": 1,
        }
        
        if country_code:
            params["countrycodes"] = country_code
        
        try:
            results = await self._make_request("search", params)
            
            if not results:
                logger.warning(f"No geocoding results for: {address}")
                return None
            
            result = results[0]
            
            # Parse address components
            address_parts = result.get("address", {})
            address_components = {
                "house_number": address_parts.get("house_number"),
                "road": address_parts.get("road"),
                "city": address_parts.get("city") or address_parts.get("town") or address_parts.get("village"),
                "state": address_parts.get("state"),
                "postcode": address_parts.get("postcode"),
                "country": address_parts.get("country"),
            }
            
            # Calculate confidence based on result importance
            importance = float(result.get("importance", 0.5))
            match_type = result.get("type", "")
            
            # Boost confidence for exact matches
            confidence = importance
            if match_type in ["house", "building", "residential"]:
                confidence = min(confidence + 0.2, 1.0)
            
            return GeocodedAddress(
                original_address=address,
                formatted_address=result.get("display_name", address),
                coordinates=Coordinates(
                    latitude=float(result["lat"]),
                    longitude=float(result["lon"])
                ),
                confidence=round(confidence, 3),
                place_id=str(result.get("place_id")),
                address_components=address_components
            )
            
        except httpx.HTTPStatusError as e:
            logger.error(f"Geocoding HTTP error: {e}")
            return None
        except Exception as e:
            logger.error(f"Geocoding failed for '{address}': {e}")
            return None
    
    async def batch_geocode(
        self,
        addresses: list[str],
        country_code: Optional[str] = None
    ) -> GeocodeResult:
        """
        Geocode multiple addresses.
        
        Args:
            addresses: List of address strings
            country_code: Optional country code
            
        Returns:
            GeocodeResult with all geocoded addresses
        """
        start_time = time.time()
        
        geocoded = []
        failed = []
        
        for address in addresses:
            result = await self.geocode_address(address, country_code)
            
            if result:
                geocoded.append(result)
            else:
                failed.append({
                    "address": address,
                    "error": "Geocoding failed or no results found"
                })
        
        processing_time = (time.time() - start_time) * 1000
        
        return GeocodeResult(
            geocoded_addresses=geocoded,
            failed_addresses=failed,
            processing_time_ms=round(processing_time, 2)
        )
    
    async def reverse_geocode(
        self,
        coordinates: Coordinates
    ) -> Optional[str]:
        """
        Convert coordinates to address (reverse geocoding).
        
        Args:
            coordinates: Geographic coordinates
            
        Returns:
            Address string if successful
        """
        params = {
            "lat": coordinates.latitude,
            "lon": coordinates.longitude,
            "format": "json",
        }
        
        try:
            result = await self._make_request("reverse", params)
            return result.get("display_name")
        except Exception as e:
            logger.error(f"Reverse geocoding failed: {e}")
            return None
    
    async def validate_address(
        self,
        address: str,
        country_code: Optional[str] = None
    ) -> AddressValidation:
        """
        Validate an address by attempting to geocode it.
        
        Args:
            address: Address to validate
            country_code: Optional country code
            
        Returns:
            AddressValidation result
        """
        issues = []
        suggestions = []
        
        # Try to geocode
        result = await self.geocode_address(address, country_code)
        
        if not result:
            return AddressValidation(
                is_valid=False,
                original=address,
                normalized=None,
                issues=["Address could not be found or geocoded"],
                suggestions=["Please verify the address is complete and correctly spelled"]
            )
        
        # Check confidence
        if result.confidence < 0.5:
            issues.append("Low confidence match - address may be ambiguous")
        
        # Check if components are missing
        components = result.address_components or {}
        if not components.get("house_number"):
            issues.append("No house/building number found")
        if not components.get("postcode"):
            issues.append("No postal code found")
            suggestions.append("Consider adding a ZIP/postal code")
        
        is_valid = len(issues) == 0 or (len(issues) == 1 and result.confidence >= 0.6)
        
        return AddressValidation(
            is_valid=is_valid,
            original=address,
            normalized=result.formatted_address,
            issues=issues,
            suggestions=suggestions
        )


# Singleton instance
geocoding_service = GeocodingService()
