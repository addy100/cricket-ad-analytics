# Cricket Broadcast Ad Analytics

An offline-first Python tool and Streamlit web app that samples a cricket broadcast recording, uses EasyOCR to identify configured brand text and scoreboard context, summarizes candidate ad appearances, and provides a downloadable CSV. The command-line tool can also save 15–30 second candidate clips, create an exploratory forecast from prior match logs, and optionally email a report.

The web app stores only session settings and analysis results in a per-session in-memory SQLite database. It does not create accounts or save passwords, SMTP credentials, uploaded videos, or media settings between sessions. The input file is written to a temporary directory for scanning, deleted after processing (including failures), and the upload widget is reset. Results remain available in the active app session and can be downloaded as a CSV.

The OCR and break-detection method is heuristic: it uses the absence of scoreboard text in the lower part of sampled frames to estimate commercial breaks. Review findings before relying on counts.

## Run the web app locally

Requirements: Python 3.9+.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run streamlit_app.py
```

The app allows a maximum upload of 200 MB and five minutes. These ceilings can still be constrained by the Streamlit host's resource limits. OCR weights are downloaded on first use; the app needs outbound network access for that initial setup.

## Streamlit Community Cloud

The existing deployment URL supplied for this project is [Cricket Ad Analyzer](https://cricket-ad-analyticsgit-akezegznf97eggsn6eccca.streamlit.app/). The app source entry point is `streamlit_app.py`; dependencies are in `requirements.txt`; upload limits are in `.streamlit/config.toml`.

To publish or update from GitHub:

1. In Streamlit Community Cloud, connect `addy100/cricket-ad-analytics` and select the `main` branch.
2. Set the app file path to `streamlit_app.py`, then deploy. Pushes to the selected branch trigger rebuilds when connected.
3. If the app should be usable by anyone, set its sharing/access control to public in the Streamlit Cloud app settings. The URL check during this change redirected unauthenticated visitors to Streamlit login, so public sharing still needs to be verified in the hosting dashboard.
4. Test with an authorized, short video within both limits. Streamlit Cloud CPU/memory constraints and first-run OCR model downloads may make processing slower than local runs.

The repository is ready for Streamlit Cloud, but it does not contain Cloud account credentials and this code change does not alter hosting-dashboard access settings.

## Outputs

- The web app shows detected brand names as notifications and on-screen results; its CSV download contains one row per brand per candidate slot and OCR confidence.
- The CLI writes clips and reports under `analysis_output/`, and maintains its separate CLI history CSV there.

Run `python -m cricket_ads.cli analyze --help` for sampling, clip length, match ID, history, and optional GPU options.

See [Streamlit deployment and privacy notes](STREAMLIT_DEPLOYMENT.md) for user-data boundaries, upload cleanup, and the optional external IP-audit proxy.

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
- The web app only keeps its settings/results in an in-memory database for the active Streamlit session; it does not provide durable user accounts or cross-session storage.
- The optional IP audit is disabled by default and cannot be performed by the Streamlit app itself. It needs a separately configured, consent-aware trusted proxy and custom domain. Only keyed IP hashes are stored, and the configured retention is five days.
- Phase labels assume an innings length configured by `--max-overs`; star-player context is inferred only from OCR text in the lower scoreboard area.
- The forecast is a preliminary Random Forest trained on detected historical brand slots. It ranks brands conditional on an ad slot being present; it does not predict whether a slot will occur. It requires three prior matches and two brands, does not have calibrated probabilities or demonstrated out-of-sample accuracy, and must not be treated as a buying recommendation.
- The slot opportunity index is a configurable heuristic, not an actual option price, audience measurement, or financial valuation.
- EasyOCR may download pretrained model weights on first use. Check its license and the license of every dependency/model before commercial use.
- Only process recordings you are authorized to analyze. Broadcast rights remain with their owners; this repository's license does not grant rights to any video, marks, OCR model, or generated clips.

## License

The project code is provided under the MIT License. See [LICENSE](LICENSE).
