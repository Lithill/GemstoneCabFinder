"use strict";
// Prototype only. Entries are held in JavaScript memory and never transmitted or persisted.
// Define question categories and input types; names and answer formats must agree with the server's validation rules.
const groups = [
  {name:"Daily activities & lifestyle",items:[["Did you drink alcohol yesterday?","yesno"],["Did you socialise yesterday?","social"],["Did you work today?","yesno"],["Did you exercise today?","exercise"],["Time spent outdoors","minutes"]]},
  {name:"Sleep & rest",items:[["Difficulty sleeping / insomnia","sleep"],["Did you wake up refreshed?","yesno"],["Did you have a nap today?","yesno"]]},
  {name:"Energy & recovery",items:[["Fatigue / lacking in energy","severity"],["Need for solitude","severity"]]},
  {name:"Thinking & memory",items:[["Brain fog","severity"],["Difficulty concentrating / loss of concentration","severity"]]},
  {name:"Mood & emotions",items:[["Overall mood","mood"],["Feeling socially connected","connection"],["Stress levels","severity"],["Anhedonia (loss of enjoyment)","severity"],["Anxiety / feeling tense or nervous","severity"],["Change to your mood / mood swings","severity"],["Crying spells","severity"],["Depression / low mood","severity"],["Irritability","severity"],["Lack of motivation","severity"],["Panic attacks","severity"],["Anger or angry outbursts","severity"]]},
  {name:"Overload & daily functioning",items:[["Shutdowns","severity"],["Meltdowns","severity"],["Difficulty managing everyday activities","severity"]]},
  {name:"Sensory symptoms",items:[["Light sensitivity","severity"],["Noise sensitivity","severity"],["Tinnitus","severity"]]},
  {name:"Temperature & hormonal symptoms",items:[["Hot flushes","yesno"],["Night sweats","yesno"],["Sore breasts","severity"]]},
  {name:"Periods and bleeding",items:[["Period / bleeding today","period"],["Period start or end date","date"],["Cycle changes or irregular periods","severity"],["Heavy bleeding or flooding","severity"]]},
  {name:"Pain & discomfort",items:[["Fibromyalgia pain","severity"],["Joint stiffness","severity"],["Headaches","severity"],["Migraines","severity"]]},
  {name:"Digestion",items:[["Bloating","severity"],["Digestive problems","severity"],["Heartburn","severity"],["Nausea","severity"]]},
  {name:"Other physical symptoms",items:[["Rash / skin irritation","yesno"],["Breathing difficulties","severity"],["Feeling dizzy or faint","severity"],["Heart palpitations","severity"],["Pins and needles / tingling hands or feet","severity"]]},
  {name:"Urinary and sexual health",items:[["UTI episode / recurrent UTIs","uti"],["Sex drive / low libido / fluctuations","libido"]]},
  {name:"Body measurements",items:[["Weight measurement","weight"]]}
];
// Flatten the categories into an ordered list for guided navigation.
const questions=groups.flatMap(g=>g.items.map(([name,type])=>({name,type,category:g.name})));
const $=id=>document.getElementById(id);
// Keep the editable diary in browser memory. In private storage mode the separate staging client loads and saves it explicitly.
const diary=[];
// Morning covers overnight and waking observations; evening covers the rest of the day.
const questionLabel=name=>({"Did you work today?":"Are you working today?","Rash / skin irritation":"Do you have a rash or skin irritation?"}[name]||name);
const morningNames=new Set(["Did you work today?","Rash / skin irritation","Did you drink alcohol yesterday?","Did you socialise yesterday?","Difficulty sleeping / insomnia","Did you wake up refreshed?","Night sweats","Joint stiffness","Weight measurement"]);
let session="all", guidedQuestions=questions;
let step=0, current=null;
function sessionQuestions(mode){return questions.filter(q=>mode==="all"||(mode==="morning")===morningNames.has(q.name));}
function updateSessionCounts(){
  for(const mode of ["morning","evening"]){
    const list=sessionQuestions(mode).filter(q=>!(q.category==="Periods and bleeding"&&q.type!=="period"&&diary.some(e=>e.name==="Period / bleeding today"&&e.answer==="None")));
    const done=list.filter(q=>diary.some(e=>e.name===q.name)).length;
    $(mode+"-count").textContent=done+" of "+list.length+" answered";
  }
}
function startSession(mode){session=mode;guidedQuestions=sessionQuestions(mode);step=0;showMode("guided");$("guided").scrollIntoView({block:"start"});}

