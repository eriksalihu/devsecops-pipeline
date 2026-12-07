# devsecops-pipeline

A small Flask API with a GitHub Actions pipeline that checks every push and pull request for leaked secrets, insecure code, vulnerable dependencies and container problems before anything is merged.

![CI](https://github.com/eriksalihu/devsecops-pipeline/actions/workflows/ci.yml/badge.svg)
![Security](https://github.com/eriksalihu/devsecops-pipeline/actions/workflows/security.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

## Overview

Most security problems that reach production were visible in the code earlier: a key pasted into a config file, a string-built SQL query, a library with a known CVE, a container that runs as root. This repository shows how to catch those automatically. The application is deliberately small (a notes API with a SQLite database) so that the pipeline is the focus. The application itself is written defensively, and its tests prove the defences work.

## Features

**Pipeline**

- ✅ Secret scanning of the full git history with gitleaks
- ✅ Static analysis (SAST) with Semgrep, using the Python, Flask and secrets rule packs
- ✅ Python security linting with Bandit
- ✅ Dependency audit of the pinned requirements with pip-audit
- ✅ Container image scan (vulnerabilities, secrets, misconfigurations) and Dockerfile scan with Trivy
- ✅ Lint and format checks with Ruff, tests with pytest on Python 3.11 to 3.15
- ✅ Weekly scheduled scan, so new CVEs are found even when the code does not change
- ✅ Supply-chain hardening: actions pinned to commit SHAs, scanner binaries checked against SHA-256 checksums, read-only workflow token, no persisted git credentials
- ✅ Dependabot updates for pip packages, the Docker base image and the pinned actions
- ✅ CodeQL code scanning (GitHub default setup), secret scanning with push protection, private vulnerability reporting
- ☐ Upload results as SARIF so findings appear in the Security tab
- ☐ Sign the container image with cosign and generate an SBOM

**Application**

- ✅ Parameterised SQL queries only
- ✅ API key for write requests, compared in constant time; an unset key refuses all writes
- ✅ Input validation with length limits, and a 16 KB request size limit
- ✅ Security headers on every response (CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Cache-Control)
- ✅ JSON error responses without stack traces
- ✅ Container runs as a non-root user with a health check
- ☐ Rate limiting on write requests
- ☐ Per-user accounts instead of one shared API key

## Architecture

```mermaid
flowchart LR
    dev[Push or pull request] --> ci[CI workflow]
    dev --> sec[Security workflow]
    cron[Weekly schedule] --> sec
    ci --> ruff[Ruff lint and format]
    ci --> pytest[pytest on 3.11 to 3.15]
    ci --> bandit[Bandit]
    sec --> gitleaks[gitleaks: git history]
    sec --> semgrep[Semgrep: source code]
    sec --> pipaudit[pip-audit: requirements.txt]
    sec --> build[docker build] --> trivy[Trivy: image and Dockerfile]
    ruff & pytest & bandit & gitleaks & semgrep & pipaudit & trivy --> gate{All passed?}
    gate -- yes --> merge[Safe to merge]
    gate -- no --> block[Check fails, fix before merging]
```

## Quick start

Requires Python 3.11 or newer.

```bash
git clone https://github.com/eriksalihu/devsecops-pipeline.git
cd devsecops-pipeline
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

export NOTES_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
flask --app app run
```

Or with Docker:

```bash
docker build -t notes-api .
docker run --rm -p 8000:8000 -e NOTES_API_KEY=change-me notes-api
```

## Usage

```bash
curl http://127.0.0.1:5000/health
curl -X POST http://127.0.0.1:5000/api/notes \
  -H "X-API-Key: $NOTES_API_KEY" -H "Content-Type: application/json" \
  -d '{"title": "First note", "body": "hello"}'
curl http://127.0.0.1:5000/api/notes
```

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | none | Health check |
| GET | `/api/notes` | none | List notes |
| GET | `/api/notes/<id>` | none | Get one note |
| POST | `/api/notes` | `X-API-Key` | Create a note (`title` up to 120 characters, `body` up to 4000) |
| DELETE | `/api/notes/<id>` | `X-API-Key` | Delete a note |

Run the same checks as the pipeline locally:

```bash
ruff check . && ruff format --check .
pytest -v
bandit -c pyproject.toml -r app
pip-audit -r requirements.txt
```

## Example output

From Security workflow run #3 on this repository (7 December 2026):

```text
gitleaks   17 commits scanned. no leaks found
semgrep    Ran 188 rules on 14 files: 0 findings.
pip-audit  No known vulnerabilities found
trivy      notes-api (debian 13.8): 183 vulnerabilities reported, 0 HIGH/CRITICAL with a fix available
```

A test pull request that replaced a parameterised query with an f-string ([#2](https://github.com/eriksalihu/devsecops-pipeline/pull/2), closed without merging) was blocked by Ruff's `S608` rule.

Run #1 was blocked: Trivy found 12 HIGH vulnerabilities with fixes available, in Debian's OpenSSL and zstd packages and in Python packaging tools that came with the base image. How they were fixed is in [docs/FINDINGS.md](docs/FINDINGS.md).

## How it works

Two workflows run on every push to `main` and every pull request:

- **CI** (`.github/workflows/ci.yml`) checks code quality and correctness: Ruff, the pytest suite on five Python versions, and Bandit. Every check runs even if an earlier one fails, so one push shows all problems at once.
- **Security** (`.github/workflows/security.yml`) runs four independent jobs, so one failure does not hide another:
  - **gitleaks** scans every commit, not only the latest files, because a secret that was committed and then deleted is still in the history.
  - **Semgrep** looks for insecure patterns in the source, such as `debug=True`, hard-coded credentials or SQL built from strings. Its community rules have gaps: it missed the f-string query in the break-it test, which Ruff caught.
  - **pip-audit** compares the pinned versions in `requirements.txt` with known vulnerabilities.
  - **Trivy** builds the image, reports every finding, then fails only on HIGH or CRITICAL vulnerabilities that have a fix available, and on serious Dockerfile misconfigurations. Unfixed base-image CVEs are reported but do not block, because there is nothing to upgrade to yet.

The security workflow also runs every Monday, because a dependency that was safe last week can get a CVE this week.

The pipeline protects itself too. In March 2026 attackers force-pushed malicious code to most version tags of a popular scanner's GitHub Action, so workflows that referenced those tags during the attack ran the attacker's code. Here, the actions are pinned to full commit SHAs, which cannot be moved, and the gitleaks and Trivy binaries are downloaded from their official releases and checked against SHA-256 checksums before they run.

The results of the first pipeline runs are in [docs/FINDINGS.md](docs/FINDINGS.md).

## OWASP mapping

| Control | OWASP Top 10 (2025) |
|---|---|
| API key on write requests, refused when unset | A01 Broken Access Control, A07 Authentication Failures |
| Security headers, non-root container, Trivy config scan | A02 Security Misconfiguration |
| pip-audit, Trivy image scan, Dependabot, SHA-pinned actions, checksum-verified scanners | A03 Software Supply Chain Failures |
| Parameterised queries, input validation | A05 Injection |
| gitleaks on the full history, checksum verification | A08 Software or Data Integrity Failures |
| Logging of create and delete events | A09 Security Logging and Alerting Failures |
| JSON errors without stack traces, request size limit | A10 Mishandling of Exceptional Conditions |

## Limitations

- One shared API key, no user accounts and no rate limiting. It is a pipeline demo, not a production API.
- Scanners find known patterns and known CVEs. A clean run does not prove the code is secure.
- Semgrep downloads its rule packs from the Semgrep registry at run time, so those rules can change between runs.

## License

MIT
