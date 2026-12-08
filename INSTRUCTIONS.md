# Usage instructions

## Streamlit web app

Launch the web application from the project directory:

```bash
.venv/bin/python -m streamlit run streamlit_app.py
```

Upload an authorized MP4, MOV, MKV, or AVI file up to 200 MB and five minutes. Use the sidebar to adjust the brand/player list and sampling interval, then select **Analyze video**. Detected brand names appear as on-screen notifications and in the result table. Select **Download analysis CSV** to save the results.

Settings and result rows are isolated to the current session in an in-memory SQLite database. They disappear with the session. Uploaded video bytes are written to a temporary directory for OCR and removed when processing exits; no video file or credentials are persisted by the app. A failed scan also cleans its temporary files.

For Streamlit Cloud setup and optional consent-based IP audit requirements, see [STREAMLIT_DEPLOYMENT.md](STREAMLIT_DEPLOYMENT.md).

## 1. Install

Use Python 3.10 or later. From the project directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

EasyOCR downloads its pretrained weights on first use. This can take time and requires access to the model host. All source video processing runs locally.

## 2. Configure brands and players

Edit `config/brands.json`:

```json
{
  "brands": ["Example Brand", "Another Brand"],
  "star_players": ["PLAYER NAME"]
}
```

Use the language and spellings visible in your broadcast. OCR matching tolerates small recognition errors, but it does not identify logo-only appearances.

## 3. Analyze a recording

```bash
.venv/bin/python -m cricket_ads.cli analyze /path/to/authorized-match.mp4
```

Optional controls:

```bash
.venv/bin/python -m cricket_ads.cli analyze /path/to/match.mp4 \
  --match-id tournament-match-01 \
  --sample-interval 2 \
  --min-clip 15 \
  --max-clip 30 \
  --max-overs 20 \
  --output-dir analysis_output \
  --history analysis_output/historical_ads.csv
```

Use a stable, unique `--match-id` for each game. Reprocessing an existing ID replaces that match's rows in the history file rather than adding duplicates. `--gpu` can be used only when the installed PyTorch/EasyOCR environment supports GPU acceleration.

The scanner treats a sample as live when it recognizes a cricket scoreboard cue in the lower 30% of the frame. It groups consecutive non-live samples, divides sufficiently long groups into candidate clips, and associates configured brand text seen in each clip. Spot-check `analysis_output/clips/` and the CSV; the method is not a broadcast-aware ad-boundary detector.

## 4. Review the report and forecast

`analysis_report.txt` gives observed brand counts and timing. For next-match forecasts, the history file must contain at least three prior match IDs and two distinct brands. The model ranks brands conditional on an ad slot being present; it does not predict whether a slot will occur. Forecast scores are exploratory and not validated probabilities. The current match is added to history only after its forecast is generated.

The timing classes use the configured innings length: the first 30% is `initial_overs`, the next 45% is `middle_overs`, and the remainder is `death_overs`. Detected player text near the scoreboard can override the phase as `star_player_entry`. The report's slot index is an illustrative ranking only.

## 5. Email (optional)

Set SMTP credentials in environment variables, not in source files or JSON:

```bash
export SMTP_HOST="smtp.example.com"
export SMTP_PORT="465"
export SMTP_USERNAME="reports@example.com"
export SMTP_PASSWORD="provider-app-password"
export SMTP_SENDER="reports@example.com"
.venv/bin/python -m cricket_ads.cli analyze /path/to/match.mp4 \
  --email-to analyst@example.com
```

The email includes the report and attaches `match_ad_log.csv`. Email is never sent unless one or more `--email-to` arguments are supplied.

## Data handling and rights

Do not commit broadcast recordings, extracted clips, model weights, `.env` files, or credentials. The repository ignores common video and model files. Use only recordings you are authorized to analyze, and check the rights and license terms for the broadcast, detected trademarks, EasyOCR weights, and dependencies.
