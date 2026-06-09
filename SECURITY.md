# Security Policy

## Reporting a vulnerability

If you discover a security vulnerability in BenchBuddy, please report it
**privately** rather than opening a public issue. Use GitHub's
[private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
on this repository, or open a minimal issue asking a maintainer to contact you.

Please include steps to reproduce and the affected version/commit. We aim to
acknowledge reports within a few days.

## Secrets

This repository contains **no production secrets**. All credentials
(database password, `SECRET_KEY`, API keys, bot tokens) are supplied at runtime
through environment variables — see `.env.example`. Never commit a real `.env`
file; `.gitignore` excludes them.

When deploying:

- Generate a strong, unique `SECRET_KEY` (e.g.
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- Set `COOKIE_SECURE=true` behind HTTPS.
- Create the first admin via the `BOOTSTRAP_ADMIN_*` variables, then change the
  password after first login.
