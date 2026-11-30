"use strict";
(() => {
 const el=id=>document.getElementById(id), q=el("chart-question");if(!q)return;
 const second=el("chart-second"), status=el("chart-status"), results=el("chart-results"), start=el("chart-start"), end=el("chart-end"), range=el("chart-range");
 let types={},seq=0,ready=false;
 const severity=["None","Mild","Moderate","Severe"];
 const categories={exercise:["No","Yes"],mood:["Very low","Low","Neutral","Good","Very good"],connection:["Not at all","Slightly","Moderately","Very"],yesno:["No","Yes"],social:["No","Online","In person","Both","Yes"],period:["None","Period","Spotting","Unexpected"],uti:["None","Suspected","Confirmed","Symptoms","Resolved"],libido:["Low","Usual","Higher","Fluctuating"],date:["Start","End"]};
 function add(parent,tag,text){const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;}
 function svg(parent,tag,attrs){const n=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);parent.append(n);return n;}
 function localDate(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");}
 function dates(){if(range.value==="custom")return;const d=new Date();end.value=localDate(d);d.setDate(d.getDate()-Number(range.value)+1);start.value=localDate(d);}
 dates();range.addEventListener("change",dates);
 function isSeverity(name){return ["severity","sleep"].includes(types[name]);}
 function syncSecond(){second.disabled=!isSeverity(q.value);if(second.disabled||second.value===q.value)second.value="";}
 q.addEventListener("change",syncSecond);
 async function init(){
   if(ready)return;
   try{const r=await fetch("/private-health-api/chart-questions",{cache:"no-store"});if(!r.ok)throw Error();types=(await r.json()).questions;
     q.replaceChildren();for(const name of Object.keys(types))add(q,"option",name);
     for(const name of Object.keys(types).filter(isSeverity))add(second,"option",name);
     q.value="Fatigue / lacking in energy";syncSecond();ready=true;
   }catch(_){status.textContent="Could not load questions. Reopen Calendar & Trends to retry.";}
 }
 el("insights-tab").addEventListener("click",init);
 // Render numeric series as lines with gaps, and unordered categories as separate marker lanes.
 function render(rows,names,hours=false){
   const kind=hours?"hours":types[names[0]], levels=kind==="severity"||kind==="sleep"?severity:categories[kind];
   const value=(row,name)=>{const e=row.values[name];if(!e)return null;if(hours)return e.hours??null;if(kind==="date")return levels.indexOf(e.detail);return levels?levels.indexOf(e.value):e.value;};
   const all=rows.flatMap(r=>names.map(n=>value(r,n))).filter(v=>v!==null&&v>=0);
   const numeric=!levels, ordered=numeric||["severity","sleep"].includes(kind);
   const low=levels?0:kind==="hours"?0:all.length?Math.floor(Math.min(...all)-.5):0;
   const high=levels?levels.length-1:kind==="hours"?24:all.length?Math.ceil(Math.max(...all)+.5):1;
   const width=Math.max(560,rows.length*14+125), left=105, bottom=190;
   add(results,"h3",hours?"Hours slept":names.join(" / ")+(kind==="weight"?" (kg)":kind==="minutes"?" (minutes)":""));
   const graph=svg(results,"svg",{viewBox:"0 0 "+width+" 230",width,role:"img","aria-label":names.join(" and ")+" daily chart"});
   const y=v=>bottom-(v-low)*155/(high-low||1),x=i=>left+i*(width-left-20)/Math.max(1,rows.length-1);
   const ticks=levels?levels.map((label,i)=>[i,label]):Array.from({length:5},(_,i)=>[low+(high-low)*i/4,(low+(high-low)*i/4).toFixed(1)]);
   for(const [v,label] of ticks){svg(graph,"line",{x1:left,x2:width-15,y1:y(v),y2:y(v),stroke:"currentColor",opacity:.15});svg(graph,"text",{x:left-7,y:y(v)+4,"text-anchor":"end","font-size":11,fill:"currentColor"}).textContent=label;}
   const colors=["#2879a8","#b05b35"];
   names.forEach((name,j)=>{
     let prev=null;
     rows.forEach((row,i)=>{const v=value(row,name);if(v===null||v<0){prev=null;return;}
       if(ordered&&prev)svg(graph,"line",{x1:prev[0],y1:prev[1],x2:x(i),y2:y(v),stroke:colors[j],"stroke-width":2});
       const dot=svg(graph,"circle",{cx:x(i),cy:y(v),r:4,fill:colors[j]});svg(dot,"title",{}).textContent=row.day+" "+name+": "+(levels?levels[v]:v)+(kind==="date"?" (event date "+row.values[name].value+")":kind==="exercise"&&row.values[name].detail?" ("+row.values[name].detail+")":"");prev=[x(i),y(v)];
     });
     add(results,"p",(j===0?"Blue: ":"Orange: ")+name+" — "+rows.filter(r=>value(r,name)!==null&&value(r,name)>=0).length+"/"+rows.length+" recorded days");
   });
   rows.forEach((r,i)=>{if(i%Math.max(1,Math.ceil(rows.length/12))===0||i===rows.length-1)svg(graph,"text",{x:x(i),y:212,"text-anchor":"middle","font-size":10,fill:"currentColor"}).textContent=r.day.slice(5);});
   // Summarise actual observations, not missing days, by calendar month and seven-day blocks.
   for(const name of names){
     const details=add(results,"details","");add(details,"summary",name+" — weekly and monthly summaries"+(hours?" (hours)":""));
     for(const mode of ["Weekly (from selected start)","Monthly"]){
       add(details,"h4",mode);const buckets=new Map();
       rows.forEach((r,i)=>{const key=mode==="Monthly"?r.day.slice(0,7):rows[i-i%7].day;if(!buckets.has(key))buckets.set(key,[]);buckets.get(key).push(r);});
       for(const [key,group] of buckets){const vals=group.map(r=>value(r,name)).filter(v=>v!==null&&v>=0);let summary="No recorded answers";
         if(vals.length)summary=ordered?"Average "+(vals.reduce((a,b)=>a+b,0)/vals.length).toFixed(2):levels.map((l,i)=>l+": "+vals.filter(v=>v===i).length).join(" · ");
         add(details,"p",key+" — "+summary+" · "+vals.length+"/"+group.length+" days recorded");
       }
     }
   }
 }
 for(const control of [q,second,start,end,range,el("chart-overlays")])control.addEventListener("change",()=>{seq++;results.replaceChildren();status.textContent="Select Show chart to update.";});
 el("chart-load").addEventListener("click",async()=>{
   await init();if(!ready)return;
   const ticket=++seq,names=[q.value];if(!second.disabled&&second.value&&second.value!==q.value)names.push(second.value);
   results.replaceChildren();status.textContent="Loading recorded answers…";
   try{const params=new URLSearchParams({start:start.value,end:end.value,overlays:el("chart-overlays").checked?"1":"0"});names.forEach(n=>params.append("question",n));
     const r=await fetch("/private-health-api/chart-data?"+params,{cache:"no-store"});if(!r.ok)throw Error();const data=await r.json();if(ticket!==seq)return;
     render(data.rows,names);if(types[names[0]]==="sleep")render(data.rows,[names[0]],true);
     if(data.rows.some(r=>r.overlays)){
       add(results,"h3","Activity timeline — actual activity dates");
       const table=add(results,"table","");table.className="insight-plot";
       const head=table.insertRow();add(head,"th","Factor");for(const row of data.rows)add(head,"th",row.day.slice(5));
       for(const factor of ["Work","Socialising","Nap","Alcohol","Bleeding","Daily exercise","Exercise","Medication / supplement changes"]){
         const tr=table.insertRow();add(tr,"th",factor);
         for(const row of data.rows){const value=row.overlays?.[factor];const cell=tr.insertCell();cell.textContent=value??"—";cell.title=row.day+": "+(value??(factor==="Medication / supplement changes"?"No recorded change":"Not recorded"));if(value&&value!=="No"&&value!=="None")cell.className="insight-point";}
       }
       add(results,"p","Dash means not recorded, or no recorded medication change. No and None are explicit answers.");
     }
     status.textContent="Recorded answers only. Scroll across longer charts.";
   }catch(_){if(ticket===seq)status.textContent="Could not load chart. Check dates (maximum 366 days, ending today or earlier).";}
 });
})();
