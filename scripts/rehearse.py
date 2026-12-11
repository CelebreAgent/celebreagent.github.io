"""Répétition intégrale en privé, uniquement avec données fictives éphémères."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, json
from scripts.build import build, ROOT
from scripts.prepare import HEADERS, HEADINGS, read_ledger, check_edition, stage_private
from scripts.release_check import inspect_site


def rehearse(sha):
    days=['2020-01-01','2020-01-02']; titles=['Essai fictif 1','Essai fictif 2']
    header=['']*26
    for i,v in HEADERS.items():header[i]=v
    raw=[header]; docs=[]
    for day,title in zip(days,titles):
        fid='fixture_'+day; row=['']*26
        for i,v in {0:day,1:title,2:'Validé',21:f'https://docs.google.com/document/d/{fid}/edit',24:'Validé'}.items():row[i]=v
        raw.append(row)
        text='\n'.join([f'Date : {day}',f'Titre : {title}','Statut : Validé par le fondateur, non publié','Sujet politique : fictif','Sujet Zone Grise : fictif','Référence historique : fictif','Texte final',*[line for h in HEADINGS for line in (h,'Exercice '*140)],'Sources','https://example.org/fictif'])
        docs.append((day,fid,text))
    rows=read_ledger(raw)
    with TemporaryDirectory(dir=ROOT,prefix='rehearsal-') as tmp:
        root=Path(tmp);source=root/'input';out=root/'output';done=[]
        for day,fid,text in docs:
            edition,report=check_edition(text,day,fid,rows)
            assert stage_private(edition,report,rows,source)=='préparée localement'
            assert stage_private(edition,report,rows,source)=='identique'
            done.insert(0,day);build(out,source,sha)
            inspect_site(out,sha,done)
        print('Répétition privée : 2 éditions fictives, archives préservées, liens et SHA contrôlés, idempotence vérifiée. Aucune publication.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sha',required=True);a=p.parse_args();rehearse(a.sha)
