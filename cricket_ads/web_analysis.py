from __future__ import annotations

import csv
import io
import math
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cricket_ads.video import AdSegment, scan_video

MAX_UPLOAD_BYTES = 200 * 1024 * 1024
MAX_VIDEO_DURATION_SEC = 5 * 60
MAX_CONFIGURED_NAMES = 100
MAX_NAME_LENGTH = 80
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi"}
RESULT_FIELDS = (
    "file_name",
    "start_sec",
    "end_sec",
    "duration_sec",
    "over",
    "match_phase",
    "star_context",
    "brand",
    "ocr_confidence",
)


def validate_upload(
    file_name: str,
    file_size: int,
    duration_sec: float,
    max_size_bytes: int = MAX_UPLOAD_BYTES,
    max_duration_sec: float = MAX_VIDEO_DURATION_SEC,
) -> None:
    extension = Path(file_name).suffix.lower()
    if extension not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError(
            "Unsupported video format. Upload an MP4, MOV, MKV, or AVI file."
        )
    if file_size <= 0:
        raise ValueError("The uploaded video is empty.")
    if file_size > max_size_bytes:
        raise ValueError(
            f"Video exceeds the {max_size_bytes // (1024 * 1024)} MB upload limit."
        )
    if duration_sec <= 0:
        raise ValueError("Could not read a valid duration from this video.")
    if not math.isfinite(duration_sec):
        raise ValueError("Could not read a finite duration from this video.")
    if duration_sec > max_duration_sec:
        raise ValueError(
            f"Video exceeds the {max_duration_sec / 60:g}-minute duration limit."
        )


def validate_brand_names(brands: list[str], star_players: list[str]) -> None:
    if not brands:
        raise ValueError("Enter at least one brand name before analyzing.")
    if len(brands) > MAX_CONFIGURED_NAMES or len(star_players) > MAX_CONFIGURED_NAMES:
        raise ValueError(f"Configure no more than {MAX_CONFIGURED_NAMES} names per list.")
    if any(len(name) > MAX_NAME_LENGTH for name in brands + star_players):
        raise ValueError(f"Each configured name must be {MAX_NAME_LENGTH} characters or fewer.")


def probe_video_duration(video_path: str | Path) -> float:
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError(
            "Video validation requires OpenCV. Install the project requirements."
        ) from error

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError("Could not open this video. Check the file and codec.")
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        if fps <= 0 or frame_count <= 0:
            raise ValueError("Could not read valid frame-rate and duration metadata.")
        return frame_count / fps
    finally:
        capture.release()


def _segment_rows(file_name: str, segments: list[AdSegment]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for segment in segments:
        common: dict[str, Any] = {
            "file_name": Path(file_name).name,
            "start_sec": round(segment.start_sec, 2),
            "end_sec": round(segment.end_sec, 2),
            "duration_sec": round(segment.duration_sec, 2),
            "over": "" if segment.over is None else segment.over,
            "match_phase": segment.match_phase,
            "star_context": segment.star_context,
        }
        if not segment.brands:
            rows.append({**common, "brand": "", "ocr_confidence": ""})
            continue
        rows.extend(
            {
                **common,
                "brand": brand,
                "ocr_confidence": round(confidence, 3),
            }
            for brand, confidence in sorted(segment.brands.items())
        )
    return rows


def analyze_upload(
    file_name: str,
    video_bytes: bytes,
    brands: list[str],
    star_players: list[str],
    sample_interval_sec: float = 4.0,
    max_overs: int = 20,
    *,
    duration_reader: Callable[[str | Path], float] = probe_video_duration,
    scanner: Callable[..., tuple[float, list[AdSegment]]] = scan_video,
) -> tuple[float, list[dict[str, Any]]]:
    validate_upload(file_name, len(video_bytes), 1)
    suffix = Path(file_name).suffix.lower()
    with tempfile.TemporaryDirectory(prefix="cricket-ad-analysis-") as temp_dir:
        video_path = Path(temp_dir) / f"upload{suffix}"
        video_path.write_bytes(video_bytes)
        duration_sec = duration_reader(video_path)
        validate_upload(file_name, len(video_bytes), duration_sec)
        scanned_duration, segments = scanner(
            video_path,
            brands,
            star_players,
            sample_interval_sec=sample_interval_sec,
            max_overs=max_overs,
        )
        validate_upload(file_name, len(video_bytes), scanned_duration)
        return scanned_duration, _segment_rows(file_name, segments)


def rows_to_csv(rows: list[dict[str, Any]]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=RESULT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    text_fields = {"file_name", "match_phase", "star_context", "brand"}
    for row in rows:
        safe_row = dict(row)
        for field in text_fields:
            value = safe_row.get(field)
            if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                safe_row[field] = "'" + value
        writer.writerow(safe_row)
    return output.getvalue().encode("utf-8-sig")
