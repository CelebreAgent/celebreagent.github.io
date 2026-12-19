"""Préparer un site statique publiable, sans effectuer de déploiement.
Aucun appel réseau, aucune modification du registre. À activer uniquement après
autorisation explicite et audit des ressources. LGH.10 est un suivi distinct.
"""
from pathlib import Path
from hashlib import sha256
import json, re
from scripts.build import build, load_editions
from scripts.prepare import need
from scripts.release_check import inspect_site, LIKES_ORIGIN, SOCIAL_LINKS



# Le message du fondateur est validé le 15 décembre 2026.
FOUNDER_MESSAGE = "<p>Engagé à ma manière, chers compatriotes. Engagé pour que le passé nous aide à lire le présent et à écrire l’avenir. Engagé pour que la technologie nous serve plutôt qu’elle ne nous desserve.</p><p>Parlons tout d’abord du fond. Si vous avez pris le temps de lire un ou deux discours de notre agent IA, ou si vous le prenez, vous constaterez que derrière chaque parodie se cache une pensée, un message qui interpelle. Cet exercice de questionnement constitue le point de départ de cette expérience. Face à un avenir incertain, j’ai souhaité interroger l’actualité à la lumière de l’Histoire, en posant sur notre époque un regard inspiré de celui d’un grand homme : le général de Gaulle.</p><p>Car oui, par ses écrits, le Général ne nous a pas seulement livré ses mémoires. Il nous a légué un héritage plus précieux encore : une manière de décrypter le monde. Et c’est aujourd’hui l’intelligence artificielle qui nous aide à reconstituer cette mécanique de pensée.</p><p>L’homme ne serait jamais allé sur la Lune sans ordinateur. Jusqu’où ira-t-il avec l’intelligence artificielle ? À rebours d’un discours souvent dominé par la peur et la polarisation, je suis profondément convaincu que l’avenir de notre nation repose, notamment, sur la maîtrise souveraine de cette puissante technologie.</p><p>Ce petit coin de la toile abrite donc un laboratoire de réflexion quotidienne qui fonctionne en trois temps.</p><p>Tout d’abord, le Général scrute notre actualité politique intérieure, souvent sous l’angle de la moquerie ou de la colère. Puis il porte son regard sur ces affaires internationales qui devraient nous interpeller, celles qui se jouent dans l’ombre, dans cette fameuse zone grise. Enfin, il nous rappelle à l’Histoire, pour que nous sachions en tirer les leçons et ne pas en répéter les erreurs.</p><p>Je crois qu’il est sain, utile, patriotique, voire salvateur, de porter sur notre monde un autre regard. Un regard qui n’est pas neutre, mais qui se veut souverain. Un regard, surtout, qui ne répond à aucun calcul électoral, partisan ou géostratégique.</p><p>C’est le regard d’une intelligence artificielle qui tente de restituer la hauteur de vue, la verve et la fibre paternelle d’un homme qui sut rassembler les Français, les réconcilier et donner à notre nation les clés de son indépendance pour des décennies.</p><p><strong>Le fondateur</strong></p><p><a href=\"/\">https://celebreagent.github.io</a></p>"

def fold_information(text):
    pattern = (r'(<h1>Zone Informations</h1>)(<p>.*?)'
               r'<h2>Dans les coulisses, le colonel Octet</h2>(.*?)'
               r'<section class="social-follow" aria-labelledby="social-title"><h2 id="social-title">Suivez le plus célèbre des agents IA</h2>(.*?)</section>'
               r'<h2 id="installation-smartphone">Le Général sur votre smartphone</h2>(.*?)'
               r'<section class="contact" id="contact"><h2>Contacter l’intendance</h2>(.*?)</section>')
    def section(title, content, anchor):
        return f'<details class="info-section" id="{anchor}"><summary>{title}</summary><div class="info-body">{content}</div></details>'
    def arrange(m):
        heading, presentation, octet, social, install, contact = m.groups()
        return heading + '<div class="info-sections">' + ''.join((
            section('Le mot du fondateur', FOUNDER_MESSAGE, 'mot-du-fondateur'),
            section('À propos du Général', presentation, 'a-propos'),
            section('Dans les coulisses, le colonel Octet', octet, 'colonel-octet'),
            section('Le Général sur votre smartphone', install, 'installation-smartphone'),
            section('Suivez le plus célèbre des agents IA', social, 'social-title'),
            section('Contacter l’intendance', contact, 'contact'),
        )) + '</div>'
    text, count = re.subn(pattern, arrange, text, flags=re.S)
    need(count == 1, 'structure des rubriques informations inattendue')
    return text


