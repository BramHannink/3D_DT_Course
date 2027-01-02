"""Run the Noetsele viewer with periodic, validated forecast refreshes.

python -u final/code/21_run_auto_refresh.py
--interval-minutes 60 (default; minimum 15)
--refresh-now starts a background refresh immediately.
The browser checks for new snapshots every 30 seconds; the server stays online.
All refreshed data stays outside Git. Ctrl+C stops the viewer and refresh loop.
"""
import argparse
import importlib.util
import subprocess
import threading
from datetime import datetime,timezone
from pathlib import Path
from http.server import ThreadingHTTPServer

FINAL=Path(__file__).resolve().parents[1]
UTC=timezone.utc

def module(name,filename):
    spec=importlib.util.spec_from_file_location(name,FINAL/"code"/filename)
    if spec is None or spec.loader is None:raise RuntimeError("Missing "+filename)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

class Snapshot:
    """One immutable model dict per request; swap only after validation."""
    def __init__(self,data):
        self._data=data
        self._lock=threading.Lock()
    def get(self):
        with self._lock:return self._data
    def replace(self,data):
        with self._lock:self._data=data

def cancellable_run(stop,args,check=True):
    # Only the subprocess created for this refresh may be terminated.
    proc=subprocess.Popen(args)
    try:
        while True:
            if stop.is_set():
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                raise InterruptedError("Refresh stopped.")
            try:
                code=proc.wait(timeout=1)
                if check and code:raise subprocess.CalledProcessError(code,args)
                return subprocess.CompletedProcess(args,code)
            except subprocess.TimeoutExpired:continue
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()

def loop(stop,interval,immediate,refresh,api,state,expected):
    delay=0 if immediate else interval
    while not stop.wait(delay):
        try:
            print("\nAutomatic refresh started:",datetime.now(UTC).isoformat(),flush=True)
            snap=refresh.refresh(run=lambda args,check=True:cancellable_run(stop,args,check),api=api)
            candidate=api.load(snap/"data"/"processed")
            if set(candidate["buildings"])!=expected:
                raise ValueError("New snapshot building inventory differs.")
            if not stop.is_set():
                state.replace(candidate)
                print("New snapshot activated:",snap.name,flush=True)
                print("The open browser will reload automatically within 30 seconds.",flush=True)
        except InterruptedError:
            if stop.is_set():break
            raise
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
            print("Refresh failed; retaining previous snapshot:",exc,flush=True)
        delay=interval
        if not stop.is_set():print(f"Next refresh attempt in {interval/60:g} minutes.",flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval-minutes",type=int,default=60)
    parser.add_argument("--refresh-now",action="store_true")
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    if args.interval_minutes<15:parser.error("--interval-minutes must be at least 15")
    refresh=module("noetsele_refresh","20_refresh_forecasts.py")
    viewer=module("noetsele_viewer","18_serve_viewer.py")
    api=viewer.existing_api()
    api.ROUTES["/api/v1/geometry"]="Selected LoD 2.2 polygon geometry with BAG IDs"
    pointer=refresh.ROOT/"latest.json"
    initial=refresh.latest(refresh.ROOT)/"data"/"processed" if pointer.exists() else api.BASE
    data=api.load(initial)
    raw,geo=viewer.geometry_payload(viewer.GEOMETRY,data["buildings"])
    html=viewer.VIEWER.read_bytes()
    state=Snapshot(data);stop=threading.Event()
    server=ThreadingHTTPServer(("127.0.0.1",args.port),viewer.handler(api,state.get,html,raw))
    expired=datetime.now(UTC)>=datetime.fromisoformat(data["window_end_utc"])
    immediate=args.refresh_now or expired or not pointer.exists()
    print("Initial data:",initial)
    print(f"Viewer: http://127.0.0.1:{server.server_port}/viewer")
    print(f"Automatic refresh interval: {args.interval_minutes} minutes after each attempt.")
    print("Initial refresh:", "now" if immediate else "after interval")
    print("Keep PowerShell open. Ctrl+C stops the local service.",flush=True)
    worker=threading.Thread(target=loop,args=(stop,args.interval_minutes*60,immediate,refresh,api,state,set(data["buildings"])),name="forecast-refresh")
    worker.start()
    try:server.serve_forever()
    except KeyboardInterrupt:print("\nStopping viewer and refresh loop...",flush=True)
    finally:
        stop.set()
        server.server_close()
        worker.join()
        print("Stopped.")

if __name__=="__main__":
    main()