// Build DOM elements using textContent for displayed values rather than interpreting user text as HTML.
function el(tag,attrs={},parent){
  const node=document.createElement(tag);
  Object.entries(attrs).forEach(([k,v])=>{if(k==="text")node.textContent=v;else if(k==="className")node.className=v;else node.setAttribute(k,v);});
  if(parent)parent.appendChild(node);
  return node;
}
// Build a labelled input or radio group with a common value interface.
function field(parent,label,type,options){
  const wrap=el("div",{className:"tracker-field"},parent);
  const id="field-"+parent.id+"-"+parent.children.length;
  if(options){
    const group=el("fieldset",{className:"tracker-radio-group"},wrap);
    el("legend",{text:label},group);
    const inputs=options.map(([value,text],i)=>{
      const item=el("label",{className:"tracker-radio-option"},group);
      const radio=el("input",{type:"radio",name:id,value},item);
      if(i===0)radio.checked=true;
      el("span",{text},item);
      return radio;
    });
    return {get value(){return (inputs.find(r=>r.checked)||inputs[0]).value;},set value(v){inputs.forEach(r=>{r.checked=r.value===v;});}};
  }
  el("label",{for:id,text:label},wrap);
  const input=el("input",{id,type:type||"text"},wrap);
  if(type==="number"){input.min="0";input.step="any";}
  return input;
}
// Choose the appropriate answer and extra fields for each question type.
function fields(parent,q){
  parent.replaceChildren();
  const inputs={};
  if(q.type==="yesno") inputs.answer=field(parent,["Did you drink alcohol yesterday?","Did you socialise yesterday?"].includes(q.name)?"Day before selected diary date":"Today",null,[["","Not answered"],["Yes","Yes"],["No","No"]]);
  else if(q.type==="exercise"){
    inputs.answer=field(parent,"Today",null,[["","Not answered"],["Yes","Yes"],["No","No"]]);
    const group=el("fieldset",{className:"tracker-radio-group"},parent);
    el("legend",{text:"Exercise types — select all that apply"},group);
    const boxes=["Running","Weight training","Swimming","Other"].map(value=>{
      const label=el("label",{className:"tracker-radio-option"},group);
      const box=el("input",{type:"checkbox",value},label);
      el("span",{text:value},label);return box;
    });
    inputs.detail={get value(){return inputs.answer.value==="Yes"?boxes.filter(b=>b.checked).map(b=>b.value).join(", "):"";},set value(v){boxes.forEach(b=>{b.checked=v.split(", ").includes(b.value);});}};
    const sync=()=>{group.hidden=inputs.answer.value!=="Yes";};
    const answerGroup=parent.querySelector(".tracker-radio-group");
    answerGroup.addEventListener("change",sync);
    inputs.syncExercise=sync;sync();
  }
  else if(q.type==="social") inputs.answer=field(parent,"Day before selected diary date",null,[["","Not answered"],["No","No socialising"],["Online","Online"],["In person","In person"],["Both","Both online and in person"],["Yes","Yes — type unspecified"]]);
  else if(q.type==="mood"||q.type==="connection"){
    const choices=q.type==="mood"?["Very low","Low","Neutral","Good","Very good"]:["Not at all","Slightly","Moderately","Very"];
    inputs.answer=field(parent,q.name,null,[["","Not recorded"],...choices.map(v=>[v,v])]);
  }else if(q.type==="minutes"){
    inputs.answer=field(parent,"Minutes outdoors (0 if none)","number");
    inputs.answer.max="1440";
  }
  else if(q.type==="period"){
    inputs.answer=field(parent,"Bleeding today",null,[["","Not recorded"],["None","None"],["Period","Period"],["Spotting","Spotting"],["Unexpected","Unexpected bleeding"]]);
    inputs.flow=field(parent,"Flow",null,[["","Not recorded"],["Light","Light"],["Medium","Medium"],["Heavy","Heavy"],["Flooding","Flooding"]]);
  }else if(q.type==="date"){
    inputs.answer=field(parent,"Date","date");
    inputs.detail=field(parent,"Event",null,[["Start","Period started"],["End","Period ended"]]);
  }else if(q.type==="weight"){
    inputs.answer=field(parent,"Weight","number");
    inputs.unit=field(parent,"Unit",null,[["kg","kg"],["lb","pounds"],["st","stones (decimal)"]]);
  }else if(q.type==="libido"){
    inputs.answer=field(parent,"Sex drive",null,[["","Not recorded"],["Low","Low / absent"],["Usual","Usual for me"],["Higher","Higher than usual"],["Fluctuating","Fluctuating"]]);
  }else if(q.type==="uti"){
    inputs.answer=field(parent,"UTI status",null,[["","Not recorded"],["None","None"],["Suspected","Suspected"],["Confirmed","Confirmed"],["Symptoms","Urinary symptoms"],["Resolved","Resolved"]]);
    inputs.detail=field(parent,"Treatment or symptoms (optional)","text");
  }else if(q.type==="sleep"){
    inputs.answer=field(parent,"Difficulty",null,[["","Not recorded"],["None","None"],["Mild","Mild"],["Moderate","Moderate"],["Severe","Severe"]]);
    inputs.hours=field(parent,"Hours slept (optional)","number");
  }else{
    inputs.answer=field(parent,"Severity",null,[["","Not recorded"],["None","None"],["Mild","Mild"],["Moderate","Moderate"],["Severe","Severe"]]);
  }
  inputs.notes=field(parent,"Optional notes (not saved)","text");
  return inputs;
}
// Skip unanswered questions and package the selected answer and optional fields for the local diary.
function collect(q,inputs){
  const answer=inputs.answer.value.trim();
  if(!answer)return null;
  const extras=Object.entries(inputs).filter(([key])=>key!=="answer"&&key!=="notes"&&key!=="syncExercise").map(([key,input])=>input.value.trim()?key+": "+input.value.trim():"").filter(Boolean);
  return {name:q.name,answer,extras,notes:inputs.notes.value.trim()};
}
// Replace an existing answer to the same question rather than adding a duplicate.
function add(entry){
  if(!entry)return false;
  const existing=diary.findIndex(item=>item.name===entry.name);
  if(existing>=0)diary[existing]=entry;
  else diary.push(entry);
  renderDiary();
  return true;
}
// Restore the current local answer and its extra fields when editing.
function prefill(q,inputs){
  const saved=diary.find(item=>item.name===q.name);
  if(!saved)return;
  inputs.answer.value=q.name==="Rash / skin irritation"&&["None","Mild","Moderate","Severe"].includes(saved.answer)?(saved.answer==="None"?"No":"Yes"):saved.answer;
  for(const extra of saved.extras){
    const split=extra.indexOf(": ");
    if(split<0)continue;
    const key=extra.slice(0,split),value=extra.slice(split+2);
    if(inputs[key])inputs[key].value=value;
  }
  inputs.notes.value=saved.notes||"";
  if(inputs.syncExercise)inputs.syncExercise();
}
// Remove other period answers from the local draft only; this does not delete stored answers.
function removePeriodDetails(){
  for(let i=diary.length-1;i>=0;i--){
    if(questions.some(q=>q.category==="Periods and bleeding"&&q.type!=="period"&&q.name===diary[i].name))diary.splice(i,1);
  }
  renderDiary();
}
// Rebuild the visible diary and notify the storage client that the draft may have changed.
function renderDiary(){
  updateSessionCounts();
  $("entry-count").textContent=diary.length+" entries";
  document.dispatchEvent(new Event("tracker:diary-changed"));
  $("empty-diary").hidden=diary.length>0;
  $("diary-items").replaceChildren();
  diary.forEach((item,i)=>{
    const row=el("div",{className:"tracker-diary-item"},$("diary-items"));
    const info=el("div",{},row);
    el("strong",{text:item.name},info);
    el("p",{text:[item.answer,...item.extras].join(" · ")},info);
    if(item.notes)el("p",{text:item.notes},info);
    const edit=el("button",{type:"button",text:"Edit","aria-label":"Edit "+item.name},row);
    edit.addEventListener("click",()=>{
      const category=groups.findIndex(g=>g.items.some(q=>q[0]===item.name));
      if(category<0)return;
      quickCategory=category;
      quickSymptom=groups[category].items.findIndex(q=>q[0]===item.name);
      showMode("quick");
      quickOptions();
      $("quick").scrollIntoView({block:"start"});
    });
    const remove=el("button",{type:"button",text:"Remove", "aria-label":"Remove "+item.name},row);
    remove.addEventListener("click",()=>{diary.splice(i,1);renderDiary();});
    // Offer explicit deletion of stored answers only when the private storage client is available.
    if (typeof window.stagingDeleteEntry === "function") {
      const deleteSaved=el("button",{type:"button",text:"Delete saved entry"},row);
      deleteSaved.addEventListener("click",()=>window.stagingDeleteEntry(item.name));
    }
  });
}
// Switch between guided and quick entry panels.
function showMode(mode){
  $("guided").hidden=mode!=="guided";
  $("quick").hidden=mode!=="quick";
  if(mode==="guided")showStep();
  if(mode==="quick")quickOptions();
}
// Collect the current answer and advance through the ordered questions.
function guidedAdvance(){
  if(step>=guidedQuestions.length)return;
  const question=guidedQuestions[step];
  const answer=current.answer.value;
  if(question.type==="exercise"&&answer==="Yes"&&!current.detail.value){alert("Select at least one exercise type.");return;}
  add(collect(question,current));
  step++;
  // No bleeding today: omit the remaining period guidedQuestions from this draft.
  if(question.type==="period"&&answer==="None"){
    removePeriodDetails();
    while(step<guidedQuestions.length&&guidedQuestions[step].category==="Periods and bleeding")step++;
  }
  showStep();
}
function guidedAutoAdvance(q){
  // Multi-part guidedQuestions need a deliberate Next tap so other fields aren't skipped.
  if(!["yesno","severity","social","mood","connection"].includes(q.type))return;
  const answerGroup=$("guided-fields").querySelector(".tracker-radio-group");
  if(!answerGroup)return;
  answerGroup.addEventListener("change",event=>{
    if(!event.target.matches('input[type="radio"]'))return;
    if(!event.target.value)return;
    // If the user has chosen to add a note, let them finish before proceeding.
    if($("guided-notes-toggle")?.checked)return;
    guidedAdvance();
  });
}
// Render the current guided question or the completion screen and restore any draft answer.
function showStep(){
  if(step>=guidedQuestions.length){
    $("guided-question").textContent=(session==="morning"?"Morning":session==="evening"?"Evening":"Full day")+" check-in complete";
    $("guided-help").textContent="Save your answers if storage is enabled, or go back to edit.";
    $("guided-fields").replaceChildren();
    $("guided-progress").textContent="Complete";
    $("guided-bar").value=guidedQuestions.length;
    $("guided-next").hidden=true;$("guided-skip").hidden=true;
    $("guided-back").disabled=false;
    return;
  }
  const q=guidedQuestions[step];
  $("guided-question").textContent=questionLabel(q.name);
  $("guided-help").textContent=q.category+" · "+(session==="morning"?"Morning":session==="evening"?"Evening":"Full day")+" · Answers remain unsaved until you save.";
  $("guided-progress").textContent=(step+1)+" of "+guidedQuestions.length;
  $("guided-bar").max=guidedQuestions.length;$("guided-bar").value=step+1;
  current=fields($("guided-fields"),q);
  prefill(q,current);
  if(q.type==="exercise"){
    $("guided-fields").querySelector(".tracker-radio-group").addEventListener("change",event=>{if(event.target.value==="No")guidedAdvance();});
  }
  if(q.type==="period"){
    const answerGroup=$("guided-fields").querySelector(".tracker-radio-group");
    answerGroup.addEventListener("change",event=>{
      if(event.target.matches('input[type="radio"]')&&event.target.value==="None"){
        guidedAdvance();
      }
    });
  }
  if(["yesno","severity","social","mood","connection"].includes(q.type)){
    const notesField=current.notes.closest(".tracker-field");
    const hasNotes=Boolean(current.notes.value);
    notesField.hidden=!hasNotes;
    const toggleLabel=el("label",{className:"tracker-notes-toggle"},$("guided-fields"));
    const toggle=el("input",{type:"checkbox",id:"guided-notes-toggle"},toggleLabel);
    toggle.checked=hasNotes;
    el("span",{text:"Add a note before continuing"},toggleLabel);
    toggle.addEventListener("change",()=>{notesField.hidden=!toggle.checked;if(toggle.checked)current.notes.focus();});
    guidedAutoAdvance(q);
  }
  $("guided-next").hidden=false;$("guided-skip").hidden=false;
  $("guided-back").disabled=step===0;
}
$("guided-start").addEventListener("click",()=>startSession("all"));
$("morning-start").addEventListener("click",()=>startSession("morning"));
$("evening-start").addEventListener("click",()=>startSession("evening"));
$("guided-save").addEventListener("click",()=>{if(step<guidedQuestions.length&&current.answer.value){const q=guidedQuestions[step];if(q.type==="exercise"&&current.answer.value==="Yes"&&!current.detail.value){alert("Select at least one exercise type.");return;}guidedAdvance();}$("staging-save")?.click();});
$("quick-start").addEventListener("click",()=>showMode("quick"));
$("guided-exit").addEventListener("click",()=>showMode(null));
$("quick-exit").addEventListener("click",()=>showMode(null));
$("guided-back").addEventListener("click",()=>{
  if(step>0){
    step--;
    // Return to period status when the remaining period guidedQuestions were skipped.
    if(guidedQuestions[step].category==="Periods and bleeding"&&diary.some(item=>item.name==="Period / bleeding today"&&item.answer==="None")){
      step=guidedQuestions.findIndex(q=>q.type==="period");
    }
    showStep();
  }
});
$("guided-skip").addEventListener("click",()=>{step++;showStep();});
$("guided-next").addEventListener("click",()=>{
  guidedAdvance();
});
let quickCategory=0,quickSymptom=0;
// Build reusable radio-button selectors for quick entry categories and symptoms.
function radioChoices(container,title,items,selected,onSelect){
  container.replaceChildren();
  const fieldset=el("fieldset",{className:"tracker-radio-group"},container);
  el("legend",{text:title},fieldset);
  items.forEach((label,i)=>{
    const row=el("label",{className:"tracker-radio-option"},fieldset);
    const radio=el("input",{type:"radio",name:container.id,value:String(i)},row);
    radio.checked=i===selected;
    radio.addEventListener("change",()=>{if(radio.checked)onSelect(i);});
    el("span",{text:label},row);
  });
}
// Rebuild the symptom choices when the selected category changes.
function quickOptions(){
  radioChoices($("quick-category"),"Category",groups.map(g=>g.name),quickCategory,i=>{
    quickCategory=i;quickSymptom=0;quickOptions();
  });
  radioChoices($("quick-symptom"),"Symptom or measurement",groups[quickCategory].items.map(item=>item[0]),quickSymptom,i=>{
    quickSymptom=i;quickFields();
  });
  quickFields();
}
// Render the selected quick-entry question and prefill its current answer.
function quickFields(){
  const [name,type]=groups[quickCategory].items[quickSymptom];
  current=fields($("quick-fields"),{name,type});
  prefill({name,type},current);
}
$("quick-add").addEventListener("click",()=>{
  const [name,type]=groups[quickCategory].items[quickSymptom];
  if(type==="exercise"&&current.answer.value==="Yes"&&!current.detail.value){alert("Select at least one exercise type.");return;}
  if(!add(collect({name,type},current))){alert("Choose a value before adding this entry.");return;}
  quickFields();
});
// Clear the local draft only, without sending a deletion request.
$("clear-diary").addEventListener("click",()=>{diary.length=0;renderDiary();});
// Search all questions independently of their category, including common synonyms.
const finder=el("div",{},$("quick-category").parentNode);
$("quick-category").parentNode.insertBefore(finder,$("quick-category"));
el("label",{for:"question-search",text:"Find any question"},finder);
const search=el("input",{id:"question-search",type:"search",placeholder:"Search e.g. tired, headache, mood"},finder);
const matches=el("div",{},finder);
const aliases={"Did you exercise today?":"running weight training swimming workout gym fitness","Fatigue / lacking in energy":"tired exhaustion burnout","Brain fog":"memory confusion cognition","Difficulty concentrating / loss of concentration":"focus attention","Hot flushes":"menopause heat","Night sweats":"menopause sweating","Fibromyalgia pain":"fibro aches muscle","Joint stiffness":"joint pain stiff","Depression / low mood":"sad mental health","Light sensitivity":"bright lights eyes","Noise sensitivity":"sound hearing sensory","Difficulty sleeping / insomnia":"awake sleep","Did you wake up refreshed?":"rested sleep","Difficulty managing everyday activities":"functioning tasks chores","Feeling socially connected":"lonely loneliness friends","Need for solitude":"alone quiet recovery","Time spent outdoors":"outside daylight sunshine","Heart palpitations":"heart racing","Migraines":"headache"};
function findQuestions(){
  matches.replaceChildren();
  const term=search.value.trim().toLowerCase();
  if(!term)return;
  const found=questions.filter(q=>(q.name+" "+q.category+" "+(aliases[q.name]||"")).toLowerCase().includes(term)).sort((a,b)=>a.name.localeCompare(b.name));
  if(!found.length)el("p",{text:"No matching questions"},matches);
  for(const q of found){
    const b=el("button",{type:"button",text:questionLabel(q.name)+" — "+q.category},matches);
    b.addEventListener("click",()=>{quickCategory=groups.findIndex(g=>g.name===q.category);quickSymptom=groups[quickCategory].items.findIndex(item=>item[0]===q.name);quickOptions();search.value="";matches.replaceChildren();$("quick-fields").scrollIntoView({block:"start"});});
  }
}
search.addEventListener("input",findQuestions);
quickOptions();renderDiary();
