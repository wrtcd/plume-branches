"""
End-to-end: warp TEMPO L2, shared screen + f_p, three VCD pathways
(operational, VCD_check, VCD_adj) -> plume delta -> NO2 mass (kg), summary CSV, plots.

Calls existing Eaton and eaton-vcd-adj scripts; identical preprocessing (same grid, same mask).
"""

from __future__ import annotations

import csv
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    plt = None  # type: ignore[assignment]

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
CONFIG_PATH = PROJECT_ROOT / "config.json"
EXAMPLE = PROJECT_ROOT / "config.example.json"


def _load_config() -> dict:
    p = CONFIG_PATH if CONFIG_PATH.is_file() else EXAMPLE
    if not p.is_file():
        print(f"ERROR: missing {CONFIG_PATH} (copy from {EXAMPLE}).", file=sys.stderr)
        sys.exit(1)
    return json.loads(p.read_text(encoding="utf-8"))


def _resolve(root: Path, p: str) -> Path:
    x = Path(p)
    if x.is_absolute():
        return x
    return (root / x).resolve()


def _py() -> str:
    return sys.executable


# Default study grid (Eaton `warp_tempo_subdatasets_utm11_clipped.bat`): UTM 11N, 101 x 69
EATON_LEFT = 232153.352299999998650
EATON_BOTTOM = 3634690.804000000003725
EATON_RIGHT = 557208.806000000000331
EATON_TOP = 3856746.122800000011921
EATON_W = 101
EATON_H = 69


def _write_geotiff(path: Path, data) -> None:
    import numpy as np
    import rasterio
    from rasterio.transform import from_bounds

    h, w = data.shape[0], data.shape[1]
    if (w, h) != (EATON_W, EATON_H):
        raise SystemExit(
            f"Grid shape {w}x{h} must be {EATON_W}x{EATON_H} (Eaton default) for this helper."
        )
    tr = from_bounds(EATON_LEFT, EATON_BOTTOM, EATON_RIGHT, EATON_TOP, w, h)
    path.parent.mkdir(parents=True, exist_ok=True)
    prof = {
        "driver": "GTiff",
        "height": h,
        "width": w,
        "count": 1,
        "dtype": str(data.dtype),
        "crs": "EPSG:32611",
        "transform": tr,
        "compress": "deflate",
    }
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(np.asarray(data, dtype=data.dtype), 1)


def _ensure_reference_and_fp(cfg: dict, root: Path) -> tuple[Path, Path]:
    """
    Resolve -- or create -- reference GeoTIFF and f_p on the Eaton default 101x69 UTM11 grid.
    If only the granule is available, set use_eaton_default_reference and synthetic_f_p_value in config.
    """
    import numpy as np

    ref_gen = (root / "outputs" / "eaton_utm11_reference_grid.tif").resolve()
    if cfg.get("use_eaton_default_reference", False):
        d = np.ones((EATON_H, EATON_W), dtype=np.float32)
        _write_geotiff(ref_gen, d)
        ref_path = ref_gen
        print(f"Wrote default Eaton reference grid: {ref_path}", flush=True)
    else:
        if not cfg.get("reference_raster"):
            print("ERROR: reference_raster is required, or set use_eaton_default_reference: true", file=sys.stderr)
            raise SystemExit(1)
        ref_path = _resolve(root, str(cfg["reference_raster"]))
        if not ref_path.is_file():
            print(f"ERROR: reference raster not found: {ref_path}", file=sys.stderr)
            raise SystemExit(1)

    fp_gen = (root / "outputs" / "synthetic_f_p.tif").resolve()
    if cfg.get("synthetic_f_p_value") is not None:
        v = float(cfg["synthetic_f_p_value"])
        if not (0.0 <= v <= 1.0) or math.isnan(v):
            print("ERROR: synthetic_f_p_value must be in [0, 1].", file=sys.stderr)
            raise SystemExit(1)
        d = np.full((EATON_H, EATON_W), v, dtype=np.float32)
        _write_geotiff(fp_gen, d)
        fp_path = fp_gen
        print(
            f"Wrote constant f_p = {v} to {fp_path} (replace with your rasterized plume f_p for real results).",
            flush=True,
        )
    else:
        if not cfg.get("fp_raster"):
            print("ERROR: fp_raster is required, or set synthetic_f_p_value for a test run.", file=sys.stderr)
            raise SystemExit(1)
        fp_path = _resolve(root, str(cfg["fp_raster"]))
        if not fp_path.is_file():
            print(f"ERROR: f_p raster not found: {fp_path}", file=sys.stderr)
            raise SystemExit(1)

    return ref_path, fp_path


