"""
OCR Service for extracting addresses from images.
Fixed version with:
- Text region detection (edge-based, not contour-based)
- Lookahead for city/state lines (handles blank lines)
- Normalized deduplication (handles OCR variations)
- Multiple preprocessing approaches
"""

import re
import time
from io import BytesIO
from typing import List, Tuple, Optional

import cv2
import numpy as np
from PIL import Image, ImageOps
import pytesseract
from loguru import logger

from app.core.config import settings
from app.models.schemas import ExtractedAddress, OCRResult, ConfidenceLevel

# EasyOCR setup
EASYOCR_AVAILABLE = False
_easyocr_reader = None

try:
    import easyocr
    EASYOCR_AVAILABLE = True
    logger.info("EasyOCR available")
except ImportError:
    logger.warning("EasyOCR not installed. Run: pip install easyocr")


def get_easyocr_reader():
    """Lazy load EasyOCR reader."""
    global _easyocr_reader
    if _easyocr_reader is None and EASYOCR_AVAILABLE:
        try:
            logger.info("Loading EasyOCR models...")
            _easyocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
            logger.info("EasyOCR ready")
        except Exception as e:
            logger.error(f"EasyOCR load failed: {e}")
    return _easyocr_reader


class OCRService:
    """Address extraction OCR service."""
    
    US_STATES = {
        'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
        'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
        'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
        'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
        'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY', 'DC'
    }
    
    STREET_TYPES = {
        'street', 'st', 'avenue', 'ave', 'road', 'rd', 'drive', 'dr',
        'lane', 'ln', 'way', 'court', 'ct', 'boulevard', 'blvd',
        'place', 'pl', 'circle', 'cir', 'highway', 'hwy', 'parkway', 'pkwy',
        'terrace', 'ter', 'trail', 'trl', 'pike', 'square', 'sq',
        'loop', 'path', 'farm', 'farms', 'apt', 'suite', 'ste', 'unit'
    }
    
    def __init__(self):
        if hasattr(settings, 'tesseract_path') and settings.tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_path
        logger.info(f"OCR Service ready (EasyOCR: {EASYOCR_AVAILABLE})")

    # =========================================================================
    # IMAGE LOADING AND CROPPING
    # =========================================================================
    
    def load_image(self, image_data: bytes) -> Tuple[np.ndarray, dict]:
        """Load image with EXIF orientation fix."""
        pil_image = Image.open(BytesIO(image_data))
        pil_image = ImageOps.exif_transpose(pil_image)
        
        rgb = np.array(pil_image)
        if len(rgb.shape) == 2:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_GRAY2BGR)
        elif rgb.shape[2] == 4:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGBA2BGR)
        else:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        
        info = {
            "width": bgr.shape[1],
            "height": bgr.shape[0],
            "channels": bgr.shape[2] if len(bgr.shape) == 3 else 1,
            "format": getattr(pil_image, 'format', None),
        }
        
        return bgr, info
    
    def find_text_region(self, bgr: np.ndarray) -> np.ndarray:
        """Find region containing text using edge detection."""
        h, w = bgr.shape[:2]
        
        # Skip for small images (like direct PNG uploads)
        if h < 500 or w < 500:
            return bgr
        
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        
        # Detect edges
        edges = cv2.Canny(gray, 50, 150)
        
        # Sum edges per row
        row_sums = np.sum(edges, axis=1)
        
        # Smooth
        kernel = np.ones(50) / 50
        smoothed = np.convolve(row_sums, kernel, mode='same')
        
        # Find content region (excluding UI margins)
        margin = int(h * 0.08)
        if margin >= h // 2:
            return bgr
            
        middle = smoothed[margin:h-margin]
        
        if len(middle) == 0:
            return bgr
        
        threshold = np.max(middle) * 0.1
        content_rows = np.where(middle > threshold)[0]
        
        if len(content_rows) == 0:
            return bgr
        
        start = max(0, content_rows[0] + margin - int(h * 0.03))
        end = min(h, content_rows[-1] + margin + int(h * 0.03))
        
        return bgr[start:end, :]

    # =========================================================================
    # PREPROCESSING
    # =========================================================================
    
    def preprocess_standard(self, bgr: np.ndarray) -> np.ndarray:
        """Standard preprocessing."""
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        
        h, w = gray.shape[:2]
        # Scale up small images
        if w < 800:
            scale = 800 / w
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        gray = cv2.bilateralFilter(gray, d=5, sigmaColor=30, sigmaSpace=30)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        
        return gray
    
    def preprocess_handwriting(self, bgr: np.ndarray) -> np.ndarray:
        """Preprocessing for handwritten text with shadows."""
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        
        h, w = gray.shape[:2]
        if w < 1500:
            scale = 1500 / w
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        # Shadow removal
        bg = cv2.GaussianBlur(gray, (0, 0), sigmaX=30)
        gray = cv2.divide(gray, bg, scale=255)
        
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        gray = clahe.apply(gray)
        
        return gray
    
    def preprocess_for_tesseract(self, bgr: np.ndarray) -> np.ndarray:
        """Binarized preprocessing for Tesseract."""
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        
        h, w = gray.shape[:2]
        if w < 1200:
            scale = 1200 / w
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        
        gray = cv2.fastNlMeansDenoising(gray, None, 15, 7, 21)
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 31, 10
        )
        
        return binary

    # =========================================================================
    # OCR ENGINES
    # =========================================================================
    
    def ocr_easyocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Run EasyOCR."""
        reader = get_easyocr_reader()
        if reader is None:
            return "", 0.0
        
        try:
            results = reader.readtext(
                image,
                detail=1,
                paragraph=False,
                rotation_info=[0, 90, 180, 270],
                contrast_ths=0.1,
                adjust_contrast=0.5,
            )
            
            if not results:
                return "", 0.0
            
            # Group into lines by Y position
            boxes = []
            for (bbox, text, conf) in results:
                if text and text.strip():
                    ys = [p[1] for p in bbox]
                    y_center = (min(ys) + max(ys)) / 2
                    x_left = min(p[0] for p in bbox)
                    height = max(ys) - min(ys)
                    boxes.append((y_center, x_left, text.strip(), conf, height))
            
            if not boxes:
                return "", 0.0
            
            avg_height = np.mean([b[4] for b in boxes])
            line_tolerance = max(15, avg_height * 0.6)
            
            boxes.sort(key=lambda b: (b[0], b[1]))
            
            lines = []
            current_line = [boxes[0]]
            
            for box in boxes[1:]:
                if abs(box[0] - current_line[-1][0]) < line_tolerance:
                    current_line.append(box)
                else:
                    lines.append(current_line)
                    current_line = [box]
            lines.append(current_line)
            
            text_lines = []
            total_conf = 0
            count = 0
            
            for line in lines:
                line.sort(key=lambda b: b[1])
                line_text = ' '.join(b[2] for b in line)
                text_lines.append(line_text)
                for b in line:
                    total_conf += b[3]
                    count += 1
            
            full_text = '\n'.join(text_lines)
            avg_conf = total_conf / count if count > 0 else 0
            
            return full_text, avg_conf
            
        except Exception as e:
            logger.error(f"EasyOCR error: {e}")
            return "", 0.0
    
    def ocr_tesseract(self, image: np.ndarray, psm: int = 6) -> Tuple[str, float]:
        """Run Tesseract."""
        try:
            config = f'--psm {psm} --oem 3'
            text = pytesseract.image_to_string(image, lang='eng', config=config)
            
            try:
                data = pytesseract.image_to_data(
                    image, lang='eng', config=config,
                    output_type=pytesseract.Output.DICT
                )
                confs = [int(c) for c in data['conf'] if str(c).lstrip('-').isdigit() and int(c) > 0]
                avg_conf = sum(confs) / len(confs) / 100 if confs else 0.5
            except:
                avg_conf = 0.5
            
            return text, avg_conf
            
        except Exception as e:
            logger.error(f"Tesseract error: {e}")
            return "", 0.0

    # =========================================================================
    # TEXT CLEANING AND OCR ERROR CORRECTION
    # =========================================================================
    
    def clean_ocr_text(self, text: str) -> str:
        """Clean and fix common OCR errors."""
        if not text:
            return ""
        
        # Remove non-ASCII
        text = re.sub(r'[^\x00-\x7F]+', ' ', text)
        
        # Remove leading punctuation before numbers
        text = re.sub(r'^[/\\]+\s*(?=\d)', '', text, flags=re.MULTILINE)
        
        # Fix i/l/I at start of line followed by digits -> 1
        text = re.sub(r'^[iIl](?=\d)', '1', text, flags=re.MULTILINE)
        text = re.sub(r'(?<=\s)[iIl](?=\d)', '1', text)
        
        # Fix ] [ | at number boundaries -> 1
        text = re.sub(r'[\]\[\|](?=\d)', '1', text)
        text = re.sub(r'(?<=\d)[\]\[\|]', '1', text)
        
        # I in middle of number -> 1
        text = re.sub(r'(?<=\d)I(?=\d)', '1', text)
        
        # O in numbers -> 0
        text = re.sub(r'(?<=\d)O(?=\d)', '0', text)
        text = re.sub(r'\bO(?=\d{4}\b)', '0', text)
        
        # Q at start of ZIP -> 0
        text = re.sub(r'(?<=[A-Z]{2}\s)Q(?=\d{3,4})', '0', text)
        text = re.sub(r'\bQ(?=\d{4}\b)', '0', text)
        
        # Fix ZIP codes more aggressively
        def fix_zip(m):
            z = m.group(0)
            fixes = {'O': '0', 'o': '0', 'I': '1', 'l': '1', 'i': '1',
                    'S': '5', 's': '5', 'B': '8', 'Z': '2', 'G': '6',
                    'Q': '0', 'q': '0', 'u': '0', 'U': '0'}
            return ''.join(fixes.get(c, c) for c in z)
        
        text = re.sub(r'(?<=[A-Z]{2}\s)[0-9OoIlSsBZGgiQqu]{5}\b', fix_zip, text)
        text = re.sub(r'\b[0-9OoIlSsBZGgiQqu]{5}\b(?=\s*$)', fix_zip, text, flags=re.MULTILINE)
        
        # Common fixes
        text = text.replace('$', 'S')
        text = re.sub(r'\bM[Aa]\b', 'MA', text)
        text = re.sub(r'\bC[Aa]\b', 'CA', text)
        
        # Normalize whitespace
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()

    # =========================================================================
    # ADDRESS EXTRACTION
    # =========================================================================
    
    def extract_addresses(self, text: str) -> List[dict]:
        """Extract addresses from OCR text."""
        if not text or not text.strip():
            return []
        
        text = self.clean_ocr_text(text)
        logger.debug(f"Cleaned text:\n{text[:500]}")
        
        addresses = []
        addresses.extend(self._parse_lines(text))
        
        if len(addresses) < 1:
            addresses.extend(self._pattern_match(text))
        
        return self._deduplicate(addresses)
    
    def _parse_lines(self, text: str) -> List[dict]:
        """Parse addresses line by line."""
        addresses = []
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        
        # Filter out UI elements
        ui_patterns = [
            r'^[\d:]+\s*(am|pm|AM|PM)?$',
            r'^(Image Ready|Tap|Process|Retake|Back|Extracted)',
            r'^(all|ill|\d+%|confidence)',
            r'^\W+$',
        ]
        
        filtered = []
        for line in lines:
            is_ui = any(re.search(p, line, re.I) for p in ui_patterns)
            if not is_ui and len(line) > 3:
                filtered.append(line)
        
        lines = filtered
        logger.debug(f"Filtered lines: {lines}")
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Must start with a street number to be an address
            if re.match(r'^\d+\s+\S', line):
                full_addr = line
                used = 1
                
                # Look ahead for city/state line (handles blank lines in OCR)
                for j in range(1, min(3, len(lines) - i)):
                    next_line = lines[i + j]
                    if self._is_city_state(next_line):
                        full_addr = f"{line}, {next_line}"
                        used = j + 1
                        break
                    elif re.match(r'^\d+\s+\S', next_line):
                        # Next street address, stop looking
                        break
                
                for part in self._split_stitched(full_addr):
                    score = self._score_address(part)
                    if score >= 0.35:
                        addresses.append({
                            'address': self._format_address(part),
                            'confidence': score
                        })
                
                i += used
                continue
            
            i += 1
        
        return addresses
    
    def _pattern_match(self, text: str) -> List[dict]:
        """Pattern-based extraction."""
        addresses = []
        flat = ' '.join(text.split())
        
        state_pattern = '|'.join(self.US_STATES)
        pattern = rf'\b\d{{1,6}}\s+.{{5,50}}?\b({state_pattern})\b\s*\d{{5}}(?:-\d{{4}})?'
        
        for match in re.finditer(pattern, flat, re.IGNORECASE):
            addr = match.group().strip()
            for part in self._split_stitched(addr):
                score = self._score_address(part)
                if score >= 0.4:
                    addresses.append({
                        'address': self._format_address(part),
                        'confidence': score
                    })
        
        return addresses
    
    def _split_stitched(self, text: str) -> List[str]:
        """Split addresses stitched together."""
        text = ' '.join(text.split())
        
        m = re.search(r'\b\d{5}(?:-\d{4})?\b', text)
        if not m:
            return [text]
        
        tail = text[m.end():]
        m2 = re.search(r'\b\d+\s+[A-Za-z]', tail)
        if not m2:
            return [text]
        
        split_pos = m.end() + m2.start()
        left = text[:split_pos].strip(' ,')
        right = text[split_pos:].strip(' ,')
        
        results = []
        if left:
            results.append(left)
        if right:
            results.extend(self._split_stitched(right))
        
        return results
    
    def _is_city_state(self, line: str) -> bool:
        """Check if line is city/state/zip (NOT a street address)."""
        # If it starts with a number followed by word, it's a street address
        if re.match(r'^\d+\s+\w', line):
            return False
        
        state_pattern = '|'.join(self.US_STATES)
        has_state = bool(re.search(rf'\b({state_pattern})\b', line, re.I))
        has_zip = bool(re.search(r'\b\d{5}(?:-\d{4})?\b', line))
        
        return has_state or has_zip
    
    def _score_address(self, text: str) -> float:
        """Score address likelihood."""
        score = 0.0
        t = text.strip()
        tl = t.lower()
        
        # MUST start with street number
        if re.match(r'^\d+\s+', t):
            score += 0.28
        elif re.search(r'\d+', t):
            score += 0.10
        else:
            # No street number at all = not an address
            return 0.0
        
        street_pat = '|'.join(self.STREET_TYPES)
        if re.search(rf'\b({street_pat})\b', tl):
            score += 0.25
        
        state_pat = '|'.join(self.US_STATES)
        if re.search(rf'\b({state_pat})\b', t, re.I):
            score += 0.20
        
        if re.search(r'\b\d{5}(?:-\d{4})?\b', t):
            score += 0.22
        
        if 15 <= len(t) <= 120:
            score += 0.10
        
        return max(0.0, min(1.0, score))
    
    def _format_address(self, addr: str) -> str:
        """Format address - fix double commas etc."""
        addr = ' '.join(addr.split())
        addr = addr.strip(' ,;')
        
        # Fix double commas
        addr = re.sub(r',\s*,', ',', addr)
        addr = re.sub(r'\s*;\s*', ', ', addr)
        
        # Fix spacing around commas
        addr = re.sub(r'\s*,\s*', ', ', addr)
        
        state_pat = '|'.join(self.US_STATES)
        addr = re.sub(rf'\s+({state_pat})\s+(\d{{5}})', r', \1 \2', addr)
        
        return addr
    
    def _get_street_key(self, address: str) -> str:
        """
        Get normalized street name for deduplication.
        Uses first 4 chars of street name after collapsing repeated chars.
        This handles OCR variations like "Commonwealth" vs "COmMmonwedaitn".
        """
        addr_lower = address.lower()
        
        # Remove ZIP code
        addr_lower = re.sub(r'\b\d{5}(?:-\d{4})?\b', '', addr_lower)
        
        # Remove state abbreviations (with word boundaries)
        for state in self.US_STATES:
            addr_lower = re.sub(rf'\b{state.lower()}\b', '', addr_lower)
        
        # Get street part after number
        match = re.match(r'^\d+\s+(.+)', addr_lower)
        street_part = match.group(1) if match else addr_lower
        
        # Remove punctuation and normalize spaces
        street_part = re.sub(r'[^\w\s]', ' ', street_part)
        street_part = re.sub(r'\s+', ' ', street_part).strip()
        
        # Get first word (street name)
        words = street_part.split()
        if words:
            street_name = words[0]
            # Remove any digits
            street_name = re.sub(r'[0-9]', '', street_name)
            # Collapse repeated chars (e.g., "mmm" -> "m", "ooo" -> "o")
            street_name = re.sub(r'(.)\1+', r'\1', street_name)
            # Use first 4 chars for matching
            if len(street_name) >= 4:
                return street_name[:4]
            elif len(street_name) >= 3:
                return street_name
        return ""
    
    def _deduplicate(self, addresses: List[dict]) -> List[dict]:
        """Remove duplicates by street name."""
        if not addresses:
            return []
        
        # Group by street name, keep highest confidence
        by_street = {}
        for a in addresses:
            key = self._get_street_key(a['address'])
            logger.debug(f"Dedup: '{a['address']}' -> key='{key}'")
            
            if not key or len(key) < 3:
                continue
            
            if key not in by_street or a['confidence'] > by_street[key]['confidence']:
                by_street[key] = a
        
        unique = list(by_street.values())
        
        # Sort by confidence
        unique.sort(key=lambda x: x['confidence'], reverse=True)
        
        max_addrs = getattr(settings, 'max_addresses', 10)
        return unique[:max_addrs]

    # =========================================================================
    # MAIN PROCESSING
    # =========================================================================
    
    async def process_image(
        self,
        image_data: bytes,
        preprocess: bool = True,
        detect_orientation: bool = True,
        language: str = "eng"
    ) -> OCRResult:
        """Process image and extract addresses."""
        start_time = time.time()
        warnings = []
        all_addresses = []
        
        try:
            bgr, image_info = self.load_image(image_data)
        except Exception as e:
            logger.error(f"Failed to load image: {e}")
            raise ValueError(f"Invalid image: {e}")
        
        logger.info(f"Processing: {image_info['width']}x{image_info['height']}")
        
        # Use text region detection instead of contour-based cropping
        cropped = self.find_text_region(bgr)
        
        standard_prep = self.preprocess_standard(cropped)
        handwriting_prep = self.preprocess_handwriting(cropped)
        tesseract_prep = self.preprocess_for_tesseract(cropped)
        
        # EasyOCR
        if EASYOCR_AVAILABLE:
            try:
                text, conf = self.ocr_easyocr(standard_prep)
                if text.strip():
                    addrs = self.extract_addresses(text)
                    for a in addrs:
                        a['confidence'] = min(a['confidence'] * (0.6 + 0.4 * conf), 0.99)
                    all_addresses.extend(addrs)
                
                # Try handwriting preprocessing too
                text2, conf2 = self.ocr_easyocr(handwriting_prep)
                if text2.strip():
                    addrs2 = self.extract_addresses(text2)
                    for a in addrs2:
                        a['confidence'] = min(a['confidence'] * (0.6 + 0.4 * conf2), 0.99)
                    all_addresses.extend(addrs2)
                        
            except Exception as e:
                logger.warning(f"EasyOCR failed: {e}")
                warnings.append("EasyOCR failed")
        
        # Tesseract - try multiple PSM modes
        try:
            for psm in [6, 4, 3]:
                text, conf = self.ocr_tesseract(tesseract_prep, psm)
                if text.strip():
                    addrs = self.extract_addresses(text)
                    for a in addrs:
                        a['confidence'] = min(a['confidence'] * (0.5 + 0.5 * conf), 0.95)
                    all_addresses.extend(addrs)
                
                # Also try handwriting preprocessing
                text2, conf2 = self.ocr_tesseract(handwriting_prep, psm)
                if text2.strip():
                    addrs2 = self.extract_addresses(text2)
                    for a in addrs2:
                        a['confidence'] = min(a['confidence'] * (0.5 + 0.5 * conf2), 0.95)
                    all_addresses.extend(addrs2)
                        
        except Exception as e:
            logger.warning(f"Tesseract failed: {e}")
        
        unique = self._deduplicate(all_addresses)
        logger.info(f"Found {len(unique)} unique addresses")
        
        extracted = []
        for addr in unique:
            conf = addr['confidence']
            level = ConfidenceLevel.HIGH if conf >= 0.70 else (
                ConfidenceLevel.MEDIUM if conf >= 0.50 else ConfidenceLevel.LOW
            )
            
            extracted.append(ExtractedAddress(
                raw_text=addr['address'],
                parsed_address=addr['address'],
                confidence=round(conf, 2),
                confidence_level=level,
                bounding_box=None
            ))
        
        processing_time = (time.time() - start_time) * 1000
        
        if not extracted:
            if not EASYOCR_AVAILABLE:
                warnings.append("Install EasyOCR: pip install easyocr")
            warnings.append("No addresses found. Use good lighting and include ZIP code.")
        
        return OCRResult(
            addresses=extracted,
            total_found=len(extracted),
            processing_time_ms=round(processing_time, 2),
            image_info=image_info,
            warnings=warnings
        )


ocr_service = OCRService()