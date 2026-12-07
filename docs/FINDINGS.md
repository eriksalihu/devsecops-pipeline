# Pipeline findings

This file records what the security pipeline reported on this repository and what was done about each finding. Every number below comes from a real GitHub Actions run.

## Run 1: the container scan blocked the build

Security workflow run #1, on commit `5dc0983` ("ci: add gitleaks, semgrep, pip-audit and trivy jobs"), 7 December 2026.

| Job | Result |
|---|---|
| gitleaks | Passed: no leaks found |
| Semgrep | Passed: 0 findings |
| pip-audit | Passed: no known vulnerabilities in `requirements.txt` |
| Trivy | **Failed**: 12 HIGH vulnerabilities with a fix available |

The Trivy gate (`--severity HIGH,CRITICAL --ignore-unfixed --exit-code 1`) found two groups of problems in the image built from `python:3.13-slim`:

**Debian 13.8 packages: 7 HIGH, 0 CRITICAL**

| Package | CVE | Installed | Fixed in |
|---|---|---|---|
| libssl3t64, openssl, openssl-provider-legacy | CVE-2026-107494 (OpenSSL DoS, QUIC frame queueing) | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 |
| libssl3t64, openssl, openssl-provider-legacy | CVE-2026-124709 (OpenSSL DoS, QUIC stream memory leak) | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 |
| libzstd1 | CVE-2026-124851 (zstd information disclosure) | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 |

**Python packages: 5 HIGH, 0 CRITICAL**

| Package | Vulnerability | Installed | Fixed in |
|---|---|---|---|
| msgpack | CVE-2026-114613, GHSA-6v7p-g79w-8964 | 1.1.2 | 1.2.3 |
| setuptools | CVE-2025-47273 (path traversal in PackageIndex) | 70.3.0 | 78.1.1 |
| urllib3 | CVE-2026-97687, CVE-2026-97689 | 2.7.0 | 2.8.0 |

None of these Python packages is in `requirements.txt`, and pip-audit, which only reads `requirements.txt`, did not see them. They were part of the packaging tools in the base image. This is the main lesson of the run: auditing your own dependency list is not enough, because the image also contains everything the base image brought with it.

### Fix

Commit `194d61f` changed the Dockerfile in two ways:

1. `apt-get upgrade` during the build, so the image gets the Debian security fixes that were published after the base image was built.
2. `pip uninstall -y pip setuptools wheel` after the app's dependencies are installed. The running app never installs packages, so the installers are only attack surface.

## Run 3: all checks pass

Security workflow run #3, on commit `194d61f`, 7 December 2026.

| Job | Result |
|---|---|
| gitleaks | 17 commits scanned, no leaks found |
| Semgrep | 188 rules (Python, Flask and secrets packs) on 14 files: 0 findings |
| pip-audit | No known vulnerabilities in `requirements.txt` |
| Trivy gate | 0 HIGH or CRITICAL vulnerabilities with a fix available |
| Trivy config | No HIGH or CRITICAL misconfigurations |

The informational Trivy report still lists 183 Debian package vulnerabilities of all severities. These have no fixed version in Debian yet, so there is nothing to upgrade to. They are reported on every run and the weekly scheduled scan, and the gate will fail as soon as a HIGH or CRITICAL one gets a fix. Every Python package the report lists in the image (Flask, gunicorn and their dependencies) shows 0 known vulnerabilities, and msgpack, setuptools and urllib3 are gone.

## Open items

- Dependabot opened a pull request to move the base image from `python:3.13-slim` to `python:3.15-slim`. It needs review: the CI matrix tests Python 3.11 to 3.13, so 3.15 should be added to the matrix before the image moves to it.
- A smaller base image (for example a distroless Python image) would remove most of the 183 unfixed Debian findings. Not done yet.
