@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>nul || set "PY=python"

echo Creating venv: %CD%\smoke
%PY% -m venv smoke
if errorlevel 1 (
  echo ERROR: failed to create venv. Install Python 3.10+ and ensure py/python is on PATH.
  exit /b 1
)

call smoke\Scripts\activate.bat
python -m pip install -U pip wheel
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

REM Editable install so compute_amf_adj can import eaton_vcd_adj (path = sibling of this folder by default)
if exist "%~dp0..\eaton-vcd-adj\pyproject.toml" (
  echo Installing eaton-vcd-adj in editable mode...
  python -m pip install -e "%~dp0..\eaton-vcd-adj"
) else if exist "%~dp0eaton-vcd-adj\pyproject.toml" (
  python -m pip install -e "%~dp0eaton-vcd-adj"
) else (
  echo NOTE: eaton-vcd-adj not found next to this folder. After clone, run: pip install -e "path\to\eaton-vcd-adj"
)
echo.
echo Next: 1^) Copy set_qgis_root.example.bat to set_qgis_root.bat and set QGIS_ROOT
echo       2^) Run run_with_smoke_env.bat
endlocal
exit /b 0
