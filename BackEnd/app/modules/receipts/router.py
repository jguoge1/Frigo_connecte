import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from openai import APIError, RateLimitError

from app.modules.receipts.schemas import ReceiptScanResult
from app.modules.receipts.service import (
    IMAGE_SUFFIXES,
    MAX_IMAGE_BYTES,
    OcrNotConfiguredError,
    ScanFn,
    scan_image,
    to_scan_result,
)
from app.ocr.extractors import ExtractionError, UnsupportedFileError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["fridge"])


def get_receipt_scanner() -> ScanFn:
    """Dependency, so tests can replace the Gemini call."""
    return scan_image


@router.post("/fridge/scan-receipt", response_model=ReceiptScanResult)
async def scan_receipt(
    file: UploadFile = File(...), scan: ScanFn = Depends(get_receipt_scanner)
) -> ReceiptScanResult:
    """Read a receipt photo with Gemini and return the articles and quantities found.

    Nothing is added to the inventory: the app lets the user choose, then calls
    POST /households/{household_id}/inventory for each article kept.
    """
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Le fichier doit être une image.")
    suffix = IMAGE_SUFFIXES.get(content_type)
    if suffix is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Format d'image non pris en charge (JPEG, PNG, WebP ou HEIC).",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Image vide.")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"Image trop lourde (maximum {MAX_IMAGE_BYTES // (1024 * 1024)} Mo).",
        )

    logger.info("scan-receipt: %s, %s, %d bytes", file.filename, content_type, len(data))
    try:
        receipt = await scan(data, suffix)
    except OcrNotConfiguredError as exc:
        logger.error("scan-receipt: %s", exc)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "La lecture de tickets n'est pas configurée."
        ) from exc
    except (ExtractionError, UnsupportedFileError) as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Ticket illisible : {exc}"
        ) from exc
    except RateLimitError as exc:
        logger.warning("scan-receipt: LLM quota reached: %s", exc)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Trop de demandes, réessayez dans un instant."
        ) from exc
    except (APIError, ValueError) as exc:
        # APIError: Gemini unreachable or in error. ValueError: the model kept returning bad JSON.
        logger.exception("scan-receipt: the LLM call failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Le service de lecture de tickets a échoué."
        ) from exc

    result = to_scan_result(
        receipt, filename=file.filename, content_type=content_type, size_bytes=len(data)
    )
    logger.info("scan-receipt: %d articles, %d warnings", len(result.items), len(result.warnings))
    return result
