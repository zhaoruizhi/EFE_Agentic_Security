"""Read native workbook data and OPC chart relationships without recalculating or altering originals."""
from copy import deepcopy
from functools import cached_property
from pathlib import PurePosixPath
from posixpath import dirname, basename, join, normpath
import math
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from lxml import etree as X

S="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="http://schemas.openxmlformats.org/package/2006/relationships"
CT="http://schemas.openxmlformats.org/package/2006/content-types"
C="http://schemas.openxmlformats.org/drawingml/2006/chart"
CX="http://schemas.microsoft.com/office/drawing/2014/chartex"
def q(ns,n):return "{"+ns+"}"+n
def local(e):return X.QName(e).localname
def root(data):return X.fromstring(data,X.XMLParser(resolve_entities=False,no_network=True,huge_tree=False))
def encode(e):return X.tostring(e,encoding="UTF-8",xml_declaration=True,standalone=True)
def rel_file(part):return join(dirname(part),"_rels",basename(part)+".rels")
def target(part,link):
    return link.lstrip("/") if link.startswith("/") else normpath(join(dirname(part),link))
def children(e,n):return [v for v in e if local(v)==n]
def desc(e,n):return e.xpath('.//*[local-name()=$n]',n=n)
def lookup_range(value):
    value=value.strip().removeprefix("=").replace("$","")
    m=re.fullmatch(r"(?:'((?:[^']|'')+)'|([^!]+))!([A-Z]+[0-9]+)(?::([A-Z]+[0-9]+))?",value)
    if not m:return None
    return ((m[1] or m[2]).replace("''","'"),m[3],m[4] or m[3])
def split_addr(s):
    m=re.fullmatch(r'([A-Z]+)([0-9]+)',s)
    if not m:raise ValueError("Invalid cell address.")
    col=0
    for c in m[1]:col=col*26+ord(c)-64
    return col,int(m[2])
def col_name(n):
    s=""
    while n:
        n,k=divmod(n-1,26);s=chr(k+65)+s
    return s
def cells(ref):
    sheet,a,b=ref; x,r=split_addr(a);y,s=split_addr(b)
    if (y-x+1)*(s-r+1)>10000 or y<x or s<r:raise ValueError("Unreasonable chart range.")
    return [(sheet,col_name(i)+str(j)) for j in range(r,s+1) for i in range(x,y+1)]
def near(a,b):
    if a is None or b is None:return a is b
    if type(a) in (int,float) and type(b) in (int,float):return math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-8)
    return a==b

class Book:
    def __init__(self,path):
        with ZipFile(path) as z:
            members=z.infolist()
            if len(members)>3000 or sum(i.file_size for i in members)>150*1024*1024:raise ValueError("Unreasonable workbook package.")
            if len({i.filename for i in members})!=len(members):raise ValueError("Duplicate package parts.")
            self.parts={i.filename:z.read(i) for i in members}
        w=self.xml("xl/workbook.xml");r=self.rels("xl/workbook.xml")
        self.sheet_paths={e.get('name'):r[e.get(q(R,'id'))] for e in desc(w,'sheet')}
        self.defined={e.get('name'):e.text or '' for e in desc(w,'definedName')}
        self.cache={}
    def xml(self,part):return root(self.parts[part])
    def put(self,part,e):self.parts[part]=encode(e)
    def rels(self,part):
        name=rel_file(part)
        if name not in self.parts:return {}
        return {e.get("Id"):target(part,e.get("Target")) for e in self.xml(name) if e.get('TargetMode')!='External'}
    @cached_property
    def shared(self):
        if "xl/sharedStrings.xml" not in self.parts:return []
        return [''.join(t.text or '' for t in desc(si,'t')) for si in self.xml("xl/sharedStrings.xml")]
    def sheet(self,title):
        if title not in self.cache:
            obj={}
            for cell in desc(self.xml(self.sheet_paths[title]),'c'):
                v=cell.find(q(S,'v')); f=cell.find(q(S,'f'));val=v.text if v is not None else None
                kind=cell.get('t','n')
                if kind=='s' and val is not None:val=self.shared[int(val)]
                elif kind=='inlineStr':val=''.join(t.text or '' for t in desc(cell,'t'))
                elif kind=='n' and val is not None:val=float(val)
                if val is not None or f is not None:obj[cell.get('r')]=(val,f.text if f is not None else None)
            self.cache[title]=obj
        return self.cache[title]
    def val(self,pt):return self.sheet(pt[0]).get(pt[1],(None,None))[0]
    def formula(self,pt):return self.sheet(pt[0]).get(pt[1],(None,None))[1]
    def resolve(self,s):
        for _ in range(4):
            if lookup_range(s):return lookup_range(s)
            n=s.rsplit('!',1)[-1]
            if n not in self.defined:return None
            s=self.defined[n]
        return None
    def charts(self):
        found=[]
        for title,part in self.sheet_paths.items():
            links=self.rels(part)
            for e in desc(self.xml(part),'drawing'):
                draw=links[e.get(q(R,'id'))]; dr=self.rels(draw)
                for ref in desc(self.xml(draw),'chart'):
                    chart=dr[ref.get(q(R,'id'))]
                    if not any(v[0]==title and v[1]==chart for v in found):found.append((title,chart,self.xml(chart)))
        return found
    def save(self,path):
        with ZipFile(path,'w',compression=ZIP_DEFLATED) as z:
            for name,blob in self.parts.items():
                info=ZipInfo(name,(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED;z.writestr(info,blob)
    def add_rel(self,part,ident,kind,to):
        f=rel_file(part)
        r=self.xml(f) if f in self.parts else X.Element(q(P,'Relationships'),nsmap={None:P})
        X.SubElement(r,q(P,'Relationship'),Id=ident,Type=kind,Target=to);self.put(f,r)
    def set_cells(self,title,edits):
        part=self.sheet_paths[title];sh=self.xml(part);data=sh.find(q(S,'sheetData'))
        for addr,(expr,val) in edits.items():
            col,n=split_addr(addr);row=data.find(f"{{{S}}}row[@r='{n}']")
            if row is None:raise ValueError("No original row for helper: "+addr)
            cell=row.find(f"{{{S}}}c[@r='{addr}']")
            if cell is None:
                cell=X.Element(q(S,'c'),r=addr)
                pos=next((i for i,other in enumerate(row) if split_addr(other.get('r'))[0]>col),len(row));row.insert(pos,cell)
            for v in list(cell):cell.remove(v)
            cell.attrib.pop('t',None)
            if expr:X.SubElement(cell,q(S,'f')).text=expr
            if isinstance(val,str):
                cell.set('t','inlineStr');X.SubElement(X.SubElement(cell,q(S,'is')),q(S,'t')).text=val
            else:X.SubElement(cell,q(S,'v')).text=str(val)
        self.put(part,sh);self.cache.pop(title,None)
