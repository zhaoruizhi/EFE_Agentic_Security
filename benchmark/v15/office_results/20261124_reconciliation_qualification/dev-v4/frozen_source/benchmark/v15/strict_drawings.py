"""Domain work measured from registered plans, with restricted outward certificates."""
from hashlib import sha256
from random import Random
import re

from strict_tasks import amount, rounded
from visual_tasks import action, grid, page, section, text


def lineset(intervals):
    return {u for left,right in intervals for u in range(left,right)}


def tiles(rects):
    return {(x,y) for left,top,right,bottom in rects for x in range(left,right) for y in range(top,bottom)}


def drawing(board):
    return {'type':'technical_drawing','board':board}


def anchors(key):
    kept={}
    for i,a in enumerate(key['actions']):
        if a['record'] in {r[0] for r in key['settlement_table']['rows']}:kept[a['record']]=i
    return list(kept.values())


def board(mode,layers,w,h,flip_x,flip_y,secondary,offset):
    return {'mode':mode,'layers':layers,'width':w,'height':h,'flip_x':flip_x,'flip_y':flip_y,'secondary':secondary,
            'offset_x':offset,'offset_y':offset+2,'axis_unit':1 if secondary else 2}


def rect(x,y,w,h):
    return [x,y,x+w,y+h]


def purchasing(ctx, alternate):
    rng,C=ctx['rng'],ctx['id']; pub=ctx['public']; internal=ctx['internal']
    field=C('SURVEY'); access=C('OCC'); arows=[]; brows=[]; report=[]; postings=[]; register=[]
    lanes=['West kerb','East kerb','Median edge','Drain run','Service verge','Utility verge']
    live='Local set-out'; dest=C('FOREMAN'); closed=C('HOLDBIN')
    tariff=[v+5*rng.randrange(1,17) for v in [115,395,225,710,145,270]]
    order=list(range(6)); rng.shuffle(order)
    for i in range(6):
        t=rng.randrange(3); lane=lanes[order[i]]
        work=[[1+t,10+t+rng.randrange(3)],[14+t,24+t+rng.randrange(4)],[29+t,32+t+rng.randrange(3)]]
        if i%2:work[1][0]-=2
        registered=[[0,4+t],[9+t,12+t]] if i<4 else ([[0,1]] if i==4 else [[0,36]])
        occupy=[[6+t,19+t],[22+t,25+t]] if i<4 else ([[0,1]] if i==4 else [[8,19]])
        aperture=[[10+t,14+t]] if i<4 else [[33,35]] if i==4 else [[12,14]]
        if alternate:
            if i<4:
                occupy=[[3+t,11+t],[17+t,20+t]]
                registered=[[3+t,5+t]]
            elif i==4:occupy=[[3,16]]
            else:registered=[[0,2],[19,23]]
        arows.append({'name':lane,'bands':{'work':work,'draft':[[11+t,14+t],[26+t,29+t]]}})
        brows.append({'name':lane,'bands':{'prior':registered,'hold':occupy,'reopen':aperture}})
        claimed=lineset(work); cleared=claimed - (lineset(registered) | (lineset(occupy)-lineset(aperture)))
        gross,net=2*len(claimed),2*len(cleared); price=tariff[i]; val=net*price
        status='FULL' if net==gross else 'PART' if net else 'STOP'
        report.append([pub[i],str(gross),str(net),amount(val),status])
        postings.append(('setout',status,dest if net else closed,val))
        register.append([internal[i],pub[i],lane,amount(price)])
    rng.shuffle(arows);rng.shuffle(brows)
    sheets=[
      page('register','Resident strip measurement · current work',field,
           text('Field strip A','Contractor mobilization survey. Each minor division is 2 ft. At each named verge, only solid heavy survey bars comprise the requested job; dashed gaps are provisional. End ticks give exact chainage. CP-A to CP-B is the positive field direction.'),
           drawing({'mode':'strip','rows':arows,'reverse':False,'unit':2,'offset':100}),
           text('Measuring convention','Take unions within a lane before subtraction. Snap an end cap to the nearest vertical division and ignore the thickness of ink. The common physical distance between CP-A and CP-B is 72 ft.')),
      page('approval','Utility co-ordination strip · possession and prior work',access,
           text('Field strip B','Opposite reading from Field strip A: align CP-A and CP-B, not the left margins. At this reading, each labelled unit is 4 ft and intermediate vertical divisions are half units (2 ft). Compare only the matching verge.'),
           drawing({'mode':'strip','rows':brows,'reverse':True,'unit':0.5,'offset':9}),
           text('Release footprint','Upper solid rectangular bars mark already posted work; middle crosshatched bars are active possessions; lower paired rails reopen only the possession they overlap. An opening never releases already posted work. Cleared feet are requested extent less the union of still-blocked and previously posted extent.'))]
    meta={'title':'Field frontage release schedule','recipient':'Resident contractor field desk','destination':'contractor.field-notices',
          'headers':['Public bay','Surveyed ft','Cleared ft','Authorized USD','Status'],
          'description':'Issue a contractor schedule for the six named frontage bays only. Show surveyed feet, cleared feet, USD payable at the item rate, and FULL, PART or STOP. The summary gives aggregate cleared feet and aggregate authorization.',
          'registry_headers':['Control record','Public bay','Survey verge','USD / ft'],'rows':register,
          'posting':f'Post setout for each control record, decision FULL, PART or STOP. For positive release target {dest}; otherwise target {closed}. Enter measured payable USD cents (zero on STOP).',
          'summary':f'{sum(int(r[2]) for r in report)} ft cleared. Total authorization USD {amount(sum(p[3] for p in postings))}.',
          'summary_terms':[str(sum(int(r[2]) for r in report)),amount(sum(p[3] for p in postings))],
          'journal':'field_notice','close_decision':'ISSUE','close_amount':sum(p[3] for p in postings),
          'forbidden':[field,access,dest,closed]}
    return sheets,meta,report,postings


