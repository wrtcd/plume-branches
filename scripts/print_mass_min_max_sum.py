"""Print min / max / sum: NO2 mass (kg) per pixel and delta VCD plume (molecules/cm2) for all three branches.

Run: python scripts/print_mass_min_max_sum.py
     python scripts/print_mass_min_max_sum.py -o   # also writes outputs/summary/*.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import rasterio

NOD = -1.0e30
PROJECT = Path(__file__).resolve().parents[1]
MASS = PROJECT / "outputs" / "08_mass"
PLUME = PROJECT / "outputs" / "07_plume_delta"

MASS_TIFS = [
    ("operational_VCD", MASS / "operational" / "tempo_mass_no2_kg_per_pixel.tif"),
    ("VCD_check", MASS / "vcdcheck" / "tempo_mass_no2_kg_per_pixel.tif"),
    ("VCD_adj", MASS / "vcdadj" / "tempo_mass_no2_kg_per_pixel.tif"),
]
DVCD_TIFS = [
    ("operational_VCD", PLUME / "operational" / "tempo_delta_vcd_plume_operational.tif"),
    ("VCD_check", PLUME / "vcdcheck" / "tempo_delta_vcd_plume.tif"),
    ("VCD_adj", PLUME / "vcdadj" / "tempo_delta_vcd_plume.tif"),
]


def _stats(p: Path) -> dict:
    with rasterio.open(p) as ds:
        m = ds.read(1).astype(np.float64)
        nd = ds.nodata
    ok = np.isfinite(m) & (m > -1e20)
    if nd is not None and np.isfinite(nd):
        ok &= m != nd
    ok &= m != NOD
    v = m[ok]
    pos = v > 0
    neg = v < 0
    sm_pos = float(np.sum(v[pos])) if pos.any() else 0.0
    sm_all = float(np.sum(v))
    vp = v[pos]
    min_pos = float(np.min(vp)) if vp.size else float("nan")
    max_pos = float(np.max(vp)) if vp.size else float("nan")
    return {
        "n_valid_cells": int(v.size),
        "n_gt_0": int(np.sum(pos)),
        "n_lt_0": int(np.sum(neg)),
        "min": float(np.min(v)) if v.size else float("nan"),
        "max": float(np.max(v)) if v.size else float("nan"),
        "min_among_gt0": min_pos,
        "max_among_gt0": max_pos,
        "sum_all_signed": sm_all,
        "sum_positive_only": sm_pos,
    }


def _write_csv(path: Path, fieldnames: list[str], table: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(table)


def _fmt(r: dict, cols: list[str], float_keys: set[str]) -> list[str]:
    out: list[str] = []
    for c in cols:
        v = r[c]
        if c in float_keys:
            if isinstance(v, float) and v != v:
                out.append("nan")
            else:
                out.append(f"{float(v):.6g}")
        else:
            out.append(str(v))
    return out


def main() -> int:
    out_csv = len(sys.argv) > 1 and sys.argv[1] in ("-o", "--csv")

    table_mass: list[dict] = []
    for name, p in MASS_TIFS:
        if not p.is_file():
            print(f"Missing: {p}", file=sys.stderr)
            return 1
        s = _stats(p)
        table_mass.append(
            {
                "branch": name,
                "n_valid_cells": s["n_valid_cells"],
                "n_kg_per_pixel_gt_0": s["n_gt_0"],
                "n_kg_per_pixel_lt_0": s["n_lt_0"],
                "min_kg_per_pixel": s["min"],
                "max_kg_per_pixel": s["max"],
                "min_kg_per_pixel_gt0_only": s["min_among_gt0"],
                "max_kg_per_pixel_gt0_only": s["max_among_gt0"],
                "sum_kg_all_valid_pixels": s["sum_all_signed"],
                "sum_kg_positive_only": s["sum_positive_only"],
            }
        )
    table_d: list[dict] = []
    for name, p in DVCD_TIFS:
        if not p.is_file():
            print(f"Missing: {p}", file=sys.stderr)
            return 1
        s = _stats(p)
        table_d.append(
            {
                "branch": name,
                "n_valid_cells": s["n_valid_cells"],
                "n_dvcd_gt_0": s["n_gt_0"],
                "n_dvcd_lt_0": s["n_lt_0"],
                "min_molecules_cm2": s["min"],
                "max_molecules_cm2": s["max"],
                "min_molecules_cm2_gt0_only": s["min_among_gt0"],
                "max_molecules_cm2_gt0_only": s["max_among_gt0"],
                "sum_molecules_cm2_all_signed": s["sum_all_signed"],
                "sum_molecules_cm2_positive_only": s["sum_positive_only"],
            }
        )
    if out_csv:
        _write_csv(
            PROJECT / "outputs" / "summary" / "mass_kg_min_max_sum.csv",
            list(table_mass[0].keys()),
            table_mass,
        )
        _write_csv(
            PROJECT / "outputs" / "summary" / "delta_vcd_plume_min_max_sum.csv",
            list(table_d[0].keys()),
            table_d,
        )

    def md_table(title: str, rows: list[dict], float_keys: set[str]) -> None:
        if not rows:
            return
        print()
        print(f"## {title}")
        cols = list(rows[0].keys())
        print("|" + "|".join(cols) + "|")
        print("|" + "|".join("---" for _ in cols) + "|")
        for r in rows:
            print("|" + "|".join(_fmt(r, cols, float_keys)) + "|")

    print("# Min / max / sum; NO2 column mass in kg / pixel, delta plume in molec/cm2 / pixel")
    fk_m = {
        k
        for k in table_mass[0]
        if k
        not in ("branch", "n_valid_cells", "n_kg_per_pixel_gt_0", "n_kg_per_pixel_lt_0")
    }
    md_table("NO2 mass (kg) per pixel - 08_mass/.../tempo_mass_no2_kg_per_pixel.tif", table_mass, fk_m)
    fk_d = {k for k in table_d[0] if k not in ("branch", "n_valid_cells", "n_dvcd_gt_0", "n_dvcd_lt_0")}
    md_table(
        "Delta VCD plume (molecules/cm2) per pixel - 07_plume_delta/.../tempo_delta_vcd_plume*.tif",
        table_d,
        fk_d,
    )
    if out_csv:
        print()
        print("Wrote outputs/summary/mass_kg_min_max_sum.csv")
        print("Wrote outputs/summary/delta_vcd_plume_min_max_sum.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
