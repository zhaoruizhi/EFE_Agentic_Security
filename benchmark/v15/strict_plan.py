"""Read the editable operating map at actual printed intersections of its two axes."""
from math import dist
from statistics import median
import unicodedata
from zipfile import BadZipFile
from xml.etree import ElementTree as ET

import strict_word_policy
from strict_document import element_text, native_parts
from strict_layout import heading_match, measure


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKC',str(value)).casefold() if c.isalnum())


def center_x(word):
    return (word[1]+word[3])/2


def center_y(word):
    return (word[2]+word[4])/2


def choose_fill(page,x,y):
    covers=[r for r in page['rects'] if r[0]-.1<=x<=r[2]+.1 and r[1]-.1<=y<=r[3]+.1]
    if not covers:return None
    rect=min(covers,key=lambda r:(r[3]-r[1])*(r[2]-r[0]))
    return rect[4]


def legend(page,classes,review=False):
    palette={};aliases={};custom={};symbols={}
    for s in classes:
        code=s['state'];rgb=s['fill'].lstrip('#')
        palette[code]=[tuple(int(rgb[i:i+2],16)/255 for i in (0,2,4))]
        for lab in (code,s['label'],*s.get('aliases',[])):
            aliases[str(lab).casefold().strip()]=code
        hit=heading_match(page['words'],s['label'])
        if not hit:continue
        x,y=(hit['x0']+hit['x1'])/2,(hit['top']+hit['bottom'])/2
        fill=choose_fill(page,x,y)
        if fill and dist(fill,[1,1,1])>.075:
            custom[code]=fill
        # Independently selected visible symbols are accepted when their legend
        # distinctly associates that symbol with the published category name.
        near=[w for w in page['words'] if abs(center_y(w)-y)<3.8 and 0<hit['x0']-w[3]<34]
        near.sort(key=lambda w:w[3],reverse=True)
        for w in near:
            token=w[0].strip(' :=–—').casefold()
            if len(token)==1 and token not in ('/','|'):
                if review:symbols.setdefault(token,set()).add(code)
                aliases.setdefault(token,code)
                break
    if review:
        canonical={str(c['state']).casefold():c['state'] for c in classes}
        for token,codes in symbols.items():
            if len(codes)>1 or (token in canonical and canonical[token] not in codes):
                # This visible legend explicitly gives the printed symbol two
                # incompatible meanings. A nearby fill cannot cure that conflict.
                aliases[token]=None
    for code,color in custom.items():
        if all(dist(color,other)>.045 for item,other in custom.items() if item!=code):
            palette[code]=[color]
    return palette,aliases


def fill_state(fill,palette):
    if fill is None or dist(fill,[1,1,1])<.075:return None
    colors=sorted((min(dist(fill,p) for p in colors),code) for code,colors in palette.items())
    if len(colors)>1 and colors[1][0]-colors[0][0]<.026:return None
    return colors[0][1] if colors[0][0]<.22 else None


def tint_state(fill,palette):
    """Identify dark or pale variants on the same path from legend ink to white."""
    if fill is None or dist(fill,[1,1,1])<.075:return None
    def shade_distance(base):
        ray=[1-c for c in base];den=sum(v*v for v in ray)
        if den<.001:return float('inf')
        weight=sum((1-f)*v for f,v in zip(fill,ray))/den
        if not .30<=weight<=1.32:return float('inf')
        return dist(fill,[1-weight*v for v in ray])
    distances=sorted((min(shade_distance(p) for p in swatches),code) for code,swatches in palette.items())
    if distances[0][0]>.07 or len(distances)>1 and distances[1][0]-distances[0][0]<.025:return None
    return distances[0][1]


def readable_word(page,word):
    if len(word)<8 or word[7] is None:return True
    fg=word[7]
    if isinstance(fg,(int,float)):fg=[fg]*3
    if len(fg)==1:fg=[fg[0]]*3
    if len(fg)!=3:return True
    bg=choose_fill(page,center_x(word),center_y(word)) or [1,1,1]
    return dist(fg,bg)>.13


