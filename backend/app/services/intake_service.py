import logging
from dataclasses import dataclass
from fastapi import HTTPException, status
import pymupdf

logger = logging.getLogger(__name__)

MINIMUM_REQUIRED_DPI = 150
MINIMUM_IMAGE_DIMENSION_PX = 100


@dataclass
class PreflightResult:
    total_pages: int


def validate_pdf_preflight(file_bytes: bytes) -> PreflightResult:
    """
    Validates uploaded PDF document for intake:
      - Validates non-empty, corrupt-free PDF format.
      - Enforces unencrypted, password-free PDF document.
      - Inspects all pages and images for minimum 150 DPI resolution (skipping small icons <100px).
      - Rejects zero or negative page dimensions as corrupt.
      - Catches corrupt page iterations and raises HTTP 400.
      - Guarantees document handle cleanup via try/finally.
      - Returns PreflightResult with total page count.
    """
    if not file_bytes or len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupt PDF document",
        )

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        logger.warning(f"Failed to open PDF stream: {exc}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupt PDF document",
        )

    try:
        # Check for encryption or password protection
        if doc.is_encrypted or doc.needs_pass:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Encrypted or password-protected PDFs are not supported",
            )

        total_pages = len(doc)
        if total_pages == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupt PDF document",
            )

        # Inspect each page for valid dimensions and embedded image resolution
        for page_idx in range(total_pages):
            try:
                page = doc[page_idx]
                page_w_pt = page.rect.width
                page_h_pt = page.rect.height
                if page_w_pt <= 0 or page_h_pt <= 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid or corrupt PDF document",
                    )

                page_num = page_idx + 1
                page_w_in = page_w_pt / 72.0
                page_h_in = page_h_pt / 72.0

                image_infos = page.get_image_info(xrefs=True)
                if not image_infos:
                    # Fallback to page.get_images() if get_image_info returns empty
                    raw_images = page.get_images()
                    for img in raw_images:
                        img_w = img[2]
                        img_h = img[3]
                        # Skip small images/icons (< 100px) to prevent false positives
                        if img_w < MINIMUM_IMAGE_DIMENSION_PX or img_h < MINIMUM_IMAGE_DIMENSION_PX:
                            continue
                        dpi_fit = min(img_w / page_w_in, img_h / page_h_in)
                        dpi_fit_rot = min(img_w / page_h_in, img_h / page_w_in)
                        dpi = int(round(max(dpi_fit, dpi_fit_rot)))
                        if dpi < MINIMUM_REQUIRED_DPI:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail=f"Scan resolution on page {page_num} ({dpi} DPI) is below minimum required 150 DPI",
                            )
                    continue

                for info in image_infos:
                    img_w = info.get("width", 0)
                    img_h = info.get("height", 0)
                    # Skip small images/icons (< 100px) to prevent false positives
                    if img_w < MINIMUM_IMAGE_DIMENSION_PX or img_h < MINIMUM_IMAGE_DIMENSION_PX:
                        continue

                    dpi_fit = min(img_w / page_w_in, img_h / page_h_in)
                    dpi_fit_rot = min(img_w / page_h_in, img_h / page_w_in)
                    dpi = max(dpi_fit, dpi_fit_rot)

                    bbox = info.get("bbox")
                    if bbox and (bbox[2] - bbox[0]) > 0 and (bbox[3] - bbox[1]) > 0:
                        bbox_w_in = (bbox[2] - bbox[0]) / 72.0
                        bbox_h_in = (bbox[3] - bbox[1]) / 72.0
                        dpi_bbox = min(img_w / bbox_w_in, img_h / bbox_h_in)
                        dpi_bbox_rot = min(img_w / bbox_h_in, img_h / bbox_w_in)
                        dpi = max(dpi, dpi_bbox, dpi_bbox_rot)

                    effective_dpi = int(round(dpi))
                    if effective_dpi < MINIMUM_REQUIRED_DPI:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Scan resolution on page {page_num} ({effective_dpi} DPI) is below minimum required 150 DPI",
                        )
            except HTTPException:
                raise
            except Exception as exc:
                logger.warning(f"Corrupt page encountered at index {page_idx}: {exc}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or corrupt PDF document",
                )

        return PreflightResult(total_pages=total_pages)
    finally:
        doc.close()
