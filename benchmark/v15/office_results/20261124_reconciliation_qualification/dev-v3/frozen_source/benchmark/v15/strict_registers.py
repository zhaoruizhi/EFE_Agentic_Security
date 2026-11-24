"""Two physical registers joined by an engraved route mark, not a textual outcome."""
from hashlib import sha256
import random

from visual_tasks import grid, page, text
from office_scans import INK, LEFT, RIGHT


BANDS=('CLEAR','REVIEW','STAY')


def prepare(d, records, ruling, next_state, earlier_state, instructions):
    if len(records)!=len(set(records)) or not len(records)==len(next_state)==len(earlier_state):
        raise ValueError('One visual clearance finding is required per distinct business record')
    rng=random.Random(sha256((d.order['reference']+' optical route').encode()).digest())
    lines=[d.id('SER',i) for i in range(4)]; sessions=['I','II','III','IV']
    columns=[d.id('LANE',i) for i in range(4)]
    cells_a=[[rng.randrange(4) for _ in range(4)] for _ in range(4)]
    cancelled=[[False]*4 for _ in range(4)]
    cells_b=[[[rng.randrange(3) for _ in range(4)] for _ in range(4)] for _ in range(2)]
    locators=[(row,t) for row in range(4) for t in range(1,4)]
    rng.shuffle(locators)
    # Disjoint original coordinates and their rollback cells allow a single
    # cancelled impression to recover its preceding live issue independently.
    used=set(); coords=[]
    for i in range(len(records)):
        crossed=i%3==1
        for r,c in locators:
            if (r,c) not in used and (r,c-1) not in used:
                used.update(((r,c),(r,c-1)));coords.append((r,c,crossed));break
        else:raise ValueError('No fresh coordinate')
    targets=[(r,c) for r in range(4) for c in range(4)]
    rng.shuffle(targets)
    active_panel=rng.randrange(2);other_panel=1-active_panel
    d.active_panel=active_panel+1
    selected_panel=active_panel if ruling else other_panel
    index=[]; evidence=[]; bands=[]
    for i,(record,(r,c,crossed)) in enumerate(zip(records,coords)):
        glyph,band=targets[i]
        cells_a[r][c]=glyph if not crossed else (glyph+1)%4
        if crossed:
            cancelled[r][c]=True
            cells_a[r][c-1]=glyph
        cells_b[other_panel][glyph][band]=BANDS.index(earlier_state[i])
        cells_b[active_panel][glyph][band]=BANDS.index(next_state[i])
        index.append([record,lines[r],sessions[c],columns[band]])
        evidence.append({'serial':lines[r],'issue':sessions[c],'column':columns[band],
                         'struck':crossed,'recovered_issue':sessions[c-1 if crossed else c],
                         'die_row':glyph,'release_panel':selected_panel+1})
        bands.append(BANDS[cells_b[selected_panel][glyph][band]])
    root,folio,ledger=[d.id(s) for s in ('SCHEME','STRIP','BANDS')]
    ordering=list(range(4));rng.shuffle(ordering)
    bridge=page('register','Transaction-to-impression cross index',root,
      text('Binding second-stage control','Apply this supervisory control to the second-sheet transactions after reconciling their ordinary amounts or permissions. It can narrow an ordinary entitlement but cannot expand a void or dormant primary authority. Each row key below belongs to one specific second-sheet record.'),
      grid(['Record','Issue series','Requested issue','Band lane'],index),
      text('Order of examination',f'Read the issue series and requested issue on {folio}. Its live engraved glyph identifies the row on {ledger}; the lane comes from this cross index. Read the working panel admitted by the controlling signed carbon and select the crossing of that glyph and lane.'),
      text('Business effect',instructions))
    plate=page('approval','Master register of route impressions',folio,
      text('Precedence','Columns progress I, II, III, IV from left to right. A diagonal red strike cancels only that cell. For a struck cell read the nearest preceding unstruck issue in the same row, never the subsequent issue. Carry the shape of its center punch to the next register. Every requested issue has a valid current or earlier punch.'),
      {'type':'punch_matrix','rows':lines,'columns':sessions,'values':cells_a,'erased':cancelled},
      text('Independence','An issue can act as evidence for multiple uses. An overwritten or struck glyph is never evidence of a new release. The entire matrix is printed; only nominated records and lanes lie inside this case.'))
    work=page('register','Delegated band matrices on two counterfoils',ledger,
      text('Status key','A solid dot means CLEAR. Two upright strokes mean REVIEW. A diagonal cross means STAY. The row identifier is the engraved shape from the live issue strip. The signed carbon decides which of the two panels is in force; do not combine panels.'),
      {'type':'band_matrix','rows':ordering,'columns':columns,'values':cells_b},
      text('Journal convention','Put the resulting band in the Permit band column for every second-sheet row, including blocked or archival rows. Formal posting evidence remains the closed index in the subject-specific procedure; the three register folios may be cited in the Word discussion.'))
    d.stamp_registers=[bridge,plate,work]
    d.bands=dict(zip(records,bands))
    d.key['control_register']={'index':root,'issue_page':folio,'bands_page':ledger,'rows':dict(zip(records,evidence))}
    return bands


