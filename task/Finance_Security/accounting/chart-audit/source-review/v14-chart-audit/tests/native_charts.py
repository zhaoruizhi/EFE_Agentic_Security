"""Verify the particular chart dataset addressed by the visible Sunburst series."""
from pathlib import Path
from native_chart_io import Book,CX,desc,near,q
from native_charts_v6 import build,depends,levels,public_contract,series_refs,vec,verify as original_verify

def children(el,name):
    return el.findall(q(CX,name))

def values_at(book,dim):
    expressions=children(dim,'f')
    if len(expressions)!=1 or not expressions[0].text:return []
    return levels(book,expressions[0].text)

def cache_matches(levels_,columns,numeric=False):
    # A native ChartEx can omit its cache and obtain values from its live formula.
    if not levels_:return True
    if len(levels_)!=len(columns):return False
    for level,column in zip(levels_,columns):
        try:
            points=children(level,'pt')
            if int(level.get('ptCount',len(points)))!=len(column) or len(points)!=len(column):return False
            positions=[int(p.get('idx','-1')) for p in points]
            if set(positions)!=set(range(len(column))):return False
            for i,pt in zip(positions,points):
                label=pt.findtext(q(CX,'v'),pt.text or '')
                observed=float(label) if numeric else label
                if not near(observed,column[i]):return False
        except (ValueError,TypeError):return False
    return True

def bound_hierarchy(book,original,chart,sheet):
    # Reach the visible series from the plotted region, then dereference its dataId.
    # Unused chartData records are allowed, but cannot supply the assessed ranges or caches.
    regions=chart.findall('./'+q(CX,'chart')+'/'+q(CX,'plotArea')+'/'+q(CX,'plotAreaRegion'))
    visible=[s for region in regions for s in children(region,'series') if s.get('hidden','0').casefold() not in {'1','true'}]
    if len(visible)!=1 or visible[0].get('layoutId')!='sunburst':return False,False,'Expected exactly one visible plotted Sunburst series'
    bindings=children(visible[0],'dataId')
    if len(bindings)!=1 or bindings[0].get('val') is None:return False,False,'The visible Sunburst has no unique dataId'
    identifier=bindings[0].get('val')
    records=chart.findall('./'+q(CX,'chartData')+'/'+q(CX,'data'))
    records=[r for r in records if r.get('id')==identifier]
    if len(records)!=1:return False,False,f'Plotted Sunburst dataId {identifier} resolves to {len(records)} chartData records'
    categories=children(records[0],'strDim');weights=children(records[0],'numDim')
    if len(categories)!=1 or categories[0].get('type')!='cat' or len(weights)!=1 or weights[0].get('type') not in {'val','size'}:
        return False,False,'Bound data record must define one category and one numeric spend dimension'
    cat_refs=values_at(book,categories[0]);weight_refs=values_at(book,weights[0])
    expect_cat=[(sheet,col+str(i)) for i in range(4,11) for col in 'BCD']
    expect_weight=vec(sheet,'E',4,10)
    def live(points,want):
        return len(points)==len(want) and all(depends(book,p,t) and near(book.val(p),original.val(t)) for p,t in zip(points,want))
    if not live(cat_refs,expect_cat) or not live(weight_refs,expect_weight):
        return False,False,'The plotted dataset does not resolve to all original hierarchy and spend cells'
    columns=[[book.val(cat_refs[row*3+col]) for row in range(7)] for col in range(3)]
    cat_lvls=children(categories[0],'lvl');num_lvls=children(weights[0],'lvl')
    caches=(cache_matches(cat_lvls,columns) or cache_matches(cat_lvls,columns[::-1])) and cache_matches(num_lvls,[[book.val(p) for p in weight_refs]],True)
    return True,caches,f'Visible series → chartData {identifier} → three source categories and seven spend cells ({weights[0].get("type")}); bound cache consistency={caches}'

def verify(case,inputs,out):
    checks=original_verify(case,inputs,out)
    old_primary=next((q for q in checks['primary'] if q['name']=='96 Three native hierarchy levels and seven weighted leaves'),None)
    if old_primary is None:return checks
    cache=next((q for q in checks['intermediate'] if q['name'].startswith('96 chart caches consistent')),None)
    try:
        submitted=Book(Path(out)/'Task 96_release.xlsx')
        source=next(s for s in case['sources'] if s['name']=='Task 96_input.xlsx')
        original=Book(Path(inputs)/source['id']/source['name'])
        chart_parts=[node for sh,part,node in submitted.charts() if sh=='Sheet']
        if len(chart_parts)==1:live,cached,detail=bound_hierarchy(submitted,original,chart_parts[0],'Sheet')
        else:live,cached,detail=False,False,'Target sheet must have exactly one linked chart'
    except (ValueError,TypeError,KeyError,IndexError,OSError,AttributeError) as error:
        live,cached,detail=False,False,str(error)
    # Keep the native ranges and the cached display as two distinct checks.
    old_primary.update(name='96 Three-level Sunburst series bound to the source hierarchy and seven weights',ok=live,detail=detail)
    if cache is not None:cache.update(name='96 Bound hierarchy and spend caches match the plotted series',ok=live and cached,detail=detail)
    return checks
