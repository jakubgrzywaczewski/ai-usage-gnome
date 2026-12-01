param(
    [string]$Python
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not $IsWindows) {
    throw "The Windows executable must be built on Windows."
}

if (-not $Python) {
    $Python = Join-Path $repoRoot ".venv\Scripts\python.exe"
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python environment not found at $Python. Create .venv and install .[build] first."
}

$entryPoint = Join-Path $repoRoot "ai_usage\main.py"
$distPath = Join-Path $repoRoot "dist"
$workPath = Join-Path $repoRoot "build\pyinstaller"
$specPath = Join-Path $repoRoot "build"

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name "AIUsage" `
    --paths $repoRoot `
    --collect-data "ai_usage" `
    --hidden-import "keyring.backends.Windows" `
    --copy-metadata "keyring" `
    --distpath $distPath `
    --workpath $workPath `
    --specpath $specPath `
    $entryPoint

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

Write-Output "Built $(Join-Path $distPath 'AIUsage\AIUsage.exe')"
