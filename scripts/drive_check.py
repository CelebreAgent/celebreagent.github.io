"""Contrôle LGH07 en lecture seule. Pas de publication ni de modification Drive."""
import argparse
import base64
import json
import os
import re
import subprocess
import time
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError
from scripts.build import ROOT
from scripts.prepare import Blocked, need, iso, read_ledger, check_edition, stage_private

TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE = 'https://www.googleapis.com/drive/v3'
SHEETS = 'https://sheets.googleapis.com/v4/spreadsheets'
SCOPES = 'https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/spreadsheets.readonly'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = build_opener(NoRedirect())

def request(url, token=None, data=None, accept='application/json'):
    headers = {'Accept':accept}
    if token:
        headers['Authorization'] = 'Bearer '+token
    if data is not None:
        headers['Content-Type']='application/x-www-form-urlencoded'
    try:
        with OPENER.open(Request(url, data=data, headers=headers),timeout=25) as r:
            raw = r.read(12*1024*1024+1)
            need(len(raw)<=12*1024*1024,'réponse Google trop volumineuse')
            return raw
    except HTTPError as e:
        raise Blocked(f'API Google : HTTP {e.code} (détails privés non affichés)') from None
    except (URLError,TimeoutError):
        raise Blocked('API Google inaccessible') from None


def b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=')


def get_token():
    # Le JSON reste en mémoire. Aucun fichier de clé dans le dépôt ou les journaux.
    try:
        key=json.loads(os.environ['LGH_GOOGLE_SERVICE_ACCOUNT'])
        email=key['client_email']
        expected=os.environ['LGH_GOOGLE_SERVICE_EMAIL']
        need(key['type']=='service_account' and email==expected and email.endswith('.iam.gserviceaccount.com'),'identité technique LGH inattendue')
        need(key['token_uri']==TOKEN_URL,'serveur OAuth inattendu')
        private=key['private_key']
        need(isinstance(private,str) and private.startswith('-----BEGIN PRIVATE KEY-----'),'clé de service invalide')
        now=int(time.time())
        # OpenSSL signe le JWT via stdin avec une clé conservée dans un dossier
        # temporaire privé; aucune dépendance Python externe.
        import tempfile
        from pathlib import Path
        msg=b'.'.join((b64(b'{"alg":"RS256","typ":"JWT"}'),b64(json.dumps({'iss':email,'scope':SCOPES,'aud':TOKEN_URL,'iat':now,'exp':now+600},separators=(',',':')).encode())))
        with tempfile.TemporaryDirectory(prefix='lgh-key-') as tmp:
            p=Path(tmp)/'key.pem'
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,'w') as f:f.write(private)
            signed=subprocess.run(['openssl','dgst','-sha256','-sign',str(p)],input=msg,capture_output=True,timeout=10,check=True).stdout
        jwt=msg+b'.'+b64(signed)
        ans=json.loads(request(TOKEN_URL,data=urlencode({'grant_type':'urn:ietf:params:oauth:grant-type:jwt-bearer','assertion':jwt.decode()}).encode()))
        return ans['access_token']
    except Blocked:
        raise
    except (KeyError,ValueError,TypeError,AttributeError,OSError,subprocess.SubprocessError):
        raise Blocked('configuration du compte technique absente ou invalide') from None


def resource_id(name):
    v=os.environ.get(name,'')
    need(re.fullmatch(r'[A-Za-z0-9_-]{10,150}',v),'identifiant LGH absent ou invalide')
    return v


def get_json(url,token,params=None):
    try:
        return json.loads(request(url+('?' + urlencode(params) if params else ''),token))
    except (ValueError,UnicodeError):
        raise Blocked('réponse Google illisible') from None


def audit(target=None, stage=False):
    token=get_token()
    folder=resource_id('LGH_ARCHIVE_FOLDER')
    ledger=resource_id('LGH_LEDGER_ID')
    # Vérifier la nature et les noms attendus, sans afficher les identifiants.
    for rid,name,mime in ((folder,'LGH04-Archives Générales','application/vnd.google-apps.folder'),(ledger,'LGH05-Le GénéralSheet','application/vnd.google-apps.spreadsheet')):
        meta=get_json(f'{GOOGLE}/files/{quote(rid,safe="")}',token,{'fields':'name,mimeType,trashed'})
        need(meta.get('name')==name and meta.get('mimeType')==mime and not meta.get('trashed'),'ressource LGH inattendue')
    props=get_json(f'{SHEETS}/{quote(ledger,safe="")}',token,{'fields':'properties(locale,timeZone),sheets(properties(title,gridProperties(rowCount)))'})
    need(props.get('properties',{}).get('timeZone')=='Europe/Paris','fuseau du registre inattendu')
    tabs=[s['properties'] for s in props.get('sheets',[]) if s.get('properties',{}).get('title')=='Discours']
    need(len(tabs)==1 and tabs[0]['gridProperties']['rowCount']<=20000,'onglet Discours absent ou trop volumineux')
    row_count=tabs[0]['gridProperties']['rowCount']
    values=get_json(f'{SHEETS}/{quote(ledger,safe="")}/values/{quote(f"Discours!A1:Z{row_count}",safe="")}',token,{'valueRenderOption':'FORMATTED_VALUE'}).get('values',[])
    rows=read_ledger(values)
    docs={}
    cursor=None
    while True:
        params={'q':f"'{folder}' in parents and trashed = false",'fields':'nextPageToken,files(id,name,mimeType,parents)','pageSize':100}
        if cursor:params['pageToken']=cursor
        listing=get_json(f'{GOOGLE}/files',token,params)
        for f in listing.get('files',[]):
            day=f.get('name','')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):
                continue
            iso(day)
            need(day not in docs,'archive dupliquée')
            need(f.get('mimeType')=='application/vnd.google-apps.document' and folder in f.get('parents',[]),'archive inattendue')
            docs[day]=f['id']
        cursor=listing.get('nextPageToken')
        if not cursor:break
    if target:
        iso(target)
        need(target in docs,'archive demandée absente')
    else:
        need(set(docs)==set(rows),'dates archive et registre différentes')
    result=[]
    for day in sorted([target] if target else docs):
        fid=docs[day]
        # L'export texte reste privé et est immédiatement réduit aux champs publics.
        try:
            text=request(f'{GOOGLE}/files/{quote(fid,safe="")}/export?'+urlencode({'mimeType':'text/plain'}),token,accept='text/plain').decode('utf-8-sig')
        except UnicodeError:
            raise Blocked('archive illisible') from None
        e,r=check_edition(text,day,fid,rows)
        if stage:
            r['local']=stage_private(e,r,rows,ROOT/'editions')
        result.append({'date':day,**r})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date',help='date ISO ; défaut : contrôler toutes les archives')
    p.add_argument('--stage-local',action='store_true',help='préparer une seule édition doublement validée dans editions/, sans push')
    a=p.parse_args()
    try:
        need(not a.stage_local or (a.date and not os.getenv('GITHUB_ACTIONS')),'préparation locale uniquement, date obligatoire')
        for r in audit(a.date,a.stage_local):
            # Le rapport ne contient ni texte, ni source, ni identifiant Drive.
            print(json.dumps(r,ensure_ascii=False))
        print('Contrôle privé terminé. Aucun déploiement ni écriture Drive.')
    except Blocked as e:
        raise SystemExit('ARRÊT LGH07 : '+str(e)) from None
    except (ValueError,KeyError,TypeError,OSError):
        raise SystemExit('ARRÊT LGH07 : réponse ou configuration inattendue (détails privés non affichés)') from None

if __name__=='__main__':main()
