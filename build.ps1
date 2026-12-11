$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python -m PyInstaller --noconfirm --clean --onefile --windowed `
        --name AntigravityRu --version-file version_info.txt `
        --add-data 'ru.json;.' --add-data 'overrides.json;.' `
        --add-data 'renderer.js;.' --add-data 'native.js;.' gui.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
    $digest = (Get-FileHash -LiteralPath 'dist/AntigravityRu.exe' -Algorithm SHA256).Hash.ToLowerInvariant()
    "$digest  AntigravityRu.exe" | Set-Content -Encoding ascii 'dist/SHA256SUMS.txt'
} finally {
    Pop-Location
}
