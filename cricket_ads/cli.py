from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from cricket_ads.emailing import send_report
from cricket_ads.forecast import append_match_history, forecast_next_match
from cricket_ads.report import build_report
from cricket_ads.video import AdSegment, save_clips, scan_video

SEGMENT_FIELDS = (
    "match_id",
    "segment_id",
    "clip_file",
    "start_sec",
    "end_sec",
    "duration_sec",
    "over",
    "match_phase",
    "star_context",
    "brands",
)
LOG_FIELDS = (
    "match_id",
    "segment_id",
    "clip_file",
    "start_sec",
    "end_sec",
    "duration_sec",
    "over",
    "match_phase",
    "star_context",
    "brand",
    "ocr_confidence",
)


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _write_csv(path: Path, fields: tuple[str, ...], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _read_brand_config(path: Path) -> tuple[list[str], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Brand configuration not found: {path}")
    with path.open(encoding="utf-8") as file:
        config = json.load(file)
    brands = config.get("brands")
    players = config.get("star_players", [])
    if not isinstance(brands, list) or not brands or not all(
        isinstance(brand, str) and brand.strip() for brand in brands
    ):
        raise ValueError("Brand configuration must contain a non-empty brands string list.")
    if not isinstance(players, list) or not all(isinstance(player, str) for player in players):
        raise ValueError("star_players must be a list of strings.")
    return brands, players


def _to_rows(segments: list[AdSegment], match_id: str) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    segment_rows: list[dict[str, object]] = []
    log_rows: list[dict[str, object]] = []
    for index, segment in enumerate(segments, start=1):
        segment_id = f"{match_id}-{index:04d}"
        common: dict[str, object] = {
            "match_id": match_id,
            "segment_id": segment_id,
            "clip_file": segment.clip_path,
            "start_sec": round(segment.start_sec, 2),
            "end_sec": round(segment.end_sec, 2),
            "duration_sec": round(segment.duration_sec, 2),
            "over": "" if segment.over is None else segment.over,
            "match_phase": segment.match_phase,
            "star_context": segment.star_context,
        }
        segment_rows.append({**common, "brands": ";".join(sorted(segment.brands))})
        for brand, confidence in sorted(segment.brands.items()):
            log_rows.append(
                {
                    **common,
                    "brand": brand,
                    "ocr_confidence": round(confidence, 3),
                }
            )
    return segment_rows, log_rows


def _analyze(args: argparse.Namespace) -> int:
    video_path = Path(args.video)
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    match_id = args.match_id or video_path.stem
    brands, star_players = _read_brand_config(Path(args.brands))
    duration, segments = scan_video(
        video_path,
        brands,
        star_players,
        sample_interval_sec=args.sample_interval,
        min_clip_sec=args.min_clip,
        max_clip_sec=args.max_clip,
        max_overs=args.max_overs,
        use_gpu=args.gpu,
    )
    save_clips(video_path, segments, output_dir / "clips")

    segment_rows, log_rows = _to_rows(segments, match_id)
    segments_path = output_dir / "ad_segments.csv"
    log_path = output_dir / "match_ad_log.csv"
    _write_csv(segments_path, SEGMENT_FIELDS, segment_rows)
    _write_csv(log_path, LOG_FIELDS, log_rows)

    history_path = Path(args.history) if args.history else output_dir / "historical_ads.csv"
    historical_rows = _read_csv(history_path)
    forecast = forecast_next_match(
        historical_rows, exclude_match_id=match_id, max_overs=args.max_overs
    )
    report = build_report(log_rows, forecast)
    report_path = output_dir / "analysis_report.txt"
    report_path.write_text(report, encoding="utf-8")

    updated_history = append_match_history(historical_rows, log_rows, match_id)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(history_path, LOG_FIELDS, updated_history)

    print(f"Video duration: {duration / 3600:.2f} hours")
    print(f"Candidate ad segments: {len(segments)}")
    print(f"Brand detections: {len(log_rows)}")
    print(f"Segments CSV: {segments_path}")
    print(f"Brand log CSV: {log_path}")
    print(f"Report: {report_path}")
    print()
    print(report)

    if args.email_to:
        required = ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD")
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            raise RuntimeError(
                "Email was requested but these environment variables are missing: "
                + ", ".join(missing)
            )
        send_report(
            subject=f"Cricket ad analysis: {match_id}",
            body=report,
            attachment_path=log_path,
            recipients=args.email_to,
            host=os.environ["SMTP_HOST"],
            port=int(os.environ.get("SMTP_PORT", "465")),
            username=os.environ["SMTP_USERNAME"],
            password=os.environ["SMTP_PASSWORD"],
            sender=os.environ.get("SMTP_SENDER"),
        )
        print(f"Email sent to: {', '.join(args.email_to)}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cricket-ads",
        description="Scan an authorized cricket broadcast recording for candidate ad slots and brand text.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="Scan one local video recording.")
    analyze.add_argument("video", help="Input video path; the video is not uploaded.")
    analyze.add_argument("--brands", default="config/brands.json", help="Brand/player JSON file.")
    analyze.add_argument("--output-dir", default="analysis_output", help="Directory for clips and reports.")
    analyze.add_argument("--history", help="Prior match log CSV; defaults to <output-dir>/historical_ads.csv.")
    analyze.add_argument("--match-id", help="Stable match identifier; defaults to the video filename.")
    analyze.add_argument("--sample-interval", type=float, default=4.0, help="Seconds between OCR samples.")
    analyze.add_argument("--min-clip", type=float, default=15.0, help="Minimum candidate clip duration.")
    analyze.add_argument("--max-clip", type=float, default=30.0, help="Maximum candidate clip duration.")
    analyze.add_argument("--max-overs", type=int, default=20, help="Scheduled innings length; default assumes T20.")
    analyze.add_argument("--gpu", action="store_true", help="Use EasyOCR GPU support when available.")
    analyze.add_argument(
        "--email-to",
        action="append",
        default=[],
        metavar="ADDRESS",
        help="Send report to this address (repeat the option for multiple recipients).",
    )
    analyze.set_defaults(handler=_analyze)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (FileNotFoundError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
