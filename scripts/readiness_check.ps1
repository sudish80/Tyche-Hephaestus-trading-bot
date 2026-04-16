$ErrorActionPreference = "Stop"

Set-Location "$PSScriptRoot\.."
$python = "c:/Users/deuja/Desktop/Real/codefile/codefile/.venv/Scripts/python.exe"

$env:BROKER = "paper"
$env:SKIP_DB_INIT = "1"
$env:JWT_SECRET = "test-secret-with-sufficient-length-123456"

Write-Output "[1/3] Compiling critical backend modules"
& $python -m py_compile backend/main.py backend/unified_broker.py backend/paper_broker.py automation.py
if ($LASTEXITCODE -ne 0) { throw "py_compile failed" }

Write-Output "[2/3] Running backend paper-mode tests"
& $python -m pytest backend/tests/test_main.py -q
if ($LASTEXITCODE -ne 0) { throw "pytest failed" }

Write-Output "[3/3] Readiness endpoint smoke check"
$code = @"
import os
from fastapi.testclient import TestClient
os.environ.setdefault('BROKER', 'paper')
os.environ.setdefault('SKIP_DB_INIT', '1')
os.environ.setdefault('JWT_SECRET', 'test-secret-with-sufficient-length-123456')
from backend.main import app
client = TestClient(app)
resp = client.get('/health/readiness')
print('READINESS_STATUS', resp.status_code)
print('READINESS_BODY', resp.json())
"@
& $python -c $code
if ($LASTEXITCODE -ne 0) { throw "readiness smoke check failed" }

Write-Output "READINESS_SCRIPT_OK"
