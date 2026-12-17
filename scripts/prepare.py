"""LGH07: validation et extraction déterministes, sans réseau ni publication."""
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import json
import re
import unicodedata
from scripts.build import SECTIONS, fr_date
from scripts.teachings import validate_message

HEADINGS = tuple(f'{n}. {s}' for n, s in zip(('I','II','III'), SECTIONS))
HEADERS = {0:'Date édition (ISO)', 1:'Titre', 2:'Statut', 21:'Lien archive LGH04',
           22:'Date publication', 23:'Lien édition publiée', 24:'Contrôle juridique public', 25:'SHA publié'}
WEEKDAYS = ('lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche')

class Blocked(ValueError):
    """Message volontairement dépourvu de texte privé et d'identifiant Drive."""


def need(ok, message):
    if not ok:
        raise Blocked(message)


def iso(value, today=None):
    need(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value), 'date ISO invalide')
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise Blocked('date inexistante') from None
    need(day <= (today or datetime.now(ZoneInfo('Europe/Paris')).date()), 'date future')
    return day


def norm(value):
    return unicodedata.normalize('NFC', value).strip()


def one_index(lines, options, label):
    hits = [i for i, line in enumerate(lines) if line in options]
    need(len(hits) == 1, f'{label} absent ou dupliqué')
    return hits[0]


def field(lines, label):
    pat = re.compile(r'^' + re.escape(label) + r'\s*:\s*(.+)$', re.I)
    vals = [m.group(1).strip() for line in lines if (m := pat.fullmatch(line))]
    need(len(vals) == 1 and vals[0], f'{label} absent ou dupliqué')
    return vals[0]


def parse_document(text, day, today=None):
    d = iso(day, today)
    need(isinstance(text,str), 'document illisible')
    lines = [norm(x) for x in text.lstrip('\ufeff').splitlines() if norm(x)]
    start = one_index(lines, ('Texte final','Discours final','Discours'), 'texte final')
    heads = [one_index(lines, (h,), 'mouvement '+str(i)) for i,h in enumerate(HEADINGS,1)]
    end = one_index(lines, ('Sources','Sources :'), 'sources')
    need(start < heads[0] < heads[1] < heads[2] < end, 'ordre des sections incorrect')
    meta = lines[:start]
    need(field(meta,'Date') == day, 'date interne différente')
    title = field(meta,'Titre')
    status = field(meta,'Statut')
    for key in ('Sujet politique','Sujet Zone Grise','Référence historique'):
        field(meta,key)
    intro = lines[start+1:heads[0]]
    valid_subtitles = (f'Zone Grise du {fr_date(day)}',f'Zone Grise du {WEEKDAYS[d.weekday()]} {fr_date(day)}')
    need(not intro or (len(intro)==1 and intro[0] in valid_subtitles), 'sous-titre inattendu ou date divergente')
    moves = [lines[h+1:b] for h,b in zip(heads,heads[1:]+[end])]
    need(all(moves), 'mouvement vide')
    count = sum(len(p.split()) for m in moves for p in m)
    need(count >= 400, 'moins de 400 mots')
    urls = []
    for line in lines[end+1:]:
        if line.startswith(('https://','http://')):
            try:
                u = urlsplit(line)
                valid = bool(u.hostname and not u.username and not u.password and not re.search(r'\s',line))
            except ValueError:
                valid = False
            need(valid, 'lien source mal formé')
            urls.append(line)
    need(urls, 'aucun lien source direct')
    # Le contrôle éditorial humain reste indispensable. Les données privées
    # et les liens ne font jamais partie des données publiques extraites.
    public = '\n'.join([title]+[p for m in moves for p in m])
    need(not re.search(r'https?://(?:docs|drive)\.google\.com|\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|\b(?:BEGIN PRIVATE KEY|BEGIN RSA PRIVATE KEY)\b',public,re.I), 'référence privée potentielle dans le texte')
    approved_in_doc = 'validé' in status.casefold() and 'fondateur' in status.casefold() and not re.search(r'non validé|à valider|pas validé',status,re.I)
    report = {'words':count,'sources':len(set(urls)),'founder_status':approved_in_doc}
    if any(re.match(r'^Message essentiel\s*:', line, re.I) for line in meta):
        report['teaching'] = validate_message(field(meta,'Message essentiel'))
    return {'date':day,'title':title,'movements':moves}, report


def read_ledger(values, today=None):
    need(bool(values) and isinstance(values[0],list), 'registre absent')
    header = values[0]
    need(all(i < len(header) and header[i] == h for i,h in HEADERS.items()), 'colonnes du registre inattendues')
    rows = {}
    for raw in values[1:]:
        if not any(raw):
            continue
        row = list(raw)+['']*max(0,26-len(raw))
        day = row[0]
        iso(day,today)
        need(day not in rows,'date dupliquée dans le registre')
        need(isinstance(row[1],str) and bool(row[1].strip()),'titre absent du registre')
        need(row[2] in ('Préparé','Validé','Archivé','Publié','À corriger'), 'statut éditorial inattendu')
        need(row[24] in ('','À contrôler','Validé','Bloqué'), 'statut juridique inattendu')
        if row[2] == 'Publié':
            need(bool(row[22]) and row[23] == f'https://celebreagent.github.io/archives/{day}.html' and isinstance(row[25],str) and re.fullmatch(r'[a-f0-9]{40}',row[25]),'publication précédente incohérente')
        else:
            need(not any(row[i] for i in (22,23,25)), 'trace de publication incohérente')
        rows[day] = row
    return rows


def check_edition(text, day, doc_id, rows, today=None):
    need(day in rows,'édition absente du registre')
    row = rows[day]
    try:
        link = urlsplit(row[21])
        matches = link.scheme=='https' and link.hostname=='docs.google.com' and link.path.split('/')[1:4]==['document','d',doc_id]
    except (ValueError,TypeError,AttributeError):
        matches = False
    need(matches,'lien archive différent du document')
    edition, result = parse_document(text,day,today)
    need(norm(row[1])==edition['title'],'titre différent du registre')
    result['editorial'] = row[2]
    result['legal'] = row[24] or 'À contrôler'
    result['eligible'] = bool(result['founder_status'] and row[2]=='Validé' and row[24]=='Validé')
    return edition, result


def stage_private(edition, report, rows, folder):
    """Option locale explicite. Aucune écriture Drive, aucun push ni déploiement."""
    need(report['eligible'],'double validation publique absente')
    need(not any(r[2]=='Publié' for r in rows.values()),'publication précédente à vérifier avant toute préparation')
    folder = Path(folder)
    p = folder / (edition['date']+'.json')
    if p.exists():
        try:
            existing = json.loads(p.read_text(encoding='utf-8'))
        except (ValueError,OSError):
            raise Blocked('édition locale illisible') from None
        need(existing==edition,'édition de même date mais contenu différent')
        return 'identique'
    folder.mkdir(parents=True,exist_ok=True)
    # Création exclusive, jamais de remplacement silencieux.
    with p.open('x',encoding='utf-8') as f:
        json.dump(edition,f,ensure_ascii=False,indent=2)
        f.write('\n')
    return 'préparée localement'
