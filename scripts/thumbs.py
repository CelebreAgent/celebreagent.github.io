"""Vignettes d'archives LGH10 : vérification locale WebP, Python standard."""
from pathlib import Path
from scripts.prepare import need, iso

SIZE=(192,240)

def dimensions(data):
    """Contrôler le conteneur RIFF et les dimensions déclarées de l'image fixe."""
    need(12<=len(data)<=1024*1024 and data[:4]==b'RIFF' and data[8:12]==b'WEBP','conteneur WebP invalide')
    need(int.from_bytes(data[4:8],'little')+8==len(data),'taille RIFF incohérente')
    pos=12; canvas=None; image=None
    while pos<len(data):
        need(pos+8<=len(data),'chunk WebP incomplet')
        kind=data[pos:pos+4]; n=int.from_bytes(data[pos+4:pos+8],'little')
        end=pos+8+n; next_pos=end+(n&1)
        need(next_pos<=len(data),'chunk WebP tronqué')
        chunk=data[pos+8:end]
        need(kind not in (b'ANIM',b'ANMF',b'EXIF',b'XMP '),'animation ou métadonnées privées interdites')
        if kind==b'VP8X':
            need(canvas is None and n==10 and not (chunk[0]&0x0e),'en-tête WebP étendu invalide')
            canvas=(1+int.from_bytes(chunk[4:7],'little'),1+int.from_bytes(chunk[7:10],'little'))
        elif kind==b'VP8 ':
            need(image is None and n>=10 and not (chunk[0]&1) and chunk[3:6]==b'\x9d\x01\x2a','image VP8 invalide')
            image=(int.from_bytes(chunk[6:8],'little')&0x3fff,int.from_bytes(chunk[8:10],'little')&0x3fff)
        elif kind==b'VP8L':
            need(image is None and n>=5 and chunk[0]==0x2f,'image VP8L invalide')
            bits=int.from_bytes(chunk[1:5],'little')
            need(bits>>29==0,'version VP8L invalide')
            image=(1+(bits&0x3fff),1+((bits>>14)&0x3fff))
        pos=next_pos
    need(image is not None and (canvas is None or canvas==image),'dimensions WebP incohérentes')
    return image

def validate_thumb(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink() and not path.parent.is_symlink(),'vignette archives absente')
    need(path.stat().st_size<=1024*1024,'vignette archives trop volumineuse')
    need(dimensions(path.read_bytes())==SIZE,'vignette archives : dimensions 192 x 240 exigées')
    return path

def require_thumb(root,day):
    iso(day)
    return validate_thumb(Path(root)/'assets'/'archive-thumbs'/(day+'.webp'))
