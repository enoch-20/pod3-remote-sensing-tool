"""Reusable raster tools: sensor/band detection, indices, LST/UHI, clip/reproject."""
import re, numpy as np, rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.mask import mask as rio_mask
import geopandas as gpd

# Band roles per sensor: blue, green, red, nir, swir1, swir2, thermal
SENSORS={
 "landsat5":{"blue":"B1","green":"B2","red":"B3","nir":"B4","swir1":"B5","swir2":"B7","thermal":"B6"},
 "landsat7":{"blue":"B1","green":"B2","red":"B3","nir":"B4","swir1":"B5","swir2":"B7","thermal":"B6"},
 "landsat8":{"blue":"B2","green":"B3","red":"B4","nir":"B5","swir1":"B6","swir2":"B7","thermal":"B10"},
 "landsat9":{"blue":"B2","green":"B3","red":"B4","nir":"B5","swir1":"B6","swir2":"B7","thermal":"B10"},
 "sentinel2":{"blue":"B02","green":"B03","red":"B04","nir":"B08","swir1":"B11","swir2":"B12","thermal":None},
}
REQUIRED={"NDVI":["nir","red"],"NDWI":["green","nir"],"MNDWI":["green","swir1"],
"EVI":["nir","red","blue"],"SAVI":["nir","red"],"NDBI":["swir1","nir"],"NBR":["nir","swir2"],
"LST":["thermal","nir","red"],"UHI":["thermal","nir","red"]}
FORMULAS={
"NDVI":lambda b:(b["nir"]-b["red"])/(b["nir"]+b["red"]),
"NDWI":lambda b:(b["green"]-b["nir"])/(b["green"]+b["nir"]),
"MNDWI":lambda b:(b["green"]-b["swir1"])/(b["green"]+b["swir1"]),
"EVI":lambda b:2.5*(b["nir"]-b["red"])/(b["nir"]+6*b["red"]-7.5*b["blue"]+1),
"SAVI":lambda b:1.5*(b["nir"]-b["red"])/(b["nir"]+b["red"]+0.5),
"NDBI":lambda b:(b["swir1"]-b["nir"])/(b["swir1"]+b["nir"]),
"NBR":lambda b:(b["nir"]-b["swir2"])/(b["nir"]+b["swir2"]),
}

def detect_sensor(filenames):
    text=" ".join(filenames).upper()
    if "S2" in text or "SENTINEL" in text or re.search(r"_B0[2348]\b|_B1[12]\b",text): return "sentinel2"
    for n in (9,8,7,5):
        if re.search(rf"L[CET]0?{n}\b|LANDSAT[_ ]?{n}",text): return f"landsat{n}"
    # Fallback by band numbering present
    if re.search(r"_B10\b",text): return "landsat8"
    if re.search(r"_B6\b",text): return "landsat5"
    raise ValueError(f"Cannot detect sensor from filenames: {filenames}. Name files e.g. LC08_..._B4.tif or S2_..._B04.tif")

def find_bands(folder,sensor):
    found={}
    for p in sorted(folder.glob("*.tif"))+sorted(folder.glob("*.tiff")):
        m=re.search(r"_(B\d{1,2})\.tiff?$",p.name,re.I)
        if not m: continue
        code=m.group(1).upper()
        # normalise B04->B4 for landsat, keep B02 style for sentinel
        for role,want in SENSORS[sensor].items():
            if want and code.lstrip("B").lstrip("0")==want.lstrip("B").lstrip("0"):
                found[role]=p
    return found

def verify_bands(found,analysis):
    missing=[r for r in REQUIRED[analysis] if r not in found]
    if missing: raise FileNotFoundError(f"{analysis} needs {REQUIRED[analysis]}; missing {missing}. Found: {sorted(found)}")
    return True

def read_clipped(path,study_gdf,target_crs):
    """Reproject to target CRS (in memory via WarpedVRT-like reproject) then clip to study area."""
    from rasterio.io import MemoryFile
    with rasterio.open(path) as src:
        if src.crs and str(src.crs)!=target_crs:
            transform,width,height=calculate_default_transform(src.crs,target_crs,src.width,src.height,*src.bounds)
            profile=src.profile.copy(); profile.update(crs=target_crs,transform=transform,width=width,height=height)
            data=np.empty((height,width),dtype="float32")
            reproject(source=rasterio.band(src,1),destination=data,src_transform=src.transform,src_crs=src.crs,
                      dst_transform=transform,dst_crs=target_crs,resampling=Resampling.bilinear)
            mem=MemoryFile(); ds=mem.open(**profile); ds.write(data,1)
        else:
            profile=src.profile.copy(); data=src.read(1).astype("float32")
            mem=MemoryFile(); ds=mem.open(**{**profile,"dtype":"float32"}); ds.write(data,1)
    gdf=study_gdf.to_crs(target_crs)
    clipped,transform=rio_mask(ds,gdf.geometry,crop=True,nodata=np.nan)
    profile=ds.profile.copy(); profile.update(height=clipped.shape[1],width=clipped.shape[2],transform=transform,dtype="float32",nodata=np.nan,count=1)
    ds.close(); mem.close()
    arr=clipped[0].astype("float32")
    # Scale reflectance if stored as 0-10000 integers
    if np.nanmax(arr)>1000: arr=arr/10000.0
    return arr,profile

def compute(analysis,bands):
    with np.errstate(invalid="ignore",divide="ignore"):
        if analysis in FORMULAS: return FORMULAS[analysis](bands).astype("float32")
        if analysis in ("LST","UHI"):
            ndvi=FORMULAS["NDVI"](bands)
            pv=np.clip((ndvi-np.nanmin(ndvi))/(np.nanmax(ndvi)-np.nanmin(ndvi)+1e-9),0,1)**2
            emissivity=0.004*pv+0.986
            bt=bands["thermal"]  # brightness temperature in Kelvin (document assumption)
            if np.nanmax(bt)<100: bt=bt+273.15  # supplied in Celsius
            lst_k=bt/(1+(10.895e-6*bt/14388)*np.log(emissivity))
            lst_c=lst_k-273.15
            if analysis=="LST": return lst_c.astype("float32")
            return (lst_c-np.nanmean(lst_c)).astype("float32")  # UHI intensity vs scene mean
    raise ValueError(analysis)

def stats(arr):
    v=arr[np.isfinite(arr)]
    return {"count":int(v.size),"min":float(v.min()),"max":float(v.max()),"mean":float(v.mean()),"std":float(v.std())} if v.size else {"count":0}

def write_geotiff(path,arr,profile):
    path.parent.mkdir(parents=True,exist_ok=True)
    with rasterio.open(path,"w",**{**profile,"driver":"GTiff","compress":"deflate"}) as dst: dst.write(arr,1)
