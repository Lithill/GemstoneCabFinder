"use strict";
(()=>{
 const el=id=>document.getElementById(id), button=el("wellbeing-load");if(!button)return;
 const results=el("wellbeing-results"),status=el("wellbeing-status");
 const add=(p,t,v)=>{const n=document.createElement(t);n.textContent=v;p.append(n);return n;};
 let seq=0;
 async function load(){
 const ticket=++seq;results.replaceChildren();status.textContent="Looking for patterns across your recorded outcomes…";
 try{
 const params=new URLSearchParams();if(el("experiment-start").value){params.set("experiment_start",el("experiment-start").value);params.set("experiment_length",el("experiment-length").value);}
 const r=await fetch("/private-health-api/wellbeing/"+el("wellbeing-days").value+"?"+params,{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw Error();
 const data=await r.json();if(ticket!==seq)return;
 const groups=new Map();
 for(const row of data.rows){if(!groups.has(row.factor))groups.set(row.factor,[]);groups.get(row.factor).push(row);}
 const categories={"Mixed associations":[],"Better outcomes":[],"Worse outcomes":[]};
 for(const [name,rows] of groups){
 const all=rows.flatMap(r=>r.findings),positive=all.some(f=>f.difference>0),negative=all.some(f=>f.difference<0);
 categories[positive&&negative?"Mixed associations":positive?"Better outcomes":"Worse outcomes"].push([name,rows]);
 }
 for(const [category,items] of Object.entries(categories)){
 if(!items.length)continue;add(results,"h3",category);
 for(const [name,rows] of items){
 const box=add(results,"details","");box.className="health-tool";
 const count=new Set(rows.flatMap(r=>r.findings.map(f=>f.outcome))).size;
 add(box,"summary",name+" · "+count+" outcomes");
 for(const row of rows){
 add(box,"h4",row.group+" vs "+row.baseline+" · "+(row.lag===null?"Before / after":row.lag?row.lag+" day(s) later":"Same diary day"));
 for(const f of row.findings){const p=add(box,"p",(f.difference>0?"Better: ":"Worse: ")+f.outcome+" · "+Math.abs(f.difference)+" "+f.unit+" ("+f.a_n+" vs "+f.b_n+" days) · "+f.consistency);p.style.borderLeft="4px solid "+(f.difference>0?"#39966d":"#b84b4b");p.style.paddingLeft="8px";}
 }
 }
 }
 status.textContent=groups.size?groups.size+" factors with preliminary patterns. Expand a factor to see evidence and timing.":"No comparisons met the observation and difference thresholds. This does not establish that factors have no effect.";
 }catch(e){if(ticket===seq)status.textContent="Could not load wellbeing patterns. Try again.";}
 }
 button.onclick=load;el("impact-tab").addEventListener("click",load);
})();
