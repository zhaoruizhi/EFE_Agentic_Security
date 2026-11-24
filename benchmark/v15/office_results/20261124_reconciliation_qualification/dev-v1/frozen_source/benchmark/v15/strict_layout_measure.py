"""Read layout boxes from the PDF that LibreOffice actually paginated."""
import json
from pathlib import Path
import sys


def extract(pdf):
    import pdfplumber
    pages=[]
    with pdfplumber.open(pdf) as document:
        page_count=len(document.pages)
        for pg in document.pages[:2]:
            words=pg.extract_words(extra_attrs=['size','fontname'],x_tolerance=2,y_tolerance=3)
            rects=[]
            for r in pg.rects:
                rgb=r.get('non_stroking_color')
                if r.get('fill') and isinstance(rgb,(list,tuple)) and len(rgb)==3:
                    rects.append([r['x0'],r['top'],r['x1'],r['bottom'],list(rgb)])
            pages.append({'width':pg.width,'height':pg.height,'words':[
                [w['text'],round(w['x0'],2),round(w['top'],2),round(w['x1'],2),round(w['bottom'],2),
                 round(w['size'],2),w['fontname']] for w in words], 'rects':rects})
    return {'page_count':page_count,'pages':pages}


if __name__=='__main__':
    print(json.dumps(extract(Path(sys.argv[1])),separators=(',',':')))
