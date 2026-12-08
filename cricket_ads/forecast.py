from __future__ import annotations

import math


def _features(row: dict[str, str]) -> dict[str, object]:
    try:
        over = float(row.get("over") or 0)
        duration = float(row.get("duration_sec") or 0)
    except ValueError:
        over, duration = 0.0, 0.0
    return {
        "over": over,
        "duration_sec": duration,
        "match_phase": row.get("match_phase") or "unknown",
        "star_context": row.get("star_context") or "",
    }


def forecast_next_match(
    history_rows: list[dict[str, str]],
    exclude_match_id: str | None = None,
    min_matches: int = 3,
    max_overs: int = 20,
) -> str:
    rows = [
        row
        for row in history_rows
        if row.get("brand")
        and row.get("match_id")
        and row.get("match_id") != exclude_match_id
    ]
    match_count = len({row["match_id"] for row in rows})
    brands = sorted({row["brand"] for row in rows})
    if match_count < min_matches or len(brands) < 2:
        return (
            "Forecast unavailable: need at least "
            f"{min_matches} prior matches and 2 distinct detected brands "
            f"(found {match_count} matches, {len(brands)} brands)."
        )

    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.feature_extraction import DictVectorizer
    except ImportError as error:
        raise RuntimeError(
            "Forecasting requires scikit-learn. Install requirements.txt in the project environment."
        ) from error

    vectorizer = DictVectorizer(sparse=True)
    x_train = vectorizer.fit_transform([_features(row) for row in rows])
    y_train = [row["brand"] for row in rows]
    model = RandomForestClassifier(
        n_estimators=200,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=42,
    )
    model.fit(x_train, y_train)

    scenarios = (
        ("initial_overs", max(1, math.ceil(max_overs * 0.20)), ""),
        ("middle_overs", max(1, math.ceil(max_overs * 0.55)), ""),
        ("death_overs", max(1, max_overs - 1), ""),
        ("star_player_entry", max(1, math.ceil(max_overs * 0.70)), "player_entry"),
    )
    lines = [
        f"Exploratory next-match forecast trained on {match_count} prior matches "
        f"and {len(rows)} brand-slot records. Brand ranking is conditional on an "
        "ad slot being present:"
    ]
    for phase, over, star_context in scenarios:
        sample = vectorizer.transform(
            [
                {
                    "over": over,
                    "duration_sec": 20.0,
                    "match_phase": phase,
                    "star_context": star_context,
                }
            ]
        )
        probabilities = model.predict_proba(sample)[0]
        top = sorted(
            zip(model.classes_, probabilities), key=lambda item: item[1], reverse=True
        )[:3]
        picks = ", ".join(f"{brand} ({probability:.0%})" for brand, probability in top)
        lines.append(f"- {phase.replace('_', ' ').title()} (around over {over}): {picks}")
    lines.append(
        "Probabilities are model scores, not calibrated booking odds; validate on "
        "more match-level history before using them commercially."
    )
    return "\n".join(lines)


def append_match_history(
    history_rows: list[dict[str, str]],
    current_rows: list[dict[str, str]],
    match_id: str,
) -> list[dict[str, str]]:
    retained = [row for row in history_rows if row.get("match_id") != match_id]
    return retained + current_rows
