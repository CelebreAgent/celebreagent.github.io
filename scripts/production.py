"""LGH07 : production sous verrou explicite. Pas de publication depuis le dépôt privé.
Le registre ne peut être clôturé qu'après contrôle HTTP intégral de la version servie.
"""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
from urllib.error import HTTPError
from urllib.parse import quote
import argparse, json, os, re, subprocess, time
from scripts.build import ROOT, load_editions, article
from scripts.prepare import Blocked, need, iso, read_ledger
from scripts.public_candidate import build_candidate
from scripts.release_check import verify_served, fetch_public, ORIGIN
from scripts.thumbs import require_thumb
from scripts.teachings import load_teachings, write_teaching
from scripts.drive_check import get_token, snapshot, get_json, request, resource_id, SHEETS

NOREPLY='367923940+CelebreAgent@users.noreply.github.com'
WORKFLOW='CelebreAgent/celebreagent.github.io/.github/workflows/publication.yml@refs/heads/main'
KEYS={'opening_approved','lgh10_closed','rights_checked','host_name','host_address','reply_channel'}


def approval_from(raw, enabled, public):
    need(enabled=='true' and public=='true','publication verrouillée')
    try: a=json.loads(raw)
    except (ValueError,TypeError):raise Blocked('autorisation absente ou invalide') from None
    need(isinstance(a,dict) and set(a)==KEYS,'autorisation incomplète')
    need(all(a[k] is True for k in ('opening_approved','rights_checked')),'ouverture non autorisée')
    need(type(a['lgh10_closed']) is bool,'statut de suivi LGH.10 invalide')  # Informatif, jamais une condition de déploiement.
    for k in ('host_name','host_address','reply_channel'):
        v=a[k];need(isinstance(v,str) and 0<len(v.strip())<=500 and '\n' not in v and '\r' not in v,'mention légale invalide')
        need(not re.search(r'docs\.google\.com|drive\.google\.com|BEGIN PRIVATE KEY|@(?:gmail|outlook|hotmail)\.',v,re.I),'mention privée potentielle')
    return a


def gate():
    need(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('GITHUB_REPOSITORY_ID')=='1493072900' and os.getenv('GITHUB_REPOSITORY_OWNER_ID')=='367923940' and os.getenv('GITHUB_REF')=='refs/heads/main' and os.getenv('GITHUB_WORKFLOW_REF')==WORKFLOW and os.getenv('GITHUB_EVENT_NAME')=='workflow_dispatch','contexte de production inattendu')
    return approval_from(os.getenv('LGH_PUBLICATION_APPROVAL',''),os.getenv('LGH_PUBLICATION_ENABLED'),os.getenv('LGH_REPO_PUBLIC'))


def git(*args):
    p=subprocess.run(['git',*args],cwd=ROOT,text=True,capture_output=True)
    need(p.returncode==0,'opération Git en échec (détails privés non affichés)');return p.stdout.strip()


def head():
    sha=git('rev-parse','HEAD');need(re.fullmatch(r'[a-f0-9]{40}',sha),'SHA inattendu');return sha


def remote_head(sha):
    r=git('ls-remote','--heads','origin','refs/heads/main').split()
    need(r==[sha,'refs/heads/main'],'main a changé ; arrêt sans écrasement')


def read_current(folder, rows, docs, day):
    """Toutes les éditions existantes doivent correspondre à un texte approuvé.
    Au plus une édition préparée mais non clôturée, celle de la demande.
    """
    iso(day);need(day in rows and day in docs,'édition demandée absente')
    existing={e['date']:e for e in load_editions(folder)}
    published={d for d,r in rows.items() if r[2]=='Publié'}
    need(published<=set(existing) and set(existing)<=published|{day},'registre et Git divergent ; rapprochement requis')
    for d,e in existing.items():
        need(d in docs and e==docs[d][0],'texte déjà inscrit différent de son archive')
        report=docs[d][1]
        need(report['founder_status'] and report['legal']=='Validé','validation historique absente')
    e,report=docs[day]
    need((day in published and report['founder_status'] and report['legal']=='Validé') or report['eligible'],'double validation publique absente')
    return existing,published,e


