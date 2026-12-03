"use strict";
(()=>{
 const el=id=>document.getElementById(id), button=el("wellbeing-load");if(!button)return;
 const results=el("wellbeing-results"),status=el("wellbeing-status"),nav=el("wellbeing-factors"),outcome=el("wellbeing-outcome"),lag=el("wellbeing-lag");
 const add=(p,t,v)=>{const n=document.createElement(t);n.textContent=v;p.append(n);return n;};
 const categories={"All factors":()=>true,"Exercise":n=>["Exercise","Running","Weight training","Swimming","Other"].includes(n),"Sleep":n=>n.startsWith("Sleep"),"Medication & supplements":n=>/^(Medication|Supplement):/.test(n),"Alcohol":n=>n==="Alcohol","Work & socialising":n=>["Work","Socialising"].includes(n),"Outdoor time":n=>n==="Outdoor time","Naps":n=>n==="Nap","Menstrual cycle":n=>n==="Menstrual bleeding","My experiment":n=>n==="Personal experiment"};
 let selected="All factors",rows=[],seq=0;
 for(const name of Object.keys(categories)){const b=add(nav,"button",name);b.type="button";b.setAttribute("aria-pressed",String(name===selected));b.onclick=()=>{selected=name;for(const x of nav.children)x.setAttribute("aria-pressed",String(x===b));render();};}
 function render(){
 results.replaceChildren();
 const filtered=rows.filter(r=>categories[selected](r.factor)&&(lag.value==="all"||r.lag===null||String(r.lag)===lag.value));
 const groups=new Map();
 for(const r of filtered){if(!groups.has(r.factor))groups.set(r.factor,[]);groups.get(r.factor).push(r);}
 if(!groups.size){add(results,"p","No comparable records for this factor and timing yet. Check your diary or ongoing factor dates.");return;}
 for(const [name,items] of groups){
 const box=add(results,"section","");box.className="impact-result";add(box,"h3",name);
 for(const r of items){
 const findings=r.findings.filter(f=>!outcome.value||f.outcome===outcome.value).sort((a,b)=>Number(b.notable)-Number(a.notable)||Number(a.limited)-Number(b.limited)||Math.abs(b.difference)-Math.abs(a.difference));
 if(!findings.length){if(selected!=="All factors")add(box,"p","No paired observations for "+r.group+" vs "+r.baseline);continue;}
 const section=add(box,"details","");section.className="health-tool";section.open=selected!=="All factors"||!!outcome.value;
 const timing=r.lag===null?"Before / after":r.lag===0?"Same diary day":r.lag===1?"Next day":r.lag+" days later";
 add(section,"summary",r.group+" vs "+r.baseline+" · "+timing);
 const notable=findings.filter(f=>f.notable),rest=findings.filter(f=>!f.notable);
 add(section,"p",notable.filter(f=>f.difference>0).length+" better · "+notable.filter(f=>f.difference<0).length+" worse · "+rest.length+" small or limited");
 function show(parent,f){
 const card=add(parent,"div","");card.className="wellbeing-row";
 add(card,"strong",f.outcome==="Did you wake up refreshed?"?"Refreshed mornings":f.outcome);
 const direction=f.limited?"Limited data":!f.notable?"Small / no clear difference":f.difference>0?"Better with "+r.group:"Worse with "+r.group;
 add(card,"p",direction+" · "+Math.abs(f.difference)+" "+f.unit);
 const percent=f.unit==="percentage points";
 add(card,"p",r.baseline+": "+f.a_value+(percent?"%":" rating points")+" ("+f.a_n+" days)");
 add(card,"p",r.group+": "+f.b_value+(percent?"%":" rating points")+" ("+f.b_n+" days)");
 add(card,"small",f.consistency+" · Higher wellbeing ratings are better.");
 }
 for(const f of notable)show(section,f);
 if(rest.length){const more=add(section,"details","");more.open=!!outcome.value||!notable.length;add(more,"summary","Small differences / limited data ("+rest.length+")");for(const f of rest)show(more,f);}
 }
 }
 }
 async function load(){
 const ticket=++seq;results.replaceChildren();status.textContent="Loading your comparisons…";
 try{
 const params=new URLSearchParams();if(el("experiment-start").value){params.set("experiment_start",el("experiment-start").value);params.set("experiment_length",el("experiment-length").value);}
 const r=await fetch("/private-health-api/wellbeing/"+el("wellbeing-days").value+"?"+params,{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw Error();
 const data=await r.json();if(ticket!==seq)return;rows=data.rows;
 const old=outcome.value;while(outcome.options.length>2)outcome.remove(2);
 for(const q of [...new Set(rows.flatMap(r=>r.findings.map(f=>f.outcome)))].sort()){if(q==="Did you wake up refreshed?")continue;const o=add(outcome,"option",q);o.value=q;}outcome.value=old;if(outcome.selectedIndex<0)outcome.value="";
 status.textContent="Choose any factor above. Missing answers are excluded.";render();
 }catch(e){if(ticket===seq)status.textContent="Could not load comparisons. Check experiment dates or try again.";}
 }
 outcome.onchange=render;lag.onchange=render;button.onclick=load;el("wellbeing-days").onchange=load;el("impact-tab").addEventListener("click",load);
})();
