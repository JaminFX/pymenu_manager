param([string]$Python = "$PSScriptRoot\environments\python31411\python.exe", [switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (!(Test-Path -LiteralPath $Python)) { throw 'Supply Python 3.14.11 with -Python <path>.' }
& $Python -c 'import sys; assert sys.version_info[:3] == (3, 14, 11), "Use reviewed Python 3.14.11"'
if ($LASTEXITCODE) { throw 'Python version check failed' }
$appVersion = (& $Python -c 'import sys; sys.path.insert(0,"dev/tools"); from project_paths import VERSION; print(VERSION)').Trim()
$appName = "PyMenuManager-v$appVersion"
$releaseEnvironment = "dev\environments\release31411"
if (!(Test-Path -LiteralPath "$releaseEnvironment\Scripts\python.exe")) {
    & $Python -m venv $releaseEnvironment
    if ($LASTEXITCODE) { throw 'venv failed' }
}
$buildPython = Join-Path $projectRoot "$releaseEnvironment\Scripts\python.exe"
& $buildPython -m pip install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r dev/requirements-build.lock
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $buildPython dev/run_tests.py
if ($LASTEXITCODE) { throw 'Security tests failed' }
& $buildPython dev/tools/verify_release_assets.py
if ($LASTEXITCODE) { throw 'Application asset verification failed' }
$icon = Join-Path $projectRoot 'src\logo.ico'
$assets = Join-Path $projectRoot 'src\assets'
$splash = Join-Path $assets 'startup.png'
# Build only the installed runtime; no self-extracting application EXE.
& $buildPython dev/tools/build_exe.py --noconfirm --clean --onedir --windowed --noupx --name $appName --icon $icon --splash $splash --add-data "$assets;assets" --distpath dev/build/packages --workpath dev/build/portable --specpath dev/build/portable src/launch.py
if ($LASTEXITCODE) { throw 'Portable directory build failed' }
& $buildPython dev/tools/verify_release_assets.py --assets "dev/build/packages/$appName/_internal/assets"
if ($LASTEXITCODE) { throw 'Packaged application assets are incomplete' }
$portableExe = Join-Path $projectRoot "dev\build\packages\$appName\$appName.exe"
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
