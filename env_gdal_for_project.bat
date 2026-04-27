@echo off
REM Put gdalwarp and GDAL_DATA on PATH for this shell. Edit set_qgis_root.bat (from the .example) if your QGIS path differs.
if exist "%~dp0set_qgis_root.bat" call "%~dp0set_qgis_root.bat"
if not defined QGIS_ROOT set "QGIS_ROOT=C:\Program Files\QGIS 3.34.9"
if not exist "%QGIS_ROOT%\bin\gdalwarp.exe" (
  echo ERROR: gdalwarp.exe not found at "%QGIS_ROOT%\bin\gdalwarp.exe"
  echo Copy set_qgis_root.example.bat to set_qgis_root.bat and set QGIS_ROOT to your QGIS folder.
  exit /b 1
)
REM Match eaton\scripts\env_smoke_gdal.bat — if your QGIS uses Python 3.36, change Python312 to Python312 in the next line.
set "PATH=%QGIS_ROOT%\bin;%QGIS_ROOT%\apps\Python312;%QGIS_ROOT%\apps\Python312\Scripts;%PATH%"
set "GDAL_DATA=%QGIS_ROOT%\apps\gdal\share\gdal"
REM Do not set PROJ_LIB globally: pip rasterio/pyproj use a bundled PROJ; QGIS share\proj\proj.db can mismatch and break CRS.
REM scripts\warp_tempo_2d_to_reference.py sets PROJ_LIB only for gdalwarp subprocesses when QGIS_ROOT is set.
exit /b 0
