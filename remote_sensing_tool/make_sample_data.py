"""Create small SYNTHETIC sample data so pod members can test without downloads.
Real Landsat/Sentinel files replace these in the same folders. Thermal = Kelvin."""
import json, numpy as np, rasterio
from rasterio.transform import from_origin
from pathlib import Path
BASE=Path(__file__).resolve().parent
rng=np.random.default_rng(42); H=W=100
# Study area near Abuja, EPSG:4326; rasters in EPSG:32632 (UTM 32N) to demo reprojection/clip
study={"type":"FeatureCollection","features":[{"type":"Feature","properties":{"name":"sample_study_area"},
"geometry":{"type":"Polygon","coordinates":[[[7.45,9.02],[7.56,9.02],[7.56,9.12],[7.45,9.12],[7.45,9.02]]]}}]}
(BASE/"input"/"study_area"/"study_area.geojson").write_text(json.dumps(study,indent=2))
transform=from_origin(328000,1002000,30,30)
def write(folder,name,arr):
    p=BASE/"input"/folder/name; p.parent.mkdir(parents=True,exist_ok=True)
    with rasterio.open(p,"w",driver="GTiff",height=H,width=W,count=1,dtype="float32",crs="EPSG:32632",transform=transform) as d: d.write(arr.astype("float32"),1)
y,x=np.mgrid[0:H,0:W]; veg=np.exp(-((x-35)**2+(y-40)**2)/800); water=np.exp(-((x-75)**2+(y-70)**2)/300); built=np.exp(-((x-65)**2+(y-30)**2)/500)
def bands(scale=1.0):
    return {"blue":0.08+0.03*built+rng.normal(0,.005,(H,W)),"green":0.09+0.08*veg+0.10*water+rng.normal(0,.005,(H,W)),
    "red":0.10-0.05*veg+0.06*built+rng.normal(0,.005,(H,W)),"nir":0.18+0.35*veg-0.10*water+rng.normal(0,.008,(H,W)),
    "swir1":0.16+0.12*built-0.08*water+rng.normal(0,.005,(H,W)),"swir2":0.10+0.08*built-0.05*water+rng.normal(0,.005,(H,W)),
    "thermal":300+8*built-4*veg-5*water+rng.normal(0,.4,(H,W))}
b=bands()
for role,code in [("blue","B2"),("green","B3"),("red","B4"),("nir","B5"),("swir1","B6"),("swir2","B7"),("thermal","B10")]:
    write("Landsat_2005",f"LC08_SAMPLE_2005_{code}.tif",b[role])
b2=bands()
for role,code in [("blue","B02"),("green","B03"),("red","B04"),("nir","B08"),("swir1","B11"),("swir2","B12")]:
    write("Sentinel2_2024",f"S2_SAMPLE_2024_{code}.tif",b2[role])
print("Synthetic sample data created in input/Landsat_2005, input/Sentinel2_2024, input/study_area")
