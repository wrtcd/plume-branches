"""Quick checks: NetCDF, eaton paths, eaton_vcd_adj import, gdalwarp. Run: python scripts/check_env.py"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.json"


def main() -> int:
    print("Project root:", ROOT)
    print("sys.executable:", sys.executable)
    if not CONFIG.is_file():
        print("ERROR: config.json missing")
        return 1
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    for k in ("eaton_root", "eaton_vcd_adj_root", "tempo_nc"):
        p = Path(cfg[k])
        if not p.is_absolute():
            p = (ROOT / p).resolve()
        ex = p.is_file() if k == "tempo_nc" else p.is_dir()
        print(f"  {k}: {p} ->", "OK" if ex else "MISSING")
        if not ex:
            return 1
    try:
        import netCDF4  # noqa: F401
        import numpy  # noqa: F401
        import rasterio  # noqa: F401
        import scipy  # noqa: F401
        print("Python packages: numpy, rasterio, netCDF4, scipy: OK")
    except ImportError as e:
        print("ERROR: missing package:", e)
        return 1
    vadj = Path(cfg["eaton_vcd_adj_root"])
    if str(vadj) not in sys.path:
        sys.path.insert(0, str(vadj))
    try:
        import eaton_vcd_adj  # noqa: F401
        print("Import eaton_vcd_adj: OK (adjust PYTHONPATH or pip install -e eaton-vcd-adj if this fails in compute_amf_adj)")
    except ImportError as e:
        print("ERROR: cannot import eaton_vcd_adj — from eaton-vcd-adj run: pip install -e .")
        print(" ", e)
        return 1
    env = os.environ.copy()
    gr = os.environ.get("QGIS_ROOT")
    if gr:
        p = Path(gr) / "share" / "proj"
        if p.is_dir():
            env["PROJ_LIB"] = str(p)
    r = subprocess.run(
        ["gdalwarp", "--version"],
        capture_output=True,
        text=True,
        env=env,
    )
    if r.returncode != 0:
        print("ERROR: gdalwarp not on PATH or failed. Install QGIS/OsGeo4W and run eaton\\scripts\\env_smoke_gdal.bat")
        print(r.stderr)
        return 1
    print("gdalwarp:", (r.stdout or r.stderr or "").splitlines()[0] if (r.stdout or r.stderr) else "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
