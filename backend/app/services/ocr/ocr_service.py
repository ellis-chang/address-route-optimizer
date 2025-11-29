"""
OCR Service for extracting addresses from images.
Uses Tesseract OCR with OpenCV preprocessing.
Improved address detection and deduplication.
"""

import re
import time
from io import BytesIO
from typing import Optional
import cv2
import numpy as np
from PIL import Image
import pytesseract
from loguru import logger

from app.core.config import settings
from app.models.schemas import ExtractedAddress, OCRResult, ConfidenceLevel


class OCRService:
    """Service for OCR processing and address extraction."""
    
    # Common US state abbreviations for validation
    US_STATES = {
        'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
        'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
        'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
        'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
        'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY', 'DC'
    }
    
    # Street type words
    STREET_TYPES = {
        'street', 'st', 'avenue', 'ave', 'road', 'rd', 'drive', 'dr',
        'lane', 'ln', 'way', 'court', 'ct', 'boulevard', 'blvd',
        'place', 'pl', 'circle', 'cir', 'highway', 'hwy', 'parkway', 'pkwy'
    }
    
    def __init__(self):
        """Initialize the OCR service."""
        if settings.tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_path
        
        logger.info("OCR Service initialized")
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy.
        """
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        # Resize if image is too small
        height, width = gray.shape[:2]
        if width < 800:
            scale = 800 / width
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        # Increase contrast using CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        contrast = clahe.apply(denoised)
        
        # Adaptive thresholding
        binary = cv2.adaptiveThreshold(
            contrast, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )
        
        return binary
    
    def extract_text(self, image: np.ndarray, language: str = "eng") -> tuple[str, list[dict]]:
        """
        Extract text from image using Tesseract.
        """
        config = '--psm 6 --oem 3'
        
        # Get detailed OCR data
        data = pytesseract.image_to_data(
            image,
            lang=language,
            config=config,
            output_type=pytesseract.Output.DICT
        )
        
        # Get full text
        text = pytesseract.image_to_string(image, lang=language, config=config)
        
        # Build word details
        word_details = []
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            if int(data['conf'][i]) > 0:
                word_details.append({
                    'text': data['text'][i],
                    'confidence': float(data['conf'][i]) / 100,
                })
        
        return text, word_details
    
    def parse_addresses_by_line(self, text: str, word_details: list[dict]) -> list[ExtractedAddress]:
        """
        Parse addresses line by line, then combine street + city lines.
        This is the main address extraction logic.
        """
        addresses = []
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        logger.info(f"Processing {len(lines)} lines: {lines}")
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Check if this line starts with a street number
            if re.match(r'^\d+\s+', line):
                # This looks like a street address line
                street_line = line
                full_address = street_line
                
                # Check if next line is city/state/zip
                if i + 1 < len(lines):
                    next_line = lines[i + 1]
                    # Check if next line has city, state pattern (not starting with number)
                    if self._is_city_state_line(next_line):
                        full_address = f"{street_line}, {next_line}"
                        i += 1  # Skip the next line since we consumed it
                
                # Validate and add the address
                if self._is_valid_address(full_address):
                    confidence = self._calculate_confidence(full_address, word_details)
                    addresses.append(self._create_address_entry(full_address, confidence))
            
            # Also check if this single line is a complete address
            elif self._is_complete_single_line_address(line):
                confidence = self._calculate_confidence(line, word_details)
                addresses.append(self._create_address_entry(line, confidence))
            
            i += 1
        
        # Deduplicate
        addresses = self._deduplicate_addresses(addresses)
        
        return addresses[:settings.max_addresses]
    
    def _is_city_state_line(self, line: str) -> bool:
        """Check if a line looks like a city, state, zip line."""
        # Should not start with a number (that would be a street address)
        if re.match(r'^\d+\s+', line):
            return False
        
        # Should contain state abbreviation
        state_pattern = r'\b(' + '|'.join(self.US_STATES) + r')\b'
        if not re.search(state_pattern, line, re.IGNORECASE):
            return False
        
        return True
    
    def _is_valid_address(self, address: str) -> bool:
        """Check if an address string looks valid."""
        # Must have a street number
        if not re.match(r'^\d+\s+', address):
            return False
        
        # Must have reasonable length
        if len(address) < 10:
            return False
        
        # Should have some word content
        words = re.findall(r'[a-zA-Z]+', address)
        if len(words) < 2:
            return False
        
        return True
    
    def _is_complete_single_line_address(self, line: str) -> bool:
        """Check if a single line contains a complete address."""
        # Must start with street number
        if not re.match(r'^\d+\s+', line):
            return False
        
        # Must contain state abbreviation
        state_pattern = r'\b(' + '|'.join(self.US_STATES) + r')\b'
        if not re.search(state_pattern, line, re.IGNORECASE):
            return False
        
        # Should contain a street type word
        street_pattern = r'\b(' + '|'.join(self.STREET_TYPES) + r')\b'
        if not re.search(street_pattern, line, re.IGNORECASE):
            return False
        
        return True
    
    def _create_address_entry(self, address: str, confidence: float) -> ExtractedAddress:
        """Create an ExtractedAddress object."""
        # Clean up the address
        cleaned = self._clean_address(address)
        
        # Determine confidence level
        if confidence >= 0.8:
            conf_level = ConfidenceLevel.HIGH
        elif confidence >= 0.6:
            conf_level = ConfidenceLevel.MEDIUM
        else:
            conf_level = ConfidenceLevel.LOW
        
        return ExtractedAddress(
            raw_text=address,
            parsed_address=cleaned,
            confidence=round(confidence, 2),
            confidence_level=conf_level,
            bounding_box=None
        )
    
    def _calculate_confidence(self, address: str, word_details: list[dict]) -> float:
        """Calculate confidence score for an address."""
        address_words = address.lower().split()
        confidences = []
        
        for word in address_words:
            word_clean = re.sub(r'[^\w]', '', word)
            if not word_clean:
                continue
            
            for detail in word_details:
                detail_word = re.sub(r'[^\w]', '', detail['text'].lower())
                if detail_word == word_clean:
                    confidences.append(detail['confidence'])
                    break
        
        if confidences:
            return sum(confidences) / len(confidences)
        return 0.7  # Default confidence
    
    def _clean_address(self, address: str) -> str:
        """Clean and normalize an address string."""
        # Remove extra whitespace
        cleaned = ' '.join(address.split())
        
        # Ensure proper comma placement
        # Pattern: word followed by state abbreviation - add comma if missing
        state_pattern = r'\b(' + '|'.join(self.US_STATES) + r')\b'
        
        # Add comma before city if missing (after street type)
        for st in self.STREET_TYPES:
            pattern = rf'\b({st})\s+([A-Z][a-z]+)'
            cleaned = re.sub(pattern, r'\1, \2', cleaned, flags=re.IGNORECASE)
        
        return cleaned
    
    def _deduplicate_addresses(self, addresses: list[ExtractedAddress]) -> list[ExtractedAddress]:
        """Remove duplicate and subset addresses, keeping the most complete ones."""
        if not addresses:
            return []
        
        # Sort by length (longest first) then by confidence
        sorted_addrs = sorted(addresses, key=lambda x: (len(x.parsed_address or x.raw_text), x.confidence), reverse=True)
        
        unique = []
        seen_normalized = set()
        
        for addr in sorted_addrs:
            # Normalize for comparison
            normalized = self._normalize_for_comparison(addr.parsed_address or addr.raw_text)
            
            # Check if this is a subset of an existing address
            is_subset = False
            for seen in seen_normalized:
                if normalized in seen or seen in normalized:
                    # Check if they share the same street number
                    addr_num = re.match(r'^(\d+)', normalized)
                    seen_num = re.match(r'^(\d+)', seen)
                    if addr_num and seen_num and addr_num.group(1) == seen_num.group(1):
                        is_subset = True
                        break
            
            if not is_subset:
                unique.append(addr)
                seen_normalized.add(normalized)
        
        return unique
    
    def _normalize_for_comparison(self, address: str) -> str:
        """Normalize address for duplicate comparison."""
        # Lowercase, remove punctuation, collapse whitespace
        normalized = address.lower()
        normalized = re.sub(r'[^\w\s]', '', normalized)
        normalized = ' '.join(normalized.split())
        return normalized
    
    async def process_image(
        self,
        image_data: bytes,
        preprocess: bool = True,
        detect_orientation: bool = True,
        language: str = "eng"
    ) -> OCRResult:
        """
        Process an image and extract addresses.
        """
        start_time = time.time()
        warnings = []
        
        # Load image
        try:
            pil_image = Image.open(BytesIO(image_data))
            image = np.array(pil_image)
            
            if len(image.shape) == 3 and image.shape[2] == 4:
                # Convert RGBA to RGB
                image = cv2.cvtColor(image, cv2.COLOR_RGBA2RGB)
            if len(image.shape) == 3 and image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.error(f"Failed to load image: {e}")
            raise ValueError(f"Invalid image format: {e}")
        
        image_info = {
            "width": image.shape[1],
            "height": image.shape[0],
            "channels": image.shape[2] if len(image.shape) == 3 else 1,
            "format": pil_image.format,
        }
        
        # Preprocess
        if preprocess:
            processed = self.preprocess_image(image)
        else:
            processed = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        
        # Extract text
        text, word_details = self.extract_text(processed, language)
        logger.info(f"Raw OCR text:\n{text}")
        
        # Parse addresses line by line
        addresses = self.parse_addresses_by_line(text, word_details)
        
        processing_time = (time.time() - start_time) * 1000
        
        if not addresses:
            warnings.append("No addresses detected. Try a clearer image with good lighting.")
        
        return OCRResult(
            addresses=addresses,
            total_found=len(addresses),
            processing_time_ms=round(processing_time, 2),
            image_info=image_info,
            warnings=warnings
        )


# Singleton instance
ocr_service = OCRService()