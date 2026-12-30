"""Generate an evidence figure for the stored Noetsele energy-balance snapshot.
Run outside QGIS: python -u final/code/14_plot_energy_balance.py
Uses only the Python standard library. SVG saved to final/media/screenshots.
"""
import csv
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "media/screenshots/07_energy_balance.svg"
COL = {"ink":"#172b39","muted":"#526575","grid":"#dce4e9","demand":"#314f82",
       "pv":"#128267","import":"#859ab3","export":"#b66a24","price":"#7851a0"}

def read(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def num(row, name):
    v = float(row[name])
    if not math.isfinite(v):
        raise ValueError(f"Nonfinite {name}")
    return v

def figure(hourly, summary):
    rows = [r for r in hourly if r["demand_scenario"] == "central"
            and r["pv_capacity_fraction_pct"] == "100"]
    sums = sorted((r for r in summary if r["demand_scenario"] == "central"),
                  key=lambda r:int(r["pv_capacity_fraction_pct"]))
    if len(rows) != 48 or [int(r["pv_capacity_fraction_pct"]) for r in sums] != [0,25,50,100]:
        raise ValueError("Missing central scenario rows; run script 13.")
    times = [datetime.fromisoformat(r["timestamp_utc"]) for r in rows]
    if any(t.utcoffset()!=timedelta(0) or t!=times[0]+timedelta(hours=i)
           for i,t in enumerate(times)):
        raise ValueError("Expected contiguous UTC forecast hours.")
    demand = [num(r,"demand_kwh")/1000 for r in rows]
    pv = [num(r,"generation_kwh")/1000 for r in rows]
    price = [num(r,"day_ahead_eur_kwh")*1000 if r["price_status"]=="available" else None for r in rows]
    for k in ("demand_kwh","generation_kwh","district_matched_kwh","residual_import_kwh","residual_export_kwh"):
        if abs(sum(num(r,k) for r in rows)-num(sums[-1],k))>0.01:
            raise ValueError("Summary does not match hourly data.")
    if sum(p is not None for p in price)!=int(sums[-1]["priced_hours"]):
        raise ValueError("Inconsistent price coverage.")

    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1030" viewBox="0 0 1200 1030" role="img" aria-labelledby="title desc">',
         '<title id="title">Noetsele: 48-hour electricity balance and prices</title>',
         '<desc id="desc">Central demand, full screened PV scenario, market prices and capacity comparison.</desc>',
         '<rect width="1200" height="1030" fill="#ffffff"/>',
         '<g font-family="Arial, Helvetica, sans-serif">']
    def txt(x,y,t,size=14,color="ink",weight=400,anchor="start"):
        s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{COL.get(color,color)}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(t))}</text>')
    def line(x1,y1,x2,y2,c="grid",w=1,dash=""):
        s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{COL.get(c,c)}" stroke-width="{w}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    def rect(x,y,w,h,c,op=1):
        s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{COL.get(c,c)}" opacity="{op}"/>')
    def legend(x,y,c,label):
        line(x,y-5,x+30,y-5,c,4)
        txt(x+39,y,label,14)
    def step(values,x,y,c):
        # Each value is the average for one complete hour. Break at missing values.
        segments=[]; path=[]
        for i,v in enumerate(values):
            if v is None:
                if path: segments.append(path); path=[]
                continue
            if not path: path=[f"M {x(i):.2f} {y(v):.2f}"]
            else: path.append(f"V {y(v):.2f}")
            path.append(f"H {x(i+1):.2f}")
        if path: segments.append(path)
        for seg in segments:
            s.append(f'<path d="{" ".join(seg)}" fill="none" stroke="{COL[c]}" stroke-width="2.7" stroke-linejoin="round"/>')
    def axis(top,bottom,lo,hi,ticks,unit):
        left,right=104,1150
        x=lambda i:left+(right-left)*i/48
        y=lambda val:bottom-(bottom-top)*(val-lo)/(hi-lo)
        txt(left,top-12,unit,13,"muted")
        for tick in ticks:
            yy=y(tick);line(left,yy,right,yy)
            txt(left-12,yy+5,f"{tick:g}",13,"muted",anchor="end")
        for i in range(0,49,6):
            xx=x(i);line(xx,top,xx,bottom,"grid",1,"3 5")
            t=times[0]+timedelta(hours=i)
            txt(xx,bottom+22,t.strftime("%d %b %H:%M"),12,"muted",anchor="middle")
        return x,y
    start=times[0]; end=times[-1]+timedelta(hours=1)
    txt(42,43,"Noetsele | 48-hour electricity balance",30,"ink",700)
    txt(42,70,f"{start:%d %b %Y %H:%M} – {end:%d %b %Y %H:%M} UTC  •  Central demand scenario",15,"muted")
    txt(42,108,"1  Hourly demand and PV generation",21,"ink",700)
    legend(670,108,"demand","Estimated demand")
    legend(920,108,"pv","100% screened PV capacity")
    hi=max(0.5,math.ceil(max(demand+pv)*2)/2)
    x,y=axis(150,343,0,hi,[hi*i/4 for i in range(5)],"Hourly average power (MW)")
    for i,(d,g) in enumerate(zip(demand,pv)):
        if g>d: rect(x(i),y(g),x(i+1)-x(i),y(d)-y(g),"pv",0.15)
    step(demand,x,y,"demand");step(pv,x,y,"pv")
    txt(42,394,"2  Dutch day-ahead wholesale prices",21,"ink",700)
    available=[p for p in price if p is not None]
    lo=min(0,math.floor(min(available,default=0)/50)*50)
    hi=max(50,math.ceil(max(available,default=0)/50)*50)
    if lo==hi: hi=lo+50
    x,y=axis(435,590,lo,hi,[lo+(hi-lo)*i/4 for i in range(5)],"EUR/MWh")
    for i,p in enumerate(price):
        if p is None: rect(x(i),435,x(i+1)-x(i),155,"#e7ebef")
    step(price,x,y,"price")
    txt(42,640,f"Available prices: {len(available)}/48 hours. Grey = unavailable; no extrapolation.",14,"muted")
    txt(42,683,"3  Comparison of PV capacity scenarios",21,"ink",700)
    legend(620,683,"pv","District-matched demand")
    legend(890,683,"import","Residual import")
    maxd=max(num(r,"demand_kwh") for r in sums)/1000
    left=147; span=690
    for i,r in enumerate(sums):
        yy=724+i*49
        adoption=int(r["pv_capacity_fraction_pct"])
        m=num(r,"district_matched_kwh")/1000; imp=num(r,"residual_import_kwh")/1000
        exp=num(r,"residual_export_kwh")/1000
        txt(left-17,yy+16,f"{adoption}%",16,"ink",700,"end")
        rect(left,yy,span*m/maxd,22,"pv")
        rect(left+span*m/maxd,yy,span*imp/maxd,22,"import")
        txt(left+span+14,yy+16,f"{num(r,'demand_matched_pct'):.1f}% matched",14,"ink",700)
        txt(1010,yy+16,f"{exp:.2f} MWh export",14,"export")
    txt(left,922,f"Each bar represents the same {maxd:.2f} MWh modelled demand over 48 hours.",14,"muted")
    line(42,943,1150,943)
    txt(42,966,"Modelled district-level matching, not measured consumption or physical grid flows. PV fractions are of screened capacity.",13,"muted")
    txt(42,987,"Sources: CBS, Energiedatawijzer, BAG, 3DBAG, Open-Meteo and Bundesnetzagentur | SMARD.de (CC BY 4.0).",13,"muted")
    txt(42,1008,"Wholesale prices exclude retail taxes and charges; demand reference excludes holiday-specific and current-temperature effects.",13,"muted")
    s.append("</g></svg>")
    return "\n".join(s)

def main():
    data=BASE/"data/processed"
    svg=figure(read(data/"noetsele_energy_balance_hourly.csv"),
               read(data/"noetsele_energy_balance_summary.csv"))
    OUT.parent.mkdir(parents=True,exist_ok=True)
    temp=OUT.with_suffix(".svg.tmp")
    temp.write_text(svg,encoding="utf-8")
    temp.replace(OUT)
    print("Saved:",OUT)
    print("Figure uses the central demand scenario, the stored 48-hour snapshot and four uniform capacity fractions.")

if __name__=="__main__":
    main()