def write_edition(folder, edition):
    path=folder/(edition['date']+'.json')
    if path.exists():
        need(json.loads(path.read_text(encoding='utf-8'))==edition,'édition de même date mais contenu différent');return False
    with path.open('x',encoding='utf-8') as f:
        json.dump(edition,f,ensure_ascii=False,indent=2);f.write('\n')
    return True


def candidate(output, source, sha, approval):
    days=[e['date'] for e in load_editions(source)]
    build_candidate(output, source, sha, {**approval,'approved_dates':days})
    return days


def served_equals(folder, sha, days, fetch=fetch_public):
    try:verify_served(folder,sha,days,fetch);return True
    except (Blocked,OSError,ValueError):return False


def previous_verified(existing, published, rows, approval, fetch=fetch_public):
    """Vérifier la release et les discours déjà servis, indépendamment de leur habillage."""
    if not published:
        for path in ('release.json','index.html'):
            try:fetch(path)
            except HTTPError as e:need(e.code==404,'état public initial incertain')
            except OSError:raise Blocked('état public initial incertain') from None
            else:raise Blocked('site public préexistant ; rapprochement requis')
        return
    days=sorted(published,reverse=True)
    try:rel=json.loads(fetch('release.json'))
    except (ValueError,OSError):raise Blocked('version précédente inaccessible') from None
    sha=rel.get('sha');need(isinstance(sha,str) and re.fullmatch(r'[a-f0-9]{40}',sha),'SHA public précédent invalide')
    need(rel=={'sha':sha,'latest':days[0],'count':len(days),'preview':False},'release précédente divergente')
    anchor=rows[days[0]][25]
    need(isinstance(anchor,str) and re.fullmatch(r'[a-f0-9]{40}',anchor),'SHA de dernière publication invalide')
    if sha!=anchor:
        # Un SHA d'habillage peut être postérieur au SHA de publication enregistré.
        if git('rev-parse','--is-shallow-repository')=='true':git('fetch','--unshallow','--no-tags','origin','main')
        git('merge-base','--is-ancestor',anchor,sha)
        git('merge-base','--is-ancestor',sha,head())
    for path,day in [('index.html',days[0])]+[(f'archives/{d}.html',d) for d in days]:
        page=fetch(path).decode('utf-8');expected=article(existing[day])
        # Correction exceptionnelle du titre du 10 décembre 2026, autorisée le 12 décembre.
        # Le texte complet, la date et tous les autres contrôles restent strictement identiques.
        if expected not in page and day=='2026-12-10' and existing[day]['title']=='L’art de rester debout':
            previous={**existing[day], 'title':'Les fauteuils de Paris et les chaises du Kremlin'}
            if git('rev-parse','--is-shallow-repository')=='true':git('fetch','--unshallow','--no-tags','origin','main')
            historical=json.loads(git('show',sha+':editions/2026-12-10.json'))
            need(historical==previous,'correction exceptionnelle : édition antérieure divergente')
            expected=article(previous)
        # Correction exceptionnelle du titre du 12 décembre 2026, autorisée par le fondateur.
        # Aucun changement du texte ni de la date ; contrôle exact de l'édition historique.
        if expected not in page and day=='2026-12-12' and existing[day]['title']=="L'intelligence artificielle et les imbéciles naturels":
            previous={**existing[day], 'title':"L'intelligence artificielle et le mystère du géranium"}
            if git('rev-parse','--is-shallow-repository')=='true':git('fetch','--unshallow','--no-tags','origin','main')
            historical=json.loads(git('show',sha+':editions/2026-12-12.json'))
            need(historical==previous,'correction exceptionnelle : édition antérieure divergente')
            expected=article(previous)
        # Douaumont, correction du 19 décembre autorisée pour cette seule version.
        if expected not in page and day=='2026-12-19' and sha=='0333fca11bdd503f142be3ae1dfb15ccc3fa2c40':
            if git('rev-parse','--is-shallow-repository')=='true':git('fetch','--unshallow','--no-tags','origin','main')
            previous=json.loads(git('show',sha+':editions/2026-12-19.json'))
            corrected=json.loads(json.dumps(previous))
            paragraph=corrected['movements'][2][2]
            original="Nous étions à peu près enveloppés."
            need(paragraph.count(original)==1,'Passage de Douaumont introuvable')
            corrected['movements'][2][2]=paragraph.replace(original,"De toutes parts, l'ennemi nous pressait. L'encerclement était presque achevé.")
            need(corrected==existing[day],'Autre modification du discours de Douaumont')
            expected=article(previous)
        need(page.count('<article>')==1 and page.count('</article>')==1 and expected in page,'discours public précédent divergent : '+path)
    listing=fetch('zone-archives.html').decode('utf-8')
    # Transition : la version antérieure utilisait une liste de discours.
    legacy=re.findall(r'href="/archives/(\d{4}-\d{2}-\d{2})\.html"',listing)
    teaching_links=re.findall(r'class="teaching-title" href="/archives/(\d{4}-\d{2}-\d{2})\.html#contenu"',listing)
    need((legacy==days) if legacy else (teaching_links==days),'archives publiques précédentes divergentes')


