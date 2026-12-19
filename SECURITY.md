# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| 1.0.x | ✅ |

## Reporting a Vulnerability

Please do not open a public issue for security vulnerabilities. Report them privately via [GitHub Security Advisories](https://github.com/akashpannala/X-CV/security/advisories/new) with:

- A description of the issue and its impact
- Steps to reproduce
- Affected endpoint, version, or configuration

You can expect an initial acknowledgement within 72 hours. Please allow reasonable time for a fix before public disclosure.

## Security Model and Operational Notes

- Never commit `backend/.env` or `deploy/.env`. They contain the Supabase service-role key, JWT secret, and Grafana Cloud credentials.
- The Supabase service-role key bypasses row-level security and must remain server-side only.
- Set a strong, random `JWT_SECRET` (32+ characters) in production and rotate it if exposed.
- Restrict SSH (port 22) to trusted IPs; expose only ports 80 and 443 publicly. Do not expose port 8000.
- `/metrics` is blocked at Caddy in the production deployment.
- If a credential is accidentally committed, remove it from history and rotate it immediately in Supabase, your JWT secret, and Grafana Cloud.
