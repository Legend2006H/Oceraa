import io
import json
import logging
import math
from dataclasses import dataclass
from typing import Optional, Sequence
from fastapi import HTTPException, status
import numpy as np
from PIL import Image, ImageOps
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


# ---------------------------------------------------------------------------
# Mobile Camera Scanning & Perspective Rectification Services
# ---------------------------------------------------------------------------

def validate_and_decode_image(file_bytes: bytes) -> np.ndarray:
    """
    Validates uploaded file as a decodable image (JPEG, PNG, WebP)
    and returns a uint8 RGB numpy array of shape (H, W, 3).
    Rejects empty, corrupt, or unsupported non-image uploads with HTTP 400.
    """
    if not file_bytes or len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid or readable image",
        )

    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(file_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ("JPEG", "JPG", "PNG", "WEBP"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File is not a valid or readable image",
                )
            img = ImageOps.exif_transpose(img)
            rgb_img = img.convert("RGB")
            arr = np.array(rgb_img, dtype=np.uint8)
            if arr.ndim != 3 or arr.shape[0] <= 0 or arr.shape[1] <= 0 or arr.shape[2] != 3:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File is not a valid or readable image",
                )
            return arr
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning(f"Failed to decode image file: {exc}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid or readable image",
        )


def order_corners(pts: Sequence[Sequence[float]]) -> list[tuple[float, float]]:
    """
    Orders 4 quadrilateral corners consistently:
    [top-left, top-right, bottom-right, bottom-left].
    Uses centroid polar angle sorting and top-left alignment to avoid duplicate vertex collapse.
    """
    pts_arr = np.array(pts, dtype=np.float64)
    if len(pts_arr) != 4:
        return [(float(p[0]), float(p[1])) for p in pts]

    cx = float(np.mean(pts_arr[:, 0]))
    cy = float(np.mean(pts_arr[:, 1]))

    # Compute polar angle in image coordinates (y down)
    angles = np.arctan2(pts_arr[:, 1] - cy, pts_arr[:, 0] - cx)
    sort_idx = np.argsort(angles)
    sorted_pts = pts_arr[sort_idx]

    # Find the top-left corner (minimum sum x + y)
    s = sorted_pts.sum(axis=1)
    tl_idx = int(np.argmin(s))
    ordered = np.roll(sorted_pts, -tl_idx, axis=0)

    # Fallback if points are coincident
    if len({(float(p[0]), float(p[1])) for p in ordered}) < 4:
        s_orig = pts_arr.sum(axis=1)
        diff_orig = pts_arr[:, 1] - pts_arr[:, 0]
        return [
            (float(pts_arr[np.argmin(s_orig)][0]), float(pts_arr[np.argmin(s_orig)][1])),
            (float(pts_arr[np.argmin(diff_orig)][0]), float(pts_arr[np.argmin(diff_orig)][1])),
            (float(pts_arr[np.argmax(s_orig)][0]), float(pts_arr[np.argmax(s_orig)][1])),
            (float(pts_arr[np.argmax(diff_orig)][0]), float(pts_arr[np.argmax(diff_orig)][1])),
        ]

    return [(float(p[0]), float(p[1])) for p in ordered]


