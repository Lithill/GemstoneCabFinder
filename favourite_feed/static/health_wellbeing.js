"use strict";
(()=>{
 const el=id=>document.getElementById(id), button=el("wellbeing-load");if(!button)return;
 const results=el("wellbeing-results"),status=el("wellbeing-status"),nav=el("wellbeing-factors"),outcome=el("wellbeing-outcome"),lag=el("wellbeing-lag");
 const add=(p,t,v)=>{const n=document.createElement(t);n.textContent=v;p.append(n);return n;};
 const categories={"All factors":()=>true,"Exercise":n=>["Exercise","Running","Weight training","Swimming","Other"].includes(n),"Sleep":n=>n.startsWith("Sleep"),"Medication & supplements":n=>/^(Medication|Supplement):/.test(n),"Alcohol":n=>n==="Alcohol","Work & socialising":n=>["Work","Socialising"].includes(n),"Outdoor time":n=>n==="Outdoor time","Naps":n=>n==="Nap","Menstrual cycle":n=>n==="Menstrual bleeding"};
 let selected="All factors",rows=[],metrics=[],seq=0;
 const tabs=[...document.querySelectorAll("[data-wb-tab]")];
 function switchTab(name){for(const b of tabs)b.setAttribute("aria-pressed",String(b.dataset.wbTab===name));for(const p of document.querySelectorAll("[data-wb-panel]"))p.hidden=p.dataset.wbPanel!==name;}
 tabs.forEach(b=>b.onclick=()=>switchTab(b.dataset.wbTab));
 const short=q=>({"Did you wake up refreshed?":"Refreshed mornings","Fatigue / lacking in energy":"Fatigue","Fibromyalgia pain":"Pain","Overall mood":"Mood"}[q]||q);
 function value(m,v){return v==null?"—":v+(m.max===100?"%":" / "+m.max);}
 function bar(parent,v,max,baseline=false){const b=add(parent,"progress","");b.max=max;b.value=Math.max(0,v);b.className=baseline?"wb-baseline":"";b.setAttribute("aria-label",v+" of "+max);}
 function overview(){const dest=el("wb-metrics"),patterns=el("wb-patterns");dest.replaceChildren();patterns.replaceChildren();for(const q of ["Did you wake up refreshed?","Fatigue / lacking in energy","Overall mood","Fibromyalgia pain"]){const m=metrics.find(x=>x.question===q);if(!m)continue;const c=add(dest,"div","");c.className="wb-card";add(c,"small",short(q));add(c,"strong",value(m,m.mean)).className="wb-value";add(c,"small",m.n+" recorded days"+(m.lower_better?" · Lower is better":""));if(m.mean!==null)bar(c,m.mean,m.max);}
 const ranked=rows.filter(r=>r.factor!=="Personal experiment").map(r=>({r,fs:r.findings.filter(f=>f.notable)})).filter(x=>x.fs.length).sort((a,b)=>b.fs.length-a.fs.length);const seen=new Set();for(const {r,fs} of ranked){const cat=Object.keys(categories).find(k=>k!=="All factors"&&categories[k](r.factor));if(!cat||seen.has(cat))continue;seen.add(cat);const b=add(patterns,"button",r.factor);b.type="button";b.className="wb-pattern";add(b,"small",fs.filter(f=>f.difference>0).length+" better · "+fs.filter(f=>f.difference<0).length+" worse · "+(r.lag===null?"Before / after":r.lag+" day delay"));b.onclick=()=>{selected=cat;lag.value=r.lag===null?"all":String(r.lag);outcome.value="";for(const x of nav.children)x.setAttribute("aria-pressed",String(x.textContent===cat));switchTab("explore");render();};if(seen.size>=5)break;}if(!seen.size)add(patterns,"p","No notable comparisons yet. Explore available records for smaller differences.");}
 function trends(){const dest=el("wb-trends");dest.replaceChildren();const m=metrics.find(x=>x.question===el("wb-trend").value);if(!m||!m.n){add(dest,"p","No recorded values in this period.");return;}add(dest,"p",m.lower_better?"Lower severity is better.":"Monthly recorded averages.");for(const month of m.months){const c=add(dest,"div","");c.className="wb-card";add(c,"strong",month.month+" · "+value(m,month.value));bar(c,month.value,m.max);add(c,"small",month.n+" recorded days · Months may be partial");}}
 function experiments(){const dest=el("wb-experiment-results");dest.replaceChildren();if(!el("experiment-start").value)return;const r=rows.find(x=>x.factor==="Personal experiment");if(!r||!r.findings.length){add(dest,"p","No paired observations yet.");return;}for(const f of [...r.findings].sort((a,b)=>Number(b.notable)-Number(a.notable))){const c=add(dest,"div","");c.className="wb-card";add(c,"strong",short(f.outcome));add(c,"p","Before: "+f.a_value+" · During: "+f.b_value+(f.unit==="percentage points"?"%":" wellbeing points"));add(c,"small",f.a_n+" vs "+f.b_n+" days · "+(f.limited?"Limited data":f.notable?(f.difference>0?"Better":"Worse"):"Small difference"));}}
 for(const name of Object.keys(categories)){const b=add(nav,"button",name);b.type="button";b.setAttribute("aria-pressed",String(name===selected));b.onclick=()=>{selected=name;for(const x of nav.children)x.setAttribute("aria-pressed",String(x===b));render();};}
 function render(){
 results.replaceChildren();
 const filtered=rows.filter(r=>r.factor!=="Personal experiment"&&categories[selected](r.factor)&&(lag.value==="all"||r.lag===null||String(r.lag)===lag.value));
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
 add(card,"p",direction+" · "+Math.abs(f.difference)+" "+f.unit).className=f.notable?(f.difference>0?"wb-good":"wb-bad"):"";
 const percent=f.unit==="percentage points";
 add(card,"p",r.baseline+": "+f.a_value+(percent?"%":" rating points")+" ("+f.a_n+" days)");
 bar(card,f.a_value,percent?100:f.outcome==="Overall mood"?4:3,true);
 add(card,"p",r.group+": "+f.b_value+(percent?"%":" rating points")+" ("+f.b_n+" days)");bar(card,f.b_value,percent?100:f.outcome==="Overall mood"?4:3);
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
 const data=await r.json();if(ticket!==seq)return;rows=data.rows;metrics=data.metrics||[];const trend=el("wb-trend"),prev=trend.value;trend.replaceChildren();for(const m of metrics){const o=add(trend,"option",short(m.question));o.value=m.question;}trend.value=prev||"Did you wake up refreshed?";if(trend.selectedIndex<0)trend.selectedIndex=0;overview();trends();experiments();
 const old=outcome.value;while(outcome.options.length>2)outcome.remove(2);
 for(const q of [...new Set(rows.flatMap(r=>r.findings.map(f=>f.outcome)))].sort()){if(q==="Did you wake up refreshed?")continue;const o=add(outcome,"option",q);o.value=q;}outcome.value=old;if(outcome.selectedIndex<0)outcome.value="";
 status.textContent="Choose any factor above. Missing answers are excluded.";render();
 }catch(e){if(ticket===seq)status.textContent="Could not load comparisons. Check experiment dates or try again.";}
 }
 el("wb-trend").onchange=trends;el("wb-experiment-run").onclick=load;outcome.onchange=render;lag.onchange=render;button.onclick=load;el("wellbeing-days").onchange=load;el("impact-tab").addEventListener("click",load);
})();
