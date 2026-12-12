param([switch]$Installer)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& .venv/Scripts/python.exe prepare.py --check
if ($LASTEXITCODE -ne 0) { throw 'Run prepare.py first' }
& .venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name VoiceCut --icon icon.ico --add-data "models;models" --add-binary "bin/ffmpeg.exe;bin" --add-binary "bin/ffprobe.exe;bin" --collect-binaries sherpa_onnx --exclude-module scipy --exclude-module torch --exclude-module matplotlib VoiceCut.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Copy-Item README.md,third-party dist/VoiceCut -Recurse -Force


if ($Installer) {
    $compiler = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (!$compiler) { $compiler = (Get-Command ISCC.exe -ErrorAction Stop).Source }
    & $compiler installer/VoiceCut.iss
    if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
}
