"""Pod 3 pipeline: 9-step workflow. Interactive menu or --analysis for non-interactive runs.
Examples:
  python -m remote_sensing_tool.pipeline --demo
  python -m remote_sensing_tool.pipeline --input input/Landsat_2005 --analysis NDVI
  python -m remote_sensing_tool.pipeline            # terminal menu
"""
import argparse, logging, sys
from pathlib import Path
import geopandas as gpd, pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from remote_sensing_tool.tools import detect_sensor,find_bands,verify_bands,read_clipped,compute,stats,write_geotiff,REQUIRED

BASE=Path(__file__).resolve().parent
ANALYSES=list(REQUIRED)

def setup_log(name):
    (BASE/"logs").mkdir(exist_ok=True)
    log=logging.getLogger("pod3"); log.setLevel(logging.INFO); log.handlers.clear()
    fmt=logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for h in (logging.FileHandler(BASE/"logs"/f"{name}.log"),logging.StreamHandler()):
        h.setFormatter(fmt); log.addHandler(h)
    return log

def run(input_dir,analysis,target_crs="EPSG:32632",study=None):
    input_dir=Path(input_dir); 
    if not input_dir.is_absolute(): input_dir=BASE/input_dir
    label=input_dir.name.replace("_"," ")
    log=setup_log(f"{analysis}_{input_dir.name}")
    log.info("Step 1 organize inputs: %s",input_dir)
    files=[p.name for p in input_dir.glob("*.tif*")]
    if not files: raise FileNotFoundError(f"No GeoTIFF bands in {input_dir}")
    sensor=detect_sensor(files); log.info("Step 2 detect sensor: %s",sensor)
    log.info("Step 3 select analysis: %s",analysis)
    found=find_bands(input_dir,sensor); verify_bands(found,analysis)
    log.info("Step 4 verify bands OK: %s",{k:v.name for k,v in found.items()})
    study_path=Path(study) if study else next((BASE/"input"/"study_area").glob("*.geojson"),None)
    if not study_path: raise FileNotFoundError("Put study area .geojson in input/study_area/")
    gdf=gpd.read_file(study_path)
    log.info("Step 5 reproject to %s; Step 6 clip to %s",target_crs,study_path.name)
    bands={}; profile=None
    for role in REQUIRED[analysis]:
        bands[role],profile=read_clipped(found[role],gdf,target_crs)
    # Align shapes (clip to common min shape)
    h=min(a.shape[0] for a in bands.values()); w=min(a.shape[1] for a in bands.values())
    bands={k:v[:h,:w] for k,v in bands.items()}; profile.update(height=h,width=w)
    log.info("Step 7 analyse: %s",analysis)
    result=compute(analysis,bands)
    out_dir=BASE/"output"/f"{analysis} {label.split()[-1]}"
    out=out_dir/f"{analysis}_{input_dir.name}.tif"
    write_geotiff(out,result,profile); log.info("Step 8 save output: %s",out)
    s=stats(result)
    (BASE/"reports").mkdir(exist_ok=True)
    report=BASE/"reports"/f"{analysis}_{input_dir.name}_report.csv"
    pd.DataFrame([{"analysis":analysis,"input":str(input_dir),"sensor":sensor,"crs":target_crs,
      "study_area":str(study_path),"output":str(out),"status":"success",**s}]).to_csv(report,index=False)
    log.info("Step 9 report: %s | stats %s",report,s)
    return out,report,s

def menu():
    inputs=sorted(p for p in (BASE/"input").iterdir() if p.is_dir() and p.name not in ("study_area","DEM"))
    print("Select input folder:"); [print(i+1,p.name) for i,p in enumerate(inputs)]
    inp=inputs[int(input("Number: "))-1]
    print("Select analysis:"); [print(i+1,a) for i,a in enumerate(ANALYSES)]
    analysis=ANALYSES[int(input("Number: "))-1]
    print(run(inp,analysis))

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--input"); ap.add_argument("--analysis",choices=ANALYSES)
    ap.add_argument("--crs",default="EPSG:32632"); ap.add_argument("--study"); ap.add_argument("--demo",action="store_true")
    a=ap.parse_args()
    if a.demo:
        for inp,an in [("input/Landsat_2005","NDVI"),("input/Landsat_2005","LST"),("input/Sentinel2_2024","NDVI"),("input/Sentinel2_2024","MNDWI")]:
            print(run(inp,an,a.crs))
    elif a.input and a.analysis: print(run(a.input,a.analysis,a.crs,a.study))
    else: menu()
