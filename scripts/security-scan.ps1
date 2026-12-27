# Run every security, fuzz and load tool from docker-compose.security.yml and report
# PASS/FAIL per tool. Usage: .\scripts\security-scan.ps1 [static|dynamic|all]   (default: all)
# "dynamic" needs the stack running: docker compose up -d --build --wait
param([ValidateSet("static", "dynamic", "all")] [string]$Mode = "all")
Set-Location (Join-Path $PSScriptRoot "..")
$static = "gitleaks", "semgrep", "hadolint", "trivy-config", "trivy-fs", "trivy-images"
$dynamic = "schemathesis", "zap-baseline", "zap-api", "k6"
$tools = switch ($Mode) { "static" { $static } "dynamic" { $dynamic } default { $static + $dynamic } }
New-Item -ItemType Directory -Force reports\zap, reports\schemathesis | Out-Null
$failed = @()
foreach ($tool in $tools) {
    Write-Host "=== $tool"
    # cmd /c keeps docker's stderr out of PowerShell's error stream (PowerShell 5.1 quirk).
    cmd /c "docker compose -f docker-compose.security.yml run --rm $tool > reports\$tool.log 2>&1"
    if ($LASTEXITCODE -eq 0) { Write-Host "PASS $tool" -ForegroundColor Green }
    else { Write-Host "FAIL $tool  (see reports\$tool.log)" -ForegroundColor Red; $failed += $tool }
}
Write-Host "Reports: reports\  (ZAP HTML: reports\zap\*.html)"
if ($failed.Count -eq 0) { Write-Host "ALL PASSED" -ForegroundColor Green; exit 0 }
Write-Host "FAILED: $($failed -join ', ')" -ForegroundColor Red; exit 1