def publication_values(raw, day, sha, now):
    """Construire une seule écriture par lot des quatre cellules autorisées."""
    rows=read_ledger(raw);need(day in rows,'ligne à clôturer absente')
    row=rows[day];url=f'{ORIGIN}/archives/{day}.html'
    need(re.fullmatch(r'[a-f0-9]{40}',sha),'SHA invalide')
    if row[2]=='Publié':
        need(row[23]==url and row[25]==sha and bool(row[22]),'clôture précédente divergente')
        return None
    need(row[2]=='Validé' and row[24]=='Validé','validation modifiée avant clôture')
    index=next(i for i,r in enumerate(raw[1:],2) if r and r[0]==day)
    stamp=now.astimezone(ZoneInfo('Europe/Paris')).isoformat(timespec='seconds')
    return {'valueInputOption':'RAW','data':[{'range':f'Discours!{col}{index}','values':[[value]]} for col,value in [('C','Publié'),('W',stamp),('X',url),('Z',sha)]]}


def read_values(token):
    ledger=resource_id('LGH_LEDGER_ID');base=f'{SHEETS}/{quote(ledger,safe="")}'
    meta=get_json(base,token,{'fields':'properties(title,timeZone),sheets(properties(title,gridProperties(rowCount)))'})
    need(meta.get('properties',{}).get('title')=='LGH05-Le GénéralSheet' and meta.get('properties',{}).get('timeZone')=='Europe/Paris','registre inattendu')
    tabs=[x['properties'] for x in meta.get('sheets',[]) if x.get('properties',{}).get('title')=='Discours']
    need(len(tabs)==1 and 0<tabs[0]['gridProperties']['rowCount']<=20000,'onglet registre inattendu')
    n=tabs[0]['gridProperties']['rowCount'];uri=base+'/values/'+quote(f'Discours!A1:Z{n}',safe='')
    return base,get_json(uri,token,{'valueRenderOption':'FORMATTED_VALUE'}).get('values',[])


def close_ledger(day,sha,expected_raw,read,write,now):
    """Appelé uniquement après preuve HTTP. Refuse toute divergence de registre.
    Sheets ne fournit pas de CAS sur les cellules : ne pas éditer LGH05 pendant un run.
    """
    before=read();need(before==expected_raw,'registre modifié depuis le contrôle ; clôture suspendue')
    body=publication_values(before,day,sha,now)
    if body is None:return False
    write(body)
    after=read();rows=read_ledger(after);row=rows[day]
    need(row[2]=='Publié' and row[22]==body['data'][1]['values'][0][0] and row[23]==body['data'][2]['values'][0][0] and row[25]==sha and row[24]=='Validé','clôture non confirmée ; ne pas relancer à l’aveugle')
    need(len(before)==len(after),'registre modifié pendant la clôture')
    for i,(old,new) in enumerate(zip(before,after)):
        if i and old and old[0]==day:
            a=list(old)+['']*max(0,26-len(old));b=list(new)+['']*max(0,26-len(new))
            need(all(a[k]==b[k] for k in range(min(len(a),len(b))) if k not in (2,22,23,25)),'autres cellules modifiées pendant clôture')
        else:need(old==new,'autre ligne modifiée pendant clôture')
    return True


