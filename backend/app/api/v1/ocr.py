"""
OCR API endpoints.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from loguru import logger

from app.models.schemas import OCRResult, ErrorResponse
from app.services.ocr import ocr_service
from app.utils import validate_image_format, validate_image_size

router = APIRouter(prefix="/ocr", tags=["OCR"])


@router.post(
    "/extract",
    response_model=OCRResult,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid image"},
        500: {"model": ErrorResponse, "description": "Processing error"},
    },
    summary="Extract addresses from image",
    description="Upload an image containing addresses and extract them using OCR."
)
async def extract_addresses(
    file: UploadFile = File(..., description="Image file to process"),
    preprocess: bool = Form(True, description="Apply image preprocessing"),
    detect_orientation: bool = Form(True, description="Detect and correct orientation"),
    language: str = Form("eng", description="OCR language code")
):
    """
    Extract addresses from an uploaded image.
    
    Supports JPG, PNG, BMP, and TIFF formats.
    The image will be preprocessed for optimal OCR accuracy.
    """
    # Validate file format
    if not validate_image_format(file.filename):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image format. Supported: jpg, jpeg, png, bmp, tiff"
        )
    
    # Read file content
    try:
        content = await file.read()
    except Exception as e:
        logger.error(f"Failed to read file: {e}")
        raise HTTPException(status_code=400, detail="Failed to read uploaded file")
    
    # Validate file size
    if not validate_image_size(len(content)):
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {10} MB"
        )
    
    # Process image
    try:
        result = await ocr_service.process_image(
            image_data=content,
            preprocess=preprocess,
            detect_orientation=detect_orientation,
            language=language
        )
        
        logger.info(
            f"OCR completed: found {result.total_found} addresses "
            f"in {result.processing_time_ms}ms"
        )
        
        return result
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"OCR processing failed: {e}")
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")


@router.post(
    "/batch",
    response_model=list[OCRResult],
    summary="Process multiple images",
    description="Upload multiple images and extract addresses from each."
)
async def batch_extract_addresses(
    files: list[UploadFile] = File(..., description="Image files to process"),
    preprocess: bool = Form(True),
    language: str = Form("eng")
):
    """
    Process multiple images and extract addresses from each.
    
    Maximum 5 images per batch.
    """
    if len(files) > 5:
        raise HTTPException(
            status_code=400,
            detail="Maximum 5 images per batch"
        )
    
    results = []
    
    for file in files:
        try:
            # Validate format
            if not validate_image_format(file.filename):
                results.append(OCRResult(
                    addresses=[],
                    total_found=0,
                    processing_time_ms=0,
                    image_info={"filename": file.filename},
                    warnings=[f"Unsupported format: {file.filename}"]
                ))
                continue
            
            content = await file.read()
            
            if not validate_image_size(len(content)):
                results.append(OCRResult(
                    addresses=[],
                    total_found=0,
                    processing_time_ms=0,
                    image_info={"filename": file.filename},
                    warnings=["File too large"]
                ))
                continue
            
            result = await ocr_service.process_image(
                image_data=content,
                preprocess=preprocess,
                language=language
            )
            results.append(result)
            
        except Exception as e:
            logger.error(f"Failed to process {file.filename}: {e}")
            results.append(OCRResult(
                addresses=[],
                total_found=0,
                processing_time_ms=0,
                image_info={"filename": file.filename},
                warnings=[f"Processing failed: {str(e)}"]
            ))
    
    return results
