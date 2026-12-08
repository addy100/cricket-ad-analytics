from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class FrameObservation:
    timestamp: float
    is_live: bool
    over: int | None
    star_player: str | None
    brands: dict[str, float] = field(default_factory=dict)


@dataclass
class AdSegment:
    start_sec: float
    end_sec: float
    over: int | None
    match_phase: str
    star_context: str
    brands: dict[str, float] = field(default_factory=dict)
    clip_path: str = ""

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec


def _normalized(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def match_brand_mentions(
    recognized_text: Iterable[tuple[str, float]],
    brands: Iterable[str],
    similarity_cutoff: float = 0.76,
) -> dict[str, float]:
    """Match OCR snippets to configured names and retain the strongest confidence."""
    known_brands = [(brand, _normalized(brand)) for brand in brands]
    matches: dict[str, float] = {}
    for text, confidence in recognized_text:
        if confidence < 0.25:
            continue
        words = re.findall(r"[A-Z0-9]+", text.upper())
        for brand, normalized_brand in known_brands:
            window_size = max(1, len(re.findall(r"[A-Z0-9]+", brand)))
            candidates = [
                _normalized(" ".join(words[index : index + window_size]))
                for index in range(max(1, len(words) - window_size + 1))
            ]
            if not candidates:
                candidates = [_normalized(text)]
            similarity = max(
                (SequenceMatcher(None, candidate, normalized_brand).ratio() for candidate in candidates),
                default=0.0,
            )
            if similarity >= similarity_cutoff:
                matches[brand] = max(matches.get(brand, 0.0), float(confidence) * similarity)
    return matches


def classify_phase(
    over: int | None, star_player: str | None, max_overs: int = 20
) -> str:
    if star_player:
        return "star_player_entry"
    if over is None or over < 0:
        return "unknown"
    if over <= math.ceil(max_overs * 0.30):
        return "initial_overs"
    if over <= math.ceil(max_overs * 0.75):
        return "middle_overs"
    return "death_overs"


def _split_interval(
    start_sec: float, end_sec: float, min_clip_sec: float, max_clip_sec: float
) -> list[tuple[float, float]]:
    duration = end_sec - start_sec
    if duration < min_clip_sec:
        return []
    count = math.ceil(duration / max_clip_sec)
    if duration / count < min_clip_sec:
        count -= 1
    if count < 1 or duration / count > max_clip_sec:
        return []
    segment_length = duration / count
    return [
        (
            start_sec + index * segment_length,
            end_sec if index == count - 1 else start_sec + (index + 1) * segment_length,
        )
        for index in range(count)
    ]


def build_ad_segments(
    observations: list[FrameObservation],
    duration_sec: float,
    min_clip_sec: float = 15.0,
    max_clip_sec: float = 30.0,
    max_overs: int = 20,
) -> list[AdSegment]:
    if min_clip_sec <= 0 or max_clip_sec < min_clip_sec:
        raise ValueError("Clip limits must satisfy 0 < min_clip_sec <= max_clip_sec.")
    if max_overs < 1:
        raise ValueError("max_overs must be a positive integer.")

    segments: list[AdSegment] = []
    break_start: float | None = None
    break_observations: list[FrameObservation] = []
    break_over: int | None = None
    break_star: str | None = None
    last_over: int | None = None
    last_star: str | None = None
    last_star_time: float | None = None

    def finish_break(end_sec: float) -> None:
        if break_start is None:
            return
        end_sec = min(max(end_sec, break_start), duration_sec)
        for start, end in _split_interval(
            break_start, end_sec, min_clip_sec, max_clip_sec
        ):
            brands: dict[str, float] = {}
            for observation in break_observations:
                if start <= observation.timestamp < end:
                    for brand, confidence in observation.brands.items():
                        brands[brand] = max(brands.get(brand, 0.0), confidence)
            segments.append(
                AdSegment(
                    start_sec=start,
                    end_sec=end,
                    over=break_over,
                    match_phase=classify_phase(break_over, break_star, max_overs),
                    star_context=break_star or "",
                    brands=brands,
                )
            )

    for observation in observations:
        if not observation.is_live:
            if break_start is None:
                break_start = observation.timestamp
                break_over = last_over
                break_star = (
                    last_star
                    if last_star_time is not None
                    and observation.timestamp - last_star_time <= 90
                    else None
                )
                if break_star is None:
                    break_over = last_over
            break_observations.append(observation)
            continue

        if break_start is not None:
            finish_break(observation.timestamp)
            break_start = None
            break_observations = []
            break_over = None
            break_star = None
        if observation.over is not None:
            last_over = observation.over
        if observation.star_player:
            last_star = observation.star_player
            last_star_time = observation.timestamp

    if break_start is not None:
        finish_break(duration_sec)
    return segments


def scan_video(
    video_path: str | Path,
    brands: list[str],
    star_players: list[str],
    sample_interval_sec: float = 4.0,
    min_clip_sec: float = 15.0,
    max_clip_sec: float = 30.0,
    max_overs: int = 20,
    use_gpu: bool = False,
) -> tuple[float, list[AdSegment]]:
    try:
        import cv2
        import easyocr
    except ImportError as error:
        raise RuntimeError(
            "Video scanning requires the packages in requirements.txt. "
            "Install them in the project virtual environment."
        ) from error

    if sample_interval_sec <= 0:
        raise ValueError("sample_interval_sec must be positive.")
    if min_clip_sec <= 0 or max_clip_sec < min_clip_sec:
        raise ValueError("Clip limits must satisfy 0 < min_clip_sec <= max_clip_sec.")
    if max_overs < 1:
        raise ValueError("max_overs must be a positive integer.")
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"Could not open video: {path}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if fps <= 0 or frame_count <= 0:
        capture.release()
        raise ValueError("Video metadata does not contain a valid frame rate and duration.")

    duration_sec = frame_count / fps
    stride = max(1, round(sample_interval_sec * fps))
    observations: list[FrameObservation] = []
    live_cues = ("CRR", "RRR", "OVERS", "TARGET", "INNINGS", "WICKET")
    over_pattern = re.compile(r"(?<!\d)(\d{1,2})\.(\d)(?!\d)")
    star_lookup = {player.upper(): player for player in star_players}

    try:
        reader = easyocr.Reader(["en"], gpu=use_gpu)
        for frame_number in range(0, frame_count, stride):
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ok, frame = capture.read()
            if not ok:
                continue
            height = frame.shape[0]
            recognized = reader.readtext(frame, detail=1, paragraph=False)
            all_text: list[tuple[str, float]] = []
            scoreboard_text: list[str] = []
            for box, text, confidence in recognized:
                all_text.append((str(text), float(confidence)))
                center_y = sum(point[1] for point in box) / len(box)
                if center_y >= height * 0.70:
                    scoreboard_text.append(str(text).upper())

            scoreboard_blob = " ".join(scoreboard_text)
            over_matches = [
                int(match.group(1))
                for match in over_pattern.finditer(scoreboard_blob)
                if int(match.group(2)) <= 5
            ]
            over = over_matches[-1] if over_matches else None
            is_live = any(cue in scoreboard_blob for cue in live_cues) or over is not None
            detected_star = next(
                (
                    name
                    for normalized, name in star_lookup.items()
                    if normalized in _normalized(scoreboard_blob)
                ),
                None,
            )
            observations.append(
                FrameObservation(
                    timestamp=frame_number / fps,
                    is_live=is_live,
                    over=over,
                    star_player=detected_star,
                    brands=match_brand_mentions(all_text, brands),
                )
            )
    finally:
        capture.release()

    segments = build_ad_segments(
        observations,
        duration_sec,
        min_clip_sec=min_clip_sec,
        max_clip_sec=max_clip_sec,
        max_overs=max_overs,
    )
    return duration_sec, segments


def save_clips(video_path: str | Path, segments: list[AdSegment], output_dir: str | Path) -> None:
    import cv2

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError(f"Could not reopen video: {video_path}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if fps <= 0 or width <= 0 or height <= 0:
        capture.release()
        raise ValueError("Video metadata is invalid; cannot write candidate clips.")

    try:
        for index, segment in enumerate(segments, start=1):
            clip_path = output / f"ad_candidate_{index:04d}.mp4"
            writer = cv2.VideoWriter(
                str(clip_path),
                cv2.VideoWriter_fourcc(*"mp4v"),
                fps,
                (width, height),
            )
            if not writer.isOpened():
                raise RuntimeError(f"Could not create video clip: {clip_path}")
            try:
                start_frame = max(0, round(segment.start_sec * fps))
                end_frame = min(round(segment.end_sec * fps), int(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
                capture.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
                for _ in range(start_frame, end_frame):
                    ok, frame = capture.read()
                    if not ok:
                        break
                    writer.write(frame)
            finally:
                writer.release()
            segment.clip_path = str(clip_path)
    finally:
        capture.release()
