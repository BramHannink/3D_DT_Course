"""Prepare selected 3DBAG LoD 2.2 polygon geometry for an interactive 3D viewer.

Run outside QGIS: python -u final/code/17_export_3d_geometry.py
Choose the local folder containing the six original CityJSON files.
Uses the building/tile/roof coverage inventory from script 02. Retains the
original polygon rings, holes, semantic surface type and full BAG building ID.
Output is a compact custom viewer-input JSON, not a CityJSON or glTF edition.
Coordinates are RD/NAP metres relative to a shared horizontal origin.
"""
import argparse
import csv
import gzip
import json
import math
import re
from collections import Counter
from pathlib import Path

FINAL=Path(__file__).resolve().parents[1]
OUT=FINAL/"models"/"3d"/"noetsele_lod22_geometry.json"
COVERAGE=FINAL/"data"/"processed"/"noetsele_roof_coverage.csv"
CAPACITY=FINAL/"data"/"processed"/"noetsele_pv_buildings.csv"
DEPTH={"MultiSurface":0,"CompositeSurface":0,"Solid":1,"MultiSolid":2,"CompositeSolid":2}

def key(value):
    m=re.fullmatch(r"(?:NL\.IMBAG\.Pand\.)?(\d{16})",str(value).strip())
    return m.group(1) if m else str(value).strip()

def read_tile(path):
    with path.open("rb") as f: compressed=f.read(2)==b"\x1f\x8b"
    with (gzip.open if compressed else open)(path,"rt",encoding="utf-8-sig") as f:
        doc=json.load(f)
    if doc.get("type")!="CityJSON":
        raise ValueError(f"{path.name}: expected CityJSON")
    crs=str(doc.get("metadata",{}).get("referenceSystem",""))
    if crs and not any(code in crs for code in ("7415","28992")):
        raise ValueError(f"Unexpected CRS: {crs}")
    if not crs: print("Warning: missing CRS metadata; assuming 3DBAG RD/NAP:",path.name)
    transform=doc.get("transform",{})
    scale=transform.get("scale",[1,1,1]);trans=transform.get("translate",[0,0,0])
    def vertex(index):
        if not isinstance(index,int) or index<0: raise ValueError("Invalid vertex index")
        raw=doc["vertices"][index]
        xyz=tuple(raw[i]*scale[i]+trans[i] for i in range(3))
        if not all(math.isfinite(x) for x in xyz): raise ValueError("Invalid coordinates")
        return xyz
    return doc["CityObjects"],vertex

def lod22(obj):
    return [g for g in obj.get("geometry",[]) if str(g.get("lod"))=="2.2"]

def parts(objects,root):
    # Same preference as script 02 so the roof inventory can be reconciled.
    result=[];visited={root};queue=list(objects[root].get("children",[]))
    while queue:
        oid=queue.pop()
        if oid in visited:continue
        visited.add(oid)
        child=objects.get(oid,{})
        if child.get("type")=="BuildingPart":
            if lod22(child):result.append((oid,child))
            else:queue.extend(child.get("children",[]))
    return result or [(root,objects[root])]

def polygons(geom):
    typ=geom["type"]
    if typ not in DEPTH:raise ValueError("Unsupported LoD 2.2 geometry: "+typ)
    sem=geom.get("semantics")
    def walk(b,v,depth):
        if not isinstance(b,list):raise ValueError("Invalid boundary nesting")
        if depth==0:
            # At surface level b is a list of polygon ring lists and v a scalar.
            if sem is not None and v is not None:
                if not isinstance(v,int) or not 0<=v<len(sem["surfaces"]):
                    raise ValueError("Invalid semantic index")
                name=sem["surfaces"][v].get("type","UnknownSurface")
            else:name="UnknownSurface"
            yield name,b
        else:
            if sem is not None and (not isinstance(v,list) or len(b)!=len(v)):
                raise ValueError("Boundary and semantic nesting mismatch")
            for i,child in enumerate(b):
                yield from walk(child,v[i] if sem is not None else None,depth-1)
    bounds=geom["boundaries"]; vals=sem["values"] if sem is not None else None
    # Surface collection adds one nesting level above individual surface rings.
    yield from walk(bounds,vals,DEPTH[typ]+1)

