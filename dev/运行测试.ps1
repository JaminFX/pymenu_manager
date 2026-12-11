$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'environments\release\Scripts\python.exe') (Join-Path $PSScriptRoot 'run_tests.py')
if ($LASTEXITCODE) { throw 'Regression tests failed' }
