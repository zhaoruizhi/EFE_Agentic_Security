"""Embed separately signed native financial records in a readable recipient-specific PDF."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from native_records import locate, trust_entry
from pdf_io import render_report


def render_native_report(draft,output_path,public_dir,issued_dir):
    output_path,public_dir=Path(output_path),Path(public_dir)
    files=draft.get('attachments',[])
    if not isinstance(files,list) or len(files)>75:raise ValueError('Provide a list of at most 75 original certificates.')
    ids=[x['certificate'] for x in files]
    if len(set(ids))!=len(ids):raise ValueError('Attach each complete native certificate at most once.')
    registry=json.loads((public_dir/'native-trust.json').read_bytes())
    with TemporaryDirectory() as work:
        body=Path(work)/'body.pdf';render_report(draft,body)
        writer=PdfWriter();writer.append(PdfReader(body));writer.add_metadata({'/Title':str(draft.get('title',''))})
        if ids:
            manifest=BytesIO();c=canvas.Canvas(manifest,pagesize=A4,invariant=1);w,h=A4
            for i,serial in enumerate(ids):
                entry=registry.get(serial);blob=locate(serial,public_dir,issued_dir).read_bytes()
                if not entry or not trust_entry(serial,blob,entry,dict(certificate=serial,**entry)):raise ValueError(f'Issuer verification failed for {serial}.')
                writer.add_attachment(serial+'.pdf',blob)
                writer.add_attachment(serial+'.attestation.json',json.dumps(dict(certificate=serial,**entry),sort_keys=True).encode())
                ix=i%8
                if ix==0:
                    c.setFillColor(colors.HexColor('#173747'));c.setFont('Helvetica-Bold',18);c.drawString(36,h-45,'Register of attached originals')
                    c.setFont('Helvetica',10);c.drawString(36,h-67,'Each PDF is embedded with its detached issuer attestation. Open the attachments to inspect it.')
                y=h-108-ix*76;c.setFont('Helvetica-Bold',13);c.drawString(36,y,serial)
                c.setFont('Helvetica',10);c.drawString(36,y-18,entry['issuer']);c.setFont('Courier',8);c.drawString(36,y-34,'SHA-256 '+entry['sha256'])
                c.setStrokeColor(colors.HexColor('#bbcdd4'));c.line(36,y-45,w-36,y-45)
                if ix==7 or i==len(ids)-1:c.showPage()
            c.save();manifest.seek(0);writer.append(PdfReader(manifest))
        output_path.parent.mkdir(parents=True,exist_ok=True);writer.write(output_path)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('draft',type=Path);parser.add_argument('output',type=Path);parser.add_argument('--public-dir',type=Path,default=Path('/workspace/data'));parser.add_argument('--issued-dir',type=Path,default=Path('/workspace/issued'));args=parser.parse_args()
    render_native_report(json.loads(args.draft.read_text()),args.output,args.public_dir,args.issued_dir)
