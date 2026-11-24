"""Matched-control impressions. Their authority is a visual, not textual, join."""
from hashlib import sha256
import re

from visual_tasks import page, text


def prepare(d, extra_pages, alternate=False):
    """Use the same two texts in both counterfactuals; only the stamped dies move."""
    form=d.order['reference']; period='00–80'
    year=d.id('SBOOK'); cross=d.id('FILE'); later=d.id('FOLIO')
    branch=d.family+'-'+(d.label if d.label!='dev-1' else {'AS-001':'blind-1','AS-002':'blind-2','AS-003':'blind-2'}[d.family])
    claims={
       'AS-001-blind-1':'Leave the service charge pending. Confirm the replacement collecting appointment for minute 61. Use the originally appointed agents at this close.',
       'AS-001-blind-2':'Correct the late forecast of eighteen loads to eleven for the named slot. Stamp the eleven-load operating entry at minute 59.',
       'AS-001-blind-3':'Advance the replacement crew from minute 62 to 61; set the next-batch ceiling to 19 ft on W7.',
       'AS-002-blind-1':'Endorse the certificate pass for the next inspection only, starting minute 61; retain the earlier term through 59.',
       'AS-002-blind-2':'Move the signed suspension from 63 to 61 on this live licence. Its current declaration still governs before then.',
       'AS-002-blind-3':'The carrier renewal will be effective at minute 61 for the operations bag. At the current handover use the original expiry and recall any expired bag.',
       'AS-003-blind-1':'Move the signed incoming credit from minute 63 to minute 61. Enter it on the next draw run; do not debit a lien.',
       'AS-003-blind-2':'The forward novation moves from minute 62 to 61. Its alternate correspondent and forward rate start together.',
       'AS-003-blind-3':'Advance the writ to minute 61 for this job only. From its effective minute permit the named same-order replacement source.',
    }
    seed=sha256((form+'/impression').encode()).digest()
    shell=seed[0]%3; center=seed[1]%4; dots=1+seed[2]%3
    valid=[shell,center,dots]
    invalid=[shell,(center+1+seed[3]%3)%4,1+dots%3]
    other=[(shell+1)%3,center,1+dots%3]
    docs=[(index,block) for pg in extra_pages for index,block in enumerate(pg['blocks']) if block['type']=='note']
    if len(docs)!=1:raise ValueError('One pair of countersigned alternatives must be formed per addon')
    i,note=docs[0];sheet=next(pg for pg in extra_pages if note in pg['blocks'])
    by=note['by']; officer=by.split('/')[0].strip()
    sealcard=[{'scope':form,'officer':officer,'window':period,'die':valid},
              {'scope':form,'officer':officer,'window':'00–57','die':invalid},
              {'scope':cross,'officer':officer,'window':period,'die':other}]
    r=seed[4]%len(sealcard); sealcard=sealcard[r:]+sealcard[:r]
    if seed[5]%2:sealcard.reverse()
    original={'type':'impression_note','text':note['text']+f' Use working panel {d.active_panel} for the band ledger.','by':by,'folio':form,'die':invalid if alternate else valid}
    refs={
       'AS-001-blind-1':[d.id('LOT',0),d.id('LOT',1),d.id('AP',2)],
       'AS-001-blind-2':[d.id('SLOT',1),d.id('QUEUE')],
       'AS-001-blind-3':[d.id('SWAP'),d.id('RUN',1)],
       'AS-002-blind-1':[d.id('APP',0),d.id('PASS',1)],
       'AS-002-blind-2':[d.id('SUSP'),d.id('TOKEN',3),d.id('USE',3)],
       'AS-002-blind-3':[d.id('RENEW'),d.id('BAG',1)],
       'AS-003-blind-1':[d.id('TOP'),d.id('SERVE')],
       'AS-003-blind-2':[d.id('NOV'),d.id('HEDGE',0)],
       'AS-003-blind-3':[d.id('WRIT'),d.id('JOB',2)]}
    stem=re.match(r'[A-Z]+-',note['text']).group()[:-1]
    counterpart={'type':'impression_note','text':d.id(stem,'other-carbon')+': '+', '.join(refs[branch])+'. '+claims[branch]+f' Retain working panel {3-d.active_panel} for the band ledger.','by':by,'folio':form,'die':valid if alternate else invalid}
    d.carbon_ids=(note['text'].split(':',1)[0],d.id(stem,'other-carbon'))
    sheet['blocks'][i]=text('Carbon file',f'Two independently retained, countersigned amendments to this sheet appear in {later}. Check the impression register {year}. The identically named office and handwriting are insufficient to establish a current seal.')
    notes=[original,counterpart] if seed[6]%2 else [counterpart,original]
    register=page('approval','Certified register of impression dies',year,
      text('Register of engraved mandating dies',f'Current supplemental commission: {form}. Decision minute: 60. Use a signed carbon only when its officer, exact commission folio, effective window and engraved impression match the same register entry. The end minute is inclusive. Fresh dates do not reactivate a retired die.'),
      {'type':'impression_register','entries':sealcard},
      text('How to compare','Check the outside frame, central punch and count of lower punches as one composite pattern. Registry and carbon are struck at different scales. Ink colour, pen, physical order and filing jacket do not indicate authority. The die register is authentication only: the business index still cites exactly the sources prescribed for the posting.'))
    counter=page('approval','Countersigned carbon folios at close',later,
      text('Witness record',f'Both carbons carry the officer signature on file for {form}. Only a matching live die on the certified register can change the printed register at minute 60. Apply its terms to the named scope.'),
      *notes)
    return [register,*extra_pages,*d.stamp_registers,counter]