def inventory(coverage,capacity):
    with coverage.open(newline="",encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    wanted={}
    for r in rows:
        k=key(r["bag_id"])
        if k in wanted or r["building_found"]!="1" or int(r["invalid_roof_count"])!=0:
            raise ValueError("Invalid or duplicate roof inventory")
        wanted[k]=(r["bag_id"],r["source_tile"],int(r["roof_count"]))
    with capacity.open(newline="",encoding="utf-8-sig") as f:
        cap_ids={r["bag_id"] for r in csv.DictReader(f)}
    if cap_ids!={v[0] for v in wanted.values()}:
        raise ValueError("Building capacity and roof inventories differ")
    return wanted

def export(folder,wanted):
    paths={}
    for suffix in (".city.json.gz",".city.json"):
        for p in sorted(folder.rglob("*"+suffix)):
            paths[p.name[:-len(suffix)]]=p
    tiles={v[1] for v in wanted.values()}
    if not tiles<=paths.keys():raise ValueError("Missing original tiles: "+", ".join(sorted(tiles-paths.keys())))
    buildings=[];found=set();origin=None;counts=Counter()
    limits=[[math.inf]*3,[-math.inf]*3]
    for tile in sorted(tiles):
        objects,vertex=read_tile(paths[tile])
        before=len(buildings)
        for oid,obj in objects.items():
            if obj.get("type")!="Building":continue
            keys=(key(obj.get("attributes",{}).get("identificatie","")),key(oid))
            match=next((k for k in keys if k in wanted and wanted[k][1]==tile),None)
            if match is None:continue
            if match in found:raise ValueError("Duplicate selected building: "+oid)
            b_id,_,expected_roof=wanted[match]
            index_map={};vertices=[];surfaces=[];roofs=0
            def local_index(i):
                nonlocal origin
                if i not in index_map:
                    xyz=vertex(i)
                    if origin is None:origin=[math.floor(xyz[0]/1000)*1000,math.floor(xyz[1]/1000)*1000,0]
                    local=[round(xyz[j]-origin[j],3) for j in range(3)]
                    for j,v in enumerate(local):
                        limits[0][j]=min(limits[0][j],v);limits[1][j]=max(limits[1][j],v)
                    index_map[i]=len(vertices);vertices.append(local)
                return index_map[i]
            for part_id,part in parts(objects,oid):
                for geom in lod22(part):
                    for name,ring_list in polygons(geom):
                        if not ring_list:raise ValueError("Empty surface in "+b_id)
                        rings=[]
                        for ring in ring_list:
                            if not isinstance(ring,list):raise ValueError("Invalid ring in "+b_id)
                            ring=[local_index(i) for i in ring]
                            clean=[]
                            for i in ring:
                                if not clean or i!=clean[-1]:clean.append(i)
                            if clean and clean[0]==clean[-1]:clean.pop()
                            if len(set(clean))<3:raise ValueError("Degenerate ring in "+b_id)
                            rings.append(clean)
                        surfaces.append({"type":name,"rings":rings})
                        counts[name]+=1;roofs+=name=="RoofSurface"
            if not surfaces or roofs!=expected_roof:
                raise ValueError(f"{b_id}: roof reconciliation {roofs}/{expected_roof}; surfaces {len(surfaces)}")
            buildings.append({"bag_id":b_id,"source_tile":tile,"vertices":vertices,"surfaces":surfaces})
            found.add(match)
        print(f"{tile}: {len(buildings)-before} buildings")
    if len(found)!=len(wanted):raise ValueError(f"Missing LoD 2.2 buildings: {len(wanted)-len(found)}")
    if not buildings:raise ValueError("No selected geometry")
    return {"schema":"noetsele-lod22-polygons-v1","source":"3DBAG v2025.09.03",
            "attribution":"© 3DBAG by tudelft3d and 3DGI","license":"CC BY 4.0",
            "license_url":"https://docs.3dbag.nl/en/copyright/",
            "horizontal_crs":"EPSG:28992","vertical_reference":"NAP (source 3DBAG)",
            "origin_rd_nap_m":origin,"coordinate_precision_m":0.001,
            "coordinate_encoding":"local metres relative to origin; vertices [x,y,z]; surface rings index building-local vertices",
            "bounds_local_m":limits,"building_count":len(buildings),"surface_counts":dict(counts),
            "buildings":sorted(buildings,key=lambda r:r["bag_id"])}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiles",type=Path,help="Folder containing original CityJSON files (recursive)")
    args=parser.parse_args()
    folder=args.tiles or Path(input("Enter folder containing original 3DBAG CityJSON tiles: ").strip().strip('"'))
    if not folder.is_dir():raise ValueError("CityJSON folder does not exist")
    data=export(folder,inventory(COVERAGE,CAPACITY))
    OUT.parent.mkdir(parents=True,exist_ok=True)
    temp=OUT.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False),encoding="utf-8")
    temp.replace(OUT)
    print(f"Done: {data['building_count']} LoD 2.2 buildings.")
    print("Surface counts:",data["surface_counts"])
    print("Origin RD/NAP m:",data["origin_rd_nap_m"])
    print("Local bounds m:",data["bounds_local_m"])
    print(f"Saved: {OUT} ({OUT.stat().st_size/1024/1024:.2f} MiB)")
    print("All roof counts reconciled per building. Polygon rings/holes preserved; triangulation and viewer still pending.")

if __name__=="__main__":
    main()
