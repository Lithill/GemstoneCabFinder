(() => {
// Find the discovery controls and status display, which may be absent when no run is active.
const go=document.getElementById('continue-search'),pause=document.getElementById('pause-search'),status=document.getElementById('search-progress');
const search=document.getElementById('seller-search');
const cards=Array.from(document.querySelectorAll('.seller-card'));
const count=document.getElementById('seller-count');
// Filter existing review cards locally by shop name or country without making server requests.
if(search)search.addEventListener('input',()=>{
 const term=search.value.trim().toLowerCase();
 let shown=0;
 for(const card of cards){card.hidden=!card.dataset.search.toLowerCase().includes(term);if(!card.hidden)shown++;}
 count.textContent=shown+' of '+cards.length+' shops shown';
});
// Ask for confirmation before submitting a rejection.
for(const button of document.querySelectorAll('.seller-reject')){
 button.addEventListener('click',event=>{if(!window.confirm('Reject this shop? It will no longer appear in your review list.'))event.preventDefault();});
}
// Open Etsy directly from the user gesture; the normal form still saves the dashboard favourite.
for(const form of document.querySelectorAll("form[data-etsy-url]")){
 form.addEventListener("submit",event=>{
  if(["favourite","favourite_import_all"].includes(event.submitter?.value))window.open(form.dataset.etsyUrl,"_blank","noopener,noreferrer");
 });
}
// Keep local filtering available even when there is no active discovery run.
if(!go)return;
let running=false,busy=false;
const state=document.getElementById("discovery-state");
const setState=value=>{state.textContent=value;};
let cancelWait=null;
const wait=ms=>new Promise(resolve=>{const timer=setTimeout(()=>{cancelWait=null;resolve();},ms);cancelWait=()=>{clearTimeout(timer);cancelWait=null;resolve();};});
// Start a sequential request loop and prevent overlapping loops from this page.
go.onclick=async()=>{
 if(busy)return;
 running=true;busy=true;go.disabled=true;pause.disabled=false;
 setState("Actively searching…");
 try{
 // Request one discovery step at a time, awaiting each result before continuing.
 let failures=0;
 while(running){
 setState("Actively searching…");
 let r;
 try { r=await fetch('/discover',{method:'POST',body:new URLSearchParams({operation:'step'}),cache:'no-store'}); } catch(e) {
 if(!running)break;
 if(++failures>3)throw Error('Connection interrupted. Continue search to resume.');
 if(running)setState('Retrying connection…');
 status.textContent='Connection interrupted; retrying shortly.'; await wait(5000*2**(failures-1)); continue;
 }
 if(!r.ok){
   const data=await r.json().catch(()=>({}));
   if(!running)break;
   if([409,502,503,504].includes(r.status)&&++failures<=3){if(running)setState("Retrying temporary failure…");status.textContent=(data.error||"Temporary failure")+" Retrying shortly.";await wait(5000*2**(failures-1));continue;}
   if(r.status===429){setState('Waiting for Etsy — rate limit reached');status.textContent=data.error||'Wait for Etsy to reset its allowance before continuing.';return;}
   throw Error((data.error || 'Search request failed')+' (HTTP '+r.status+'). Progress saved; use Continue search to retry.');
 }
 const data=await r.json();
 failures=0;
 status.textContent=data.message;
 if(data.progress){const p=data.progress;document.getElementById("discovery-queue").textContent=p.queued+" shops awaiting checks";document.getElementById("discovery-bar").value=p.position;document.getElementById("discovery-count").textContent=p.position+" / "+p.total+" pages processed ("+Math.floor(100*p.position/p.total)+"%) · "+p.failed.length+" skipped · "+p.queued+" shops awaiting checks"+(p.term?" · Next term: "+p.term:"");}
 // Reload the review list when the server reports completion or no active run.
 if(['Search complete','Search complete with skipped pages','Not running'].includes(data.message)){setState(data.message==='Search complete with skipped pages'?'Completed with skipped pages':'Search completed');if(running)location.replace("/discover");return;}
 }
 if(!running){setState("Paused — ready to continue");status.textContent="Progress saved. Continue search to resume.";}
 }catch(e){setState("Paused — request failed");status.textContent=e.message;}
 // Reset browser controls whether the loop completes, pauses or encounters an error.
 finally{busy=false;running=false;go.disabled=false;pause.disabled=true;}
};
// Stop issuing new steps after the current request finishes; this pauses the browser loop, not the persisted server run.
pause.onclick=()=>{running=false;if(cancelWait)cancelWait();pause.disabled=true;setState('Pausing…');status.textContent='Pausing after current request. Reload to see newly found shops.';};
// A newly started search begins automatically; ordinary page visits remain paused.
if(document.getElementById('search-auto-start')){history.replaceState(null,'','/discover');go.click();}
})();