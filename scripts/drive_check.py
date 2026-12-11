"""Contrôle LGH07 en lecture seule. Pas de publication ni de modification Drive."""
import argparse
import json
import os
import re
from urllib.parse import quote, urlencode, urlsplit, parse_qsl, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError
from scripts.prepare import Blocked, need, iso, read_ledger, check_edition

STS = 'https://sts.googleapis.com/v1/token'
IAM = 'https://iamcredentials.googleapis.com/v1'
WORKFLOW = 'CelebreAgent/celebreagent.github.io/.github/workflows/controle-archives-prive.yml@refs/heads/main'
GOOGLE = 'https://www.googleapis.com/drive/v3'
SHEETS = 'https://sheets.googleapis.com/v4/spreadsheets'
SCOPES = 'https://www.googleapis.com/auth/drive.readonly https://www.googleapis.com/auth/spreadsheets.readonly'

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = build_opener(NoRedirect())

def request(url, token=None, data=None, accept='application/json', content_type='application/x-www-form-urlencoded'):
    headers = {'Accept':accept}
    if token:
        headers['Authorization'] = 'Bearer '+token
    if data is not None:
        headers['Content-Type']=content_type
    try:
        with OPENER.open(Request(url, data=data, headers=headers),timeout=25) as r:
            raw = r.read(12*1024*1024+1)
            need(len(raw)<=12*1024*1024,'réponse Google trop volumineuse')
            return raw
    except HTTPError as e:
        raise Blocked(f'API Google : HTTP {e.code} (détails privés non affichés)') from None
    except (URLError,TimeoutError):
        raise Blocked('API Google inaccessible') from None


def get_token(production=False, write=False):
    """Échange OIDC sans clé. Le fournisseur IAM contrôle aussi les claims signés."""
    need(not write or production,'écriture interdite au contrôle privé')
    workflow = 'CelebreAgent/celebreagent.github.io/.github/workflows/publication.yml@refs/heads/main' if production else WORKFLOW
    expected = {'GITHUB_ACTIONS':'true','GITHUB_REPOSITORY_ID':'1493072900',
                'GITHUB_REPOSITORY_OWNER_ID':'367923940','GITHUB_REF':'refs/heads/main',
                'GITHUB_EVENT_NAME':'workflow_dispatch','GITHUB_WORKFLOW_REF':workflow}
    need(all(os.getenv(k)==v for k,v in expected.items()),'contexte GitHub LGH inattendu')
    try:
        provider=os.environ['LGH_PROD_PROVIDER' if production else 'LGH_GOOGLE_PROVIDER']
        email=os.environ['LGH_PROD_SERVICE_EMAIL' if production else 'LGH_GOOGLE_SERVICE_EMAIL']
        if production:
            need(os.getenv('LGH_PUBLICATION_ENABLED')=='true' and os.getenv('LGH_REPO_PUBLIC')=='true','publication verrouillée')
        need(re.fullmatch(r'projects/[0-9]+/locations/global/workloadIdentityPools/[a-z0-9-]+/providers/[a-z0-9-]+',provider),'fournisseur Google invalide')
        need(re.fullmatch((r'lgh-publication@' if production else r'lgh-lecture@')+r'[a-z][a-z0-9-]+\.iam\.gserviceaccount\.com',email),'compte de service LGH invalide')
        url=urlsplit(os.environ['ACTIONS_ID_TOKEN_REQUEST_URL'])
        host=url.hostname or ''
        need(url.scheme=='https' and (host=='actions.githubusercontent.com' or host.endswith('.actions.githubusercontent.com')) and not url.username and not url.password and url.port in (None,443) and not url.fragment,'serveur OIDC inattendu')
        query=[(k,v) for k,v in parse_qsl(url.query,keep_blank_values=True) if k!='audience']
        query.append(('audience','https://iam.googleapis.com/'+provider))
        oidc_url=urlunsplit((url.scheme,url.netloc,url.path,urlencode(query),''))
        jwt=json.loads(request(oidc_url,os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']))['value']
        federated=json.loads(request(STS,data=urlencode({
            'audience':'//iam.googleapis.com/'+provider,
            'grant_type':'urn:ietf:params:oauth:grant-type:token-exchange',
            'requested_token_type':'urn:ietf:params:oauth:token-type:access_token',
            'scope':'https://www.googleapis.com/auth/cloud-platform',
            'subject_token_type':'urn:ietf:params:oauth:token-type:jwt','subject_token':jwt}).encode()))['access_token']
        payload=json.dumps({'scope':(['https://www.googleapis.com/auth/spreadsheets'] if write else SCOPES.split()),'lifetime':'600s'}).encode()
        result=json.loads(request(f'{IAM}/projects/-/serviceAccounts/{quote(email,safe="")}:generateAccessToken',federated,data=payload,content_type='application/json'))
        token=result['accessToken']
        need(isinstance(token,str) and bool(token),'jeton Google absent')
        return token
    except Blocked:
        raise
    except (KeyError,ValueError,TypeError,AttributeError,OSError):
        raise Blocked('configuration fédérée absente ou invalide') from None


def resource_id(name):
    v=os.environ.get(name,'')
    need(re.fullmatch(r'[A-Za-z0-9_-]{10,150}',v),'identifiant LGH absent ou invalide')
    return v


def get_json(url,token,params=None):
    try:
        return json.loads(request(url+('?' + urlencode(params) if params else ''),token))
    except (ValueError,UnicodeError):
        raise Blocked('réponse Google illisible') from None


def snapshot(token, target=None):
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
    result={}
    for day in sorted([target] if target else docs):
        fid=docs[day]
        # L'export texte reste privé et est immédiatement réduit aux champs publics.
        try:
            text=request(f'{GOOGLE}/files/{quote(fid,safe="")}/export?'+urlencode({'mimeType':'text/plain'}),token,accept='text/plain').decode('utf-8-sig')
        except UnicodeError:
            raise Blocked('archive illisible') from None
        e,r=check_edition(text,day,fid,rows)
        result[day]=(e,r)
    return rows, values, result

def audit(target=None):
    rows, values, result=snapshot(get_token(),target)
    return [{'date':day,**r} for day,(e,r) in result.items()]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date',help='date ISO ; défaut : contrôler toutes les archives')
    a=p.parse_args()
    try:
        for r in audit(a.date):
            # Le rapport ne contient ni texte, ni source, ni identifiant Drive.
            print(json.dumps(r,ensure_ascii=False))
        print('Contrôle privé terminé. Aucun déploiement ni écriture Drive.')
    except Blocked as e:
        raise SystemExit('ARRÊT LGH07 : '+str(e)) from None
    except (ValueError,KeyError,TypeError,OSError):
        raise SystemExit('ARRÊT LGH07 : réponse ou configuration inattendue (détails privés non affichés)') from None

if __name__=='__main__':main()
