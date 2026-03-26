@echo off
setlocal EnableExtensions
chcp 65001 >nul

set "ROOT=%~dp0.."
set "LOG=%~dp0full_test_report.log"
set "PYTHON=python"

if exist "%ROOT%\venv\Scripts\python.exe" (
  set "PYTHON=%ROOT%\venv\Scripts\python.exe"
)

pushd "%ROOT%"

echo ========================================= > "%LOG%"
echo Fylax Full Automation Test >> "%LOG%"
echo Start: %date% %time% >> "%LOG%"
echo Root: %ROOT% >> "%LOG%"
echo ========================================= >> "%LOG%"

echo [1/4] Running pytest full suite...
"%PYTHON%" -m pytest -q >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [FAIL] pytest suite failed. See log: %LOG%
  popd
  exit /b 1
)

echo [2/4] Running targeted work_documents regression...
"%PYTHON%" -m pytest -q tests/test_work_documents_profile.py >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [FAIL] work_documents regression failed. See log: %LOG%
  popd
  exit /b 1
)

echo [3/4] Running coverage...
"%PYTHON%" -m pytest --cov=fylax.main --cov-report=term-missing >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [FAIL] coverage run failed. See log: %LOG%
  popd
  exit /b 1
)

echo [4/4] Completed.
echo End: %date% %time% >> "%LOG%"
echo [PASS] Full automation test completed.
echo Log: %LOG%

popd
exit /b 0