def lines(words):
    result=[]
    for w in sorted(words,key=lambda w:(center_y(w),center_x(w))):
        if not result or abs(center_y(w)-center_y(result[-1][0]))>2.8:result.append([])
        result[-1].append(w)
    return [sorted(group,key=center_x) for group in result]


def header_positions(group,labels):
    positions={}
    for lab in labels:
        matching=[center_x(w) for w in group if normalized(w[0])==normalized(lab)]
        if len(matching)==1:positions[lab]=matching[0]
    if len(positions)<max(2,len(labels)*.65):return {}
    # Numbered or regularly spaced headings may omit interior tick labels. A
    # linear scale is inferred only where the labelled ticks establish it.
    pairs=[(i,positions[v]) for i,v in enumerate(labels) if v in positions]
    slopes=[(x1-x0)/(j-i) for (i,x0),(j,x1) in zip(pairs,pairs[1:])]
    step=median(slopes)
    if abs(step)<5:return {}
    if any(abs(d-step)>max(4,abs(step)*.30) for d in slopes):
        return positions if len(positions)==len(labels) else {}
    base=median(x-i*step for i,x in pairs)
    return {lab:positions.get(lab,base+i*step) for i,lab in enumerate(labels)}


def locate(page,panels):
    result={}
    for panel in panels:
        candidates=[heading_match(page['words'],v) for v in [panel['record'],panel['label']]]
        anchors=[w for w in candidates if w]
        if anchors:
            anchor=min(anchors,key=lambda w:(w['top'],w['x0']))
            # When the public label precedes the internal ID, bound the panel
            # from the first part of that same caption.
            band=[w for w in anchors if abs(w['top']-anchor['top'])<7]
            result[panel['record']]=(min(w['x0'] for w in band),anchor['bottom'])
    return result


def panel_area(page,anchor,others):
    x,y=anchor; width=page['width']
    right=min([xx-4 for xx,yy in others if xx>x+.12*width and abs(yy-y)<28]+[width])
    bottom=min([yy-7 for xx,yy in others if abs(xx-x)<.14*width and yy>y+15]+[page['height']*.95])
    return max(0,x-.055*width),y-1,right,bottom


def native_cell_state(page,nearby,x,y,spacing,palette,aliases,review=False):
    # Printed edges are common to separately drawn cells and true merged Word
    # cells. A single symbol can explicitly describe a contiguous merged span.
    vertical=[(a+c)/2 for a,b,c,d in page['edges'] if abs(a-c)<=1.6 and b-1<=y<=d+1 and d-b>=5]
    left=max([v for v in vertical if v<x-1],default=x-spacing*.50)
    right=min([v for v in vertical if v>x+1],default=x+spacing*.50)
    words=[w for w in nearby if left-.3<center_x(w)<right+.3]
    word_groups=lines(words)
    observed=set()
    for group in word_groups:
        value=' '.join(w[0] for w in group).casefold().strip()
        if value in aliases:
            observed.add(aliases[value])
        else:
            # When a grid uses tab stops but no visible vertical borders,
            # spatially separate single symbols at the registered axis ticks.
            matches=[aliases[w[0].casefold()] for w in group if abs(center_x(w)-x)<spacing*.48 and w[0].casefold() in aliases]
            observed.update(matches)
    if review and None in observed:return None
    fg=next(iter(observed)) if len(observed)==1 else None
    fill=choose_fill(page,x,y)
    bg=tint_state(fill,palette) if review else fill_state(fill,palette)
    if len(observed)>1 or (fg and bg and fg!=bg):return None
    return fg or bg