def out(key,value):
    with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:f.write(f'{key}={value}\n')


def run(phase,day):
    approval=gate();day=day or datetime.now(ZoneInfo('Europe/Paris')).date().isoformat();iso(day)
    sha=head();need(sha==os.getenv('GITHUB_SHA'),'SHA du lancement divergent');remote_head(sha)
    read_token=get_token(production=True)
    rows,raw,docs=snapshot(read_token)
    source=ROOT/'editions';existing,published,e=read_current(source,rows,docs,day)
    if day not in published:
        require_thumb(ROOT,day)
    teaching_path=ROOT/'scripts'/'teachings.json'
    teachings=load_teachings(teaching_path)
    for d in existing:
        message=docs[d][1].get('teaching')
        if message is not None:
            need(teachings.get(d)==message,'enseignement publié ou préparé différent de son archive')
    if phase=='prepare':
        if day in published:
            previous_verified(existing,published,rows,approval);print('Édition déjà publiée, état vérifié.');out('dispatch','false');return
        if day in existing:
            days=candidate(ROOT/'site',source,sha,approval)
            # Une publication déjà servie doit être clôturée, jamais redéployée.
            if not served_equals(ROOT/'site',sha,days):previous_verified(existing,published,rows,approval)
        else:
            previous_verified(existing,published,rows,approval)
            message=docs[day][1].get('teaching')
            need(message is not None,'message essentiel validé absent de l’archive')
            write_teaching(teaching_path,day,message)
            write_edition(source,e)
            git('add','--','editions/'+day+'.json','scripts/teachings.json')
            git('-c','user.name=CelebreAgent','-c','user.email='+NOREPLY,'commit','-m','Publier Zone Grise '+day)
            new=head();need(git('log','-1','--format=%ae%n%ce').splitlines()==[NOREPLY,NOREPLY],'identité de commit incorrecte')
            remote_head(sha);git('push','origin','HEAD:refs/heads/main');remote_head(new);sha=new
        out('dispatch','true');out('day',day);out('sha',sha);print('Édition validée inscrite dans Git ; déploiement non encore effectué.');return
    need(day in existing,'édition non préparée')
    need(os.getenv('LGH_EXPECTED_SHA')==sha,'SHA de préparation divergent')
    days=candidate(ROOT/'site',source,sha,approval)
    if phase=='build':
        if served_equals(ROOT/'site',sha,days):out('deploy','false');print('Version déjà servie : clôture seulement.');return
        if day in published:need(set(existing)==published and day==max(published),'actualisation réservée à la dernière édition, sans édition en attente')
        previous_verified(existing,published,rows,approval);out('deploy','true');print('Version candidate et état précédent vérifiés.');return
    # La preuve réelle est répétée dans le job de clôture ; aucun jeton écriture avant elle.
    for attempt in range(6):
        if served_equals(ROOT/'site',sha,days):break
        if attempt==5:raise Blocked('version publique non vérifiée ; aucune clôture')
        time.sleep(10)
    remote_head(sha)
    need(snapshot(read_token)==(rows,raw,docs),'archives ou registre modifiés pendant le contrôle ; clôture suspendue')
    if day in published:
        need(set(existing)==published and day==max(published),'actualisation de présentation incohérente')
        print('Présentation actualisée et vérifiée : '+sha+' ; registre LGH05 inchangé.');return
    token=get_token(production=True,write=True)
    def read():return read_values(token)[1]
    def write(body):
        base=f'{SHEETS}/{quote(resource_id("LGH_LEDGER_ID"),safe="")}'
        request(base+'/values:batchUpdate',token,data=json.dumps(body).encode(),content_type='application/json')
    close_ledger(day,sha,raw,read,write,datetime.now(ZoneInfo('Europe/Paris')))
    print('Publication vérifiée et clôture LGH05 confirmée : '+day+' ; SHA '+sha)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['prepare','build','close']);p.add_argument('--date');a=p.parse_args()
    try:run(a.phase,a.date)
    except (Blocked,ValueError,KeyError,TypeError,OSError):raise SystemExit('ARRÊT LGH07 : publication ou clôture non confirmée. Examiner le site et le registre avant toute reprise.') from None
