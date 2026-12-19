# Contributing to X-CV

X-CV is released as a complete v1.0.0 reference project. Bug reports and focused improvement proposals are welcome.

## Development Setup

```bash
git clone https://github.com/akashpannala/X-CV.git
cd X-CV
cp .env.example backend/.env   # fill in Supabase/JWT values
./run.sh                       # or runx.sh on Windows
```

Run the test suite before proposing changes:

```bash
./venv/bin/python -m pytest backend/test -q
```

## Guidelines

- Keep pull requests small and focused on a single concern.
- Preserve the single-worker constraint: camera stream state is held in memory.
- Never commit `.env` files, secrets, or new credentials.
- Add or update tests for backend behavior changes.
- Follow existing code style: Python formatting as used in `backend/`, vanilla JS with `const`/`let` and existing helper patterns in `frontend/js/`.
- Update `CHANGELOG.md` for user-visible changes.

## Reporting Issues

Use [GitHub Issues](https://github.com/akashpannala/X-CV/issues) for bugs and feature requests. For security vulnerabilities, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
