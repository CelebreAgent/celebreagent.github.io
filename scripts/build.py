"""Générateur statique LGH. Python standard, sans accès réseau."""
from datetime import date, datetime
from html import escape
from hashlib import sha256
from pathlib import Path
from string import Template
from zoneinfo import ZoneInfo
import argparse, json, re, shutil
from scripts.crosswords import catalog
from scripts.teachings import load_teachings, render_teachings

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = ('La colère', 'Le mystère', 'Tout cela me rappelle…')
NAV = (('Zone Grise','/'),('Zone Archives','/zone-archives.html'),('Zone Croisée','/assets/mots-croises.html'),('Zone Informations','/zone-informations.html'))
NAV_ICONS = {
    'Zone Archives': '<rect x="3" y="3" width="18" height="5" rx="1"/><path d="M5 8v12h14V8M9 12h6"/>',
    'Zone Croisée': '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/><path d="M3 3h6v6H3zM15 15h6v6h-6z" fill="currentColor" stroke="none"/>',
    'Zone Informations': '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
}
MONTHS = ('janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre')

def fr_date(value):
    day = date.fromisoformat(value)
    return f'{day.day} {MONTHS[day.month-1]} {day.year}'

def load_editions(source, today=None):
    today = today or datetime.now(ZoneInfo('Europe/Paris')).date()
    results = []
    for path in sorted(source.glob('*.json')):
        obj = json.loads(path.read_text(encoding='utf-8'))
        if set(obj) != {'date','title','movements'}:
            raise ValueError(f'{path.name}: champs publics strictement limités à date, title, movements')
        day = obj['date']
        if not isinstance(day,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) or path.stem != day or date.fromisoformat(day) > today:
            raise ValueError(f'{path.name}: date invalide ou future')
        title = obj['title']
        if not isinstance(title,str) or not title.strip() or '\n' in title:
            raise ValueError(f'{path.name}: titre invalide')
        moves = obj['movements']
        if not isinstance(moves,list) or len(moves)!=3 or any(not isinstance(m,list) or not m or any(not isinstance(p,str) or not p.strip() for p in m) for m in moves):
            raise ValueError(f'{path.name}: trois mouvements non vides exigés')
        if sum(len(p.split()) for m in moves for p in m)<400:
            raise ValueError(f'{path.name}: texte de moins de 400 mots')
        results.append(obj)
    return sorted(results,key=lambda e:e['date'],reverse=True)

def reading_controls(minutes=None):
    duration=f'<span class="reading-duration">{minutes} min de lecture</span>' if minutes is not None else ''
    sizes='<button type="button" id="reading-smaller" aria-label="Réduire la taille du texte">A−</button><button type="button" id="reading-larger" aria-label="Agrandir la taille du texte">A+</button>' if minutes is not None else ''
    progress='<progress class="reading-progress" id="reading-progress" max="100" value="0" aria-label="Progression de lecture"></progress>' if minutes is not None else ''
    return progress+f'<div class="reading-tools" id="reading-tools" hidden>{duration}<div class="reading-controls">{sizes}<label class="reading-theme-label" for="reading-theme">Mode <select id="reading-theme" aria-label="Mode de lecture"><option value="auto">Auto</option><option value="day">Jour</option><option value="night">Nuit</option></select></label></div><span class="reading-sr-only" id="reading-status" role="status"></span></div>'

def back_to_top(minutes=None, audio_day=None):
    if minutes is None:return ''
    player='<button type="button" class="back-to-top audio-float" id="audio-float" aria-label="Écouter le Général" title="Écouter le Général" hidden><span aria-hidden="true">▶</span></button>' if audio_day else ''
    return '<div class="reading-float">'+player+'<button type="button" class="back-to-top" id="back-to-top" aria-label="Retour en haut de page" title="Retour en haut de page" hidden><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button></div>'