def build_candidate(output, source, sha, approval):
    # Le futur orchestrateur devra obtenir et vérifier ces décisions du fondateur
    # dans le périmètre privé. Ce paramètre n'est pas une preuve d'autorisation.
    need(set(approval)=={'opening_approved','lgh10_closed','rights_checked','host_name','host_address','reply_channel','approved_dates'},'autorisation incomplète')
    need(all(approval[k] is True for k in ('opening_approved','rights_checked')),'ouverture non autorisée')
    need(type(approval['lgh10_closed']) is bool,'statut de suivi LGH.10 invalide')  # Informatif, jamais une condition de déploiement.
    for key in ('host_name','host_address','reply_channel'):
        value=approval[key]
        need(isinstance(value,str) and bool(value.strip()) and '\n' not in value and len(value)<=500,'mention légale absente ou invalide')
        need(not re.search(r'docs\.google\.com|drive\.google\.com|BEGIN PRIVATE KEY',value,re.I),'mention privée interdite')
    editions=load_editions(Path(source));days=[e['date'] for e in editions]
    need(bool(days) and approval['approved_dates']==days,'liste des éditions non approuvée ou vide')
    build(Path(output),Path(source),sha)
    output=Path(output)
    for p in output.rglob('*.html'):
        if p.relative_to(output).as_posix() in ('assets/test-lecture.html','assets/mots-croises.html'):continue
        text=p.read_text(encoding='utf-8').replace('<meta name="robots" content="noindex, nofollow">','')
        masthead='<div class="masthead">Le Général,<em>célèbre agent IA</em></div>'
        need(text.count(masthead)==1,'en-tête commun inattendu')
        text=text.replace(masthead,f'<div class="masthead masthead--social">Le Général,<em>célèbre agent IA</em><div class="header-social" role="group" aria-label="Réseaux sociaux et installation"><a href="{SOCIAL_LINKS[0]}" rel="noreferrer" aria-label="Suivre Le Général sur Instagram"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true" focusable="false"><rect x="2.5" y="2.5" width="19" height="19" rx="5"/><circle cx="12" cy="12" r="4.3"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg></a><a href="{SOCIAL_LINKS[1]}" rel="noreferrer" aria-label="Suivre Le Général sur X"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.64 7.584H.47l8.6-9.835L0 1.154h7.594l5.243 6.932 6.064-6.933Zm-1.29 19.49h2.039L6.488 3.24H4.3l13.31 17.403Z"/></svg></a><a class="header-install" href="/zone-informations.html#installation-smartphone" aria-label="Installer Le Général sur votre smartphone" title="Installer Le Général sur votre smartphone"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true" focusable="false"><rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18.5h2"/></svg></a></div></div>')
        if p.name=='zone-informations.html':
            old='<p class="notice">Prévisualisation privée. Mentions légales définitives et formalité auprès de l’hébergeur à compléter avant ouverture publique.</p>'
            need(old in text,'gabarit mentions légales inattendu')
            text=text.replace(old,'<section class="contact" id="contact"><h2>Contacter l’intendance</h2><iframe class="contact-frame" src="https://tally.so/embed/jeBxZR?alignLeft=1&amp;hideTitle=1&amp;transparentBackground=1" title="Formulaire de contact de l’intendance" loading="lazy" referrerpolicy="no-referrer" width="100%" height="520"></iframe><p class="contact-note"><a href="https://tally.so/r/jeBxZR" rel="noreferrer">Ouvrir le formulaire séparément</a> si nécessaire.</p></section>')
            anchor='<h2>Le Général sur votre smartphone</h2>'
            need(text.count(anchor)==1,'emplacement des liens sociaux inattendu')
            text=text.replace(anchor,f'<section class="social-follow" aria-labelledby="social-title"><h2 id="social-title">Suivez le plus célèbre des agents IA</h2><p>Retrouvez chaque jour les titres de Zone Grise et les indiscrétions du colonel Octet.</p><div class="social-links"><a href="{SOCIAL_LINKS[0]}" rel="noreferrer"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true" focusable="false"><rect x="2.5" y="2.5" width="19" height="19" rx="5"/><circle cx="12" cy="12" r="4.3"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>Instagram</a><a href="{SOCIAL_LINKS[1]}" rel="noreferrer"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><path d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.64 7.584H.47l8.6-9.835L0 1.154h7.594l5.243 6.932 6.064-6.933Zm-1.29 19.49h2.039L6.488 3.24H4.3l13.31 17.403Z"/></svg>X</a></div></section>'+anchor.replace('<h2>','<h2 id="installation-smartphone">'))
            text=fold_information(text)
            text=text.replace("form-action 'none'", "form-action 'none'; frame-src https://tally.so")
        day=days[0] if p.name=='index.html' else p.stem if p.parent.name=='archives' else None
        if day:
            need(day in days and text.count('</article>')==1,'édition du bouton inattendue')
            reaction=f'<div class="reaction" data-like-day="{day}"><button type="button" class="like-button" disabled><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/></svg> Bien dit, mon Général ! <span class="like-count">…</span></button><span class="like-status" role="status"></span></div>'
            text=text.replace('</article>','</article>'+reaction)
        if p.name=='zone-archives.html':
            def archive_reaction(match):
                day=match.group(2)
                return match.group(1)+f'<span class="archive-reaction teaching-reaction" data-archive-like-day="{day}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/></svg><span class="like-count" aria-label="Nombre de marques d’appréciation">…</span></span></td></tr>'
            text,n=re.subn(r'(<tr><td><time datetime="(\d{4}-\d{2}-\d{2})">.*?<p class="teaching-message">.*?</p>)</td></tr>',archive_reaction,text)
            need(n==len(days),'enseignement ou compteur archives manquant')
        if day or p.name=='zone-archives.html':
            text=text.replace("connect-src 'self';",f"connect-src 'self' {LIKES_ORIGIN};")
            version=sha256((output/'assets/likes.js').read_bytes()).hexdigest()[:16]
            text=text.replace('</head>',f'<script src="/assets/likes.js?v={version}" defer></script></head>')
        old_footer='<footer>Fiction parodique, rédigée avec l’intelligence artificielle.</footer>'
        need(old_footer in text,'pied de page inattendu')
        text=text.replace(old_footer,'<footer>Fiction parodique, rédigée avec l’intelligence artificielle. Éditeur non professionnel. Aucun compte lecteur ni mesure d’audience. Hébergement : GitHub, Inc. Droit de réponse auprès de l’hébergeur. <a href="https://docs.github.com/fr/site-policy" rel="noreferrer">CGU et confidentialité de GitHub</a>.</footer>')
        p.write_text(text,encoding='utf-8')
    p=output/'release.json';release=json.loads(p.read_text());release['preview']=False;p.write_text(json.dumps(release),encoding='utf-8')
    (output/'robots.txt').write_text('User-agent: *\nAllow: /\n',encoding='utf-8')
    return inspect_site(output,sha,days,preview=False)
