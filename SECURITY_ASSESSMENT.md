# NetPulse security assessment

This is a local learning exercise, not a production security audit.

| Area | Classification | Evidence and remaining work |
| --- | --- | --- |
| Authentication | Protected for the lab | Login verifies Argon2 hashes and issues 30-minute HS256 tokens with required subject, issued-at and expiry claims. Missing, invalid and expired tokens receive 401. Active users are looked up on every request. |
| Authorization | Protected for the lab | Viewers can read inventory, alerts, analytics and the simulated probe. Only admins can register devices or change status; viewers receive 403. Health, login and local docs remain public. |
| Validation | Protected for the lab; review ongoing | Pydantic checks device type, status, IPv4, trimmed bounded IDs/names and pagination. Login validation errors do not echo submitted credentials. Review constraints for deployment. |
| SQL queries | Already protected | Device lookups, users and analytics use SQLAlchemy expressions and bound values rather than constructing SQL from request strings. Continue using parameterized queries. |
| XSS | Already protected | Dashboard data is rendered as React text; no raw HTML rendering is used. Continue avoiding unsafe HTML; this is not a general security audit. |
| Error handling | Protected for the lab; review ongoing | Login and token failures use generic 401 responses; unexpected errors return a generic 500 and application logs omit the exception message. Review future routes and deployment server logs. |
| Secrets | Protected for the lab; review ongoing | A random local signing key is generated when absent and `.env` is ignored. Example values are placeholders. Keep credentials local, use HTTPS and a deployment secret manager; do not capture or commit secrets. |
| Logging | Requires review | Request bodies are not deliberately logged, and configured top-level sensitive keys are masked. Redaction does not cover nested fields, arbitrary key names, or other server logs. |
| CORS | Protected for the lab | Explicit localhost and 127.0.0.1 port 5173 origins, methods and headers are allowed. The Vite proxy forwards requests to port 8001. |
| Security headers | Protected for the lab | Responses include `nosniff`, frame denial and a strict-origin referrer policy. Review additional deployment headers such as CSP and HSTS with HTTPS. |

Automated tests use isolated SQLite databases. In this local workspace, both
demo logins and safe profiles were verified, as were missing-token 401 and
viewer-write 403 responses. Browser checks verified admin/viewer controls,
logout, refresh and mobile width. Device and alert records were unchanged.
These live checks depend on the local demo accounts and are not implied by
passing tests. The lab has no MFA, refresh tokens, token revocation, password
reset or production rate limiting. Local HTTP is not appropriate for deployment.
