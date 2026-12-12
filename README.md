# GeoDev Lab Pod 3 — Automated Remote Sensing Image Preprocessing & Analysis

Python tool for Landsat (5/7/8/9) and Sentinel-2: detect sensor → verify bands → reproject to common CRS → clip to study area → analyse → save GeoTIFF + report + log.

**Analyses:** NDVI, NDWI, MNDWI, EVI, SAVI, NDBI, NBR, LST (thermal band, brightness temperature in Kelvin or °C), UHI (LST minus scene mean). Sentinel-2 has no thermal band, so LST/UHI need Landsat.

## Run step by step (VS Code)
1. Open this folder in VS Code. Open Terminal.
2. Create environment: `python -m venv .venv` then activate (Windows: `.venv\Scripts\activate`; Mac/Linux: `source .venv/bin/activate`)
3. Install: `pip install -r requirements.txt`
4. Make sample data: `python -m remote_sensing_tool.make_sample_data`
5. Run demo (NDVI+LST Landsat, NDVI+MNDWI Sentinel-2): `python -m remote_sensing_tool.pipeline --demo`
6. Or interactive menu: `python -m remote_sensing_tool.pipeline`
7. Or one analysis: `python -m remote_sensing_tool.pipeline --input input/Landsat_2005 --analysis NDVI`
8. Check `remote_sensing_tool/output/` (e.g. `NDVI 2005/`), `reports/*.csv`, `logs/*.log`. Open GeoTIFF in QGIS.

## Use real imagery
- Put one scene per folder in `remote_sensing_tool/input/` e.g. `Landsat_2015/` with band files ending `_B4.tif`, `_B5.tif`… (Sentinel-2 `_B04.tif`, `_B08.tif`…).
- Put study-area boundary (`.geojson`) in `input/study_area/`. DEMs go in `input/DEM/` (reserved for elevation analysis).
- Default CRS EPSG:32632 (UTM 32N, Nigeria west/central); change with `--crs EPSG:32633` etc.
- Reflectance 0–1 or 0–10000 both handled. LST thermal must be brightness temperature (K or °C) — for raw Landsat DN, convert first using MTL metadata (next improvement).

## Structure
`remote_sensing_tool/tools.py` reusable functions · `pipeline.py` 9-step workflow/menu · `make_sample_data.py` synthetic test data · `input/ output/ reports/ logs/`
