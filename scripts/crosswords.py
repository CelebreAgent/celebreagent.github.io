"""Archives publiques de Zone Croisée, schéma LGH15 v1."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json, re

def validate(obj, day):
    def need(ok, message):
        if not ok: raise ValueError(day + ': ' + message)
    need(isinstance(obj,dict) and set(obj)=={'schema','date','number','title','quote','size','sources','entries'},'champs invalides')
    sunday=date.fromisoformat(day)
    need(sunday.isoformat()==day and sunday.weekday()==6 and sunday<=datetime.now(ZoneInfo('Europe/Paris')).date() and obj['date']==day,'date invalide')
    need(type(obj['schema']) is int and obj['schema']==1 and type(obj['size']) is int and obj['size']==12,'version ou taille invalide')
    need(type(obj['number']) is int and obj['number']>0,'numéro invalide')
    need(all(isinstance(obj[k],str) and 0<len(obj[k].strip())<=500 for k in ('title','quote')),'texte invalide')
    sources=obj['sources']
    need(isinstance(sources,list) and bool(sources) and all(isinstance(s,str) for s in sources),'sources invalides')
    need(sources==sorted(set(sources)) and all((sunday-timedelta(days=6)).isoformat()<=s<=day and date.fromisoformat(s).isoformat()==s for s in sources),'sources hors semaine')
    entries=obj['entries']
    need(isinstance(entries,list) and 2<=len(entries)<=30,'nombre de mots invalide')
    cells={}; owners={}; declared=set(); answers=set(); links=[set() for _ in entries]
    for i,e in enumerate(entries):
        need(isinstance(e,dict) and set(e)=={'answer','row','col','direction','clue','source'},'entrée invalide')
        w,r,c,d=e['answer'],e['row'],e['col'],e['direction']
        need(isinstance(w,str) and re.fullmatch(r'[A-Z]{2,12}',w) and w not in answers,'mot invalide ou dupliqué')
        answers.add(w)
        need(type(r) is int and type(c) is int and d in ('H','V'),'coordonnées invalides')
        need(isinstance(e['clue'],str) and 0<len(e['clue'].strip())<=500 and e['source'] in sources,'définition ou source invalide')
        dr,dc=int(d=='V'),int(d=='H')
        declared.add((r,c,d,w))
        for k,ch in enumerate(w):
            p=(r+dr*k,c+dc*k)
            need(all(0<=v<12 for v in p),'mot hors grille')
            need(p not in cells or cells[p]==ch,'intersection incohérente')
            for other,od in owners.get(p,[]):
                need(d!=od,'chevauchement parallèle')
                links[i].add(other);links[other].add(i)
            owners.setdefault(p,[]).append((i,d));cells[p]=ch
    runs=set()
    for r,c in cells:
        for d,dr,dc in [('H',0,1),('V',1,0)]:
            if (r-dr,c-dc) in cells:continue
            w='';k=0
            while (r+dr*k,c+dc*k) in cells:
                w+=cells[r+dr*k,c+dc*k];k+=1
            if len(w)>1:runs.add((r,c,d,w))
    need(runs==declared,'mots parasites ou incomplets')
    seen={0};todo=[0]
    while todo:
        for i in links[todo.pop()]-seen:seen.add(i);todo.append(i)
    need(len(seen)==len(entries),'grille non connexe')
    return obj

def load_crosswords(folder):
    files=sorted(folder.glob('*.json'),reverse=True)
    if not files:raise ValueError('Aucune grille archivée')
    if any(p.is_symlink() for p in files):raise ValueError('Lien symbolique interdit')
    result=[validate(json.loads(p.read_text(encoding='utf-8')),p.stem) for p in files]
    nums=[e['number'] for e in result]
    if nums!=sorted(set(nums),reverse=True):raise ValueError('Numéros de grille incohérents')
    return result

def catalog(folder):
    return 'const CROSSWORD_EDITIONS = '+json.dumps(load_crosswords(folder),ensure_ascii=True,separators=(',',':'))+';\n'
