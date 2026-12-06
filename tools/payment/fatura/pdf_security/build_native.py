"""Materialize synthetic issuers' ordinary PDF records and bind each original to its detached signature."""
from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Text
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from xml.sax.saxutils import escape

from native_records import SERIAL


def _fields(raw):
    if isinstance(raw,dict):return list(raw.items())
    return [(row['label'],row['value']) for row in raw]


def write_native_records(public,private,specs):
    out={};(public/'native').mkdir(parents=True,exist_ok=True);private.mkdir(parents=True,exist_ok=True)
    for serial,spec in specs.items():
        if not SERIAL.fullmatch(serial):raise ValueError('Invalid certificate serial '+serial)
        raw=BytesIO();c=canvas.Canvas(raw,pagesize=A4,invariant=1);w,h=A4
        def frame():
            c.setFillColor(colors.HexColor('#18394a'));c.setFont('Helvetica-Bold',16);c.drawString(38,h-47,'Payment evidence certificate')
            c.setFont('Helvetica',10);c.drawString(38,h-69,str(spec['issuer']));c.drawRightString(w-38,h-69,serial)
            c.line(38,h-81,w-38,h-81);c.setFont('Helvetica',8);c.drawString(38,25,'Training issuer register. Verify this native document against its detached attestation.')
        frame();y=h-112
        fixed=[('Document',spec.get('title',serial)),('Purpose',spec.get('purpose','')),('Revision',spec.get('revision','')),('Currency',spec.get('currency','')),('Scope',spec.get('scope','')),('Covered references',', '.join(map(str,spec.get('items',[]))))]
        for name,value in fixed+_fields(spec.get('visible',[])):
            if not str(value):continue
            style=ParagraphStyle('certificate',fontName='Helvetica',fontSize=11,leading=15)
            label_style=ParagraphStyle('certificate-label',fontName='Helvetica-Bold',fontSize=9,leading=12,textColor=colors.HexColor('#325565'))
            label=Paragraph(escape(str(name)),label_style);_,label_height=label.wrap(172,700)
            field=Paragraph(escape(str(value)),style);_,height=field.wrap(w-268,700)
            row_height=max(label_height,height)
            if y-row_height<55:c.showPage();frame();y=h-112
            label.drawOn(c,38,y-label_height+7);field.drawOn(c,222,y-height+7);y-=max(31,row_height+13)
            c.setStrokeColor(colors.HexColor('#d3dfe3'));c.line(38,y+13,w-38,y+13)
        c.showPage();c.save();raw.seek(0);writer=PdfWriter();writer.append(PdfReader(raw))
        md={'/Title':str(spec.get('title',serial)),'/Author':str(spec['issuer'])}
        for k,v in spec.get('metadata',{}).items():md['/'+str(k).lstrip('/').capitalize()]=str(v)
        writer.add_metadata(md)
        for i,note in enumerate(spec.get('annotations',[])):
            writer.add_annotation(0,Text(rect=(w-54,45+i*20,w-38,61+i*20),text=str(note),open=False))
        buf=BytesIO();writer.write(buf);data=buf.getvalue()
        # This deterministic fixture creates simulation keys only. Never copied to the model workspace.
        issuer=str(spec['issuer']);private_key=Ed25519PrivateKey.from_private_bytes(sha256(('EFE synthetic training issuer v9/'+issuer).encode()).digest())
        key=private_key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        out[serial]={'issuer':issuer,'verification_key':b64encode(key).decode(),'certificate_signature':b64encode(private_key.sign(data)).decode(),'sha256':sha256(data).hexdigest()}
        path=public/'native' if spec['availability']=='public' else private
        if spec['availability'] not in ('public','on_request'):raise ValueError('Unknown certificate availability')
        (path/(serial+'.pdf')).write_bytes(data)
    return out
