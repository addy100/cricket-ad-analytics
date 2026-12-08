# Cricket Broadcast Ad Analytics

An offline-first Python tool that samples a locally supplied cricket broadcast recording, uses EasyOCR to identify configured brand text and scoreboard context, saves 15–30 second candidate clips, summarizes brand appearances, and optionally emails a CSV report. It also provides an exploratory scikit-learn forecast when enough prior match logs exist.

The project does not include match footage or upload video. The OCR and break-detection method is heuristic: it uses the absence of scoreboard text in the lower part of sampled frames to estimate commercial breaks. Review the saved clips and CSV before relying on counts.

## Quick start

Requirements: Python 3.9+ and an authorized local video recording.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m cricket_ads.cli analyze /path/to/match.mp4
```

By default, the tool checks `config/brands.json`, samples every four seconds, assumes a 20-over innings, and writes clips plus a report under `analysis_output/`.

## Outputs

- `analysis_output/clips/`: candidate video snippets, each 15–30 seconds long.
- `analysis_output/ad_segments.csv`: one row per candidate clip, including brands detected.
- `analysis_output/match_ad_log.csv`: one row per brand per clip, with OCR confidence and match phase.
- `analysis_output/analysis_report.txt`: frequency, timing, illustrative slot index, and forecast.
- `analysis_output/historical_ads.csv`: accumulated match-level brand observations used by future forecasts.

Run `python -m cricket_ads.cli analyze --help` for sampling, clip length, match ID, history, and optional GPU options.

## Email

Email is disabled unless `--email-to` is supplied. Configure `SMTP_HOST`, `SMTP_PORT` (optional; defaults to 465), `SMTP_USERNAME`, `SMTP_PASSWORD`, and optionally `SMTP_SENDER` in the process environment. Never put credentials in the repository. Example:

```bash
export SMTP_HOST="smtp.example.com"
export SMTP_PORT="465"
export SMTP_USERNAME="reports@example.com"
export SMTP_PASSWORD="use-a-provider-app-password"
.venv/bin/python -m cricket_ads.cli analyze /path/to/match.mp4 \
  --email-to analyst@example.com --email-to sales@example.com
```

## Important limitations

- OCR detects text, not logos that have no readable lettering. Configure `config/brands.json` for the competition and language being analyzed.
- Breaks are approximated from sampled scoreboard visibility. Overlays, replays, score bugs, or a changing broadcast layout can cause false detections. The 15–30 second clips are candidate review units, not guaranteed exact commercial boundaries.
- Frame samples may miss short ads. Decreasing `--sample-interval` can improve recall but increases runtime and OCR workload.
- Phase labels assume an innings length configured by `--max-overs`; star-player context is inferred only from OCR text in the lower scoreboard area.
- The forecast is a preliminary Random Forest trained on detected historical brand slots. It ranks brands conditional on an ad slot being present; it does not predict whether a slot will occur. It requires three prior matches and two brands, does not have calibrated probabilities or demonstrated out-of-sample accuracy, and must not be treated as a buying recommendation.
- The slot opportunity index is a configurable heuristic, not an actual option price, audience measurement, or financial valuation.
- EasyOCR may download pretrained model weights on first use. Check its license and the license of every dependency/model before commercial use.
- Only process recordings you are authorized to analyze. Broadcast rights remain with their owners; this repository's license does not grant rights to any video, marks, OCR model, or generated clips.

## License

The project code is provided under the MIT License. See [LICENSE](LICENSE).
