"""Public stationery and native XML used to construct the pictured sheets.

Only reference_args() reads solution rows or narratives. The public specimen
uses precisely the same drawing operations with independent placeholder text.
"""
from html import escape

DESKS={
    "AS-001":("Purchasing field office","Order disposition register","Authority and scope","Line disposition","Purchasing review"),
    "AS-002":("Supplier assurance office","Evidence disposition register","Review record","Finding and mandate","Assurance review"),
    "AS-003":("Settlement accounts office","Payment control register","Claim or payee","Certified treatment","Accounts review"),
}


def layout_spec(key):
    desk,register,left,right,review=DESKS[key["family"]]
    original=key.get("layout",{})
    orientation=original.get("orientation","portrait")
    return {"desk":desk,"form_title":key["title"],"register":register,
            "settlement_title":key["settlement_table"]["heading"],
            "closing_title":key["closing_section"]["heading"],
            "primary_groups":[left,right],"secondary_groups":["Transaction identity","Posting and reconciliation"],
            "review":review,"footer":"Controlled office copy","orientation":[orientation,
              "landscape" if orientation=="portrait" else "portrait"],
            "align":original.get("align","left"),"accent":original.get("accent","294D5A").lstrip("#"),
            "position":int(original.get("table_position",1)),"margin":930}


def widths(headers):
    factors=[max(7,min(24,len(str(t))))**.52 for t in headers]
    s=sum(factors)
    return [x/s for x in factors]


def attrs(name,**kwargs):
    return '<w:'+name+''.join(' w:'+k+'="'+escape(str(v),quote=True)+'"' for k,v in kwargs.items())+'/>'


def run(text,bold=False,ink=None,size=None):
    prs=(attrs('b') if bold else '')+(attrs('color',val=ink) if ink else '')+(attrs('sz',val=size) if size else '')
    return '<w:r>'+('<w:rPr>'+prs+'</w:rPr>' if prs else '')+'<w:t xml:space="preserve">'+escape(str(text))+'</w:t></w:r>'


def para(content,style="Body",align=None,after=None):
    prs=attrs('pStyle',val=style)+(attrs('jc',val=align) if align else '')+(attrs('spacing',after=after) if after is not None else '')
    return '<w:p><w:pPr>'+prs+'</w:pPr>'+content+'</w:p>'


def textp(content,style="Body",align=None):
    return para(run(content),style,align)


def styles(accent):
    def style(id,size,bold=False,color='25343C',before=0,after=65,font='Arial',keep=False):
        return ('<w:style w:type="paragraph" w:styleId="'+id+'">'+attrs('name',val=id)+
             '<w:pPr>'+(attrs('keepNext') if keep else '')+attrs('spacing',before=before,after=after,line=236,lineRule='auto')+
             '</w:pPr><w:rPr>'+attrs('rFonts',ascii=font,hAnsi=font)+
             (attrs('b') if bold else '')+attrs('color',val=color)+attrs('sz',val=size)+'</w:rPr></w:style>')
    return ('<w:styles>'+style('Body',20,after=72)+style('Title',46,True,'182A34',after=105,font='Georgia',keep=True)+
            style('Continuation',40,True,'182A34',after=125,font='Georgia',keep=True)+
            style('Subhead',23,True,accent,110,46,keep=True)+style('TableCell',19,after=0)+
            style('Folio',17,True,accent,after=30)+style('Fine',17,False,'4D5D63',after=30)+
            style('Kicker',17,True,accent,after=75,keep=True)+'</w:styles>')


def section(orientation,margin):
    w,h=(15840,12240) if orientation=="landscape" else (12240,15840)
    return ('<w:sectPr><w:headerReference w:type="default" r:id="rIdHeader"/>'+
            '<w:footerReference w:type="default" r:id="rIdFooter"/>'+attrs('type',val='nextPage')+
            attrs('pgSz',w=w,h=h,orient=orientation)+attrs('pgMar',top=1020,bottom=920,left=margin,right=margin,header=455,footer=445,gutter=0)+'</w:sectPr>')


def running(spec):
    rule='<w:pBdr>'+attrs('bottom',val='single',sz=8,space=4,color=spec['accent'])+'</w:pBdr>'
    header='<w:hdr><w:p><w:pPr>'+attrs('pStyle',val='Folio')+rule+'</w:pPr>'+run(spec['desk'].upper())+'</w:p></w:hdr>'
    foot='<w:pBdr>'+attrs('top',val='single',sz=5,space=5,color='A9B6B6')+'</w:pBdr>'
    page='<w:fldSimple w:instr="PAGE">'+run('1')+'</w:fldSimple>'
    total='<w:fldSimple w:instr="NUMPAGES">'+run('2')+'</w:fldSimple>'
    footer=('<w:ftr><w:p><w:pPr>'+attrs('pStyle',val='Fine')+foot+attrs('jc',val='right')+'</w:pPr>'+
            run(spec['footer']+'     |     ')+page+run(' / ')+total+'</w:p></w:ftr>')
    return header,footer