def _run(
    name: str,
    args: list[str],
    *,
    cwd: Path | None = None,
) -> None:
    cmd = [_py(), *args]
    print(f"\n--- {name} ---\n" + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=cwd, shell=False)
    if r.returncode != 0:
        raise SystemExit(f"Command failed ({r.returncode}): {name}")


def _log_error(msg: str) -> None:
    p = PROJECT_ROOT / "last_run.log"
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(p, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except OSError:
        # run_with_smoke_env.bat may hold last_run.log open for stdout; skip duplicate append
        pass


def main() -> int:
    cfg = _load_config()
    root = PROJECT_ROOT
    eaton = Path(cfg["eaton_root"])
    vadj = Path(cfg["eaton_vcd_adj_root"])
    if not eaton.is_dir():
        print(f"ERROR: eaton_root not found: {eaton}", file=sys.stderr)
        return 1
    if not vadj.is_dir():
        print(f"ERROR: eaton_vcd_adj_root not found: {vadj}", file=sys.stderr)
        return 1

    nc = _resolve(root, cfg["tempo_nc"])
    if not nc.is_file():
        print(f"ERROR: TEMPO NetCDF not found: {nc}", file=sys.stderr)
        return 1
    ref, fp = _ensure_reference_and_fp(cfg, root)

    o3 = root / "outputs" / "03_tempo"
    o5a = root / "outputs" / "05_amf_trop_atbd"
    o6v = root / "outputs" / "06_vcd_check"
    o5j = root / "outputs" / "05_amf_trop_adj"
    o6a = root / "outputs" / "06_vcd_adj"
    d_op = root / "outputs" / "07_plume_delta" / "operational"
    d_ck = root / "outputs" / "07_plume_delta" / "vcdcheck"
    d_aj = root / "outputs" / "07_plume_delta" / "vcdadj"
    m_op = root / "outputs" / "08_mass" / "operational"
    m_ck = root / "outputs" / "08_mass" / "vcdcheck"
    m_aj = root / "outputs" / "08_mass" / "vcdadj"
    final_dir = root / "outputs" / "final"
    sum_dir = root / "outputs" / "summary"

    for p in (o3, o5a, o6v, o5j, o6a, d_op, d_ck, d_aj, m_op, m_ck, m_aj, final_dir, sum_dir):
        p.mkdir(parents=True, exist_ok=True)

    prof = str(cfg.get("amf_adj_profile", "gaussian-pressure"))
    p0 = float(cfg.get("amf_adj_p_center_hpa", 800.0))
    p1 = float(cfg.get("amf_adj_p_sigma_hpa", 50.0))
    fp_eps = float(cfg.get("delta_fp_eps", 1e-6))
    fp_low = float(cfg.get("delta_fp_low", 0.05))

    w2 = SCRIPTS_DIR / "warp_tempo_2d_to_reference.py"
    regrid3 = eaton / "scripts" / "tempo" / "regrid_tempo_3d_to_reference.py"
    atbd = eaton / "scripts" / "tempo" / "amf_atbd_from_tempo.py"
    screen = eaton / "scripts" / "tempo" / "screen_tempo_pixels.py"
    vck = eaton / "scripts" / "tempo" / "vcd_check_scd_amf.py"
    damf = vadj / "scripts" / "compute_amf_adj.py"
    vadjf = vadj / "scripts" / "vcd_adj_from_rasters.py"
    dvp = eaton / "scripts" / "tempo" / "delta_vcd_plume.py"
    massp = eaton / "scripts" / "tempo" / "mass_no2_from_plume.py"

    vcd_trop = o3 / "tempo_vcd_troposphere_utm11_clipped.tif"
    scd = o3 / "tempo_sup_fitted_slant_column_utm11_clipped.tif"
    amf_atbd = o5a / "tempo_amf_trop_atbd.tif"
    vcd_check = o6v / "tempo_vcd_check_scd_over_amf_trop.tif"
    amf_adj = o5j / "tempo_amf_trop_adj.tif"
    vcd_a = o6a / "tempo_vcd_adj.tif"
    screen_tif = o3 / "tempo_mask_screen_utm11_clipped.tif"

    if not bool(cfg.get("skip_warp_2d", False)):
        _run(
            "warp_2d",
            [
                str(w2),
                "--nc",
                str(nc),
                "--reference",
                str(ref),
                "--out-dir",
                str(o3),
            ],
        )
    if bool(cfg.get("run_3d_regrid", False)) and regrid3.is_file():
        _run(
            "regrid_3d",
            [
                str(regrid3),
                "--nc",
                str(nc),
                "--reference",
                str(vcd_trop),
                "--out-dir",
                str(o3),
            ],
        )

    if not vcd_trop.is_file() or not scd.is_file():
        print(
            f"ERROR: after warp, expected 03_tempo rasters. Missing {vcd_trop} or {scd}",
            file=sys.stderr,
        )
        return 1

    _run(
        "amf_trop_atbd",
        [
            str(atbd),
            "--nc",
            str(nc),
            "--reference",
            str(vcd_trop),
            "--out-dir",
            str(o5a),
        ],
    )
    if not amf_atbd.is_file():
        print(f"ERROR: missing {amf_atbd}", file=sys.stderr)
        return 1

    _run(
        "screen",
        [str(screen), "--dir", str(o3), "--reference", str(vcd_trop), "-o", screen_tif.name],
    )
    if not screen_tif.is_file():
        print(f"ERROR: missing {screen_tif}", file=sys.stderr)
        return 1

    _run(
        "vcd_check",
        [
            str(vck),
            "--scd",
            str(scd),
            "--amf",
            str(amf_atbd),
            "--screen",
            str(screen_tif),
            "--out-dir",
            str(o6v),
        ],
    )
    if not vcd_check.is_file():
        print(f"ERROR: missing {vcd_check}", file=sys.stderr)
        return 1

    # Custom profile AMF_adj (plume) — same screen mask
    vadj_args = [
        str(damf),
        "--nc",
        str(nc),
        "--reference",
        str(vcd_trop),
        "--profile",
        prof,
        "--p-center",
        str(p0),
        "--p-sigma",
        str(p1),
        "--out-dir",
        str(o5j),
        "-o",
        str(amf_adj),
        "--screen",
        str(screen_tif),
    ]
    _run("compute_amf_adj", vadj_args)
    if not amf_adj.is_file():
        print(f"ERROR: missing {amf_adj}", file=sys.stderr)
        return 1

    _run(
        "vcd_adj",
        [
            str(vadjf),
            "--vcd-check",
            str(vcd_check),
            "--amf-atbd",
            str(amf_atbd),
            "--amf-adj",
            str(amf_adj),
            "-o",
            str(vcd_a),
        ],
    )
    if not vcd_a.is_file():
        print(f"ERROR: missing {vcd_a}", file=sys.stderr)
        return 1

    dvp_common = [str(dvp), "--fp", str(fp), "--screen", str(screen_tif), "--fp-eps", str(fp_eps), "--fp-low", str(fp_low)]
    _run(
        "delta_operational",
        dvp_common
        + [
            "--operational-vcd",
            "--out-dir",
            str(d_op),
        ],
    )
    _run(
        "delta_vcdcheck",
        dvp_common
        + [
            "--vcd-adj",
            str(vcd_check),
            "--out-dir",
            str(d_ck),
        ],
    )
    _run(
        "delta_vcdadj",
        dvp_common
        + [
            "--vcd-adj",
            str(vcd_a),
            "--out-dir",
            str(d_aj),
        ],
    )

    tif_op = d_op / "tempo_delta_vcd_plume_operational.tif"
    tif_ck = d_ck / "tempo_delta_vcd_plume.tif"
    tif_aj = d_aj / "tempo_delta_vcd_plume.tif"
    for p in (tif_op, tif_ck, tif_aj):
        if not p.is_file():
            print(f"ERROR: expected plume column raster: {p}", file=sys.stderr)
            return 1

    _run("mass_op", [str(massp), "--delta-plume", str(tif_op), "--out-dir", str(m_op)])
    _run("mass_vcdcheck", [str(massp), "--delta-plume", str(tif_ck), "--out-dir", str(m_ck)])
    _run("mass_vcdadj", [str(massp), "--delta-plume", str(tif_aj), "--out-dir", str(m_aj)])

    # Copy three final mass rasters + collect JSON for CSV
    def _read_mass_json(d: Path) -> dict:
        j = d / "tempo_plume_mass_summary.json"
        if not j.is_file():
            return {}
        return json.loads(j.read_text(encoding="utf-8"))

    row_op = _read_mass_json(m_op)
    row_ck = _read_mass_json(m_ck)
    row_aj = _read_mass_json(m_aj)

    fop = final_dir / "no2_mass_kg_per_pixel_operational.tif"
    fck = final_dir / "no2_mass_kg_per_pixel_vcdcheck.tif"
    faj = final_dir / "no2_mass_kg_per_pixel_vcdadj.tif"
    m_kg = m_op / "tempo_mass_no2_kg_per_pixel.tif"
    shutil.copy2(m_kg, fop)
    shutil.copy2(m_ck / "tempo_mass_no2_kg_per_pixel.tif", fck)
    shutil.copy2(m_aj / "tempo_mass_no2_kg_per_pixel.tif", faj)
    print(f"Wrote {fop}, {fck}, {faj}")

    def _dmeta(path: Path) -> dict:
        js = (
            (d_op / "tempo_delta_vcd_plume_meta_operational.json")
            if path == d_op
            else (path / "tempo_delta_vcd_plume_meta.json")
        )
        if not js.is_file():
            return {}
        return json.loads(js.read_text(encoding="utf-8"))

    m_opj = _dmeta(d_op)
    m_clj = _dmeta(d_ck)
    m_ajj = _dmeta(d_aj)

    csv_path = sum_dir / "three_branch_no2_summary.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "branch",
                "total_no2_mass_kg_sum_all_pixels",
                "total_no2_mass_kg_sum_positive_only",
                "n_positive_mass_pixels",
                "vcd_bg_molecules_cm2",
                "vcd_bg_method",
            ],
        )
        w.writeheader()
        w.writerow(
            {
                "branch": "operational_VCD",
                "total_no2_mass_kg_sum_all_pixels": row_op.get("total_no2_mass_kg_sum_all_pixels", ""),
                "total_no2_mass_kg_sum_positive_only": row_op.get("total_no2_mass_kg_sum_positive_only", ""),
                "n_positive_mass_pixels": row_op.get("n_positive_mass_pixels", ""),
                "vcd_bg_molecules_cm2": m_opj.get("vcd_bg_molecules_cm2", ""),
                "vcd_bg_method": m_opj.get("vcd_bg_method", ""),
            }
        )
        w.writerow(
            {
                "branch": "VCD_check",
                "total_no2_mass_kg_sum_all_pixels": row_ck.get("total_no2_mass_kg_sum_all_pixels", ""),
                "total_no2_mass_kg_sum_positive_only": row_ck.get("total_no2_mass_kg_sum_positive_only", ""),
                "n_positive_mass_pixels": row_ck.get("n_positive_mass_pixels", ""),
                "vcd_bg_molecules_cm2": m_clj.get("vcd_bg_molecules_cm2", ""),
                "vcd_bg_method": m_clj.get("vcd_bg_method", ""),
            }
        )
        w.writerow(
            {
                "branch": "VCD_adj",
                "total_no2_mass_kg_sum_all_pixels": row_aj.get("total_no2_mass_kg_sum_all_pixels", ""),
                "total_no2_mass_kg_sum_positive_only": row_aj.get("total_no2_mass_kg_sum_positive_only", ""),
                "n_positive_mass_pixels": row_aj.get("n_positive_mass_pixels", ""),
                "vcd_bg_molecules_cm2": m_ajj.get("vcd_bg_molecules_cm2", ""),
                "vcd_bg_method": m_ajj.get("vcd_bg_method", ""),
            }
        )
    print(f"Wrote {csv_path}")

    if plt is not None:
        labs = ["operational", "VCD_check", "VCD_adj"]
        mas = [
            float(row_op.get("total_no2_mass_kg_sum_all_pixels") or 0.0),
            float(row_ck.get("total_no2_mass_kg_sum_all_pixels") or 0.0),
            float(row_aj.get("total_no2_mass_kg_sum_all_pixels") or 0.0),
        ]
        pos = [
            float(row_op.get("total_no2_mass_kg_sum_positive_only") or 0.0),
            float(row_ck.get("total_no2_mass_kg_sum_positive_only") or 0.0),
            float(row_aj.get("total_no2_mass_kg_sum_positive_only") or 0.0),
        ]
        fig, ax = plt.subplots(figsize=(7, 4))
        x = range(3)
        w0 = 0.35
        ax.bar([i - w0 / 2 for i in x], mas, w0, label="sum all pixels (signed)", color="steelblue")
        ax.bar([i + w0 / 2 for i in x], pos, w0, label="sum positive only", color="coral")
        ax.set_xticks(list(x), labs)
        ax.set_ylabel("kg NO₂")
        ax.set_title("TEMPO plume column → mass (three VCD pathways; same f_p and screen)")
        ax.legend()
        fig.tight_layout()
        pfig = sum_dir / "no2_total_mass_by_branch.png"
        fig.savefig(pfig, dpi=140)
        plt.close(fig)
        print(f"Wrote {pfig}")
    else:
        print("Note: matplotlib not installed; skipped comparison plot.")

    note = sum_dir / "COMPARISON_NOTES.txt"
    note.write_text(
        "Same preprocessing: UTM11 grid = reference from config; TEMPO screen mask in outputs/03_tempo; "
        "f_p from config; plume/bkg rules in Eaton delta_vcd_plume.py (median bg on low f_p; delta = VCD - bg; plume = f_p * delta). "
        "VCD_check = SCD/AMF_trop (ATBD); VCD_adj = VCD_check * (AMF_atbd/AMF_adj) from eaton-vcd-adj. "
        "Mass = delta_VCD_plume * pixel_area / N_A * M_NO2 (Eaton mass_no2_from_plume.py).\n",
        encoding="utf-8",
    )
    print(f"Wrote {note}")
    return 0


if __name__ == "__main__":
    import traceback

    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        err = traceback.format_exc()
        _log_error(err)
        p = PROJECT_ROOT / "last_run.log"
        print(err, file=sys.stderr)
        print(f"Fatal error — full traceback: {p}", file=sys.stderr)
        raise SystemExit(1) from None
