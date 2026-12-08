# Streamlit deployment, data handling, and optional IP audit

## Application deployment

The Streamlit entry point is `streamlit_app.py`. Push the repository to GitHub, then select:

- Repository: `addy100/cricket-ad-analytics`
- Branch: `main`
- App file: `streamlit_app.py`

The current app URL supplied by the project owner is [cricket-ad-analyticsgit-akezegznf97eggsn6eccca.streamlit.app](https://cricket-ad-analyticsgit-akezegznf97eggsn6eccca.streamlit.app/). An unauthenticated request during setup was redirected to Streamlit login. To make the app available to arbitrary visitors, review and enable public app sharing in Streamlit Community Cloud; this repository cannot change that dashboard setting.

`.streamlit/config.toml` sets the upload/message ceiling to 200 MB. The application additionally checks video duration and rejects recordings longer than five minutes. Host resource limits, codecs, CPU, and OCR model downloads can require smaller test files.

## Application data lifetime

- There are no user accounts and no passwords or SMTP credentials are collected.
- Each Streamlit session receives its own in-memory SQLite database for current settings and result rows. It is not a durable or shared user database.
- The uploaded video is written under a temporary directory. The directory is removed after scanning whether processing succeeds or fails. The upload widget is reset after processing.
- The input video is not stored in the repository, a persistent volume, or the result database. No Streamlit cache is used for media.
- A CSV is generated from the session's results for the user to download. The user controls that downloaded copy.
- Streamlit Cloud may retain operational or access logs under its own policies. This app does not extract visitor IPs from request headers.

## Optional consent-based IP audit

The app cannot reliably identify client IP addresses from Streamlit's supported app API. Direct requests to the `*.streamlit.app` URL bypass a separate proxy. IP auditing is therefore disabled unless an owner configures a trusted external reverse proxy in front of the app, a custom domain, and a durable audit database.

`cricket_ads.proxy_audit.ProxyAuditStore` is a storage helper for that external proxy integration. A trusted proxy adapter may call `record(client_ip, consented=True)` only after the visitor has actively opted in. It validates the address, stores a keyed HMAC-SHA256 fingerprint rather than the raw IP, and assigns an expiry five days after the record. It rejects audit keys shorter than 32 bytes. `purge_expired()` removes expired rows; the external host must schedule it at least daily (or provide database TTL) so expiry is enforced even during quiet periods.

Deployment requirements before enabling the audit:

1. Obtain and configure a custom domain, TLS, and an external proxy that supports Streamlit's WebSocket and streaming traffic.
2. Put a clear privacy notice and affirmative opt-in at the proxy before sending an audit event. Non-consenting requests must not be sent to `record`.
3. Pass the visitor address only from the proxy provider's trusted request context. Never trust a client-supplied `X-Forwarded-For`, `Forwarded`, or similar header.
4. Keep the HMAC key in the proxy host's secret manager, not in GitHub or app source. Use a durable, access-restricted audit database with encrypted storage and schedule `purge_expired()` daily.
5. Link the app only through the proxy domain. Direct access to the Streamlit URL will not be audited and must not be described as IP-audited.

The keyed fingerprint is pseudonymous personal data: it can correlate repeated visits while the secret remains available. The project includes no proxy provider deployment, secret, domain, or audit database credentials. Do not enable collection until the proxy integration, user notice, retention job, and applicable privacy requirements are reviewed.
