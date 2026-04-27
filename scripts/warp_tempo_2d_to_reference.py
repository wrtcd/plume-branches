"""
Warp selected TEMPO NO2 L2 2D subdatasets onto the grid of a reference GeoTIFF
(same extent, resolution, CRS as reference). Uses gdalwarp -geoloc.

Requires: GDAL gdalwarp on PATH (same as Eaton warp batch).

Usage:
  py scripts/warp_tempo_2d_to_reference.py --nc data/tempo/YOUR.nc --reference data/inputs/ref.tif --out-dir outputs/03_tempo
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def _env_for_gdalwarp() -> dict[str, str]:
    """QGIS's gdal needs PROJ_LIB; do not set it globally in env_gdal_for_project (breaks pip rasterio CRS)."""
    env = os.environ.copy()
    gr = os.environ.get("QGIS_ROOT")
    if gr:
        p = Path(gr) / "share" / "proj"
        if p.is_dir():
            env["PROJ_LIB"] = str(p)
    return env

try:
    import rasterio
except ImportError:
    print("Install rasterio", file=sys.stderr)
    sys.exit(1)

# (NETCDF subdataset path fragment, resampling: "near" | "bilinear", output filename)
LAYERS: list[tuple[str, str, str]] = [
    ("NETCDF:{nc}:/product/main_data_quality_flag", "near", "tempo_qa_main_data_quality_flag_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/ground_pixel_quality_flag", "near", "tempo_sup_ground_pixel_quality_flag_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/amf_diagnostic_flag", "near", "tempo_sup_amf_diagnostic_flag_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/fitted_slant_column", "bilinear", "tempo_sup_fitted_slant_column_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/fitted_slant_column_uncertainty", "bilinear", "tempo_sup_fitted_slant_column_uncertainty_utm11_clipped.tif"),
    ("NETCDF:{nc}:/product/vertical_column_troposphere", "bilinear", "tempo_vcd_troposphere_utm11_clipped.tif"),
    ("NETCDF:{nc}:/product/vertical_column_troposphere_uncertainty", "bilinear", "tempo_vcd_troposphere_uncertainty_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/eff_cloud_fraction", "bilinear", "tempo_sup_eff_cloud_fraction_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/amf_troposphere", "bilinear", "tempo_sup_amf_troposphere_utm11_clipped.tif"),
    ("NETCDF:{nc}:/support_data/amf_total", "bilinear", "tempo_sup_amf_total_utm11_clipped.tif"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="Warp TEMPO 2D layers to reference grid (gdalwarp).")
    ap.add_argument("--nc", type=Path, required=True, help="TEMPO NO2 L2 NetCDF path")
    ap.add_argument("--reference", type=Path, required=True, help="Reference GeoTIFF (grid to match)")
    ap.add_argument("--out-dir", type=Path, required=True, help="Output directory for GeoTIFFs")
    args = ap.parse_args()

    nc = args.nc.resolve()
    ref = args.reference.resolve()
    out_dir = args.out_dir.resolve()
    if not nc.is_file():
        print(f"ERROR: NetCDF not found: {nc}", file=sys.stderr)
        return 1
    if not ref.is_file():
        print(f"ERROR: Reference not found: {ref}", file=sys.stderr)
        return 1

    with rasterio.open(ref) as r:
        crs = r.crs
        if crs is None:
            print("ERROR: reference has no CRS", file=sys.stderr)
            return 1
        b = r.bounds
        w, h = r.width, r.height
        crs_s = crs.to_string()

    out_dir.mkdir(parents=True, exist_ok=True)
    te = ["-te", str(b.left), str(b.bottom), str(b.right), str(b.top)]
    ts = ["-ts", str(w), str(h)]
    srs = ["-t_srs", crs_s]
    geo = ["-geoloc"]
    nd = ["-srcnodata", "-1e+30", "-dstnodata", "-1e+30"]

    nc_str = str(nc).replace("\\", "/")

    for sub, resample, fname in LAYERS:
        src = sub.format(nc=nc_str)
        dst = out_dir / fname
        r_val = "bilinear" if resample == "bilinear" else "near"
        cmd = [
            "gdalwarp",
            "-of",
            "GTiff",
            "-overwrite",
            *geo,
            *srs,
            *te,
            *ts,
            "-r",
            r_val,
            *nd,
            src,
            str(dst),
        ]
        print(" ".join(cmd))
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=_env_for_gdalwarp(),
        )
        if r.returncode != 0:
            print(r.stderr or r.stdout, file=sys.stderr)
            return r.returncode
        print(f"OK: {dst}")

    print("Done (2D warp).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
