"use strict";
(()=>{
 const el=id=>document.getElementById(id), load=el("refresh-load");if(!load)return;
 const status=el("refresh-status"), results=el("refresh-results"), month=el("refresh-month"), calendar=el("refresh-calendar"), detail=el("refresh-day-detail");
 let rows=[], seq=0;
 const add=(p,t,v)=>{const n=document.createElement(t);n.textContent=v;p.append(n);return n;};
 const specs=[
 ["Alcohol yesterday","No","Yes",v=>v],
 ["Socialising yesterday","No","Yes",v=>v==="No"?"No":"Yes"],
 ["Exercise yesterday","No","Yes",v=>v],
 ["Work yesterday","No","Yes",v=>v],
 ["Nap yesterday","No","Yes",v=>v],
 ["Stress yesterday","None / Mild","Moderate / Severe",v=>["None","Mild"].includes(v)?"None / Mild":"Moderate / Severe"],
 ["Outdoor time yesterday","Under 30 min","30+ min",v=>v<30?"Under 30 min":"30+ min"],
 ["Insomnia (morning diary)","None / Mild","Moderate / Severe",v=>["None","Mild"].includes(v)?"None / Mild":"Moderate / Severe"],
 ["Sleep hours (morning diary)","Outside 7–9 hours","7–9 hours",v=>v>=7&&v<=9?"7–9 hours":"Outside 7–9 hours"],
 ["Bleeding yesterday","None","Bleeding",v=>v==="None"?"None":"Bleeding"]
 ];
 function render(){
 results.replaceChildren();const rated=rows.filter(r=>["Yes","No"].includes(r.refreshed)), yes=rated.filter(r=>r.refreshed==="Yes").length;
 add(results,"h3",rated.length?Math.round(100*yes/rated.length)+"% refreshed · "+yes+"/"+rated.length+" mornings":"No refreshed mornings recorded yet");
 const comparisons=specs.map(([name,a,b,group])=>{
 const groups=[a,b].map(label=>{const r=rated.filter(r=>r.factors[name]!=null&&group(r.factors[name])===label);return {label,n:r.length,y:r.filter(x=>x.refreshed==="Yes").length};});
 const rates=groups.map(g=>g.n?100*g.y/g.n:null);
 return {name,groups,rates,limited:groups.some(g=>g.n<5),diff:rates.every(v=>v!==null)?rates[1]-rates[0]:null};
 }).sort((a,b)=>Number(a.limited)-Number(b.limited)||Math.abs(b.diff??0)-Math.abs(a.diff??0));
 for(const c of comparisons){const box=add(results,"div","");box.className="impact-result";add(box,"strong",c.name);
 c.groups.forEach((g,i)=>{add(box,"p",g.label+": "+(g.n?Math.round(c.rates[i])+"% refreshed ("+g.y+"/"+g.n+")":"No recorded mornings"));if(g.n){const bar=add(box,"progress","");bar.max=100;bar.value=c.rates[i];bar.setAttribute("aria-label",g.label+" refreshed percentage");}});
 add(box,"p",c.limited?"Limited observations — need at least five mornings in each group":Math.abs(c.diff).toFixed(0)+" percentage points difference; higher with "+c.groups[c.diff>=0?1:0].label);
 }
 add(results,"p","Associations only, not causes. Missing answers excluded. Sleep assumes the morning diary describes the preceding night.");
 }
 function draw(){calendar.replaceChildren();detail.textContent="Select a day to see recorded factors.";const [y,m]=month.value.split("-").map(Number);if(!y||!m)return;
 for(const d of ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"])add(calendar,"span",d);
 for(let i=0;i<(new Date(y,m-1,1).getDay()+6)%7;i++)add(calendar,"span","");
 for(let i=1;i<=new Date(y,m,0).getDate();i++){const date=month.value+"-"+String(i).padStart(2,"0"),r=rows.find(x=>x.day===date),v=r?.refreshed;
 const b=add(calendar,"button",i+(v==="Yes"?" ✓":v==="No"?" ×":""));b.type="button";b.style.background=v==="Yes"?"#28754c":v==="No"?"#a43c3c":"#666";b.style.color="white";b.setAttribute("aria-label",date+" "+(v==="Yes"?"Refreshed":v==="No"?"Not refreshed":"Not recorded or outside selected range"));
 b.onclick=()=>{detail.textContent=date+": "+(v==="Yes"?"Refreshed":v==="No"?"Not refreshed":"No rating available")+(r?" · "+Object.entries(r.factors).filter(([,v])=>v!=null).map(([k,v])=>k+": "+v).join(" · "):"");};
 }}
 async function fetchRows(days){const r=await fetch("/private-health-api/refreshed/"+days,{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw Error();return (await r.json()).rows;}
 async function run(){const ticket=++seq;status.textContent="Loading recorded mornings…";results.replaceChildren();try{const data=await fetchRows(el("refresh-days").value);if(ticket!==seq)return;rows=data;render();status.textContent="Comparing recorded mornings.";}catch(e){if(ticket===seq)status.textContent="Could not load patterns. Try again.";}}
 let calendarSeq=0;
 async function cal(){const ticket=++calendarSeq;try{const data=await fetchRows(180);if(ticket!==calendarSeq)return;rows=data;draw();}catch(e){if(ticket===calendarSeq)detail.textContent="Could not load calendar.";}}
 const now=new Date();month.value=now.getFullYear()+"-"+String(now.getMonth()+1).padStart(2,"0");month.onchange=cal;
 load.onclick=run;el("impact-tab").addEventListener("click",run);el("insights-tab").addEventListener("click",cal);
})();
