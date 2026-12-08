from __future__ import annotations

from collections import defaultdict

SLOT_OPPORTUNITY_INDEX = {
    "star_player_entry": 2.5,
    "death_overs": 2.2,
    "initial_overs": 1.5,
    "middle_overs": 1.0,
    "unknown": 0.8,
}


def build_report(rows: list[dict[str, str]], forecast_text: str) -> str:
    if not rows:
        return (
            "CRICKET BROADCAST AD ANALYSIS\n\n"
            "No configured brand names were detected in eligible candidate clips. "
            "This does not prove that no advertisements aired; review the candidate "
            "segments and OCR settings.\n\n"
            f"NEXT-MATCH FORECAST\n{forecast_text}\n"
        )

    by_brand: dict[str, dict[str, float]] = defaultdict(
        lambda: {"spots": 0, "seconds": 0.0}
    )
    by_phase: dict[tuple[str, str], int] = defaultdict(int)
    for row in rows:
        brand = row.get("brand", "").strip()
        if not brand:
            continue
        duration = float(row.get("duration_sec") or 0)
        phase = row.get("match_phase") or "unknown"
        by_brand[brand]["spots"] += 1
        by_brand[brand]["seconds"] += duration
        by_phase[(phase, brand)] += 1

    lines = ["CRICKET BROADCAST AD ANALYSIS", "", "BRAND DISPLAY FREQUENCY"]
    for brand, totals in sorted(
        by_brand.items(), key=lambda item: (-item[1]["spots"], item[0].lower())
    ):
        lines.append(
            f"- {brand}: {int(totals['spots'])} candidate spots, "
            f"{totals['seconds']:.1f} seconds of candidate airtime"
        )

    lines.extend(["", "MATCH MOMENT AND ILLUSTRATIVE SLOT INDEX"])
    phase_rows = sorted(
        by_phase.items(),
        key=lambda item: (
            -SLOT_OPPORTUNITY_INDEX.get(item[0][0], 0.8),
            -item[1],
            item[0][1].lower(),
        ),
    )
    for (phase, brand), count in phase_rows:
        index = SLOT_OPPORTUNITY_INDEX.get(phase, 0.8)
        lines.append(
            f"- {phase.replace('_', ' ').title()} — {brand}: {count} spots "
            f"(illustrative index {index:.1f}x)"
        )
    lines.extend(
        [
            "",
            "The slot index is an editable heuristic, not a financial option price, "
            "audience measurement, or market valuation.",
            "",
            "NEXT-MATCH FORECAST",
            forecast_text,
        ]
    )
    return "\n".join(lines) + "\n"
