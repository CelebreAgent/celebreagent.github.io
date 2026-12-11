const SITE = 'https://celebreagent.github.io';
const headers = {'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Access-Control-Allow-Origin':SITE,'Access-Control-Allow-Methods':'GET, POST, OPTIONS','X-Content-Type-Options':'nosniff','Vary':'Origin'};
const reply = (data,status=200) => new Response(JSON.stringify(data),{status,headers});
function validDay(day) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  const value = new Date(day+'T00:00:00Z');
  return Number.isFinite(value.getTime()) && value.toISOString().slice(0,10)===day && day>='2026-12-09';
}
async function emptyBody(request) {
  if (!request.body) return true;
  const reader=request.body.getReader();
  try {
    while (true) {
      const {done,value}=await reader.read();
      if(done) return true;
      if(value.byteLength) { await reader.cancel(); return false; }
    }
  } finally { reader.releaseLock(); }
}
export default {
  async fetch(request,env) {
    const url=new URL(request.url), method=request.method;
    const origin=request.headers.get('Origin');
    if (origin && origin!==SITE) return reply({error:'origin'},403);
    if (url.search) return reply({error:'route'},404);
    const day=url.pathname.match(/^\/likes\/(\d{4}-\d{2}-\d{2})$/)?.[1];
    if (!day || !validDay(day)) return reply({error:'date'},404);
    if (method==='OPTIONS') return new Response(null,{status:204,headers});
    if (method!=='GET' && method!=='POST') return reply({error:'method'},405);
    try {
      if (method==='POST') {
        if (origin!==SITE || !(await emptyBody(request))) return reply({error:'request'},403);
        const article=await fetch(`${SITE}/archives/${day}.html`,{method:'HEAD',redirect:'error'});
        if (article.status!==200) return reply({error:'edition'},404);
        const row=await env.DB.prepare('INSERT INTO likes(day,total) VALUES (?,1) ON CONFLICT(day) DO UPDATE SET total=total+1 RETURNING total').bind(day).first();
        return reply({day,total:row.total});
      }
      const row=await env.DB.prepare('SELECT total FROM likes WHERE day=?').bind(day).first();
      return reply({day,total:row?.total??0});
    } catch { return reply({error:'unavailable'},503); }
  }
};