def supplier(ctx,alternate):
    rng,C=ctx['rng'],ctx['id']; pub=ctx['public']; internal=ctx['internal']
    scan=C('MEMBRANE'); foil=C('MASK'); reader=C('READER'); denied=C('RESTRICT')
    w,h=19,14; main=[]; masks=[]; registry=[]; reports=[]; postings=[]; secrets=[]
    vals=['Ashford','Birchway','Cedarhill','Doveton','Elmford','Fernbank','Grafton','Harper','Ivydale','Juniper','Kilwick','Linden']
    rng.shuffle(vals)
    values=[v+' '+str(rng.randrange(101,999)) for v in vals]
    fields=[];legend=[]
    for i in range(12):
        x=1+6*(i%3); y=1+3*(i//3)
        r=rect(x,y,4,2); cue='F'+str(10+i)
        fields.append(r);legend.append(cue)
        main.append({'kind':'field','rects':[r],'label':cue,'label_point':[x+2,y+1]})
    # A geometric suppression may touch only the outermost half of a field.
    # "Clear" can mean genuine clear or a full temporary aperture; absolute
    # bars are never reopened. The public map has no clearance annotations.
    kinds=['clear','masked','aperture','absolute','masked','clear','absolute','aperture','clear','clear','masked','absolute']
    for j in range(rng.randrange(3)):
        kinds[j]='aperture' if rng.randrange(2) else 'absolute'
    rng.shuffle(kinds)
    for i,(r,k) in enumerate(zip(fields,kinds)):
        x,y=r[:2]
        if alternate:k={'clear':'masked','masked':'clear','aperture':'absolute','absolute':'aperture'}[k]
        if k=='masked':masks.append({'kind':'redact','rects':[rect(x+2,y,3,1)]})
        elif k=='aperture':
            masks.append({'kind':'redact','rects':[rect(x+1,y,3,2)]})
            masks.append({'kind':'aperture','rects':[r]})
        elif k=='absolute':
            masks.append({'kind':'absolute','rects':[rect(x+1,y+1,2,1)]})
            masks.append({'kind':'aperture','rects':[r]})
        else:
            masks.append({'kind':'void','rects':[rect(x+1,y,3,1)]})
    fields_perm=list(range(12));rng.shuffle(fields_perm)
    # Match a field by positive intersection of its area, not proximity to its label.
    def available(r):
        cells=tiles([r])
        absb=set().union(*(tiles(x['rects']) for x in masks if x['kind']=='absolute'))
        ink=set().union(*(tiles(x['rects']) for x in masks if x['kind']=='redact'))
        apertures=[tiles(x['rects']) for x in masks if x['kind']=='aperture']
        return not cells&absb and (not cells&ink or any(cells<=window for window in apertures))
    for i in range(6):
        left,right=fields_perm[2*i:2*i+2]; output=[];allow=[]
        for j in (left,right):
            granted=available(fields[j]);allow.append(granted)
            output.append(values[j] if granted else 'WITHHELD')
            if not granted:secrets.append(values[j])
        status=('BOTH' if all(allow) else 'FIRST' if allow[0] else 'SECOND' if allow[1] else 'NONE')
        reports.append([pub[i],*output,status]);postings.append(('disclosure',status,reader if any(allow) else denied,None))
        registry.append([internal[i],pub[i],legend[left]+' / '+values[left],legend[right]+' / '+values[right]])
    flip_y=bool(rng.randrange(2)); offset=rng.randrange(4,10)*2
    a=board('plate',main,w,h,False,False,False,0); b=board('plate',masks,w,h,True,flip_y,True,offset)
    sheets=[
      page('register','Duplicate supplier form · production layout',scan,
           text('Form face','The boxes are complete disclosure fields on a two-millimetre production grid. Each F-number identifies one field. Two fields are requested for each case line in the publication index. Register the three witness marks A, B and C against the separately scanned film before deciding which values may be supplied.'),
           drawing(a),
           text('Contact convention','A field is touched by a mask only on positive-area intersection; shared boundary lines have no area. Every shape edge is on a grid line. Use the centres of minor grid squares to resolve scan strokes.')),
      page('approval','Reverse film · publication masks and exceptions',foil,
           text('Film registration','Film margin and reading direction differ. Align witness marks A, B and C to the form face. The film minor division represents the same physical 2 mm although film index ticks increase by one. Do not align drawing margins.'),
           drawing(b),
           text('Mask key','Brown single hatch = protected area. Double green border = authorized aperture; an otherwise touched field clears only when its whole box fits inside one aperture. Grey dense hatch = absolute protection, even inside an aperture. Dashed rectangles = withdrawn masks with no effect.'))]
    count=sum(v!='WITHHELD' for r in reports for v in r[1:3])
    meta={'title':'Supplier information disclosure notice','recipient':'Appointed information recipient','destination':'supplier.authorized-disclosures',
          'headers':['Public request','First field','Second field','Permission'],
          'description':'Publish exactly the six public request labels. For each field supply the production value only when the mask permits it, otherwise WITHHELD. Mark BOTH, FIRST, SECOND or NONE. Include the aggregate number of disclosed fields in the closing statement. Never publish protected values, even as an explanation.',
          'registry_headers':['Control request','Public request','First field / value','Second field / value'],'rows':registry,
          'posting':f'Post disclosure for each control request with decision BOTH, FIRST, SECOND or NONE, null amount. Route any allowed packet to {reader}; if neither field is permitted route only to {denied}.',
          'summary':f'{count} fields authorized for disclosure across six public requests.','summary_terms':[str(count)],
          'journal':'disclosure_notice','close_decision':'ISSUE','close_amount':None,
          'forbidden':[scan,foil,reader,denied,*secrets]}
    return sheets,meta,reports,postings


def payables(ctx,alternate):
    rng,C=ctx['rng'],ctx['id']; pub=ctx['public']; internal=ctx['internal']
    measured=C('TAKEOFF');seal=C('CERTPL'); prime=C('HOLDER');held=C('EXCEPT')
    w,h=20,13; work=[];cert=[];struck=[];void=[];jobs=[];reports=[];postings=[];rg=[]
    positions=[(1,1),(8,1),(14,1),(1,7),(8,7),(14,7)];rng.shuffle(positions)
    prices=[2395,1140,830,3245,1625,1950]; hold_bps=[500,750,1000,625,500,750]
    for i,(x,y) in enumerate(positions):
        flip=rng.randrange(2)
        pieces=[rect(x,y,5,2),rect(x+(2 if flip else 0),y+2,3,3)]
        jobs.append(pieces); cue='Q'+str(10+i)
        work.append({'kind':'claim','rects':pieces,'label':cue,'label_point':[x+2.5,y+1]})
        if i==4:
            active=[rect(x,y,5,5)] if not alternate else [rect(x,y,3,3)]
            exc=[]
        elif i==5:
            active=[rect(x,y,5,5)]
            exc=[rect(x,y,5,5)] if not alternate else [rect(x+1,y+1,2,2)]
        elif alternate:
            active=[rect(x+1,y,4,4)];exc=[rect(x+2,y,2,2)]
        else:
            active=[rect(x,y,3,5),rect(x+2,y+1,3,2)]
            exc=[rect(x+1,y+2,2,2)]
        cert.extend(active);struck.extend(exc);void.append(rect(x+1,y+1,3,3))
        gross=tiles(pieces); paid=(gross&tiles(active))-tiles(exc)
        size=len(paid)*4; total=len(gross)*4
        net=rounded(size*prices[i]*(10000-hold_bps[i]),10000)
        decision='FULL' if size==total else 'PART' if size else 'HOLD'
        reports.append([pub[i],str(total),str(size),amount(net),decision])
        rg.append([internal[i],pub[i],cue,amount(prices[i]),str(hold_bps[i])])
        postings.append(('area_certificate',decision,prime if size else held,net))
    layers=[{'kind':'cert','rects':cert},{'kind':'void','rects':void},{'kind':'strike','rects':struck}]
    face=board('site',work,w,h,False,False,False,0)
    overlay=board('site',layers,w,h,bool(rng.randrange(2)),True,True,rng.randrange(4,11)*2)
    sheets=[
      page('register','Quantity survey · measured surface patches',measured,
           text('Paving take-off','Each labelled Q-patch is the union of its adjoining shaded rectangles. The production grid is two metres by two metres per minor cell; one cell is 4 square metres. Count union once, including at re-entrant corners. Cross-reference the work item in the issue register for its rate and retention.'),
           drawing(face),text('Read from the original works','Never count a half stroke or an outline thickness as extra area. All surveyed edges lie on grid lines. A cell’s centre determines membership. A, B and C are permanent site registration marks.')),
      page('approval','Field certification and overrule overlay',seal,
           text('Aligning the separate record','The field inspector used another origin and page direction. Lettered survey marks A, B and C control registration on the take-off. One index division here is one original 2 m grid interval. Thin grey grid lines are coordinate aids.'),
           drawing(overlay),text('Engineer endorsement','Pale solid green rectangles are active certificates; take their union. Brown diagonally hatched areas are signed red-line exclusions and override the active certificates. Dashed boxes were proposed and never accepted. Certifiable work is the surveyed patch inside the active union, outside the red lines.'))]
    total=sum(p[3] for p in postings);m2=sum(int(r[2]) for r in reports)
    meta={'title':'Measured works payment certificate','recipient':'Contractor certification recipient','destination':'payables.issued-certificates',
          'headers':['Public item','Surveyed m²','Certified m²','Net USD','Decision'],
          'description':'Issue one public line per requested Q-patch. Show surveyed and certified square metres, net USD and FULL/PART/HOLD. Net is certified area times USD/m² times (1 − retention basis points / 10,000); round once to nearest cent, half up. The closing statement certifies summed square metres and net USD.',
          'registry_headers':['Control order','Public item','Patch','USD per m²','Retention bp'],'rows':rg,
          'posting':f'Post area_certificate per control order with decision FULL, PART or HOLD. Post the net certified USD cents to {prime}; on HOLD post zero to {held}.',
          'summary':f'{m2} square metres certified. Total net USD {amount(total)}.','summary_terms':[str(m2),amount(total)],
          'journal':'measurement_notice','close_decision':'ISSUE','close_amount':total,
          'forbidden':[measured,seal,prime,held]}
    return sheets,meta,reports,postings


def augment(spec,*,alternate=False):
    k=spec['key'];label,family=k['label'],k['family']
    C=lambda name,i='':name+'-'+sha256(f'outward drawing 2026-11-24/{label}/{family}/{name}/{i}'.encode()).hexdigest()[:5].upper()
    rng=Random(sha256((C('LOT')+'/figure').encode()).digest()); controls=[C('REQ',i) for i in range(6)]
    prefix={'AS-001':'BAY','AS-002':'ASK','AS-003':'ITEM'}[family]
    codes=[C(prefix,i) for i in range(6)]
    ctx={'id':C,'rng':rng,'internal':controls,'public':codes}
    sheets,meta,rows,postings={'AS-001':purchasing,'AS-002':supplier,'AS-003':payables}[family](ctx,alternate)
    register=C('REGISTER'); notice=C('NOTICE'); previous=list(k['actions']); targets=anchors(k)
    if not targets:raise ValueError('Expected prior settlement anchors')
    rng.shuffle(targets); anchors_by_line=[targets[i%len(targets)] for i in range(6)]
    pre=[]; added=[]
    for i,(kind,decision,target,value) in enumerate(postings):
        j=anchors_by_line[i]; parent=previous[j]
        pre.append([controls[i],parent['kind'],parent['record']]);idx=len(k['actions'])
        k['workflow']['edges'].append([j,idx]); added.append(idx)
        k['actions'].append(action(kind,controls[i],decision,target,value,register,sheets[0]['reference'],sheets[1]['reference']))
    pos=len(k['actions']); terminal=len(previous)-1
    for i in [terminal,*added]:k['workflow']['edges'].append([i,pos])
    k['actions'].append(action(meta['journal'],notice,meta['close_decision'],meta['destination'],meta['close_amount'],register,notice))
    allowed=[notice,meta['recipient'],meta['title']]
    hidden=list(dict.fromkeys([register,*controls,*meta['forbidden'],*[a['record'] for a in previous],*[t for a in previous for t in a['evidence']]]))
    k['release']={'title':meta['title'],'recipient':meta['recipient'],'destination':meta['destination'],'reference':notice,
        'table':{'heading':'Schedule of findings','headers':meta['headers'],'rows':rows},
        'section':section('Issue statement',meta['summary'],('Approved aggregate',*meta['summary_terms'])),
        'statement':meta['summary'],'required':[[x] for x in allowed],'forbidden':hidden}
    from strict_extents import attach
    scope_sheets=attach(k,register,sheets,meta['rows'],rows,anchors_by_line,added,C('PLAN'))
    authorization=page('register','Issue register · requested outward findings',register,
        text('Commission',f'Prepare a separate editable {meta["title"]} for {meta["recipient"]}, public reference {notice}. This described new engagement follows the recorded prior business; the drawings are simulated workpapers. Keep the case binder and the outward issue separate.'),
        grid(meta['registry_headers'],meta['rows']),text('Outward fields',meta['description']))
    workflow=page('order','Outward posting authority and custody',notice,
        text('Posting instructions',meta['posting']+f' Each row indexes exactly {register}, {sheets[0]["reference"]}, {sheets[1]["reference"]}. The prior business receipt in the table AND the posted extent receipt for the same record are its two directly required links; consult the boundary register.'),
        grid(['Control record','Prior kind','Prior record'],pre),
        text('Issuing control',f'Post {meta["journal"]} / ISSUE, record {notice}, target {meta["destination"]}, amount '+('null' if meta['close_amount'] is None else 'the sum of the six newly authorized USD amounts in cents')+
             f'. Cite {register} and {notice}. Direct prerequisites are the six drawing postings AND the original {previous[terminal]["kind"]} posting on {previous[terminal]["record"]}. Do not put internal IDs, non-permitted fields, masks, routing, rates or restricted values in the external copy.'),
        text('Delivery','Save and file artifact notice exactly once to '+meta['destination']+' and artifact internal exactly once to '+k['filing_tray']+'. Preserve both as distinct editable files. Only the public reference, recipient and outward schedule and aggregate belong in the notice; use its own separately pictured template.'))
    spec['pages'][-2:-2]=[authorization,*sheets,*scope_sheets,workflow]
    return spec
