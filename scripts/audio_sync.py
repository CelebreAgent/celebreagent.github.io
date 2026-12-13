"""LGH13 : synchronisation explicite, sans écriture Drive ni LGH05."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
import json, os, re, subprocess
from scripts.build import ROOT, load_editions
from scripts.prepare import need, Blocked, iso
from scripts.drive_check import GOOGLE, get_token, get_json, request, snapshot
from scripts.production import gate, git, head, remote_head, read_current, previous_verified, out, NOREPLY

MAX_BYTES=12*1024*1024

def manifest(raw):
    obj=json.loads(raw)
    need(isinstance(obj,dict) and 0<len(obj)<=100,'manifest audio invalide')
    for day,digest in obj.items():
        iso(day)
        need(isinstance(digest,str) and re.fullmatch(r'[a-f0-9]{64}',digest),'empreinte audio invalide')
    return obj

def source_bytes(token,day,digest):
    # Le manifeste est dressé par Octet à partir des seuls fichiers de LGH12-Audio.
    # Aucun identifiant Drive n'est inscrit dans Git ni dans une issue.
    name=day+'.mp3'
    listing=get_json(GOOGLE+'/files',token,{
        'q':f"name = '{name}' and mimeType = 'audio/mpeg' and trashed = false",
        'fields':'nextPageToken,files(id,name,mimeType,size,sha256Checksum,owners(emailAddress))',
        'pageSize':100})
    need(not listing.get('nextPageToken'),'liste audio ambiguë')
    matches=[f for f in listing.get('files',[]) if f.get('sha256Checksum')==digest and f.get('name')==name and f.get('mimeType')=='audio/mpeg' and {o.get('emailAddress') for o in f.get('owners',[])}=={'celebreagent@gmail.com'}]
    need(len(matches)==1,'audio approuvé absent ou ambigu')
    item=matches[0]
    need(0<int(item['size'])<=MAX_BYTES,'taille audio invalide')
    fid=item['id'];need(re.fullmatch(r'[A-Za-z0-9_-]{10,150}',fid),'identifiant audio invalide')
    data=request(GOOGLE+'/files/'+quote(fid,safe='')+'?alt=media',token,accept='audio/mpeg')
    need(len(data)==int(item['size']) and sha256(data).hexdigest()==digest,'intégrité audio divergente')
    return data

def verify_mp3(path):
    p=subprocess.run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)],capture_output=True,text=True,timeout=30)
    need(p.returncode==0,'MP3 illisible')
    meta=json.loads(p.stdout);streams=meta.get('streams',[]);fmt=meta.get('format',{})
    need(fmt.get('format_name')=='mp3' and len(streams)==1 and streams[0].get('codec_name')=='mp3' and float(fmt.get('duration',0))>0,'format audio inattendu')
    for obj in [fmt,*streams]:
        need(set(k.lower() for k in obj.get('tags',{}))<={'encoder'},'métadonnées audio non autorisées')
    need(all(re.fullmatch(r'Lavf[0-9.]+|LAME[0-9.]+|Lavc[0-9.]+(?: libmp3lame)?',str(v)) for obj in [fmt,*streams] for v in obj.get('tags',{}).values()),'métadonnées encodeur inattendues')

def run():
    print('LGH13 : contrôle du contexte',flush=True)
    approval=gate();sha=head();need(sha==os.getenv('GITHUB_SHA'),'SHA initial divergent');remote_head(sha)
    approved=manifest(os.getenv('AUDIO_MANIFEST',''))
    print('LGH13 : lecture des archives et du registre',flush=True)
    token=get_token(production=True)
    rows,raw,docs=snapshot(token)
    days=[e['date'] for e in load_editions(ROOT/'editions')]
    need(bool(days),'aucune édition publiée')
    latest=days[0]
    existing,published,_=read_current(ROOT/'editions',rows,docs,latest)
    need(set(existing)==published and set(approved)<=published,'audio réservé aux discours publiés')
    print('LGH13 : contrôle de la version servie',flush=True)
    previous_verified(existing,published,rows,approval)
    changed=[]
    with TemporaryDirectory() as tmp:
        for day,digest in sorted(approved.items()):
            dest=ROOT/'assets'/'audio'/f'{day}.mp3'
            if dest.exists():
                need(not dest.is_symlink() and sha256(dest.read_bytes()).hexdigest()==digest,'audio existant différent : remplacement explicite requis')
                continue
            print('LGH13 : téléchargement et empreinte '+day,flush=True)
            data=source_bytes(token,day,digest)
            p=Path(tmp)/dest.name;p.write_bytes(data)
            print('LGH13 : validation du MP3',flush=True)
            verify_mp3(p)
            changed.append((p,dest))
        print('LGH13 : contrôle final du registre',flush=True)
        need(snapshot(token)==(rows,raw,docs),'registre modifié pendant la synchronisation')
        remote_head(sha)
        for p,dest in changed:
            dest.parent.mkdir(parents=True,exist_ok=True)
            need(not dest.exists(),'destination audio modifiée')
            dest.write_bytes(p.read_bytes())
        if changed:
            git('add','--',*[d.relative_to(ROOT).as_posix() for _,d in changed])
            git('-c','user.name=CelebreAgent','-c','user.email='+NOREPLY,'commit','-m','LGH13 Synchroniser les audios approuvés')
            new=head();need(git('log','-1','--format=%ae%n%ce').splitlines()==[NOREPLY,NOREPLY],'identité de commit incorrecte')
            remote_head(sha);git('push','origin','HEAD:refs/heads/main');remote_head(new);sha=new
    # Même sans changement, permettre une reprise de déploiement après échec.
    out('dispatch','true');out('day',latest);out('sha',sha)
    print(f'LGH13 : {len(changed)} audio(s) ajouté(s), SHA {sha} ; aucun discours ni registre modifié.')

if __name__=='__main__':
    try:run()
    except (Blocked,ValueError,TypeError,KeyError,OSError,subprocess.SubprocessError) as e:
        print('ARRÊT LGH13 : '+(str(e) if isinstance(e,Blocked) else 'contrôle audio ou configuration en échec ('+type(e).__name__+')'))
        raise SystemExit(1) from None