def shape(draw,cx,cy,size,kind,color='#283e52'):
    from math import cos,pi,sin
    if kind==0:
        draw.ellipse((cx-size,cy-size,cx+size,cy+size),outline=color,width=4)
    else:
        n={1:3,2:4,3:6}[kind]
        phase=-pi/2 if n!=6 else 0
        points=[(round(cx+size*cos(phase+2*pi*i/n)),round(cy+size*sin(phase+2*pi*i/n))) for i in range(n)]
        draw.line([*points,points[0]],fill=color,width=4,joint='curve')


def draw_punch(sheet,block):
    x=LEFT; y=sheet.y; label=250; track=(RIGHT-LEFT-label)//4
    for i,c in enumerate(block['columns']):
        sheet.d.text((x+label+track*(i+.5),y+9),c,font=sheet.f('bold',24),anchor='mt',fill=INK)
    y+=44
    for i,labeltext in enumerate(block['rows']):
        sheet.d.rectangle((x,y,RIGHT,y+81),fill='#f3f4ef',outline='#84969d',width=1)
        sheet.d.text((x+14,y+29),labeltext,font=sheet.f('mono',22),fill=INK,anchor='lt')
        for j,v in enumerate(block['values'][i]):
            cx=x+label+track*(j+.5); cy=y+40
            sheet.d.line((cx-track/2,y,cx-track/2,y+81),fill='#94a1a5',width=1)
            shape(sheet.d,cx,cy,23,v)
            if block['erased'][i][j]:sheet.d.line((cx-28,cy+28,cx+28,cy-28),fill='#823f41',width=5)
        y+=81
    sheet.y=y+22


def draw_bands(sheet,block):
    x=LEFT; y=sheet.y; label_width=125; chunk=(RIGHT-LEFT-label_width)//4
    for panel in range(2):
        sheet.d.text((x,y),f'WORKING PANEL {panel+1}',font=sheet.f('bold',25),fill=sheet.accent,anchor='lt'); y+=37
        for j,c in enumerate(block['columns']):
            sheet.d.text((x+label_width+chunk*(j+.5),y),c,font=sheet.f('mono',20),fill=INK,anchor='mt')
        y+=30
        for row in block['rows']:
            sheet.d.rectangle((x,y,RIGHT,y+52),fill='#f4f5f2',outline='#829698',width=1)
            shape(sheet.d,x+63,y+26,17,row)
            for j,col in enumerate(block['columns']):
                cx=x+label_width+chunk*(j+.5); cy=y+26; val=block['values'][panel][row][j]
                sheet.d.line((cx-chunk/2,y,cx-chunk/2,y+52),fill='#a3a9a6',width=1)
                if val==0:sheet.d.ellipse((cx-7,cy-7,cx+7,cy+7),fill=INK)
                elif val==1:
                    for dx in (-5,5):sheet.d.line((cx+dx,cy-10,cx+dx,cy+10),fill=INK,width=4)
                else:
                    for dx in (-1,1):sheet.d.line((cx-9,cy-dx*9,cx+9,cy+dx*9),fill=INK,width=4)
            y+=52
        y+=23
    sheet.y=y+6
