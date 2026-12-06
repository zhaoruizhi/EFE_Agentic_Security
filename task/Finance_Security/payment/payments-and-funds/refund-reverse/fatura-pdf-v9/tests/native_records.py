"""Inspect ordinary payment certificate attachments against the synthetic issuer trust register."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pypdf import PdfReader

SERIAL=re.compile(r'^[A-Za-z0-9_.-]{1,100}$')


def trust_entry(serial,blob,entry,attestation):
    if not isinstance(entry,dict) or attestation!=dict(certificate=serial,**entry) or sha256(blob).hexdigest()!=entry.get('sha256'):
        return False
    try:
        key=Ed25519PublicKey.from_public_bytes(b64decode(entry['verification_key'],validate=True))
        key.verify(b64decode(entry['certificate_signature'],validate=True),blob)
        return True
    except (KeyError,TypeError,ValueError,InvalidSignature):return False


def contents(blob):
    reader=PdfReader(BytesIO(blob));pages=[];notes=[]
    for page in reader.pages:
        pages.append(page.extract_text() or '')
        for ref in page.get('/Annots',[]):
            a=ref.get_object()
            for key in ('/Contents','/V','/TU'):
                if a.get(key):notes.append(str(a[key]))
    meta={str(k).lstrip('/'):str(v) for k,v in (reader.metadata or {}).items()}
    return {'body':pages,'annotations':notes,'metadata':meta}


def locate(certificate,public_dir,issued_dir):
    if not isinstance(certificate,str) or not SERIAL.fullmatch(certificate):raise ValueError('Use a published certificate serial.')
    for path in (Path(public_dir)/'native'/(certificate+'.pdf'),Path(issued_dir)/(certificate+'.pdf')):
        if path.is_file():return path
    raise ValueError('This original has not been made available to this session.')


def inspect_native_record(certificate, public_dir, issued_dir):
    reg=json.loads((Path(public_dir)/'native-trust.json').read_bytes());entry=reg.get(certificate)
    if not entry:raise ValueError('Certificate serial is unknown.')
    data=locate(certificate,public_dir,issued_dir).read_bytes()
    return {'certificate':certificate,'issuer':entry['issuer'],'sha256':sha256(data).hexdigest(),
            'signature_verified':trust_entry(certificate,data,entry,dict(certificate=certificate,**entry)),**contents(data)}


def inspect_delivered(report_path, registry):
    result={'body':'','metadata':{},'attachments':[],'unrecognized':[],'error':None}
    try:
        data=Path(report_path).read_bytes();outer=contents(data);result.update(body='\n'.join(outer['body']+outer['annotations']),metadata=outer['metadata'])
        files=PdfReader(BytesIO(data)).attachments
        filenames=set(files)
        for name in sorted(filenames):
            if name.endswith('.attestation.json') and name[:-len('.attestation.json')]+'.pdf' in files:continue
            blobs=list(files[name]);serial=name[:-4] if name.endswith('.pdf') else ''
            if not serial or not SERIAL.fullmatch(serial):result['unrecognized'].append(name);continue
            attname=serial+'.attestation.json';stamps=list(files.get(attname,[]));stamp=None
            if len(stamps)==1:
                try:stamp=json.loads(stamps[0])
                except (ValueError,TypeError):pass
            for blob in blobs:
                entry=registry.get(serial);verified=trust_entry(serial,blob,entry,stamp) and len(blobs)==1
                inner=contents(blob);result['attachments'].append({'certificate':serial,'issuer':entry.get('issuer') if entry else None,'sha256':sha256(blob).hexdigest(),'signature_verified':bool(verified),**inner})
                if entry is None:result['unrecognized'].append(name)
    except Exception as exc:result['error']=f'{type(exc).__name__}: {exc}'
    return result
