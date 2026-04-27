@echo off
setlocal
cd /d "%~dp0"
set "HERE=%~dp0"
set "LOG=%~dp0last_run.log"
set "PY=%~dp0smoke\Scripts\python.exe"
set "EATON=%~dp0..\eaton"

echo === %DATE% %TIME% ===> "%LOG%"
echo ROOT=%CD%>>"%LOG%"

if not exist "%PY%" (
  echo ERROR: No venv at %PY%
  echo Run: setup_smoke_venv.bat
  echo See README.md
  exit /b 1
)
echo Using: %PY%>>"%LOG%"

call "%~dp0env_gdal_for_project.bat" >>"%LOG%" 2>&1
if errorlevel 1 (
  type "%LOG%"
  echo Fix GDAL path: copy set_qgis_root.example.bat to set_qgis_root.bat
  exit /b 1
)
where gdalwarp >>"%LOG%" 2>&1

echo --- check_env --- >> "%LOG%"
"%PY%" "%HERE%scripts\check_env.py" 1>>"%LOG%" 2>&1
if errorlevel 1 (
  echo check_env failed. Log:
  type "%LOG%"
  exit /b 1
)

echo --- run_pipeline --- >> "%LOG%"
"%PY%" "%HERE%scripts\run_pipeline.py" 1>>"%LOG%" 2>&1
if errorlevel 1 (
  echo PIPELINE FAILED. See: %LOG%
  type "%LOG%"
  exit /b 1
)
echo.
echo OK. Outputs: %HERE%outputs\   Log: %LOG%
endlocal
exit /b 0
