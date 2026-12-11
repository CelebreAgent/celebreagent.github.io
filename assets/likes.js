'use strict';
(() => {
  const box=document.querySelector('[data-like-day]');
  if (!box) return;
  const day=box.dataset.likeDay;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return;
  const button=box.querySelector('button'), count=box.querySelector('.like-count'), status=box.querySelector('.like-status');
  const endpoint='https://lgh-likes.celebreagent.workers.dev/likes/'+day;
  const request=async method=>{
    const response=await fetch(endpoint,{method,credentials:'omit',cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(10000)});
    if(!response.ok) throw Error('unavailable');
    const data=await response.json();
    if(data.day!==day||!Number.isSafeInteger(data.total)||data.total<0) throw Error('invalid');
    count.textContent=String(data.total);
  };
  let busy=false;
  button.addEventListener('click',async ()=>{
    if(busy)return;
    busy=true;button.disabled=true;status.textContent='';
    try{await request('POST');button.classList.add('is-liked');status.textContent='Merci !';}
    catch{status.textContent='Envoi non confirmé.';}
    finally{busy=false;button.disabled=false;}
  });
  request('GET').then(()=>{button.disabled=false;}).catch(()=>{status.textContent='Compteur momentanément indisponible.';button.disabled=false;});
})();
