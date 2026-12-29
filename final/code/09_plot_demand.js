// Generate the SVG figure from committed model outputs. No third-party packages.
// Run from the repository root: node final/code/09_plot_demand.js
const fs = require('node:fs');
const path = require('node:path');
function createDemandFigure(csv){
 const rows=csv.trim().split(/\r?\n/).slice(1).map(l=>l.split(","));
 const m=Array(12).fill(0),d=Array(24).fill(0),w=Array(24).fill(0),s=Array(24).fill(0),wc=Array(24).fill(0),sc=Array(24).fill(0),dc=Array(24).fill(0);
 let total=0,peak=0;
 if(rows.length!==8760)throw Error("Expected 8760 hourly rows");
 for(let i=0;i<rows.length;i++){const r=rows[i],t=new Date(r[0]),v=Number(r[6]);if(t.getTime()!==Date.UTC(2023,0,1)+i*3600000||!Number.isFinite(v)||v<0)throw Error("Invalid hour or central demand");const mo=t.getUTCMonth(),hour=t.getUTCHours();total+=v;peak=Math.max(peak,v);m[mo]+=v/1000;d[hour]+=v;dc[hour]++;if([11,0,1].includes(mo)){w[hour]+=v;wc[hour]++}if([5,6,7].includes(mo)){s[hour]+=v;sc[hour]++}}
 const daily=d.map((x,i)=>x/dc[i]),winter=w.map((x,i)=>x/wc[i]),summer=s.map((x,i)=>x/sc[i]);
 const ink="#183349",muted="#526575",grid="#dce6ed",blue="#246c9b",orange="#bd6a1a",teal="#007c79";
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="920" viewBox="0 0 1200 920" role="img" aria-labelledby="title description"><title id="title">Noetsele residential electricity demand, 2023 central scenario</title><desc id="description">Monthly totals, average daily profile, and winter versus summer daily profiles. Modelled scenario, not measured consumption.</desc><rect width="1200" height="920" fill="#ffffff"/><style>text{font-family:Arial,Helvetica,sans-serif;fill:${ink};font-size:17px}.muted{fill:${muted};font-size:15px}.section{font-size:23px;font-weight:bold}.tick{font-size:15px;fill:${muted}}</style>`;
 const txt=(x,y,t,cls="",a="start",extra="")=>`<text x="${x}" y="${y}" class="${cls}" text-anchor="${a}" ${extra}>${t}</text>`;
 svg+=txt(40,52,"Noetsele | Residential electricity demand","section","start",'style="font-size:33px"')+txt(40,82,"2023 • Central scenario (CBS grid-delivery reference + 20% illustrative uplift)","muted");
 svg+=`<rect x="40" y="106" width="555" height="76" rx="8" fill="#edf5f8"/><rect x="605" y="106" width="555" height="76" rx="8" fill="#edf5f8"/>`;
 svg+=txt(58,132,"Annual demand","muted")+txt(58,163,`${(total/1e6).toFixed(2)} GWh`,"section")+txt(623,132,"Maximum hourly average power","muted")+txt(623,163,`${(peak/1000).toFixed(2)} MW`,"section");
 svg+=txt(40,222,"Monthly electricity demand (MWh)","section");
 const x0=78, y0=246, W=1076,H=236;
 for(let v=0;v<=600;v+=150){const yy=y0+H-v/600*H;svg+=`<line x1="${x0}" y1="${yy}" x2="${x0+W}" y2="${yy}" stroke="${grid}"/>`+txt(x0-10,yy+5,String(v),"tick","end")}
 const labels=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
 for(let i=0;i<12;i++){const x=x0+(i+.5)*W/12,bh=m[i]/600*H;svg+=`<rect x="${x-27}" y="${y0+H-bh}" width="54" height="${bh}" rx="3" fill="${blue}"/>`+txt(x,y0+H-bh-8,Math.round(m[i]),"tick","middle")+txt(x,y0+H+24,labels[i],"tick","middle")}
 function panel(x,y,width,title,series){
   let result=txt(x,y,title,"section");const left=x+44,top=y+40,pw=width-55,ph=210,max=1200;
   for(let v=0;v<=1200;v+=300){const yy=top+ph-v/max*ph;result+=`<line x1="${left}" y1="${yy}" x2="${left+pw}" y2="${yy}" stroke="${grid}"/>`+txt(left-8,yy+5,String(v),"tick","end")}
   for(const i of [0,4,8,12,16,20,23])result+=txt(left+pw*i/23,top+ph+22,String(i).padStart(2,"0"),"tick","middle");
   series.forEach(z=>{const points=z.values.map((v,i)=>`${(left+pw*i/23).toFixed(2)},${(top+ph-v/max*ph).toFixed(2)}`).join(" ");result+=`<polyline points="${points}" fill="none" stroke="${z.color}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>`});
   result+=txt(left+pw/2,top+ph+45,"Hour of day (UTC)","muted","middle");
   series.forEach((z,i)=>{const xx=left+i*220;result+=`<line x1="${xx}" y1="${y+21}" x2="${xx+24}" y2="${y+21}" stroke="${z.color}" stroke-width="4"/>`+txt(xx+31,y+26,z.label,"muted")});
   return result;
 }
 svg+=panel(40,554,545,"Mean daily power (kW)",[{label:"Annual mean",values:daily,color:blue}]);
 svg+=panel(620,554,540,"Winter vs. summer (kW)",[{label:"Winter (Dec–Feb)",values:winter,color:teal},{label:"Summer (Jun–Aug)",values:summer,color:orange}]);
 svg+=txt(40,878,"Source: CBS 85999NED · Energiedatawijzer E1A 2023 v1.02 · BAG dwelling inventory · script 08.","muted");
 svg+=txt(40,901,"Modelled residential demand; 20% uplift is uncalibrated. Winter/summer grouped by UTC month. Not measured load.","muted")+"</svg>\n";
 return svg;
}
const finalDir=path.resolve(__dirname,'..');
const csv=fs.readFileSync(path.join(finalDir,'data/processed/noetsele_demand_hourly_2023.csv'),'utf8');
const output=path.join(finalDir,'media/screenshots/05_demand_profiles.svg');
fs.writeFileSync(output,createDemandFigure(csv));
console.log('Saved:', output);
