"""Préparer un site statique publiable, sans effectuer de déploiement.
Aucun appel réseau, aucune modification du registre. À activer uniquement après
autorisation explicite et audit des ressources. LGH.10 est un suivi distinct.
"""
from pathlib import Path
import json, re
from scripts.build import build, load_editions
from scripts.prepare import need
from scripts.release_check import inspect_site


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
        text=p.read_text(encoding='utf-8').replace('<meta name="robots" content="noindex, nofollow">','')
        if p.name=='zone-informations.html':
            old='<p class="notice">Prévisualisation privée. Mentions légales définitives et formalité auprès de l’hébergeur à compléter avant ouverture publique.</p>'
            need(old in text,'gabarit mentions légales inattendu')
            text=text.replace(old,'<section class="contact" id="contact"><h2>Contacter le Général</h2><iframe class="contact-frame" src="https://tally.so/embed/jeBxZR?alignLeft=1&amp;hideTitle=1&amp;transparentBackground=1" title="Formulaire de contact du Général" loading="lazy" referrerpolicy="no-referrer" width="100%" height="520"></iframe><p class="contact-note"><a href="https://tally.so/r/jeBxZR" rel="noreferrer">Ouvrir le formulaire séparément</a> si nécessaire.</p></section>')
            text=text.replace("form-action 'none'", "form-action 'none'; frame-src https://tally.so")
        old_footer='<footer>Fiction parodique, rédigée avec l’intelligence artificielle.</footer>'
        need(old_footer in text,'pied de page inattendu')
        text=text.replace(old_footer,'<footer>Fiction parodique, rédigée avec l’intelligence artificielle. Éditeur non professionnel. Aucun compte lecteur ni mesure d’audience. Hébergement : GitHub, Inc. Droit de réponse auprès de l’hébergeur. <a href="https://docs.github.com/fr/site-policy" rel="noreferrer">CGU et confidentialité de GitHub</a>.</footer>')
        p.write_text(text,encoding='utf-8')
    p=output/'release.json';release=json.loads(p.read_text());release['preview']=False;p.write_text(json.dumps(release),encoding='utf-8')
    (output/'robots.txt').write_text('User-agent: *\nAllow: /\n',encoding='utf-8')
    return inspect_site(output,sha,days,preview=False)
