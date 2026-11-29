"use strict";
(() => {
 const el=id=>document.getElementById(id), button=el("social-load");
 if(!button)return;
 const status=el("social-status"), results=el("social-results"), symptom=el("social-symptom");
 let seq=0;
 function add(parent,tag,value){const n=document.createElement(tag);n.textContent=value;parent.append(n);return n;}
 // Load only on request to conserve server resources.
 button.addEventListener("click",async()=>{
   const ticket=++seq, selected=symptom.value;
   results.replaceChildren();status.textContent="Comparing recorded activity and symptoms…";
   try{
     const url="/private-health-api/social-patterns/"+el("social-days").value+"/"+el("social-lag").value+"/"+el("social-factor").value+"?symptom="+encodeURIComponent(selected);
     const response=await fetch(url,{credentials:"same-origin",cache:"no-store"});
     if(!response.ok)throw Error();
     const data=await response.json();if(ticket!==seq)return;
     symptom.replaceChildren();for(const name of data.symptoms)add(symptom,"option",name);symptom.value=selected;
     status.textContent=data.unknown+" symptom dates without an available activity answer.";
     for(const row of data.rows){
       const block=add(results,"div","");block.className="impact-result";
       add(block,"strong",row.label);
       add(block,"p",(row.mean===null?"No matching ratings":row.mean.toFixed(2)+" / 3")+" · "+row.n+" rated days out of "+row.days+" recorded activity days");
       if(row.mean!==null){const bar=document.createElement("progress");bar.max=3;bar.value=row.mean;bar.setAttribute("aria-label",row.label+" mean severity");block.append(bar);}
       if(row.n<5)add(block,"p","Limited observations");
     }
     const baseline=data.rows[0];
     for(const row of data.rows.slice(1)){
       if(baseline.n>=5&&row.n>=5){
         const diff=row.mean-baseline.mean;
         add(results,"p",row.label+": "+(diff>=.5?"Higher":diff<=-.5?"Lower":"Similar")+" recorded severity compared with No.");
       }
     }
     add(results,"p","At least five ratings per group are needed to describe differences; 0.5 points is a descriptive threshold, not a statistical test.");
   }catch(_){if(ticket===seq)status.textContent="Could not load comparisons. Try again.";}
 });
})();
