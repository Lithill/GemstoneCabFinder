"use strict";
(() => {
 const el=id=>document.getElementById(id), symptom=el("choice-symptom");if(!symptom)return;
 const status=el("choice-status"),results=el("choice-results");let seq=0,ready=false;
 function add(parent,tag,text){const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;}
 async function init(){
   if(ready)return;
   try{const r=await fetch("/private-health-api/chart-questions",{cache:"no-store"});if(!r.ok)throw Error();
     const selected=symptom.value;const data=await r.json();symptom.replaceChildren();
     for(const [name,kind] of Object.entries(data.questions))if(["severity","sleep"].includes(kind))add(symptom,"option",name);
     symptom.value=selected;ready=true;
   }catch(_){status.textContent="Could not load symptom choices. Try again.";}
 }
 el("impact-tab").addEventListener("click",init);
 for(const id of ["choice-symptom","choice-days","choice-lag"])el(id).addEventListener("change",()=>{seq++;results.replaceChildren();status.textContent="Select Compare factors to update.";});
 el("choice-load").addEventListener("click",async()=>{
   await init();if(!ready)return;
   const ticket=++seq;results.replaceChildren();status.textContent="Comparing recorded factors…";
   try{const r=await fetch("/private-health-api/choice-patterns/"+el("choice-days").value+"/"+el("choice-lag").value+"?symptom="+encodeURIComponent(symptom.value),{cache:"no-store"});
     if(!r.ok)throw Error();const data=await r.json();if(ticket!==seq)return;
     const groups={"Lower recorded severity":[],"Higher recorded severity":[],"Similar recorded severity":[],"Limited observations":[]};
     for(const row of data.rows){const d=row.b-row.a;const label=row.a_n<5||row.b_n<5?"Limited observations":d<=-.5?"Lower recorded severity":d>=.5?"Higher recorded severity":"Similar recorded severity";groups[label].push(row);}
     status.textContent=data.rows.length+" recorded comparisons. Five ratings in each group and a half-point difference are descriptive thresholds.";
     for(const [label,rows] of Object.entries(groups)){
       const section=add(results,"details","");section.open=label!=="Limited observations";add(section,"summary",label+" ("+rows.length+")");
       for(const row of rows){const block=add(section,"div","");block.className="impact-result";add(block,"strong",row.factor);
         for(const [name,value,n] of [[row.baseline,row.a,row.a_n],[row.group,row.b,row.b_n]]){
           add(block,"p",name+": "+(value===null?"No ratings":value.toFixed(2)+" / 3")+" · "+n+" rated days");
           if(value!==null){const bar=document.createElement("progress");bar.max=3;bar.value=value;bar.setAttribute("aria-label",name+" average severity");block.append(bar);}
         }
       }
     }
   }catch(_){if(ticket===seq)status.textContent="Could not load comparisons. Try again.";}
 });
})();
