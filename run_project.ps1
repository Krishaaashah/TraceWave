[CmdletBinding()]
param(
    [string]$DatasetPath = 'C:\Users\krisha\Desktop\incedo-project\dataset\data_by_date',
    [string]$LibraryPath = '',
    [switch]$WithAI
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$resolvedLibrary = if ($LibraryPath) {
    (Resolve-Path -LiteralPath $LibraryPath).Path
} else {
    Join-Path $root 'c-call-analysis\build-ucrt64\libcall_analysis.dll'
}
$resolvedDataset = (Resolve-Path -LiteralPath $DatasetPath).Path
if (-not (Test-Path -LiteralPath $resolvedLibrary -PathType Leaf)) {
    throw "C library DLL not found: $resolvedLibrary. Build c-call-analysis first or pass -LibraryPath."
}
$summary = Join-Path $root 'outputs\cadence-c-summary.json'
$dailyCsv = Join-Path $root 'outputs\cadence-daily-metrics.csv'
$analyticsReport = Join-Path $root 'outputs\cadence-analytics-report.md'
$securityReport = Join-Path $root 'outputs\devsecops-findings.json'

Push-Location $root
try {
    & python '.\c-call-analysis\python\cadence_to_c_summary.py' --dataset $resolvedDataset --library $resolvedLibrary --output $summary
    if ($LASTEXITCODE -ne 0) { throw 'C library dataset analysis failed.' }

    & python '.\c-call-analysis\python\generate_network_report.py' --dataset $resolvedDataset --summary $summary --report $analyticsReport --daily-csv $dailyCsv
    if ($LASTEXITCODE -ne 0) { throw 'Deterministic analytics report generation failed.' }

    if ($WithAI) {
        & python '-m' 'ai_tools.cadence_ai_report' --summary $summary --daily-csv $dailyCsv --output (Join-Path $root 'outputs\cadence-gemini-report.md') --json-output (Join-Path $root 'outputs\cadence-gemini-analysis.json')
        if ($LASTEXITCODE -ne 0) { throw 'Gemini analytics narration failed.' }
        & python '.\devsecops-agent\agent.py' --repo $root --ai-triage --output $securityReport
    } else {
        & python '.\devsecops-agent\agent.py' --repo $root --output $securityReport
    }
    if ($LASTEXITCODE -ne 0) { throw 'DevSecOps review failed.' }
} finally {
    Pop-Location
}

Write-Output 'Project pipeline completed.'