def rectify_image_perspective(
    image_array: np.ndarray,
    corners: Optional[Sequence[Sequence[float]]] = None,
) -> np.ndarray:
    """
    Applies inverse homography perspective rectification via SVD with NumPy.
    Warps a 4-point quadrilateral back into a rectangular page array.
    If corners is None or empty, returns image_array unmodified.
    """
    if corners is None or len(corners) != 4:
        return image_array

    ordered = order_corners(corners)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = ordered

    # Check for degenerate or collinear corners via polygon area (shoelace formula)
    area = 0.5 * abs(
        (x0 * y1 - x1 * y0)
        + (x1 * y2 - x2 * y1)
        + (x2 * y3 - x3 * y2)
        + (x3 * y0 - x0 * y3)
    )
    if area < 10.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid corners format: points are collinear or degenerate",
        )

    w_top = np.hypot(x1 - x0, y1 - y0)
    w_bot = np.hypot(x2 - x3, y2 - y3)
    max_w = min(max(int(round(max(w_top, w_bot))), 10), 10000)

    h_left = np.hypot(x3 - x0, y3 - y0)
    h_right = np.hypot(x2 - x1, y2 - y1)
    max_h = min(max(int(round(max(h_left, h_right))), 10), 10000)

    dst_pts = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype=np.float64,
    )
    src_pts = np.array(ordered, dtype=np.float64)

    # Solve homography from src to dst: A * h = 0
    a_rows = []
    for (x, y), (u, v) in zip(src_pts, dst_pts):
        a_rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        a_rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    a_mat = np.array(a_rows, dtype=np.float64)

    _, _, vt = np.linalg.svd(a_mat)
    homography = vt[-1].reshape(3, 3)
    if homography[2, 2] != 0:
        homography = homography / homography[2, 2]

    try:
        if abs(np.linalg.det(homography)) < 1e-10:
            raise np.linalg.LinAlgError("Singular matrix")
        h_inv = np.linalg.inv(homography)
    except np.linalg.LinAlgError:
        logger.warning("Homography matrix inversion failed due to collinear or degenerate corners")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid corners format: points are collinear or degenerate",
        )

    grid_x, grid_y = np.meshgrid(np.arange(max_w, dtype=np.float32), np.arange(max_h, dtype=np.float32))
    coords = np.stack([grid_x, grid_y, np.ones_like(grid_x)], axis=-1).reshape(-1, 3).T
    mapped = (h_inv.astype(np.float32)) @ coords
    denom = mapped[2]
    denom[np.abs(denom) < 1e-7] = 1e-7
    src_x = (mapped[0] / denom).reshape(max_h, max_w)
    src_y = (mapped[1] / denom).reshape(max_h, max_w)

    orig_h, orig_w = image_array.shape[:2]
    x0_idx = np.clip(np.floor(src_x).astype(int), 0, orig_w - 1)
    x1_idx = np.clip(x0_idx + 1, 0, orig_w - 1)
    y0_idx = np.clip(np.floor(src_y).astype(int), 0, orig_h - 1)
    y1_idx = np.clip(y0_idx + 1, 0, orig_h - 1)

    wx = np.clip(src_x - x0_idx, 0.0, 1.0)[:, :, np.newaxis]
    wy = np.clip(src_y - y0_idx, 0.0, 1.0)[:, :, np.newaxis]

    top_left = image_array[y0_idx, x0_idx]
    top_right = image_array[y0_idx, x1_idx]
    bot_left = image_array[y1_idx, x0_idx]
    bot_right = image_array[y1_idx, x1_idx]

    top = top_left * (1.0 - wx) + top_right * wx
    bot = bot_left * (1.0 - wx) + bot_right * wx
    rectified = top * (1.0 - wy) + bot * wy

    return np.clip(rectified, 0, 255).astype(np.uint8)


def assemble_images_to_pdf(
    images: list[np.ndarray],
    page_width: float = 612.0,
    page_height: float = 792.0,
) -> bytes:
    """
    Assembles a list of RGB numpy arrays into a sequential multi-page PDF document
    with standard page dimensions (612x792 pt).
    """
    doc = pymupdf.open()
    try:
        for img_arr in images:
            h, w = img_arr.shape[:2]
            pix = pymupdf.Pixmap(pymupdf.csRGB, w, h, img_arr.tobytes(), False)
            page = doc.new_page(width=page_width, height=page_height)
            page.insert_image(page.rect, pixmap=pix)
        return doc.tobytes()
    finally:
        doc.close()


def parse_and_validate_corners(
    corners_str: Optional[str],
    num_images: int,
) -> Optional[list[list[tuple[float, float]]]]:
    """
    Parses and validates the JSON corners parameter.
    Must provide 4 points [ [x, y], ... ] per image.
    Raises HTTP 400 Bad Request with detail "Invalid corners format: must be 4 points per image"
    if malformed, wrong point count, or invalid numbers.
    """
    if not corners_str or not corners_str.strip() or corners_str.strip().lower() == "null":
        return None

    try:
        data = json.loads(corners_str)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid corners format: must be 4 points per image",
        )

    if not isinstance(data, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid corners format: must be 4 points per image",
        )

    def is_point(p):
        return (
            isinstance(p, (list, tuple))
            and len(p) == 2
            and all(
                isinstance(c, (int, float))
                and not isinstance(c, bool)
                and math.isfinite(c)
                and 0.0 <= c <= 100000.0
                for c in p
            )
        )

    # Special case: single image uploaded and data is a single list of 4 points [[x, y], [x, y], [x, y], [x, y]]
    if num_images == 1 and len(data) == 4 and all(is_point(p) for p in data):
        return [[(float(p[0]), float(p[1])) for p in data]]

    # General case: list of lists of 4 points, length must match num_images
    if len(data) != num_images:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid corners format: must be 4 points per image",
        )

    result = []
    for img_corners in data:
        if not isinstance(img_corners, (list, tuple)) or len(img_corners) != 4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid corners format: must be 4 points per image",
            )
        pts = []
        for p in img_corners:
            if not is_point(p):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid corners format: must be 4 points per image",
                )
            pts.append((float(p[0]), float(p[1])))
        result.append(pts)

    return result