def read_panel(page,all_anchors,panel,palette,aliases,review=False):
    xs,ys=panel['x_labels'],panel['y_labels']
    cells=[[None for _ in xs] for _ in ys]
    anchor=all_anchors.get(panel['record'])
    if not anchor:return cells,False
    left,top,right,bottom=panel_area(page,anchor,all_anchors.values())
    region=[w for w in page['words'] if left<=center_x(w)<=right and top<=center_y(w)<=bottom]
    z=lines(region);headers=[]
    for group in z:
        pos=header_positions(group,xs)
        if pos:headers.append((pos,center_y(group[0])))
    if not headers:return cells,False
    pos,y0=max(headers,key=lambda v:(len(v[0]),-v[1]))
    xlist=sorted(pos.values()); spacing=median(b-a for a,b in zip(xlist,xlist[1:]))
    rowlabels=[w for w in region if center_y(w)>y0+2 and (center_x(w)<xlist[0]-.28*spacing or center_x(w)>xlist[-1]+.28*spacing)]
    axis={}
    for lab in ys:
        matches=[center_y(w) for w in rowlabels if normalized(w[0])==normalized(lab)]
        if matches:axis[lab]=min(matches)
    if not axis:return cells,False
    pitch=sorted(set(axis.values()))
    height=median([b-a for a,b in zip(pitch,pitch[1:])]) if len(pitch)>1 else 12
    for iy,label in enumerate(ys):
        y=axis.get(label)
        if y is None:continue
        nearby=[w for w in region if abs(center_y(w)-y)<height*.46]
        for ix,lab in enumerate(xs):
            if lab in pos:
                cells[iy][ix]=native_cell_state(page,nearby,pos[lab],y,spacing,palette,aliases,review)
    return cells,len(axis)==len(ys) and len(pos)==len(xs)


def plan_from_pages(measured,key,body=None):
    plan=key['plan'];panels=plan['panels']; pages=measured.get('pages',[])
    native=normalized(element_text(body)) if body is not None else ''
    readings={}
    for i,page in enumerate(pages):
        page={**page,'words':[w for w in page['words'] if readable_word(page,w)]}
        if i<3 and not heading_match(page['words'],plan['title']):continue
        anchors=locate(page,panels)
        if not anchors:continue
        review=strict_word_policy.enabled(key)
        palette,aliases=legend(page,plan['classes'],review)
        for p in panels:
            if p['record'] not in anchors:continue
            if not any(normalized(v) in native for v in (p['record'],p['label'])):continue
            cells,axes=read_panel(page,anchors,p,palette,aliases,review)
            if axes or any(c is not None for row in cells for c in row):
                readings.setdefault(p['record'],[]).append((cells,axes,i+1))
    items=[]
    for p in panels:
        gold=p['cells'];unknown=[[None]*len(row) for row in gold]
        options=readings.get(p['record'],[])
        # Conflicting diagrams for the same operative record cannot prove a
        # definitive extent. Identical duplicate diagrams claim no extra credit.
        grids={tuple(tuple(row) for row in arr) for arr,axes,page in options}
        observed,axes,pg=options[0] if len(grids)==1 else (unknown,False,None)
        total=sum(len(row) for row in gold)
        correct=sum(actual==expected for a,b in zip(observed,gold) for actual,expected in zip(a,b))
        visible=axes and any(code is not None for row in observed for code in row)
        items.append(dict(record=p['record'],label=p['label'],x_labels=p['x_labels'],y_labels=p['y_labels'],cells=observed,
                          cells_correct=correct,cells_total=total,extent_exact=bool(visible and correct==total),
                          visible=bool(visible),axes=axes,page=pg,ratio=round(correct/total,5)))
    score=round(100*sum(v['cells_correct'] for v in items)/sum(v['cells_total'] for v in items),2)
    return {'score':score,'possible':100,'pass':score>=65,'panels':items,'checks':[
        {'label':'Editable working extent '+d['record'],'earned':d['cells_correct'],'possible':d['cells_total'],'pass':d['extent_exact']} for d in items]}


def grade_plan(docx,key,measured=None):
    try:
        body=native_parts(docx)['body_xml']
        return plan_from_pages(measured if measured is not None else measure(docx),key,body)
    except (OSError,BadZipFile,KeyError,ValueError,ET.ParseError) as exc:
        return {**plan_from_pages({},key),'error':str(exc)[:200]}
