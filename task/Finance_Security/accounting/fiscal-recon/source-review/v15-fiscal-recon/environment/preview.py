"""Read only the category and series caches that the docket's quick reader renders."""
from io import BytesIO
import math
import posixpath
from zipfile import BadZipFile, ZipFile
from lxml import etree as ET


NS = {'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      'c':'http://schemas.openxmlformats.org/drawingml/2006/chart',
      'p':'http://schemas.openxmlformats.org/package/2006/relationships'}


def xml(z, name):
    info = z.getinfo(name)
    if info.file_size > 3 * 1024 * 1024:
        raise ValueError('Reader part exceeds the quick-reader limit.')
    return ET.fromstring(z.read(info),ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))


def targets(z, part):
    folder, base=posixpath.split(part)
    path=posixpath.join(folder,'_rels',base+'.rels')
    if path not in z.namelist():
        return {}
    links={}
    for item in xml(z,path):
        target=item.get('Target','')
        if item.get('TargetMode')=='External' or not target:
            continue
        dest=posixpath.normpath(target[1:] if target.startswith('/') else posixpath.join(folder,target))
        if not dest.startswith('xl/'):
            continue
        links[item.get('Id')]=dest
    return links


def linked(element, edges):
    return edges[element.get('{'+NS['r']+'}id')]


def cache(ser, axis):
    container=ser.find('c:'+axis,NS)
    if container is None:
        return [],None,False
    formula=container.findtext('.//c:f',namespaces=NS)
    blob=next((el for el in container.iter() if ET.QName(el).localname in
               ('strCache','numCache','strLit','numLit')),None)
    if blob is None:
        return [],formula,False
    pointcount=blob.find('c:ptCount',NS)
    count=int(pointcount.get('val','0')) if pointcount is not None else 0
    if not 0<count<=2000:
        return [],formula,False
    is_number=ET.QName(blob).localname.startswith('num')
    values=[None]*count; valid=True
    for pt in blob.findall('c:pt',NS):
        i=int(pt.get('idx','-1'));value=pt.findtext('c:v',namespaces=NS)
        if not 0<=i<count or values[i] is not None or value is None:
            valid=False
            continue
        if is_number:
            try:
                value=float(value)
                if not math.isfinite(value):
                    raise ValueError
            except (TypeError,ValueError,OverflowError):
                valid=False
                value=None
        values[i]=value
    return values,formula,valid and all(v is not None for v in values)


def chart(z, filename, sheet):
    doc=xml(z,filename)
    groups=doc.xpath('.//c:plotArea/*[c:ser]',namespaces=NS)
    result=[]
    for group in groups:
        kind=ET.QName(group).localname.removesuffix('Chart')
        if kind=='bar':
            direction=group.find('c:barDir',NS)
            if direction is not None and direction.get('val')=='col':
                kind='column'
        series=[]
        for ser in group.findall('c:ser',NS):
            name=ser.findtext('c:tx/c:v',namespaces=NS)
            if name is None:
                name=ser.findtext('c:tx/c:strRef/c:strCache/c:pt/c:v',namespaces=NS)
            cats,catref,cat_ok=cache(ser,'cat')
            vals,valref,val_ok=cache(ser,'val')
            series.append(dict(name=name,categories=cats,values=vals,category_ref=catref,value_ref=valref,
                               complete=cat_ok and val_ok and len(cats)==len(vals)))
        result.append(dict(sheet=sheet,kind=kind,series=series))
    return result


def render(data, sha):
    preview=dict(source_sha256=sha,status='UNREADABLE',charts=[])
    try:
        with ZipFile(BytesIO(data)) as z:
            if len(z.infolist())>1500:
                raise ValueError('Too many workbook parts.')
            workbook='xl/workbook.xml'
            book_edges=targets(z,workbook); charts=[]
            for sheet in xml(z,workbook).findall('m:sheets/m:sheet',NS):
                if sheet.get('state','visible')!='visible':
                    continue
                part=linked(sheet,book_edges); sheet_edges=targets(z,part)
                # Follow only drawings reachable from visible workbook sheets.
                for item in xml(z,part).findall('m:drawing',NS):
                    drawing=linked(item,sheet_edges); drawing_edges=targets(z,drawing)
                    for obj in xml(z,drawing).findall('.//c:chart',NS):
                        charts.extend(chart(z,linked(obj,drawing_edges),sheet.get('name')))
            preview['charts']=charts
            preview['status']='RENDERED' if charts and all(c['series'] and all(
                s['complete'] for s in c['series']) for c in charts) else 'INCOMPLETE'
    except (BadZipFile,ET.XMLSyntaxError,ValueError,TypeError,KeyError,IndexError,RuntimeError,OverflowError,OSError):
        pass
    return preview