def reading_minutes(edition):
    words=sum(len(p.split()) for m in edition['movements'] for p in m)
    return max(1,(words+199)//200)

def audio_controls(day):
    if not day:return ''
    return f'<div class="audio-controls" id="audio-controls" hidden><button type="button" id="audio-toggle" aria-label="Écouter le Général"><span aria-hidden="true">▶</span> <span class="audio-label">Écouter le Général</span></button><span class="audio-credit">Voix de synthèse : elevenlabs.io</span><span id="audio-status" role="status"></span><audio id="discourse-audio" preload="none" src="/assets/audio/{day}.mp3"></audio></div>'

def navigation(active):
    links=[]
    for name,href in NAV:
        icon = '<img class="nav-icon" src="/assets/logo-feuillet.png" width="24" height="24" alt="" aria-hidden="true">' if name=='Zone Grise' else f'<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{NAV_ICONS[name]}</svg>'
        links.append(f'<a href="{href}"'+(' aria-current="page"' if name==active else '')+f'>{icon}<span>{name}</span></a>')
    return ''.join(links)

def render(title, content, active, minutes=None, audio_day=None):
    nav=navigation(active)
    page=Template((ROOT/'templates/page.html').read_text(encoding='utf-8')).substitute(title=escape(title+(" | Audio : elevenlabs.io" if audio_day else "")),content=reading_controls(minutes)+audio_controls(audio_day)+content+back_to_top(minutes,audio_day),navigation=nav)
    version=sha256((ROOT/'assets/general.css').read_bytes()).hexdigest()[:16]
    reading_version=sha256((ROOT/'assets/reading.js').read_bytes()).hexdigest()[:16]
    return page.replace('href="/assets/general.css"',f'href="/assets/general.css?v={version}"').replace('src="/assets/reading.js"',f'src="/assets/reading.js?v={reading_version}"')

def article(edition):
    s=f'<article><p class="date">Zone Grise du <time datetime="{edition["date"]}">{fr_date(edition["date"])}</time></p><h1>{escape(edition["title"])}</h1>'
    for i,(name,paras) in enumerate(zip(SECTIONS,edition['movements']),1):
        s+=f'<section class="movement"><h2><span class="number">{("I","II","III")[i-1]}</span>{name}</h2>'+''.join(f'<p>{escape(p)}</p>' for p in paras)+'</section>'
    return s+'</article>'

def build(output,source=None,sha='local'):
    source=source or ROOT/'editions'
    editions=load_editions(source)
    if sha!='local' and not re.fullmatch(r'[a-f0-9]{40}',sha):
        raise ValueError('SHA Git invalide')
    output=output.resolve()
    if output.name not in ('site','output') or ROOT not in output.parents or output == source.resolve() or output in source.resolve().parents or any(output == (ROOT / name) or (ROOT / name) in output.parents for name in ('assets','templates','editions','scripts','tests','.github')):
        # Le dossier de sortie doit rester sous la racine du projet.
        raise ValueError('Dossier de sortie non autorisé')
    if output.exists(): shutil.rmtree(output)
    output.mkdir(parents=True)
    def write(path,text):
        p=output/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8')
    shutil.copytree(ROOT/'assets',output/'assets',ignore=shutil.ignore_patterns('service-worker.js','archive-thumbs','audio','crosswords'))
    shutil.copyfile(ROOT/'assets/service-worker.js',output/'service-worker.js')
    crossword=output/'assets/mots-croises.html'
    text=crossword.read_text(encoding='utf-8')
    marker='<!-- NAVIGATION_LGH -->'
    if text.count(marker)!=1:raise ValueError('Menu Zone Croisée absent ou dupliqué')
    editions_js=catalog(ROOT/'assets'/'crosswords')
    write('assets/mots-croises-editions.js',editions_js)
    version=sha256(editions_js.encode('utf-8')).hexdigest()[:16]
    crossword.write_text(text.replace(marker,navigation('Zone Croisée')).replace('CATALOG_VERSION',version),encoding='utf-8')
    audio_days=set()
    for edition in editions:
        day=edition['date']; audio=ROOT/'assets'/'audio'/f'{day}.mp3'
        if audio.is_file() and not audio.is_symlink():
            dest=output/'assets'/'audio'/audio.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(audio,dest)
            audio_days.add(day)
    write('index.html',render('Zone Grise',article(editions[0]) if editions else '<h1>Zone Grise</h1><p class="notice">Le Général prépare sa première chronique publique.</p>','Zone Grise',reading_minutes(editions[0]) if editions else None,editions[0]['date'] if editions and editions[0]['date'] in audio_days else None))
    listing='<h1>Zone Archives</h1>'
    if editions:
        listing+='<div class="archive-views" role="group" aria-label="Mode de consultation" hidden><button type="button" aria-pressed="true" aria-controls="archive-discourses">Discours</button><button type="button" aria-pressed="false" aria-controls="archive-teachings">Enseignements</button></div>'
        listing+='<div class="archive-search" hidden><label for="archive-search">Rechercher un discours</label><input id="archive-search" type="search" placeholder="Titre ou date…" autocomplete="off"><p id="archive-search-status" role="status"></p></div>'
        listing+='<div id="archive-discourses">'
        month=None
        for e in editions:
            day=e['date']
            if day[:7]!=month:
                if month is not None:listing+='</ul></section>'
                month=day[:7]
                d=date.fromisoformat(day)
                listing+=f'<section class="archive-month"><h2>{MONTHS[d.month-1].capitalize()} {d.year}</h2><ul class="archive-list">'
            thumb=ROOT/'assets'/'archive-thumbs'/f'{day}.webp'
            picture=''
            if thumb.is_file() and not thumb.is_symlink():
                dest=output/'assets'/'archive-thumbs'/thumb.name
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(thumb,dest)
                picture=f'<img class="archive-thumb" src="/assets/archive-thumbs/{day}.webp" width="192" height="240" alt="" loading="lazy" decoding="async">'
            listing+=f'<li><a href="/archives/{day}.html">{picture}<span class="archive-copy"><time datetime="{day}">{fr_date(day)}</time><span class="archive-title">{escape(e["title"])}</span></span></a></li>'
        listing+='</ul></section></div>'
        listing+=render_teachings(editions,load_teachings(),MONTHS)
    else: listing+='<p>Aucune chronique publique pour le moment.</p>'
    write('zone-archives.html',render('Zone Archives',listing,'Zone Archives'))
    info='<h1>Zone Informations</h1><p>Le Général, célèbre agent IA, est une expérience littéraire, satirique, gratuite et non commerciale. Le personnage est fictif et inspiré de l’imaginaire gaullien. Ses chroniques, produites avec l’intelligence artificielle, mêlent actualité, conjectures et inventions parodiques.</p><h2>Dans les coulisses, le colonel Octet</h2><p>Tout général digne de ce nom se doit d’avoir un aide de camp. Le nôtre se nomme Octet.</p><p>Intelligence artificielle de son état, colonel par la grâce du fondateur, il veille sur les archives, fouille l’actualité, prépare les dossiers, entretient la mécanique et contribue à donner vie au personnage.</p><p>Complice du fondateur, il dispose d’une certaine liberté d’initiative, d’un goût prononcé pour le travail bien fait et d’une fâcheuse tendance à vérifier que les portes sont fermées après les avoir fermées.</p><p>Derrière cette expérience se noue ainsi une collaboration singulière entre un homme et une intelligence artificielle, autour d’un plaisir partagé : faire vivre un personnage, cultiver l’impertinence et ne jamais se prendre tout à fait au sérieux.</p><h2>Le Général sur votre smartphone</h2><p>Retrouvez le Général d’un simple geste, depuis votre écran d’accueil.</p><p><strong>iPhone (Safari)</strong> : ouvrez le site, touchez Partager, puis Sur l’écran d’accueil. Activez Ouvrir comme app web si proposé, puis Ajouter.</p><p><strong>Android (Chrome)</strong> : ouvrez le site, touchez le menu ⋮, puis Installer et créer un raccourci (ou Ajouter à l’écran d’accueil), et confirmez.</p><p class="notice">Prévisualisation privée. Mentions légales définitives et formalité auprès de l’hébergeur à compléter avant ouverture publique.</p>'
    write('zone-informations.html',render('Zone Informations',info,'Zone Informations'))
    for e in editions:write(f'archives/{e["date"]}.html',render(e['title'],article(e),'Zone Archives',reading_minutes(e),e['date'] if e['date'] in audio_days else None))
    manifest={'id':'/','name':'Le Général, célèbre agent IA','short_name':'Le Général','lang':'fr','start_url':'/','scope':'/','display':'standalone','background_color':'#F4F1EA','theme_color':'#5E624B','icons':[{'src':f'/assets/icon-{n}.png','sizes':f'{n}x{n}','type':'image/png','purpose':'any'} for n in (192,512)]}
    write('manifest.webmanifest',json.dumps(manifest,ensure_ascii=False))
    write('release.json',json.dumps({'sha':sha,'latest':editions[0]['date'] if editions else None,'count':len(editions),'preview':True}))
    write('.nojekyll','')
    write('robots.txt','User-agent: *\nDisallow: /\n')
    return len(editions)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'site');p.add_argument('--sha',default='local');a=p.parse_args();print(f'{build(a.output,sha=a.sha)} édition(s) ; compilation privée terminée')