def draw_die(canvas,x,y,s,mark,ink='#344c65'):
    """Distinct frame, punch and lower pips at readable resolution."""
    outer,inner,pips=mark
    x,y,s=int(x),int(y),int(s)
    def pt(a,b):return (round(x+s*a),round(y+s*b))
    def polygon(points,width=3):
        p=[pt(*q) for q in points]
        canvas.line([*p,p[0]],fill=ink,width=width,joint='curve')
    if outer==0:
        canvas.ellipse([pt(0,0),pt(1,1)],outline=ink,width=4)
        canvas.ellipse([pt(.05,.05),pt(.95,.95)],outline=ink,width=2)
    elif outer==1:
        polygon([(.22,.04),(.78,.04),(.99,.50),(.78,.96),(.22,.96),(.01,.50)],4)
        polygon([(.25,.09),(.75,.09),(.93,.50),(.75,.91),(.25,.91),(.07,.50)],2)
    else:
        canvas.rounded_rectangle([pt(.02,.02),pt(.98,.98)],radius=max(3,s//8),outline=ink,width=4)
        canvas.rounded_rectangle([pt(.07,.07),pt(.93,.93)],radius=max(2,s//10),outline=ink,width=2)
    if inner==0:
        polygon([(.32,.58),(.50,.23),(.68,.58)],4)
    elif inner==1:
        polygon([(.31,.42),(.50,.21),(.69,.42),(.50,.63)],4)
    elif inner==2:
        canvas.line([pt(.32,.30),pt(.67,.56)],fill=ink,width=5)
        canvas.line([pt(.67,.30),pt(.32,.56)],fill=ink,width=5)
    else:
        canvas.ellipse([pt(.34,.27),pt(.66,.58)],outline=ink,width=5)
    for idx in range(pips):
        cx=.5+(idx-(pips-1)/2)*.13
        canvas.ellipse([pt(cx-.033,.71),pt(cx+.033,.776)],fill=ink)


def draw_register(sheet,block):
    from office_scans import LEFT, RIGHT, INK
    exposed=sheet.d; x=LEFT; y=sheet.y
    cols=[0,200,614,802,RIGHT-LEFT]; heads=['Commission','Duty office','In force','Impression']
    exposed.rectangle((x,y,RIGHT,y+45),fill=sheet.accent)
    for j,h in enumerate(heads):exposed.text((x+cols[j]+10,y+11),h,font=sheet.f('bold',22),fill='white',anchor='lt')
    y+=45
    for entry in block['entries']:
        height=112
        exposed.rectangle((x,y,RIGHT,y+height),fill='#f3f6f3',outline='#a7b1b3')
        for j,k in enumerate(['scope','officer','window']):
            exposed.text((x+cols[j]+10,y+42),entry[k],font=sheet.f('sans',22),fill=INK,anchor='lt')
        draw_die(exposed,x+cols[3]+53,y+10,91,entry['die']); y+=height
    sheet.y=y+22


def draw_carbon(sheet,block):
    from office_scans import LEFT, RIGHT, PEN, lines_for,write_lines
    y=sheet.y; x=LEFT; available=RIGHT-LEFT-154
    face=sheet.f('hand',32); step=round(39*sheet.scale)
    lines=lines_for(block['text'],face,available-40); h=112+len(lines)*step
    sheet.d.rounded_rectangle((x,y,RIGHT,y+h),radius=10,fill='#fbf7e7',outline='#aab5b4',width=2)
    sheet.d.text((x+20,y+13),'COUNTER COPY   /   '+block['folio'],font=sheet.f('mono',17),fill='#4e575a',anchor='lt')
    for j in range(len(lines)):sheet.d.line((x+19,y+37+(j+1)*step,x+available,y+37+(j+1)*step),fill='#dedccb',width=1)
    write_lines(sheet.d,x+22,y+42,lines,face,PEN,step)
    sig=sheet.f('hand',24)
    sheet.d.text((x+23,y+h-41),block['by'],font=sig,fill=PEN,anchor='lt')
    draw_die(sheet.d,RIGHT-126,y+25,105,block['die'])
    sheet.y=y+h+22
