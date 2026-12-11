param([string]$Python = "$PSScriptRoot\environments\python\python.exe", [switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (!(Test-Path -LiteralPath $Python)) { throw 'Supply Python 3.14.10 with -Python <path>.' }
& $Python -c 'import sys; assert sys.version_info[:3] == (3, 14, 10), "Use reviewed Python 3.14.10"'
if ($LASTEXITCODE) { throw 'Python version check failed' }
if (!(Test-Path -LiteralPath 'dev\environments\release\Scripts\python.exe')) {
    & $Python -m venv dev\environments\release
    if ($LASTEXITCODE) { throw 'venv failed' }
}
$buildPython = Join-Path $projectRoot 'dev\environments\release\Scripts\python.exe'
& $buildPython -m pip install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r dev/requirements-build.lock
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $buildPython dev/run_tests.py
if ($LASTEXITCODE) { throw 'Security tests failed' }
$icon = Join-Path $projectRoot 'src\logo.ico'
$assets = Join-Path $projectRoot 'src\assets'
$splash = Join-Path $assets 'startup.png'
# Build only the installed runtime; no self-extracting application EXE.
& $buildPython dev/tools/build_exe.py --noconfirm --clean --onedir --windowed --noupx --name PyMenuManager-v4.4.0 --icon $icon --splash $splash --add-data "$assets;assets" --distpath dev/build/packages --workpath dev/build/portable --specpath dev/build/portable src/launch.py
if ($LASTEXITCODE) { throw 'Portable directory build failed' }
$portableExe = Join-Path $projectRoot 'dev\build\packages\PyMenuManager-v4.4.0\PyMenuManager-v4.4.0.exe'
$portableProcess = Start-Process -FilePath $portableExe -ArgumentList '--smoke-test' -WindowStyle Hidden -PassThru
if (!$portableProcess.WaitForExit(30000)) {
    Stop-Process -Id $portableProcess.Id -Force
    throw 'Portable GUI smoke test timed out'
}
if ($portableProcess.ExitCode -ne 0) { throw "Portable GUI smoke test failed: $($portableProcess.ExitCode)" }
Write-Output "Built and smoke-tested portable directory: $portableExe"
if ($ValidateOnly) {
    Write-Output 'Layout validation complete; current dist and release files were preserved.'
    return
}
& $buildPython dev/tools/package_release.py
if ($LASTEXITCODE) { throw 'Release packaging failed' }
& $buildPython dev/tools/build_installer.py
if ($LASTEXITCODE) { throw 'Installer compilation failed' }
