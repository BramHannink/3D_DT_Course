"""Serve the local interactive 3D viewer and the existing Noetsele REST API.
Run outside QGIS: python -u final/code/18_serve_viewer.py
Requires script 17 output and the existing script 16 input CSVs. The browser
loads pinned Three.js modules from jsDelivr; internet access is required.
No additional Python packages. Localhost only. Ctrl+C stops the process.
"""
import argparse
import importlib.util
import json
from pathlib import Path
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer

FINAL=Path(__file__).resolve().parents[1]
VIEWER=FINAL/"viewer"/"index.html"
GEOMETRY=FINAL/"models"/"3d"/"noetsele_lod22_geometry.json"

def existing_api():
    spec=importlib.util.spec_from_file_location("noetsele_api",FINAL/"code"/"16_serve_api.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Missing script 16.")
    api=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    return api

def geometry_payload(path,building_ids):
    raw=path.read_bytes()
    g=json.loads(raw)
    if g.get("schema")!="noetsele-lod22-polygons-v1":
        raise ValueError("Unexpected geometry schema; rerun script 17.")
    actual=[r["bag_id"] for r in g["buildings"]]
    if len(actual)!=len(set(actual)) or set(actual)!=set(building_ids) or g["building_count"]!=len(actual):
        raise ValueError("Geometry and energy API building inventories differ.")
    return raw,g

def handler(api,data,html,geometry):
    parent=api.handler(data)
    class ViewerHandler(parent):
        def do_GET(self):
            path=urlsplit(self.path).path.rstrip("/") or "/"
            if path in ("/viewer","/viewer/index.html"):
                raw,content=html,"text/html; charset=utf-8"
            elif path=="/api/v1/geometry":
                raw,content=geometry,"application/json; charset=utf-8"
            else:
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type",content)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers()
            self.wfile.write(raw)
    return ViewerHandler

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--data-dir",type=Path,help="Use a complete local refreshed snapshot instead of committed evidence CSVs.")
    args=parser.parse_args()
    api=existing_api()
    api.ROUTES["/api/v1/geometry"]="Selected LoD 2.2 polygon geometry with BAG IDs"
    data=api.load(args.data_dir.resolve() if args.data_dir else api.BASE)
    raw,geo=geometry_payload(GEOMETRY,data["buildings"])
    html=VIEWER.read_bytes()
    server=ThreadingHTTPServer(("127.0.0.1",args.port),handler(api,data,html,raw))
    print("Data directory:",args.data_dir.resolve() if args.data_dir else api.BASE)
    print("Geometry/energy ID match:",geo["building_count"],"buildings.")
    print("Surface counts:",geo["surface_counts"])
    print(f"Viewer: http://127.0.0.1:{server.server_port}/viewer")
    print(f"API:    http://127.0.0.1:{server.server_port}/api/v1")
    print("Local only. Browser needs access to pinned Three.js CDN. Ctrl+C to stop.",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:print("\nServer stopped.")
    finally:server.server_close()

if __name__=="__main__":
    main()
