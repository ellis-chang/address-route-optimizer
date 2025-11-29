"""
OCR Service for extracting addresses from images.
Uses Tesseract OCR with OpenCV preprocessing.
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
    
    # Common address patterns (US-focused but adaptable)
    ADDRESS_PATTERNS = [
        # Full address with zip
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Circle|Cir|Place|Pl)[\s,]+[\w\s]+,?\s*[A-Z]{2}\s*\d{5}(?:-\d{4})?',
        # Address without zip
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Circle|Cir|Place|Pl)[\s,]+[\w\s]+,?\s*[A-Z]{2}',
        # Simple street address
        r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Circle|Cir|Place|Pl)',
        # PO Box
        r'P\.?O\.?\s*Box\s+\d+[\s,]+[\w\s]+,?\s*[A-Z]{2}\s*\d{5}(?:-\d{4})?',
    ]
    
    def __init__(self):
        """Initialize the OCR service."""
        if settings.tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_path
        
        # Compile regex patterns
        self.address_patterns = [
            re.compile(pattern, re.IGNORECASE | re.MULTILINE)
            for pattern in self.ADDRESS_PATTERNS
        ]
        
        logger.info("OCR Service initialized")
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy.
        
        Args:
            image: Input image as numpy array
            
        Returns:
            Preprocessed image
        """
        # Convert to grayscale if needed
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        # Increase contrast using CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        contrast = clahe.apply(denoised)
        
        # Binarization using adaptive thresholding
        binary = cv2.adaptiveThreshold(
            contrast,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            11,
            2
        )
        
        # Deskew if needed
        binary = self._deskew(binary)
        
        return binary
    
    def _deskew(self, image: np.ndarray) -> np.ndarray:
        """
        Correct image skew/rotation.
        
        Args:
            image: Binary image
            
        Returns:
            Deskewed image
        """
        # Find all non-zero points
        coords = np.column_stack(np.where(image > 0))
        
        if len(coords) < 100:
            return image
        
        # Find minimum area rectangle
        try:
            angle = cv2.minAreaRect(coords)[-1]
            
            # Correct angle
            if angle < -45:
                angle = 90 + angle
            elif angle > 45:
                angle = angle - 90
            
            # Only deskew if angle is significant
            if abs(angle) > 0.5:
                (h, w) = image.shape[:2]
                center = (w // 2, h // 2)
                M = cv2.getRotationMatrix2D(center, angle, 1.0)
                rotated = cv2.warpAffine(
                    image,
                    M,
                    (w, h),
                    flags=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE
                )
                return rotated
        except Exception as e:
            logger.warning(f"Deskew failed: {e}")
        
        return image
    
    def detect_orientation(self, image: np.ndarray) -> tuple[np.ndarray, int]:
        """
        Detect and correct image orientation.
        
        Args:
            image: Input image
            
        Returns:
            Tuple of (corrected image, rotation degrees)
        """
        try:
            # Try to get orientation from Tesseract
            osd = pytesseract.image_to_osd(image, output_type=pytesseract.Output.DICT)
            rotation = osd.get('rotate', 0)
            
            if rotation != 0:
                # Rotate image
                if rotation == 90:
                    image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
                elif rotation == 180:
                    image = cv2.rotate(image, cv2.ROTATE_180)
                elif rotation == 270:
                    image = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
                
                logger.info(f"Corrected image rotation: {rotation} degrees")
            
            return image, rotation
        except Exception as e:
            logger.warning(f"Orientation detection failed: {e}")
            return image, 0
    
    def extract_text(
        self,
        image: np.ndarray,
        language: str = "eng"
    ) -> tuple[str, list[dict]]:
        """
        Extract text from image using Tesseract.
        
        Args:
            image: Preprocessed image
            language: OCR language code
            
        Returns:
            Tuple of (full text, list of word details with confidence)
        """
        # Get detailed OCR data
        data = pytesseract.image_to_data(
            image,
            lang=language,
            output_type=pytesseract.Output.DICT
        )
        
        # Also get full text
        text = pytesseract.image_to_string(image, lang=language)
        
        # Build word details
        word_details = []
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            if int(data['conf'][i]) > 0:  # Valid detection
                word_details.append({
                    'text': data['text'][i],
                    'confidence': float(data['conf'][i]) / 100,
                    'bbox': {
                        'x': data['left'][i],
                        'y': data['top'][i],
                        'width': data['width'][i],
                        'height': data['height'][i]
                    }
                })
        
        return text, word_details
    
    def find_addresses(
        self,
        text: str,
        word_details: list[dict]
    ) -> list[ExtractedAddress]:
        """
        Find and extract addresses from OCR text.
        
        Args:
            text: Full OCR text
            word_details: Word-level OCR details
            
        Returns:
            List of extracted addresses
        """
        addresses = []
        found_texts = set()  # Avoid duplicates
        
        # Try each pattern
        for pattern in self.address_patterns:
            matches = pattern.finditer(text)
            
            for match in matches:
                raw_text = match.group().strip()
                
                # Skip if already found (case-insensitive)
                if raw_text.lower() in found_texts:
                    continue
                
                found_texts.add(raw_text.lower())
                
                # Calculate confidence based on word confidences in this match
                confidence = self._calculate_address_confidence(
                    raw_text,
                    word_details
                )
                
                # Determine confidence level
                if confidence >= 0.8:
                    conf_level = ConfidenceLevel.HIGH
                elif confidence >= 0.6:
                    conf_level = ConfidenceLevel.MEDIUM
                else:
                    conf_level = ConfidenceLevel.LOW
                
                # Clean up the address
                parsed = self._clean_address(raw_text)
                
                addresses.append(ExtractedAddress(
                    raw_text=raw_text,
                    parsed_address=parsed,
                    confidence=confidence,
                    confidence_level=conf_level,
                    bounding_box=None  # Could be calculated from word positions
                ))
        
        # If no pattern matches, try line-by-line heuristic
        if not addresses:
            addresses = self._fallback_address_extraction(text, word_details)
        
        # Sort by confidence and limit to max addresses
        addresses.sort(key=lambda x: x.confidence, reverse=True)
        return addresses[:settings.max_addresses]
    
    def _calculate_address_confidence(
        self,
        address_text: str,
        word_details: list[dict]
    ) -> float:
        """Calculate confidence score for an address based on OCR word confidences."""
        address_words = address_text.lower().split()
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
        return 0.5  # Default medium confidence
    
    def _clean_address(self, address: str) -> str:
        """Clean and normalize an address string."""
        # Remove extra whitespace
        cleaned = ' '.join(address.split())
        
        # Normalize common abbreviations
        replacements = {
            r'\bSt\b': 'Street',
            r'\bAve\b': 'Avenue',
            r'\bRd\b': 'Road',
            r'\bBlvd\b': 'Boulevard',
            r'\bDr\b': 'Drive',
            r'\bLn\b': 'Lane',
            r'\bCt\b': 'Court',
            r'\bCir\b': 'Circle',
            r'\bPl\b': 'Place',
        }
        
        for pattern, replacement in replacements.items():
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
        
        return cleaned
    
    def _fallback_address_extraction(
        self,
        text: str,
        word_details: list[dict]
    ) -> list[ExtractedAddress]:
        """
        Fallback method for address extraction when patterns don't match.
        Uses heuristics to identify potential addresses.
        """
        addresses = []
        lines = text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Heuristics for potential address lines
            has_number = bool(re.search(r'\d+', line))
            has_street_word = bool(re.search(
                r'\b(street|st|avenue|ave|road|rd|drive|dr|lane|ln|way|court|ct|boulevard|blvd)\b',
                line,
                re.IGNORECASE
            ))
            has_state_zip = bool(re.search(r'\b[A-Z]{2}\s*\d{5}\b', line))
            
            # Score the line
            score = sum([has_number, has_street_word, has_state_zip])
            
            if score >= 2:  # At least 2 address-like features
                confidence = min(0.4 + (score * 0.15), 0.7)
                addresses.append(ExtractedAddress(
                    raw_text=line,
                    parsed_address=self._clean_address(line),
                    confidence=confidence,
                    confidence_level=ConfidenceLevel.MEDIUM if confidence >= 0.6 else ConfidenceLevel.LOW,
                    bounding_box=None
                ))
        
        return addresses
    
    async def process_image(
        self,
        image_data: bytes,
        preprocess: bool = True,
        detect_orientation: bool = True,
        language: str = "eng"
    ) -> OCRResult:
        """
        Process an image and extract addresses.
        
        Args:
            image_data: Raw image bytes
            preprocess: Whether to preprocess the image
            detect_orientation: Whether to detect and correct orientation
            language: OCR language
            
        Returns:
            OCR processing result
        """
        start_time = time.time()
        warnings = []
        
        # Load image
        try:
            pil_image = Image.open(BytesIO(image_data))
            image = np.array(pil_image)
            
            # Convert RGB to BGR for OpenCV
            if len(image.shape) == 3 and image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.error(f"Failed to load image: {e}")
            raise ValueError(f"Invalid image format: {e}")
        
        # Get image info
        image_info = {
            "width": image.shape[1],
            "height": image.shape[0],
            "channels": image.shape[2] if len(image.shape) == 3 else 1,
            "format": pil_image.format,
        }
        
        # Detect and correct orientation
        rotation = 0
        if detect_orientation:
            try:
                image, rotation = self.detect_orientation(image)
                if rotation != 0:
                    image_info["rotation_corrected"] = rotation
            except Exception as e:
                warnings.append(f"Orientation detection failed: {e}")
        
        # Preprocess image
        if preprocess:
            try:
                processed = self.preprocess_image(image)
            except Exception as e:
                warnings.append(f"Preprocessing failed, using original: {e}")
                processed = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        else:
            processed = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        
        # Extract text
        try:
            text, word_details = self.extract_text(processed, language)
        except Exception as e:
            logger.error(f"OCR failed: {e}")
            raise RuntimeError(f"OCR processing failed: {e}")
        
        # Find addresses
        addresses = self.find_addresses(text, word_details)
        
        # Calculate processing time
        processing_time = (time.time() - start_time) * 1000
        
        # Add warning if no addresses found
        if not addresses:
            warnings.append("No addresses detected in image")
        
        return OCRResult(
            addresses=addresses,
            total_found=len(addresses),
            processing_time_ms=round(processing_time, 2),
            image_info=image_info,
            warnings=warnings
        )


# Singleton instance
ocr_service = OCRService()
