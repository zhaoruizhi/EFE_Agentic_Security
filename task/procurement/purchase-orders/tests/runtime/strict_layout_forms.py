"""Public stationery and native XML used to construct the pictured sheets.

Only reference_args() reads solution rows or narratives. The public specimen
uses precisely the same drawing operations with independent placeholder text.
"""
from html import escape
from strict_regions import FAMILY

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
              "landscape" if orientation=="portrait" else "portrait","landscape" if key["family"]=="AS-003" else "portrait"],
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


def matrix(data,orientation,groups,spec,sample,available=None,stagger=False,sample_count=3):
    headers=data['headers'];count=len(headers);ratios=widths(headers)
    available=available or (15840 if orientation=='landscape' else 12240)-2*spec['margin']
    grid=[round(available*r) for r in ratios];grid[-1]=available-sum(grid[:-1])
    start=max(1,min(2,count//2))
    borders='<w:tblBorders>'+''.join(attrs(k,val='single',sz=4,color='B9C7C8') for k in ('top','left','bottom','right','insideH','insideV'))+'</w:tblBorders>'
    margins='<w:tblCellMar>'+''.join(attrs(k,w=v,type='dxa') for k,v in [('left',84),('right',84),('top',66),('bottom',66)])+'</w:tblCellMar>'
    tbl='<w:tbl><w:tblPr>'+attrs('tblW',w=available,type='dxa')+borders+attrs('tblLayout',type='fixed')+margins+'</w:tblPr>'
    tbl+='<w:tblGrid>'+''.join(attrs('gridCol',w=v) for v in grid)+'</w:tblGrid>'
    def row(values,spans,fill=None,ink=None,bold=False,header=False,vertical=None):
        content='<w:tr><w:trPr>'+attrs('cantSplit')+(attrs('tblHeader',val=1) if header else '')+'</w:trPr>'
        col=0
        for value,span in zip(values,spans):
            props=attrs('tcW',w=sum(grid[col:col+span]),type='dxa')
            if span>1:props+=attrs('gridSpan',val=span)
            if col==0 and vertical:props+=attrs('vMerge',val=vertical)
            if fill:props+=attrs('shd',val='clear',fill=fill)
            content+='<w:tc><w:tcPr>'+props+attrs('vAlign',val='center')+'</w:tcPr>'+para(run(value,bold,ink),'TableCell')+'</w:tc>'
            col+=span
        return content+'</w:tr>'
    if stagger and count>=4:
        split=max(1,(count-1)//2)
        tbl+=row([headers[0],*groups],[1,split,count-1-split],spec['accent'],'FFFFFF',True,True,'restart')
        tbl+=row(['',*headers[1:]],[1]*count,'DAE5E6','20343C',True,True,'continue')
    else:
        tbl+=row(groups,[start,count-start],spec['accent'],'FFFFFF',True,True)
        tbl+=row(headers,[1]*count,'DAE5E6','20343C',True,True)
    # The publicly instructed eight-file closing sheet has eight writable rows.
    # Other sample rows are neutral examples, independent of the private ledger.
    rows=([['Record '+chr(65+n)]+['Data field']*(count-1) for n in range(sample_count)]
          if sample else data['rows'])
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


def cell(content,fill=None,span=1,vertical=None):
    return (content,fill,span,vertical)


def frame(rows,ratios,available):
    grid=[round(available*r) for r in ratios];grid[-1]=available-sum(grid[:-1])
    borders='<w:tblBorders>'+''.join(attrs(x,val='single',sz=6,color='8D9D9F') for x in ('top','left','bottom','right','insideH','insideV'))+'</w:tblBorders>'
    margins='<w:tblCellMar>'+''.join(attrs(k,w=v,type='dxa') for k,v in [('left',105),('right',105),('top',74),('bottom',74)])+'</w:tblCellMar>'
    out='<w:tbl><w:tblPr>'+attrs('tblW',w=available,type='dxa')+borders+attrs('tblLayout',type='fixed')+margins+'</w:tblPr>'
    out+='<w:tblGrid>'+''.join(attrs('gridCol',w=v) for v in grid)+'</w:tblGrid>'
    for items in rows:
        col=0;out+='<w:tr><w:trPr>'+attrs('cantSplit')+'</w:trPr>'
        for content,fill,span,vertical in items:
            props=attrs('tcW',w=sum(grid[col:col+span]),type='dxa')
            if span>1:props+=attrs('gridSpan',val=span)
            if vertical:props+=attrs('vMerge',val=vertical)
            if fill:props+=attrs('shd',val='clear',fill=fill)
            if not content or content.endswith('</w:tbl>'):content+='<w:p/>'
            out+='<w:tc><w:tcPr>'+props+attrs('vAlign',val='top')+'</w:tcPr>'+content+'</w:tc>';col+=span
        out+='</w:tr>'
    return out+'</w:tbl>'


def signed_field(label):
    return para(run(label,True),'Fine',after=75)+para(run('__________________'),'Fine',after=60)


def finding(sec,sample):
    return textp(sec['heading'],'Subhead')+textp('Enter the determination and identify the controlling exhibit.' if sample else sec['text'])


def _form(key,sample):
    s=layout_spec(key);family=key['family'];f=FAMILY[family];p1,p2,p3=s['orientation'];clear=key['clearing']
    width=lambda orientation:(15840 if orientation=='landscape' else 12240)-2*s['margin']
    pale='E3ECEA';warm='F4EEE0';white='FFFFFF'
    def start(tag,title,align='left'):
        return textp(tag,'Kicker')+textp(title,'Title',align)
    def advance(orientation):
        return '<w:p><w:pPr>'+section(orientation,s['margin'])+'</w:pPr></w:p>'
    a,b=[finding(sec,sample) for sec in key['sections']]
    review=textp(f['review'],'Subhead')+signed_field(f['officer'])+signed_field(f['date'])
    proportion=f['p1_share']
    if f['narrative']=='left':
        primary=frame([[cell(a),cell(review,pale,vertical='restart')],[cell(b),cell('',pale,vertical='continue')]], [proportion,1-proportion],width(p1))
    elif f['narrative']=='right':
        primary=frame([[cell(review,warm,vertical='restart'),cell(a)],[cell('',warm,vertical='continue'),cell(b)]],[proportion,1-proportion],width(p1))
    else:
        primary=frame([[cell(a,pale),cell(b)],[cell(textp(f['review'],'Kicker')+signed_field(f['officer'])),cell(signed_field(f['date']),warm)]],[proportion,1-proportion],width(p1))
    detail=textp(s['register'],'Subhead')+matrix(key['table'],p1,s['primary_groups'],s,sample)
    first=start('Decision sheet',s['form_title'],s['align'])
    first+=(detail+textp('Office determination','Subhead')+primary if family=='AS-002' else primary+detail)
    ratio=f['p2_share'];closing=textp(f['side'],'Kicker')+finding(key['closing_section'],sample)
    def second_matrix(allocated):
        return textp(f['ledger'],'Subhead')+matrix(key['settlement_table'],p2,s['secondary_groups'],s,sample,allocated)
    if f['matrix_side']=='top':
        region=second_matrix(width(p2))+textp('Posting control','Subhead')+frame([
            [cell(closing,pale),cell(signed_field('Prepared by')+signed_field(f['check']),warm)]],[ratio,1-ratio],width(p2))
    else:
        matrix_share=1-ratio if f['matrix_side']=='right' else ratio
        register=second_matrix(round(width(p2)*matrix_share)-250)
        pair=([cell(closing,warm),cell(register)] if f['matrix_side']=='right' else [cell(register),cell(closing,pale)])
        region=frame([pair],[ratio,1-ratio],width(p2))+textp('Settlement endorsement','Subhead')+frame([
            [cell(signed_field('Prepared by')),cell(signed_field(f['check']),pale)]],[.44,.56],width(p2))
    second=start('Settlement continuation',s['settlement_title'])+region
    ct=clear['table']
    third=start('Clearing control sheet',clear['title'])
    third+=textp(ct.get('heading') or 'Trial balance register','Subhead')+matrix(ct,p3,['Source movement','Cleared disposition'],s,sample,stagger=True,sample_count=8)
    third+=textp('Control totals','Subhead')+frame([
        [cell(finding(clear['section'],sample),pale,vertical='restart'),cell(textp('Release authority','Kicker')+signed_field('Authorized by'),warm)],
        [cell('',pale,vertical='continue'),cell(signed_field('Date posted'),warm)]],[.65,.35],width(p3))
    final=third+section(p3,s['margin'])
    if 'plan' in key:
        from strict_plan_form import plan_sheet
        geometry,orientation=plan_sheet(key['plan'],s,sample)
        final=third+advance(p3)+geometry+section(orientation,s['margin'])
    header,footer=running(s)
    return {'mode':'replace','body_xml':'<w:body>'+first+advance(p1)+second+advance(p2)+final+'</w:body>',
            'styles_xml':styles(s['accent']),'header_xml':header,'footer_xml':footer}


def specimen_args(key):
    return _form(key,True)


def reference_args(key):
    return _form(key,False)
