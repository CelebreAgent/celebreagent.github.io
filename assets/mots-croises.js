'use strict';
const requested=new URLSearchParams(location.search).get('date');
const index=Math.max(0,CROSSWORD_EDITIONS.findIndex(e=>e.date===requested));
const puzzle=CROSSWORD_EDITIONS[index];
const data=puzzle.entries.map(e=>[e.answer,e.row,e.col,e.direction==='V'?1:0,e.clue,e.source]);
const formatDate=d=>new Intl.DateTimeFormat('fr-FR',{weekday:'long',day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z'));
const picker=document.getElementById('edition-picker');
const go=i=>{if(i>=0&&i<CROSSWORD_EDITIONS.length)location.assign(location.pathname+'?date='+CROSSWORD_EDITIONS[i].date)};
for(const e of CROSSWORD_EDITIONS){const o=document.createElement('option');o.value=e.date;o.textContent=formatDate(e.date)+' · N° '+e.number;picker.append(o)}
picker.value=puzzle.date;
picker.addEventListener('change',()=>go(CROSSWORD_EDITIONS.findIndex(e=>e.date===picker.value)));
const older=document.getElementById('older'),newer=document.getElementById('newer');
older.disabled=index===CROSSWORD_EDITIONS.length-1;newer.disabled=index===0;
older.addEventListener('click',()=>go(index+1));newer.addEventListener('click',()=>go(index-1));
document.getElementById('edition-number').textContent='LE RENDEZ-VOUS DU DIMANCHE · N° '+puzzle.number;
document.getElementById('edition-date').textContent=formatDate(puzzle.date);
document.getElementById('edition-quote').textContent='« '+puzzle.quote+' »';
document.getElementById('edition-intro').textContent=puzzle.entries.length+' mots tirés de '+puzzle.sources.length+' discours. Touchez une définition, puis saisissez les lettres. Les accents ne comptent pas.';
// Une partie par date et version de grille, uniquement sur cet appareil.
const edition=puzzle.date;
const storageKey='lgh:mots-croises:v1:'+edition;
const storageStatus=document.getElementById('storage-status');
const size=puzzle.size, grid=document.getElementById('grid'),clues=document.getElementById('clues'),current=document.getElementById('current'),feedback=document.getElementById('feedback'),progress=document.getElementById('progress');
const key=(r,c)=>r+','+c;
const entries=data.map(([word,r,c,d,clue,day])=>({word,r,c,d,clue,day,keys:Array.from(word,(_,i)=>key(r+d*i,c+(1-d)*i))})).sort((a,b)=>a.r-b.r||a.c-b.c||a.d-b.d);
const letters=new Map(),starts=new Map(),cells=new Map();let n=0,active=null,selected=null;
for(const e of entries){const k=e.keys[0];if(!starts.has(k))starts.set(k,++n);e.n=starts.get(k);e.keys.forEach((p,i)=>{if(letters.has(p)&&letters.get(p)!==e.word[i])throw Error('Grille incohérente');letters.set(p,e.word[i])})}
function paint(){for(const [k,x] of cells){x.box.classList.toggle('active',!!active&&active.keys.includes(k));x.box.classList.toggle('selected',k===selected)}for(const e of entries){e.button.classList.toggle('sel',e===active);e.button.setAttribute('aria-pressed',String(e===active))}if(active)current.textContent=active.n+(active.d?' vertical : ':' horizontal : ')+active.clue+' ('+active.word.length+' lettres)'}
function update(){const filled=[...cells.values()].filter(x=>x.input.value).length;progress.textContent=filled+' / '+cells.size+' cases remplies'}
function choose(e,k,focus=true){active=e;selected=k;if(focus){cells.get(k).input.focus({preventScroll:true});cells.get(k).input.select()}paint()}
function next(k,delta){if(!active)return;const j=active.keys.indexOf(k)+delta;if(j>=0&&j<active.keys.length)choose(active,active.keys[j])}
function changeDirection(){if(!selected)return;const other=entries.find(e=>e!==active&&e.keys.includes(selected));if(other)choose(other,selected);else feedback.textContent='Cette case ne possède qu’un sens.'}
function normal(s){return s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toUpperCase().replace(/[^A-Z]/g,'')}
function storageMessage(message){storageStatus.textContent=message}
function save(){
  const values=Object.fromEntries([...cells].filter(([,x])=>x.input.value).map(([k,x])=>[k,x.input.value]));
  try{
    if(Object.keys(values).length) localStorage.setItem(storageKey,JSON.stringify(values));
    else localStorage.removeItem(storageKey);
    storageMessage(Object.keys(values).length?'Partie sauvegardée sur cet appareil.':'Sauvegarde automatique sur cet appareil.');
  }catch{storageMessage('Sauvegarde locale indisponible : la partie reste ouverte en mémoire.')}
}
function restore(){
  try{
    const raw=localStorage.getItem(storageKey);
    if(raw===null){storageMessage('Sauvegarde automatique sur cet appareil.');return}
    const values=JSON.parse(raw);
    if(!values||typeof values!=='object'||Array.isArray(values))throw Error('Sauvegarde invalide');
    let count=0;
    for(const [k,v] of Object.entries(values)){
      if(cells.has(k)&&typeof v==='string'&&/^[A-Z]$/.test(v)){cells.get(k).input.value=v;count++}
    }
    storageMessage(count?'Partie retrouvée sur cet appareil.':'Sauvegarde automatique sur cet appareil.');
  }catch{storageMessage('Sauvegarde locale inaccessible ou illisible. Vous pouvez jouer normalement.')}
}
function fill(k,s,persist=true){const x=cells.get(k);x.input.value=normal(s).slice(0,1);x.box.classList.remove('good','bad');feedback.textContent='';update();if(persist)save()}
for(let r=0;r<size;r++)for(let c=0;c<size;c++){const k=key(r,c),box=document.createElement('div');box.className='cell';grid.append(box);if(!letters.has(k)){box.classList.add('block');box.setAttribute('aria-hidden','true');continue}const input=document.createElement('input');input.type='text';input.autocomplete='off';input.autocapitalize='characters';input.spellcheck=false;input.setAttribute('aria-label','Ligne '+(r+1)+', colonne '+(c+1));input.setAttribute('inputmode','text');box.append(input);if(starts.has(k)){const span=document.createElement('span');span.className='num';span.textContent=starts.get(k);box.append(span)}cells.set(k,{box,input,answer:letters.get(k)});input.addEventListener('focus',()=>{selected=k;if(!active||!active.keys.includes(k))active=entries.find(e=>e.keys.includes(k));input.select();paint()});input.addEventListener('input',ev=>{if(ev.isComposing)return;const s=normal(input.value);fill(k,s.slice(-1));if(s)next(k,1)});input.addEventListener('compositionend',()=>{const s=normal(input.value);fill(k,s.slice(-1));if(s)next(k,1)});input.addEventListener('paste',ev=>{ev.preventDefault();const s=normal(ev.clipboardData.getData('text'));if(!active)return;const pos=active.keys.indexOf(k);for(let i=0;i<s.length&&pos+i<active.keys.length;i++)fill(active.keys[pos+i],s[i]);choose(active,active.keys[Math.min(pos+s.length,active.keys.length-1)])});input.addEventListener('keydown',ev=>{if(ev.key==='Backspace'){ev.preventDefault();if(input.value)fill(k,'');else{next(k,-1);fill(selected,'')}}else if(ev.key==='Enter'){ev.preventDefault();changeDirection()}else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(ev.key)){ev.preventDefault();const [dr,dc]=({ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowUp:[-1,0],ArrowDown:[1,0]})[ev.key];const dest=key(r+dr,c+dc);if(cells.has(dest)){const e=entries.find(e=>e.d===Math.abs(dr)&&e.keys.includes(dest))||entries.find(e=>e.keys.includes(dest));choose(e,dest)}}})}
for(const d of [0,1]){const section=document.createElement('section'),h=document.createElement('h2');h.textContent=d?'Verticalement':'Horizontalement';section.append(h);for(const e of entries.filter(e=>e.d===d)){const b=document.createElement('button');b.type='button';b.className='clue';b.textContent=e.n+'. '+e.clue+' ';const small=document.createElement('small');small.textContent='('+e.word.length+' lettres)';b.append(small);b.addEventListener('click',()=>{choose(e,e.keys.find(k=>!cells.get(k).input.value)||e.keys[0]);current.scrollIntoView({block:'nearest',behavior:'instant'})});e.button=b;section.append(b)}clues.append(section)}
document.getElementById('direction').addEventListener('click',changeDirection);
document.getElementById('check').addEventListener('click',()=>{let good=0,bad=0;for(const x of cells.values()){const v=x.input.value;const correct=v===x.answer;x.box.classList.toggle('good',correct);x.box.classList.toggle('bad',!!v&&!correct);good+=Number(correct);bad+=Number(!!v&&!correct)}feedback.textContent=good===cells.size?'Je vous salue ! La France peut encore compter sur vous.':bad?bad+' lettre(s) à revoir. Courage !':good?'Toutes les lettres saisies sont justes. Poursuivez !':'À vos méninges, mes chers compatriotes !'});
document.getElementById('hint').addEventListener('click',()=>{const e=active||entries[0];const k=(selected&&e.keys.includes(selected)&&cells.get(selected).input.value!==cells.get(selected).answer?selected:null)||e.keys.find(k=>cells.get(k).input.value!==cells.get(k).answer)||e.keys[0];fill(k,cells.get(k).answer);choose(e,k);feedback.textContent='Un petit renfort du colonel Octet.'});
document.getElementById('reset').addEventListener('click',()=>{if([...cells.values()].some(x=>x.input.value)&&!confirm('Recommencer la grille ?'))return;for(const k of cells.keys())fill(k,'',false);save();choose(entries[0],entries[0].keys[0],false);feedback.textContent='En avant !'});
restore();choose(entries[0],entries[0].keys[0],false);update();
