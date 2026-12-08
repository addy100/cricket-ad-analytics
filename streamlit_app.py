from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st

from cricket_ads.session_store import (
    clear_session_database,
    get_session_database,
    load_latest_analysis,
    load_settings,
    save_analysis,
    save_settings,
)
from cricket_ads.web_analysis import (
    MAX_UPLOAD_BYTES,
    MAX_VIDEO_DURATION_SEC,
    analyze_upload,
    rows_to_csv,
    validate_brand_names,
    validate_upload,
)

BRAND_CONFIG_PATH = Path(__file__).parent / "config" / "brands.json"


def _load_brand_defaults() -> tuple[list[str], list[str]]:
    with BRAND_CONFIG_PATH.open(encoding="utf-8") as file:
        config = json.load(file)
    return config["brands"], config.get("star_players", [])


def _show_latest_result(connection) -> None:
    result = load_latest_analysis(connection)
    if result is None:
        return

    st.subheader("Latest analysis")
    st.caption(
        f"{result['file_name']} · {result['duration_sec'] / 60:.1f} minutes · "
        f"completed {result['created_at']} (this session only)"
    )
    rows = result["rows"]
    detected_rows = [row for row in rows if row["brand"]]
    counts = Counter(row["brand"] for row in detected_rows)

    if counts:
        st.markdown("#### Detected brands")
        if st.session_state.get("notified_analysis_id") != result["id"]:
            for brand, count in counts.most_common():
                st.toast(f"{brand} detected · {count} candidate appearance(s)")
            st.session_state["notified_analysis_id"] = result["id"]
        st.success(" · ".join(f"**{brand}** ({count})" for brand, count in counts.most_common()))
    else:
        st.info("No configured brand text was detected in eligible candidate ad segments.")

    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No candidate ad segments met the configured 15–30 second duration.")

    st.download_button(
        "Download analysis CSV",
        data=rows_to_csv(rows),
        file_name="cricket_ad_analysis.csv",
        mime="text/csv",
        key=f"download-{result['id']}",
    )


def main() -> None:
    st.set_page_config(
        page_title="Cricket Ad Analyzer",
        page_icon="🏏",
        layout="wide",
    )
    st.title("🏏 Cricket Ad Analyzer")
    st.write(
        "Upload a short cricket broadcast video to find candidate ad breaks, "
        "recognize configured brand names, and download the results."
    )
    st.warning(
        "Use only video you are authorized to analyze. The upload is processed "
        "temporarily; the app does not save accounts, passwords, SMTP credentials, "
        "or video files. Analysis results and settings stay in this browser session "
        "and are lost when it ends."
    )

    connection = get_session_database(st.session_state)
    if error_message := st.session_state.pop("processing_error", None):
        st.error(error_message)
    defaults = _load_brand_defaults()
    saved_settings = load_settings(connection)
    brand_default = saved_settings.get("brands", defaults[0])
    player_default = saved_settings.get("star_players", defaults[1])
    sample_default = float(saved_settings.get("sample_interval_sec", 4.0))
    max_overs_default = int(saved_settings.get("max_overs", 20))

    with st.sidebar:
        st.header("Session settings")
        brands_text = st.text_area(
            "Brand names (comma-separated)",
            value=", ".join(brand_default),
            help="OCR matching uses these names; add brands relevant to the broadcast.",
        )
        players_text = st.text_area(
            "Star-player names (comma-separated)",
            value=", ".join(player_default),
        )
        sample_interval = st.slider(
            "OCR sampling interval (seconds)",
            min_value=1,
            max_value=15,
            value=min(15, max(1, round(sample_default))),
        )
        max_overs = st.selectbox(
            "Scheduled innings length",
            options=[20, 50],
            index=0 if max_overs_default == 20 else 1,
        )

    st.caption("Upload limit: 200 MB and 5 minutes. Use a short clip for testing.")
    uploaded_file = st.file_uploader(
        "Choose a cricket video",
        type=["mp4", "mov", "mkv", "avi"],
        key=f"video-upload-{st.session_state.get('upload_version', 0)}",
    )
    st.caption(
        f"Maximum file size: {MAX_UPLOAD_BYTES // (1024 * 1024)} MB · "
        f"Maximum duration: {MAX_VIDEO_DURATION_SEC // 60} minutes."
    )

    if st.button("Analyze video", type="primary", disabled=uploaded_file is None):
        brands = [item.strip() for item in brands_text.split(",") if item.strip()]
        players = [item.strip() for item in players_text.split(",") if item.strip()]
        try:
            validate_brand_names(brands, players)
        except ValueError as error:
            st.error(str(error))
        else:
            try:
                if uploaded_file is None:
                    raise ValueError("Choose a video file before analyzing.")
                validate_upload(uploaded_file.name, uploaded_file.size, 1)
            except ValueError as error:
                st.session_state["processing_error"] = str(error)
                st.session_state["upload_version"] = (
                    st.session_state.get("upload_version", 0) + 1
                )
                st.rerun()
            else:
                settings = {
                    "brands": brands,
                    "star_players": players,
                    "sample_interval_sec": sample_interval,
                    "max_overs": max_overs,
                }
                save_settings(connection, settings)
                video_bytes = uploaded_file.getvalue()
                try:
                    with st.spinner(
                        "Scanning frames with OCR. Processing may take a few minutes..."
                    ):
                        duration, rows = analyze_upload(
                            uploaded_file.name,
                            video_bytes,
                            brands,
                            players,
                            sample_interval_sec=float(sample_interval),
                            max_overs=int(max_overs),
                        )
                    save_analysis(connection, uploaded_file.name, duration, rows)
                    st.session_state["upload_version"] = (
                        st.session_state.get("upload_version", 0) + 1
                    )
                    st.rerun()
                except (FileNotFoundError, ValueError, RuntimeError) as error:
                    st.session_state["processing_error"] = str(error)
                    st.session_state["upload_version"] = (
                        st.session_state.get("upload_version", 0) + 1
                    )
                    st.rerun()
                finally:
                    del video_bytes

    _show_latest_result(connection)
    st.divider()
    st.caption(
        "Break detection and OCR are heuristic. Review findings before using them "
        "for commercial decisions."
    )
    if st.button("Clear this session's settings and results"):
        clear_session_database(st.session_state)
        st.session_state.pop("notified_analysis_id", None)
        st.session_state["upload_version"] = (
            st.session_state.get("upload_version", 0) + 1
        )
        st.rerun()


if __name__ == "__main__":
    main()
