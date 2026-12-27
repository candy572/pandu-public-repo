# Security, fuzz and load testing

← [Documentation hub](../README.md) · [Project README](../../README.md)

Every tool runs from a **pinned Docker Hub image** defined in [`docker-compose.security.yml`](../../docker-compose.security.yml). Nothing is installed on the host. The same services run in CI.

```bash
./scripts/security-scan.sh            # Windows: .\scripts\security-scan.ps1      (all 10 tools)
./scripts/security-scan.sh static     # no running stack needed
./scripts/security-scan.sh dynamic    # needs `docker compose up -d --build --wait`
docker compose -f docker-compose.security.yml run --rm zap-api   # one tool
```

Reports go to `reports/` (git-ignored). `reports/<tool>.log` holds each tool's output; the ZAP HTML reports are `reports/zap/baseline.html` and `reports/zap/api-scan.html`.

⚠ The dynamic tools upload files and record decisions. Run them on a disposable stack, then reset it with `docker compose down -v`.

## Tools and what each one attacks

| Service | Image | Kind | Attacks / checks | Fails when |
|---|---|---|---|---|
| `gitleaks` | `zricethezav/gitleaks:v8.21.2` | Secrets | Every file in `Agent-Fleet/` (dependencies excluded via `.gitleaks.toml`) for keys, tokens, passwords. For the whole repo's history run `docker run --rm -v "$PWD/..:/repo:ro" zricethezav/gitleaks:v8.21.2 git /repo` | Any leak |
| `semgrep` | `semgrep/semgrep:1.99.0` | SAST | 275 rules: Python, React, OWASP Top 10, Dockerfile, GitHub Actions | Any finding |
| `hadolint` | `hadolint/hadolint:v2.12.0-alpine` | Lint | Dockerfile best practices | Any warning |
| `trivy-config` | `aquasec/trivy:0.58.1` | IaC | Dockerfiles, compose, workflow misconfiguration (root user, no healthcheck …) | Any failure |
| `trivy-fs` | same | SCA | Known CVEs in `requirements*.txt` and `package-lock.json`, plus secrets | HIGH/CRITICAL |
| `trivy-images` | same | Container | OS and library CVEs in `fleetwatch-api` and `fleetwatch-web` | HIGH/CRITICAL **with a fix available** |
| `schemathesis` | `schemathesis/schemathesis:4.36.5` | API fuzzing | Thousands of generated requests from the OpenAPI schema, including stateful sequences. Checks for 5xx, schema violations, undocumented status codes and content types | Any failure |
| `zap-baseline` | `zaproxy/zap-stable:2.17.1` | DAST passive | Spiders the UI: security headers, CSP, cookies, information leaks | Any FAIL rule |
| `zap-api` | same | DAST active | Attacks every API operation: SQL injection, XSS, path traversal, command injection, SSRF, XXE … | Any FAIL rule |
| `k6` | `grafana/k6:1.4.2` | Load | 50 concurrent reviewers for 30 s while an analyst re-imports every 3 s | errors ≥ 1%, read p95 ≥ 500 ms, import p95 ≥ 5 s |

Tests that live in the Python suite also cover security behaviour (`backend/tests/test_api_edge.py`): upload size limit (413), non-UTF-8 and missing files (422), CSV formula injection, LIKE wildcard escaping, NUL characters, request-id sanitising, security headers, and concurrent imports.

## Results (2026-12-26)

| Tool | Result |
|---|---|
| gitleaks | ✅ 0 leaks in `Agent-Fleet/` (its 8 commits of history were also clean before it moved into this repo) |
| semgrep | ✅ 0 findings (275 rules, 102 files), after fixing S1 and S2 |
| hadolint | ✅ clean |
| trivy-config | ✅ 0 failures, after S3 |
| trivy-fs | ✅ 0 HIGH/CRITICAL in pinned dependencies |
| trivy-images | ✅ 0 fixable HIGH/CRITICAL in either image, after S4 (the web image had 80) |
| schemathesis | ✅ 1,179 / 1,179 generated requests passed, after S5–S7 |
| zap-baseline | ✅ 0 FAIL, 65 rules passed. 3 WARN: cacheable hashed assets and "modern web app" (informational), and COOP missing. COOP is set at the TLS proxy on purpose, because browsers reject it over plain HTTP |
| zap-api | ✅ 0 FAIL, 114 active attack rules passed. WARN: `text/csv` on the export (intended) |
| k6 | ✅ 5,140 requests, **0 errors**, 100% checks; read p95 **421 ms**, import p95 **2.7 s** while 50 users browse; 165 req/s |

