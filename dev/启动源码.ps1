$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'environments\python\python.exe') (Join-Path $projectRoot 'src\launch.py')
