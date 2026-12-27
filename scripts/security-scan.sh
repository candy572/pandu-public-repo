#!/usr/bin/env sh
# Run every security, fuzz and load tool from docker-compose.security.yml and report
# PASS/FAIL per tool. Usage: ./scripts/security-scan.sh [static|dynamic|all]   (default: all)
# "dynamic" needs the stack running: docker compose up -d --build --wait
cd "$(dirname "$0")/.."
mode="${1:-all}"
static="gitleaks semgrep hadolint trivy-config trivy-fs trivy-images"
dynamic="schemathesis zap-baseline zap-api k6"
case "$mode" in static) tools="$static" ;; dynamic) tools="$dynamic" ;; *) tools="$static $dynamic" ;; esac
mkdir -p reports/zap reports/schemathesis
failed=""
for tool in $tools; do
  echo "=== $tool"
  if docker compose -f docker-compose.security.yml run --rm "$tool" > "reports/$tool.log" 2>&1; then
    echo "PASS $tool"
  else
    echo "FAIL $tool  (see reports/$tool.log)"; failed="$failed $tool"
  fi
done
echo "Reports: reports/  (ZAP HTML: reports/zap/*.html)"
[ -z "$failed" ] && echo "ALL PASSED" || { echo "FAILED:$failed"; exit 1; }
