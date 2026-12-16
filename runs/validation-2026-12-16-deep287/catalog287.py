import json, warnings; warnings.filterwarnings("ignore")
R={}; ra,dec=144.169528357905,50.6279263088542
from astropy.coordinates import SkyCoord; import astropy.units as u
coord=SkyCoord(ra*u.deg,dec*u.deg)
try:
    from astroquery.simbad import Simbad
    s=Simbad(); s.add_votable_fields("otype","sp","flux(V)","flux(B)","ids")
    r=s.query_region(coord,radius=2*u.arcmin)
    print("SIMBAD",r.colnames); 
    for row in r: print([row[c] for c in r.colnames])
    R["simbad"]=[{c:str(row[c]) for c in r.colnames} for row in r]
except Exception as e: print("SIMBAD err",e)
try:
    from astroquery.mast import Catalogs, Observations, Tesscut
    print("TESScut sectors",Tesscut.get_sectors(coordinates=coord))
    R["tesscut_sectors"]=str(Tesscut.get_sectors(coordinates=coord))
    tic=Catalogs.query_object("TIC 287226313",radius=0.001,catalog="TIC")
    print("TIC cols",tic.colnames)
    for row in tic:
        d={c:row[c] for c in tic.colnames if row[c] is not None and str(row[c])!="--"}
        print(d); R["tic"]={k:str(v) for k,v in d.items()}
    obs=Observations.query_criteria(target_name="287226313",obs_collection="TESS")
    print("MAST TESS obs",len(obs))
    if len(obs): print(obs["obs_id","dataproduct_type","t_min","t_max"])
    R["mast_obs"]=[str(x) for x in obs["obs_id"]] if len(obs) else []
except Exception as e: print("MAST err",repr(e))
try:
    from astroquery.vizier import Vizier
    v=Vizier(columns=["*"] ,row_limit=50)
    for cat in ["I/355/gaiadr3","B/vsx/vsx","VII/292/north"]:
        try:
            r=v.query_region(coord,radius=2*u.arcmin,catalog=cat)
            print(cat, [len(x) for x in r])
            for tab in r:
                print(tab.colnames)
                for row in tab[:15]: print([row[c] for c in tab.colnames])
                R[cat]=[{c:str(row[c]) for c in tab.colnames} for row in tab[:20]]
        except Exception as e: print(cat,"err",e)
except Exception as e: print("Vizier err",e)
json.dump(R,open("runs/validation-2026-12-16-deep287/catalog287.json","w"),indent=1,default=str)
print("DONE")
