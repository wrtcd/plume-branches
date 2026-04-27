# NO₂ plume — three VCD pathways (operational, VCD_check, VCD_adj)

Fair comparison: **one** preprocessing stack (same UTM grid, same TEMPO QA screen, same plume fraction `f_p`), then **three** choices of tropospheric VCD for the same plume math (ΔVCD, `f_p·ΔVCD`) and mass (kg). This matches the **Eaton** `step-by-step` flow (`delta_vcd_plume.py`, `mass_no2_from_plume.py`) and **eaton-vcd-adj** for `AMF_adj` and `VCD_adj`.

## What you need in this folder

1. **TEMPO L2 NetCDF** — e.g. `data/tempo/TEMPO_NO2_L2_V03_*.nc`
2. **Reference GeoTIFF** (EPSG:32611, same grid you use for plume work) — typically the same footprint as your warped TEMPO stack. Used to define **`-te` / `-ts`** for 2D warp so all layers align with `f_p`.
3. **`f_p`** — plume fraction on that grid (can be the **same file** as `reference_raster` if it is already the `tempo_fp_plume_utm11_clipped.tif` grid).

If you use **only** `fp` as the geometry reference, set both `reference_raster` and `fp_raster` to that path.

## Current `config.json` (example run)

The checked-in `config.json` points at granule **`TEMPO_NO2_L2_V03_20250109T184504Z_S008G09.nc`** in this folder, uses **`use_eaton_default_reference`: true** (Eaton 101×69 UTM11 grid from `warp_tempo_subdatasets_utm11_clipped.bat`), and **`synthetic_f_p_value`: 0.05** so the pipeline runs without a separate plume-fraction file. **Replace** with your rasterized **`f_p`** on the same grid (and turn off `synthetic_f_p_value`) for production results.

## Config

Copy `config.example.json` → `config.json` and set:

- `eaton_root` — path to the **eaton** repo (contains `scripts/tempo/...`)
- `eaton_vcd_adj_root` — path to **eaton-vcd-adj** (contains `compute_amf_adj.py`, `vcd_adj_from_rasters.py`)
- `tempo_nc` — path to your granule (relative to this folder is fine)
- `reference_raster`, `fp_raster` — paths to UTM11 GeoTIFFs (omitted if you use the options below)
- `use_eaton_default_reference` — if `true`, write `outputs/eaton_utm11_reference_grid.tif` and use that as the warp target
- `synthetic_f_p_value` — if set to a number in `[0, 1]`, write `outputs/synthetic_f_p.tif` (constant; for testing; prefer a real plume `f_p` when you have it)
- Optional: `amf_adj_profile`, `amf_adj_p_center_hpa`, `amf_adj_p_sigma_hpa` (passed to `compute_amf_adj.py`)
- `skip_warp_2d`: set `true` if you already populated `outputs/03_tempo/` and only want to rerun downstream steps
- `run_3d_regrid`: set `true` only if you need 72-band `scattering_weights` / `gas_profile` / `temperature_profile` rasters in `03_tempo` (not required for this pipeline, which reads 3D fields from the NetCDF in the Eaton / eaton-vcd-adj scripts)

## Environment (self-contained in this folder)

1. **Create the venv here** (one-time): run **`setup_smoke_venv.bat`**.  
   This creates **`smoke\`** (Python env in the project root), installs **`requirements.txt`**, and runs **`pip install -e ..\eaton-vcd-adj`** when that repo sits next to this one.

2. **Point GDAL at your QGIS install** (one-time): copy **`set_qgis_root.example.bat`** → **`set_qgis_root.bat`** and set **`QGIS_ROOT`** to your QGIS folder (the one that contains `bin\gdalwarp.exe`).  
   **`env_gdal_for_project.bat`** prepends that QGIS `bin` to `PATH` and sets `GDAL_DATA` / `PROJ_LIB` (same idea as Eaton’s `env_smoke_gdal.bat`, but **local to this project**).

3. Run **`run_with_smoke_env.bat`** — it uses **`smoke\Scripts\python.exe`**, calls **`env_gdal_for_project.bat`**, then **`check_env.py`** and **`run_pipeline.py`**.

You do **not** need Eaton’s separate `eaton\smoke` venv for this project unless you prefer to reuse it (then call that `python.exe` yourself).

## Run

**Recommended:** run **`setup_smoke_venv.bat`** once, configure **`set_qgis_root.bat`**, then **`run_with_smoke_env.bat`** (writes **`last_run.log`**).

**After a failed run**, open **`last_run.log`**. Typical fixes:

- **`gdalwarp` not found** — fix **`QGIS_ROOT`** in **`set_qgis_root.bat`** (or install OSGeo4W and add its `bin` to `PATH` manually, then adjust `env_gdal_for_project.bat` if needed).
- **`cannot import eaton_vcd_adj`** — from `smoke\Scripts\activate`: `pip install -e "path\to\eaton-vcd-adj"`.
- **Diagnostic:** `smoke\Scripts\python.exe scripts\check_env.py`

Manual run:

```bat
cd /d C:\path\to\no2-plume-vcd-branches
call env_gdal_for_project.bat
call smoke\Scripts\activate.bat
python scripts\run_pipeline.py
```

## Outputs

| Path | Content |
|------|---------|
| `outputs/03_tempo/` | Warped 2D layers + `tempo_mask_screen_utm11_clipped.tif` (same screen for all branches) |
| `outputs/05_amf_trop_atbd/tempo_amf_trop_atbd.tif` | ATBD `AMF_trop` (Eaton) |
| `outputs/06_vcd_check/` | `VCD_check` = SCD/AMF_trop |
| `outputs/05_amf_trop_adj/tempo_amf_trop_adj.tif` | `AMF_adj` (eaton-vcd-adj) |
| `outputs/06_vcd_adj/tempo_vcd_adj.tif` | `VCD_adj` |
| `outputs/07_plume_delta/{operational,vcdcheck,vcdadj}/` | ΔVCD, `f_p·ΔVCD` per branch |
| `outputs/08_mass/{...}/` | Mass maps, `tempo_plume_mass_summary.json`, `figures/` |
| `outputs/final/no2_mass_kg_per_pixel_*.tif` | **Three** final mass rasters |
| `outputs/summary/three_branch_no2_summary.csv` | **One** summary table |
| `outputs/summary/no2_total_mass_by_branch.png` | Bar chart of totals |
| `outputs/summary/COMPARISON_NOTES.txt` | Short method reminder |

## Note on the empty project folder

If this directory had **no** data files when checked in by an automated tool, place your **`.nc`**, **`f_p` / reference** GeoTIFFs under `data/` as above, then run.
