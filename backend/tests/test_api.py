"""
Tests for the Address Route Optimizer API.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock
import numpy as np

from app.main import app
from app.models.schemas import (
    Coordinates,
    ExtractedAddress,
    GeocodedAddress,
    ConfidenceLevel
)


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoint:
    """Tests for health check endpoint."""
    
    def test_health_check(self, client):
        """Test health endpoint returns healthy status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "services" in data
    
    def test_root_endpoint(self, client):
        """Test root endpoint returns API info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert data["docs"] == "/docs"


class TestOCREndpoints:
    """Tests for OCR endpoints."""
    
    def test_ocr_extract_no_file(self, client):
        """Test OCR endpoint without file."""
        response = client.post("/api/v1/ocr/extract")
        assert response.status_code == 422  # Validation error
    
    def test_ocr_extract_invalid_format(self, client):
        """Test OCR endpoint with invalid file format."""
        response = client.post(
            "/api/v1/ocr/extract",
            files={"file": ("test.txt", b"test content", "text/plain")}
        )
        assert response.status_code == 400
        assert "Unsupported image format" in response.json()["detail"]
    
    @patch("app.services.ocr.ocr_service.process_image")
    def test_ocr_extract_success(self, mock_process, client):
        """Test successful OCR extraction."""
        from app.models.schemas import OCRResult
        
        mock_process.return_value = OCRResult(
            addresses=[
                ExtractedAddress(
                    raw_text="123 Main St, Boston, MA 02101",
                    parsed_address="123 Main Street, Boston, MA 02101",
                    confidence=0.85,
                    confidence_level=ConfidenceLevel.HIGH,
                    bounding_box=None
                )
            ],
            total_found=1,
            processing_time_ms=150.5,
            image_info={"width": 800, "height": 600},
            warnings=[]
        )
        
        # Create a minimal valid PNG (1x1 pixel)
        png_data = bytes([
            0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
            0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
            0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
            0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,
            0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,
            0x54, 0x08, 0xD7, 0x63, 0xF8, 0xFF, 0xFF, 0x3F,
            0x00, 0x05, 0xFE, 0x02, 0xFE, 0xDC, 0xCC, 0x59,
            0xE7, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E,
            0x44, 0xAE, 0x42, 0x60, 0x82
        ])
        
        response = client.post(
            "/api/v1/ocr/extract",
            files={"file": ("test.png", png_data, "image/png")}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 1
        assert len(data["addresses"]) == 1


class TestGeocodeEndpoints:
    """Tests for geocoding endpoints."""
    
    def test_geocode_address_invalid(self, client):
        """Test geocoding with too short address."""
        response = client.post(
            "/api/v1/geocode/address",
            json={"address": "abc"}  # Too short
        )
        assert response.status_code == 422
    
    @patch("app.services.geocoding.geocoding_service.geocode_address")
    def test_geocode_address_success(self, mock_geocode, client):
        """Test successful geocoding."""
        mock_geocode.return_value = GeocodedAddress(
            original_address="123 Main St, Boston, MA",
            formatted_address="123 Main Street, Boston, MA 02101, USA",
            coordinates=Coordinates(latitude=42.3601, longitude=-71.0589),
            confidence=0.9,
            place_id="12345",
            address_components={"city": "Boston", "state": "MA"}
        )
        
        response = client.post(
            "/api/v1/geocode/address",
            json={"address": "123 Main St, Boston, MA"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["coordinates"]["latitude"] == 42.3601
        assert data["coordinates"]["longitude"] == -71.0589
    
    @patch("app.services.geocoding.geocoding_service.geocode_address")
    def test_geocode_address_not_found(self, mock_geocode, client):
        """Test geocoding with address not found."""
        mock_geocode.return_value = None
        
        response = client.post(
            "/api/v1/geocode/address",
            json={"address": "Non-existent Address, Nowhere"}
        )
        
        assert response.status_code == 404


class TestRouteEndpoints:
    """Tests for route optimization endpoints."""
    
    def test_route_optimize_too_many_addresses(self, client):
        """Test route optimization with too many addresses."""
        response = client.post(
            "/api/v1/route/optimize",
            json={
                "start_location": {"latitude": 42.3601, "longitude": -71.0589},
                "addresses": [f"Address {i}" for i in range(15)]  # Too many
            }
        )
        assert response.status_code == 400
        assert "Maximum 10" in response.json()["detail"]
    
    def test_route_optimize_no_addresses(self, client):
        """Test route optimization with no addresses."""
        response = client.post(
            "/api/v1/route/optimize",
            json={
                "start_location": {"latitude": 42.3601, "longitude": -71.0589},
                "addresses": []
            }
        )
        assert response.status_code == 400


class TestRouteOptimizationService:
    """Tests for route optimization service logic."""
    
    def test_haversine_distance(self):
        """Test haversine distance calculation."""
        from app.services.routing.routing_service import RouteOptimizationService
        
        service = RouteOptimizationService()
        
        # Boston to New York (approximately 306 km)
        boston = Coordinates(latitude=42.3601, longitude=-71.0589)
        nyc = Coordinates(latitude=40.7128, longitude=-74.0060)
        
        distance = service.haversine_distance(boston, nyc)
        
        # Should be approximately 306 km
        assert 300 < distance < 320
    
    def test_solve_tsp_small(self):
        """Test TSP solver with small input."""
        from app.services.routing.routing_service import RouteOptimizationService
        
        service = RouteOptimizationService()
        
        # Simple 3-point distance matrix
        distance_matrix = [
            [0, 10, 15],
            [10, 0, 20],
            [15, 20, 0]
        ]
        
        result = service.solve_tsp(distance_matrix, depot=0)
        
        # Should return a valid order
        assert len(result) == 3
        assert 0 in result
        assert 1 in result
        assert 2 in result


class TestOCRService:
    """Tests for OCR service logic."""
    
    def test_clean_address(self):
        """Test address cleaning."""
        from app.services.ocr.ocr_service import OCRService
        
        service = OCRService()
        
        cleaned = service._clean_address("123  Main   St  Boston")
        assert cleaned == "123 Main Street Boston"
    
    def test_address_pattern_matching(self):
        """Test address pattern detection."""
        from app.services.ocr.ocr_service import OCRService
        
        service = OCRService()
        
        # Test with sample text containing an address
        text = "Ship to: 123 Main Street, Boston, MA 02101"
        word_details = [
            {"text": "Ship", "confidence": 0.9},
            {"text": "to:", "confidence": 0.9},
            {"text": "123", "confidence": 0.95},
            {"text": "Main", "confidence": 0.92},
            {"text": "Street,", "confidence": 0.88},
            {"text": "Boston,", "confidence": 0.91},
            {"text": "MA", "confidence": 0.93},
            {"text": "02101", "confidence": 0.89},
        ]
        
        addresses = service.find_addresses(text, word_details)
        
        # Should find at least one address
        assert len(addresses) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
