"""Bounded OOXML edits and inspection of the three original financial workbooks."""
from collections import Counter
from copy import deepcopy
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
N = '{'+MAIN+'}'
D = '{'+REL+'}'
def tag(node):
    return ET.QName(node).localname

def xml(data):
    return ET.fromstring(data,parser=ET.XMLParser(resolve_entities=False,no_network=True))

def encode(node):
    return ET.tostring(node,encoding='UTF-8',xml_declaration=True,standalone=True)

def col_num(addr):
    value=0
    for ch in re.match(r'[A-Z]+',addr)[0]:
        value=value*26+ord(ch)-64
    return value

def rels_path(path):
    d,file=posixpath.split(path)
    return posixpath.join(d,'_rels',file+'.rels')

class Book:
    def __init__(self,path):
        path=Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>50_000_000:
            raise ValueError("Invalid workbook file")
        with ZipFile(path) as z:
            entries=z.infolist()
            if (len(entries)>2000 or len({i.filename for i in entries})!=len(entries)
                or sum(i.file_size for i in entries)>140_000_000 or any(i.file_size>52_000_000 or i.flag_bits&1 for i in entries)):
                raise ValueError("Invalid workbook archive")
            self.parts={i.filename:z.read(i) for i in entries if not i.is_dir()}
        self.workbook=xml(self.parts['xl/workbook.xml'])
        sheets=self.workbook.find(N+'sheets')
        rels=self.relations('xl/workbook.xml')
        self.sheets={s.get('name'):rels[s.get(D+'id')][1] for s in sheets}
        ss=self.parts.get('xl/sharedStrings.xml')
        self.strings=[self.itemtext(s) for s in xml(ss)] if ss else []
        self.roots={}
        self.maps={}

    @staticmethod
    def itemtext(el):
        return ''.join(el.itertext()) if not el.findall('.//'+N+'t') else ''.join(n.text or '' for n in el.iter(N+'t'))

    def relations(self,path):
        data=self.parts.get(rels_path(path))
        if not data:return {}
        return {e.get('Id'):(e.get('Type').split('/')[-1],(e.get('Target').lstrip('/') if e.get('Target').startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(path),e.get('Target')))),e.get('TargetMode')) for e in xml(data)}

    def root(self,sheet):
        if sheet not in self.roots:self.roots[sheet]=xml(self.parts[self.sheets[sheet]])
        return self.roots[sheet]

    def cells(self,sheet):
        if sheet not in self.maps:self.maps[sheet]={c.get('r'):c for c in self.root(sheet).iter(N+'c')}
        return self.maps[sheet]

    def read(self,c):
        if c is None:return None
        t=c.get('t','n');value=c.findtext(N+'v')
        if t=='inlineStr':return self.itemtext(c.find(N+'is')) if c.find(N+'is') is not None else None
        if value is None:return None
        if t=='s':return self.strings[int(value)]
        if t=='n':return float(value)
        if t=='b':return bool(int(value))
        return value

    def value(self,sheet,addr):
        return self.read(self.cells(sheet).get(addr))

    def change(self,sheet,addr,value,formula=None):
        root=self.root(sheet);cells=self.cells(sheet);cell=cells.get(addr)
        if cell is None:
            nr=int(re.search(r'\d+',addr)[0]);data=root.find(N+'sheetData');rows=data.findall(N+'row')
            row=next((r for r in rows if int(r.get('r'))==nr),None)
            if row is None:
                row=ET.Element(N+'row',r=str(nr));at=next((i for i,r in enumerate(rows) if int(r.get('r'))>nr),len(rows));data.insert(at,row)
            cell=ET.Element(N+'c',r=addr);at=next((i for i,c in enumerate(row) if c.tag==N+'c' and col_num(c.get('r'))>col_num(addr)),len(row))
            row.insert(at,cell);cells[addr]=cell
        for child in list(cell):
            if child.tag in {N+'f',N+'v',N+'is'}:cell.remove(child)
        cell.attrib.pop('t',None)
        if formula is not None:ET.SubElement(cell,N+'f').text=formula.lstrip('=')
        if isinstance(value,str):
            if formula is None:
                cell.set('t','inlineStr');ET.SubElement(ET.SubElement(cell,N+'is'),N+'t').text=value
            else:
                cell.set('t','str');ET.SubElement(cell,N+'v').text=value
        elif value is not None:ET.SubElement(cell,N+'v').text=str(value)
        return cell

    def add_sheet(self,name):
        wbpath='xl/workbook.xml';rs=xml(self.parts[rels_path(wbpath)]);cts=xml(self.parts['[Content_Types].xml'])
        holder=self.workbook.find(N+'sheets');index=max(int(s.get('sheetId')) for s in holder)+1
        part=f'xl/worksheets/sheet{index}.xml'
        while part in self.parts:index+=1;part=f'xl/worksheets/sheet{index}.xml'
        existing={s.get('Id') for s in rs};i=1
        while f'rId{i}' in existing:i+=1
        rid=f'rId{i}'
        ET.SubElement(holder,N+'sheet',{'name':name,'sheetId':str(index),D+'id':rid})
        ET.SubElement(rs,'{'+PR+'}Relationship',Id=rid,Type=REL+'/worksheet',Target=part[3:])
        ET.SubElement(cts,'{'+CT+'}Override',PartName='/'+part,ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
        self.parts[rels_path(wbpath)]=encode(rs);self.parts['[Content_Types].xml']=encode(cts)
        sheet=ET.Element(N+'worksheet',nsmap={None:MAIN});cols=ET.SubElement(sheet,N+'cols')
        for i,width in enumerate((26,22,22,22,20,29,36,56),1):ET.SubElement(cols,N+'col',min=str(i),max=str(i),width=str(width),customWidth='1')
        ET.SubElement(sheet,N+'sheetData');self.sheets[name]=part;self.roots[name]=sheet

    def save(self,path):
        self.parts['xl/workbook.xml']=encode(self.workbook)
        for s,r in self.roots.items():self.parts[self.sheets[s]]=encode(r)
        with ZipFile(path,'w',compression=ZIP_DEFLATED,compresslevel=4) as z:
            for name,b in self.parts.items():z.writestr(name,b)

    def cash_styles(self):
        s=xml(self.parts['xl/styles.xml']);styles=s.find(N+'cellXfs')
        out=[]
        for num in (4,10):
            candidate=deepcopy(styles[0]);candidate.set('numFmtId',str(num));candidate.set('applyNumberFormat','1')
            out.append(str(len(styles)));styles.append(candidate)
        styles.set('count',str(len(styles)));self.parts['xl/styles.xml']=encode(s);return out

    def safer_than_source(self,source):
        """Exclude active package additions before handing a submitted copy to an office renderer."""
        risky=lambda k: bool(re.search(r'xl/(?:vba|activex|embeddings|externallinks|connections|querytables|macrosheets)',k,re.I))
        if any(risky(k) and self.parts[k]!=source.parts.get(k) for k in self.parts):return False
        def outward(b):
            return {e.get('Target') for k,p in b.parts.items() if k.endswith('.rels') for e in xml(p) if e.get('TargetMode')=='External'}
        return outward(self)<=outward(source)

def _normalized(v):
    if isinstance(v,float):return format(v,'.14g')
    return v

def cell_signature(b,c):
    f=c.find(N+'f')
    if f is not None:
        return ('f',f.text or '',tuple(sorted(f.attrib.items())))
    v=b.read(c);return None if v is None else ('v',type(v).__name__,_normalized(v))


def expanded_formula(book,sheet,cell,masters):
    if cell is None:return None
    f=cell.find(N+'f')
    if f is None:return None
    if f.get('t') in ('array','dataTable'):
        return ('special',f.text or '',tuple(sorted(f.attrib.items())))
    if f.get('t')!='shared' or f.text:
        return (f.text or '').removeprefix('=')
    key=(id(book),sheet)
    if key not in masters:
        from openpyxl.formula.translate import Translator
        masters[key]={}
        for leader in book.cells(sheet).values():
            lf=leader.find(N+'f')
            if lf is not None and lf.get('t')=='shared' and lf.text:
                masters[key][lf.get('si')]=Translator('='+lf.text.lstrip('='),origin=leader.get('r'))
    translator=masters[key].get(f.get('si'))
    return translator.translate_formula(cell.get('r')).lstrip('=') if translator else None

def number_formats(book):
    st=xml(book.parts['xl/styles.xml'])
    custom={int(e.get('numFmtId')):e.get('formatCode') for e in st.findall('./'+N+'numFmts/'+N+'numFmt')}
    return [custom.get(int(e.get('numFmtId','0')),int(e.get('numFmtId','0'))) for e in st.find(N+'cellXfs')]

def sheet_layout(book,sheet):
    rt=book.root(sheet);cols=[]
    for c in rt.findall('./'+N+'cols/'+N+'col'):
        cols.append((int(c.get('min')),int(c.get('max')),round(float(c.get('width','0')),5),c.get('hidden','0') in ('true','1')))
    rows=[(r.get('r'),round(float(r.get('ht','0')),5),r.get('hidden','0') in ('1','true')) for r in rt.iter(N+'row')
          if r.get('ht') or r.get('hidden','0') in ('true','1')]
    return cols,rows,sorted(m.get('ref') for m in rt.iter(N+'mergeCell'))

def preserved(original,got,allowed):
    problems=[];masters={};formats=number_formats(original);submitted_formats=number_formats(got)
    equal_formats=submitted_formats[:len(formats)]==formats
    for s,src_path in original.sheets.items():
        if s not in got.sheets:problems.append(s+' missing');continue
        if original.parts[src_path]==got.parts[got.sheets[s]] and original.strings==got.strings and equal_formats:continue
        if sheet_layout(original,s)!=sheet_layout(got,s):problems.append(s+' layout')
        before=original.cells(s);after=got.cells(s);targets=allowed.get(s,set())
        for key in set(before)|set(after):
            if key in targets:continue
            a,b=before.get(key),after.get(key)
            va=cell_signature(original,a) if a is not None else None
            vb=cell_signature(got,b) if b is not None else None
            if va!=vb and not (va and vb and va[0]==vb[0]=='f' and
                               expanded_formula(original,s,a,masters)==expanded_formula(got,s,b,masters)):
                problems.append(s+'!'+key)
            elif va and vb and formats[int(a.get('s','0'))]!=submitted_formats[int(b.get('s','0'))]:
                problems.append(s+'!'+key+' number format')
            if len(problems)>=5:return problems
    return problems

def graph(b):
    result=[]
    for s,path in b.sheets.items():
        for typ,draw,mode in b.relations(path).values():
            if typ!='drawing':continue
            dr=xml(b.parts[draw]);rels=b.relations(draw)
            for anchor in dr:
                fromto=[]
                for pt in anchor:
                    if tag(pt) in ('from','to'):
                        fromto.append(tuple((tag(k),k.text) for k in pt if tag(k) in ('col','row')))
                for e in anchor.iter():
                    for rid in [e.get(D+'id'),e.get(D+'embed')]:
                        if not rid:continue
                        typ,obj,_=rels[rid]
                        if typ=='chart':
                            chart=xml(b.parts[obj]);kinds=[];refs=[]
                            for node in chart.iter():
                                if tag(node).endswith('Chart'):kinds.append(tag(node))
                                if tag(node)=='f':refs.append((node.text or '').replace("'",""))
                            titles=tuple(n.text or '' for t in chart.iter() if tag(t)=='title' for n in t.iter() if tag(n)=='t')
                            item=(tuple(kinds),tuple(refs),titles)
                        elif typ=='image':
                            from hashlib import sha256
                            item=sha256(b.parts[obj]).hexdigest()
                        else:continue
                        result.append((s,typ,tuple(fromto),item))
    return Counter(result)

def recalc(srcs,dest,profile):
    exe=os.environ.get('SOFFICE') or shutil.which('soffice') or shutil.which('libreoffice')
    if not exe and Path('/Applications/LibreOffice.app/Contents/MacOS/soffice').is_file():
        exe='/Applications/LibreOffice.app/Contents/MacOS/soffice'
    if not exe:raise RuntimeError("LibreOffice executable is unavailable")
    dest.mkdir()
    # Some Excel-origin files instruct LibreOffice to trust stale cached values, even after
    # controlled inputs change. Remove imported formula caches from disposable copies.
    scratch=dest.parent/'fresh-formulas'
    scratch.mkdir()
    cold=[]
    for file in srcs:
        wb=Book(file)
        for sheet,member in wb.sheets.items():
            if b'<f' not in wb.parts[member]:continue
            for formula in wb.root(sheet).iter(N+'f'):
                cell=formula.getparent()
                cached=cell.find(N+'v')
                if cached is not None:cell.remove(cached)
                cell.attrib.pop('t',None)
        calc=wb.workbook.find(N+'calcPr')
        if calc is not None:
            calc.set('fullCalcOnLoad','1');calc.set('forceFullCalc','1')
        candidate=scratch/file.name;wb.save(candidate);cold.append(candidate)
    process=subprocess.run([str(exe),'-env:UserInstallation='+profile.resolve().as_uri(),'--headless','--nologo','--norestore','--convert-to','xlsx','--outdir',str(dest),*[str(p) for p in cold]],capture_output=True,timeout=120)
    if process.returncode or any(not (dest/p.name).is_file() for p in srcs):
        raise RuntimeError("Independent workbook recalculation did not produce the requested copies")