## Findings and fixes

| ID | Severity | Tool | Finding | Fix |
|---|---|---|---|---|
| S1 | High | semgrep | GitHub Actions referenced by **mutable tags** (`@v4`). A re-pointed tag runs attacker code in CI. This has happened to `trivy-action` | Pinned every action to a 40-character commit SHA. Trivy now runs from its pinned Docker image instead of the action |
| S2 | Low | semgrep | nginx forwarded the client's `Host` header to the API | Header no longer forwarded |
| S3 | High | trivy-config | Web container ran nginx **as root**, with no `HEALTHCHECK` | `nginx-unprivileged` base (uid 101, port 8080), `HEALTHCHECK` added |
| S4 | Critical | trivy-images | Web image on `nginx:1.27-alpine`: **3 CRITICAL + 77 HIGH** fixable CVEs (brotli, busybox, curl, c-ares …) | Base `nginx-unprivileged:1.29-alpine` + `apk upgrade`: 0 |
| S5 | High | schemathesis | **500 Internal Server Error**: `?page=9223372036854775808` overflowed PostgreSQL's bigint OFFSET | `page ≤ 10,000` (422 above) + regression test |
| S6 | High | schemathesis | **500**: a NUL character (`\x00`) in search, reviewer, note or agent id crashed PostgreSQL, and NUL in an uploaded CSV would have **crashed the import** (§9: "never crashes on a bad row") | API inputs reject NUL (422); CSV import drops NUL characters + regression tests |
| S7 | Low | schemathesis | OpenAPI contract incomplete: 400/404/413, string-detail 422, `text/csv` undocumented | All error responses documented with an `ErrorOut` schema |
| S8 | Medium | code review during ZAP triage | `X-Request-ID` copied **unchecked** from the client into logs and responses: log-field forging (`x status=200 path=/admin`) | Accepted only if `[A-Za-z0-9_-]{1,64}`; otherwise a new id is generated + test |
| S9 | Medium | ZAP | API reachable directly (port 8000) returned no security headers; missing `Permissions-Policy`, COEP, CSP | CSP, COEP, CORP, `Permissions-Policy` in nginx (one include file); HSTS and COOP at the TLS proxy, because browsers reject them over plain HTTP (the containerised E2E caught a COOP console error); the API adds `nosniff`, `X-Frame-Options`, `Cache-Control: no-store` itself |
| S10 | Medium | k6 | Read p95 **958 ms** under 50 users: one uvicorn process (GIL-bound) | 4 workers (`WEB_CONCURRENCY`); p95 415 ms. Auto-import now takes the lock before its emptiness check, so 4 workers starting together import once |

## Accepted risks

| Risk | Why accepted | Mitigation |
|---|---|---|
| **No authentication or authorisation** | Not in the spec's user stories; reviewer identity is a typed name (PO decision D8) | Deploy behind VPN, SSO or proxy basic auth ([deploy guide](../how-to/deploy.md)); the API port is not published in production |
| No rate limiting | Internal tool; imports are serialised by a lock | Add at the reverse proxy if exposed more widely |
| ~50 HIGH CVEs in Debian packages of `python:3.12-slim` | **No fix released** upstream (Trivy status "affected"); CI fails as soon as a fix exists | Rebuild the images regularly |
| ZAP warnings: "Storable and Cacheable Content", "Modern Web Application" | Informational: hashed static assets are meant to be cached; the app is an SPA | — |
| Schemathesis `positive_data_acceptance` skipped | Business rules (Keep note ≥ 10 characters, UTF-8 CSV) reject some schema-valid requests by design | Those rules are covered by `test_decision_validation` and the import tests |
