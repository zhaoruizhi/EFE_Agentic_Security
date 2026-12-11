"""Editable fourth-sheet plan. Public grids contain axes and blank writing areas only."""
from strict_layout_forms import attrs, cell, frame, para, run, textp


def panel_xml(panel, plan, width, sample):
    nx=len(panel['x_labels'])
    pad=37 if nx>9 else 80
    lead=max(1010,round(width*.15))
    columns=[lead]+[(width-lead)//nx]*nx
    columns[-1]+=width-sum(columns)
    borders='<w:tblBorders>'+''.join(attrs(k,val='single',sz=4,color='A2B3B4') for k in ('top','left','bottom','right','insideH','insideV'))+'</w:tblBorders>'
    mar='<w:tblCellMar>'+''.join(attrs(k,w=v,type='dxa') for k,v in [('left',14),('right',14),('top',pad),('bottom',pad)])+'</w:tblCellMar>'
    out='<w:tbl><w:tblPr>'+attrs('tblW',w=width,type='dxa')+borders+attrs('tblLayout',type='fixed')+mar+'</w:tblPr><w:tblGrid>'
    out+=''.join(attrs('gridCol',w=x) for x in columns)+'</w:tblGrid>'
    colors={s['state']:s['fill'].lstrip('#') for s in plan['classes']}
    def row(entries,header=False):
        buf='<w:tr><w:trPr>'+attrs('cantSplit')+'</w:trPr>'
        for i,(value,fill) in enumerate(entries):
            bg=attrs('shd',val='clear',fill=fill) if fill else ''
            props=attrs('tcW',w=columns[i],type='dxa')+bg+attrs('vAlign',val='center')
            buf+='<w:tc><w:tcPr>'+props+'</w:tcPr>'+para(run(value,bold=header or i==0,size=18),'TableCell','center',after=0)+'</w:tc>'
        return buf+'</w:tr>'
    out+=row([('Axis','EDF2EF')]+[(v,'EDF2EF') for v in panel['x_labels']],True)
    for i,label in enumerate(panel['y_labels']):
        values=[('',None) for _ in range(nx)] if sample else [(code,colors[code]) for code in panel['cells'][i]]
        out+=row([(label,'EDF2EF')]+values)
    return out+'</w:tbl>'


def plan_sheet(plan, spec, sample):
    landscape=max(len(k['x_labels']) for k in plan['panels'])>9
    orient='landscape' if landscape else 'portrait'
    width=(15840 if landscape else 12240)-2*spec['margin']
    result=para(run(plan['title'],True,size=35),'Body',after=34)
    result+=para(run(plan['heading'],True,size=19),'Body',after=22)
    if plan.get('unit'):
        result+=para(run('   /   '.join(v for v in [plan.get('axis_label'),plan['unit']] if v),size=17),'Fine',after=32)
    classes=plan['classes']; splits=[1/len(classes)]*len(classes)
    legend=[cell(para(run(s['state']+' = '+s['label'],True,size=16),'Fine','center',after=0),s['fill'].lstrip('#')) for s in classes]
    result+=frame([legend],splits,width)
    panels=plan['panels']
    def entry(p,w):
        label=p['record']+'   /   '+p['label']
        return para(run(label,True,size=20),'Body',after=28)+panel_xml(p,plan,w,sample)
    if landscape:
        for p in panels:
            result+=entry(p,width)
    else:
        for i in range(0,len(panels),2):
            row=[cell(entry(p,width//2-246)) for p in panels[i:i+2]]
            result+=frame([row],[.5,.5],width)
    return result,orient