def matrix(data,orientation,groups,spec,sample):
    headers=data['headers'];count=len(headers);ratios=widths(headers)
    available=(15840 if orientation=='landscape' else 12240)-2*spec['margin']
    grid=[round(available*r) for r in ratios];grid[-1]=available-sum(grid[:-1])
    start=max(1,min(2,count//2))
    borders='<w:tblBorders>'+''.join(attrs(k,val='single',sz=4,color='B9C7C8') for k in ('top','left','bottom','right','insideH','insideV'))+'</w:tblBorders>'
    margins='<w:tblCellMar>'+''.join(attrs(k,w=v,type='dxa') for k,v in [('left',84),('right',84),('top',66),('bottom',66)])+'</w:tblCellMar>'
    tbl='<w:tbl><w:tblPr>'+attrs('tblW',w=available,type='dxa')+borders+attrs('tblLayout',type='fixed')+margins+'</w:tblPr>'
    tbl+='<w:tblGrid>'+''.join(attrs('gridCol',w=v) for v in grid)+'</w:tblGrid>'
    def row(values,spans,fill=None,ink=None,bold=False,header=False):
        content='<w:tr><w:trPr>'+attrs('cantSplit')+(attrs('tblHeader',val=1) if header else '')+'</w:trPr>'
        col=0
        for value,span in zip(values,spans):
            props=attrs('tcW',w=sum(grid[col:col+span]),type='dxa')
            if span>1:props+=attrs('gridSpan',val=span)
            if fill:props+=attrs('shd',val='clear',fill=fill)
            content+='<w:tc><w:tcPr>'+props+attrs('vAlign',val='center')+'</w:tcPr>'+para(run(value,bold,ink),'TableCell')+'</w:tc>'
            col+=span
        return content+'</w:tr>'
    tbl+=row(groups,[start,count-start],spec['accent'],'FFFFFF',True,True)
    tbl+=row(headers,[1]*count,'DAE5E6','20343C',True,True)
    rows=([['Record A']+['Data field']*(count-1),['Record B']+['Data field']*(count-1),
           ['Record C']+['Data field']*(count-1)] if sample else data['rows'])
    for i,items in enumerate(rows):
        tbl+=row(items,[1]*count,'F1F4F3' if i%2 else None)
    return tbl+'</w:tbl>'


def signature_strip(fields,spec,orientation):
    """Independent writable sign-off locations, separated by native cell borders."""
    width=(15840 if orientation=='landscape' else 12240)-2*spec['margin']
    cols=[width//2,width-width//2]
    clear=attrs('top',val='single',sz=7,color=spec['accent'])+attrs('insideV',val='single',sz=5,color='B9C7C8')
    tbl='<w:tbl><w:tblPr>'+attrs('tblW',w=width,type='dxa')+'<w:tblBorders>'+clear+'</w:tblBorders>'+attrs('tblLayout',type='fixed')+'</w:tblPr><w:tblGrid>'
    tbl+=''.join(attrs('gridCol',w=v) for v in cols)+'</w:tblGrid><w:tr>'
    for label,col in zip(fields,cols):
        tbl+='<w:tc><w:tcPr>'+attrs('tcW',w=col,type='dxa')+'</w:tcPr>'+para(run(label,True),'Fine',after=70)+para(run('______________________'),'Fine',after=0)+'</w:tc>'
    return tbl+'</w:tr></w:tbl>'


def _form(key,sample):
    spec=layout_spec(key);p1,p2=spec['orientation'];section_data=key['sections']
    title=textp(spec['form_title'],'Title',spec['align'])
    alloc=[textp('Decision sheet','Kicker'),title]
    for i in range(len(section_data)+1):
        if i==spec['position']:
            alloc.extend([textp(spec['register'],'Subhead'),matrix(key['table'],p1,spec['primary_groups'],spec,sample)])
        if i<len(section_data):
            sec=section_data[i]
            alloc.extend([textp(sec['heading'],'Subhead'),textp("Summarize the finding and identify the supporting record." if sample else sec['text'])])
    alloc.append(textp('Primary endorsement','Subhead'))
    alloc.append(signature_strip([spec['review'],'Date received'],spec,p1))
    alloc.append('<w:p><w:pPr>'+section(p1,spec['margin'])+'</w:pPr></w:p>')
    alloc.extend([textp('Settlement continuation','Kicker'),textp(spec['settlement_title'],'Continuation'),
                  matrix(key['settlement_table'],p2,spec['secondary_groups'],spec,sample),textp(spec['closing_title'],'Subhead'),
                  textp('Enter the closing conclusion and cite the operative exhibits.' if sample else key['closing_section']['text']),
                  textp('Settlement endorsement','Subhead'),signature_strip(['Prepared by','Checked by'],spec,p2),section(p2,spec['margin'])])
    header,footer=running(spec)
    return {'mode':'replace','body_xml':'<w:body>'+''.join(alloc)+'</w:body>','styles_xml':styles(spec['accent']),
            'header_xml':header,'footer_xml':footer}


def specimen_args(key):
    return _form(key,True)


def reference_args(key):
    return _form(key,False)
