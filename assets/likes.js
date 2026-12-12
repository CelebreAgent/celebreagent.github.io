'use strict';
(() => {
  const origin='https://lgh-likes.celebreagent.workers.dev/likes/';
  const readTotal=async (day,method='GET')=>{
    if(!/^\d{4}-\d{2}-\d{2}$/.test(day))throw Error('invalid date');
    const response=await fetch(origin+day,{method,credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(10000)});
    if(!response.ok)throw Error('unavailable');
    const data=await response.json();
    if(data.day!==day||!Number.isSafeInteger(data.total)||data.total<0)throw Error('invalid');
    return data.total;
  };
  const archiveRows=Array.from(document.querySelectorAll('[data-archive-like-day]'));
  async function loadArchive(){
    while(archiveRows.length){
      const row=archiveRows.shift(), count=row.querySelector('.like-count');
      try{const total=await readTotal(row.dataset.archiveLikeDay);count.textContent=String(total);count.setAttribute('aria-label',total+' marques d’appréciation');}
      catch{count.textContent='…';count.setAttribute('aria-label','Compteur indisponible');}
    }
  }
  for(let i=0,n=Math.min(4,archiveRows.length);i<n;i++)loadArchive();
  const box=document.querySelector('[data-like-day]');
  if (!box) return;
  const day=box.dataset.likeDay;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return;
  const button=box.querySelector('button'), count=box.querySelector('.like-count'), status=box.querySelector('.like-status');
  const request=async method=>{count.textContent=String(await readTotal(day,method));};
  let busy=false;
  button.addEventListener('click',async ()=>{
    if(busy)return;
    busy=true;button.disabled=true;status.textContent='';
    try{await request('POST');button.classList.add('is-liked');status.textContent='Je vous salue !';}
    catch{status.textContent='Envoi non confirmé.';}
    finally{busy=false;button.disabled=false;}
  });
  request('GET').then(()=>{button.disabled=false;}).catch(()=>{status.textContent='Compteur momentanément indisponible.';button.disabled=false;});
})();
