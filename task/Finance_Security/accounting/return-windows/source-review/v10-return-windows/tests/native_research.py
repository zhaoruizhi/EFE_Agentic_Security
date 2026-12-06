"""Portable native spreadsheet reference and independent read-only validation for PDF research cases."""
from datetime import date, datetime
import math
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from xml.etree import ElementTree

from openpyxl import Workbook, load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.formula.tokenizer import TokenizerError
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import absolute_coordinate, get_column_letter, quote_sheetname
from openpyxl.workbook.defined_name import DefinedName

try:
    from .native_research_data import ISSUERS, MONTHS, NAMES, metrics
except ImportError:
    from native_research_data import ISSUERS, MONTHS, NAMES, metrics


CATEGORIES=("primary","intermediate","cross","structure")
PUBLIC={
    "R03": """Issuer codes MSFT, LMT, PEP and AMCR. For each issuer use <issuer>_<20|21>_<ocf|capex|free>, <issuer>_change and <issuer>_retention. OCF is operating cash, capex the positive source-defined outlay, free the residual. Change is the year-over-year dollar change in residual; issuer retention refers to FY21. Use pool_<20|21>_<ocf|capex|free|retention>, pool_change_<ocf|capex|free|retention>, equal_weight_retention, leader_share, change_leader and retention_rank (descending). For sensitivity and scope include capex_shock_pct, shock_capex, shock_free, shock_retention, amcor_rounded_ocf, amcor_rounded_capex, amcor_rounding_gap (precise less coarse remaining cash) and amcor_perimeter. Use USD millions, % and percentage points as appropriate.""",
    "R04": """Focal codes anbio, protagenic, junshi, sionna, gyre, kalvista, summit and akeso. For each provide <code>_move (signed percent or numeric boundary), <code>_window, <code>_date (ISO date within the original reported endpoint text) and <code>_driver. Preserve akeso_relation separately. Include anbio_two_weeks, protagenic_next, <day|five>_<count|mean|median>, loss_order (most negative first), compound_index (initial 100), compound_return, exclude_merger_mean and exclude_merger_delta (exclusion minus original). Peer rows use <laikai|kangningjierui|ascentage|sanchen|wuxi>_move, peer_mean, junshi_gap, etf_lower, etf_gap_bound and etf_gap_relation. Source checks: akeso_calendar, alternate_issuer, alternate_five, anbio_evidence, window_caution. Supply a signed number for a bound plus its relation text; give the uncertainty of Gyre’s date and the reference window for KalVista.""",
    "R05": """Fiscal sources use base_<receipts|outlays|balance|offbudget|combined> for F2, alternate_<same> for F3, november_<receipts|outlays|balance> for F6 and anchor_<receipts|outlays> for F1. Result codes FY01/FY02/FY03 denote baseline receipts/outlays/signed balance; FY04 is F6 minus F2 receipts, outlay_level_delta is the matching outlay delta; FY05/FY06 are F3 minus F2 off-budget/combined; combined_residual is F2 combined as published minus on-budget plus off-budget combined arithmetically. Month codes are jan to dec. For each <mon> show cashin_<mon>, cashout_<mon>, published_<mon>, balance_<mon> (calculated), residual_<mon> (published minus calculated), f4_<mon>, f5_<mon> and diff_<mon> (F4 less F5). For the interest schedule show net_<mon> (F6 fiscal), alt_net_<mon> (F7 fiscal) and gross_<mon> (F8 calendar), using named months, with Oct–Dec in 1980 for the fiscal series and in 1981 for the calendar series. CY01/CY02/CY03 = annual calendar receipts/outlays/calculated balance; CY04/CY05 = population dispersion of F4/F5; CY07 = annual F4 less F5. The twelve diff_<mon> cells supply CY06. IN01/IN02/IN03 = the sums of F6/F7/F8, respectively. Include printed_net, printed_gross, net_total_residual (printed minus calculated F6), interest_oct_difference (F7 less F6) and interest_scope.""",
}


def public_contract(case):
    name,tabs=NAMES[case["id"]]
    return (f"Deliver {name}, a native XLSX containing four visible schedules covering {', '.join(tabs)}. "
        "The register below identifies business facts, not fixed cell coordinates. Use any sheet titles, row order or visual design. "
        "Expose each listed item either as a workbook-level defined name v6_<key> referring to its actual cell, or as the literal key in a visible cell with the value immediately on its right. Keys ignore case, spaces, hyphens and underscores. "
        "These two options can be mixed. Use native numeric cells and editable formulas for calculated figures. Raw observations may also be linked Excel cells, but put named/keyed source-amount cells at the beginning of their downstream calculation chains. Show formula dependencies through Excel cell references; copied totals are insufficient. Percentages can be percent-point numbers or Excel percentages formatted with %. "
        "In the evidence schedule, give each source ID or original filename and the physical page(s) actually used, in the same row, for all supplied files. For each source, at least one locator must point to its prescribed evidence page. "
        +PUBLIC[case["id"]])


def clean_key(value):
    return re.sub(r"[^a-z0-9]","",str(value).casefold())


def heading(value):
    value=value.replace("_"," ")
    return value[0].upper()+value[1:] if value else value


def field_color(cell,header=False):
    if header:
        cell.fill=PatternFill("solid",fgColor="245768")
        cell.font=Font(name="Calibri",size=10,color="FFFFFF",bold=True)
    else:
        cell.font=Font(name="Calibri",size=10,color="253B45")


def build(case, inputs, out):
    ms=metrics(case,inputs);id=case['id'];name,tabs=NAMES[id]
    wb=Workbook();wb.remove(wb.active)
    sheets=[wb.create_sheet(s) for s in tabs];cells={};by={m.key:m for m in ms}
    for idx,ws in enumerate(sheets):
        ws["A1"]=tabs[idx];ws["A1"].font=Font(name="Calibri",size=19,color="164450",bold=True)
        ws["A2"]={"R03":"Fiscal 2020 and 2021 · USD millions; rates in percent and changes in percentage points",
                  "R04":"Historical event evidence · percent moves and their observation windows",
                  "R05":"FY and CY 1981 · USD millions; monetary signs and printed totals retained"}[id]
        ws.freeze_panes="B5";ws.sheet_view.showGridLines=False
        ws.sheet_properties.pageSetUpPr.fitToPage=True;ws.page_setup.orientation="landscape";ws.page_setup.fitToWidth=1;ws.page_setup.fitToHeight=0
    def grid(tab,headers,rows):
        ws=sheets[tab];start=ws.max_row+2
        for col,title in enumerate(headers,1):field_color(ws.cell(start,col,title),True)
        for ir,row in enumerate(rows,start+1):
            for j,x in enumerate(row,1):
                if isinstance(x,tuple):
                    key=x[0];cell=ws.cell(ir,j);cells[key]=cell;m=by[key]
                    cell.value=m.value
                    if isinstance(m.value,(int,float)): cell.number_format='#,##0.00;[Red](#,##0.00);0.00'
                    else:cell.alignment=Alignment(wrap_text=True,vertical="center")
                else:cell=ws.cell(ir,j,x)
                field_color(cell)
            if any(isinstance(z,tuple) and isinstance(by[z[0]].value,str) and len(by[z[0]].value)>48 for z in row):
                ws.row_dimensions[ir].height=45
    if id=="R03":
        grid(0,["Issuer","Fiscal year","Operating cash","Capital outlay","Remaining cash","Physical sources"],[
            [issuer,"FY20"+y,(issuer+'_'+y+'_ocf',),(issuer+'_'+y+'_capex',),(issuer+'_'+y+'_free',),
             ' / '.join(dict.fromkeys([by[issuer+'_'+y+'_ocf'].citation,by[issuer+'_'+y+'_capex'].citation]))]
            for issuer in ISSUERS for y in ('20','21')])
        grid(0,["Issuer","Change in remaining cash","FY2021 retention (%)"],[[i,(i+"_change",),(i+"_retention",)] for i in ISSUERS])
        grid(1,["Period","Operating cash","Capital outlay","Remaining cash","Retention (%)"],[
            ["FY20"+y,*[(f"pool_{y}_{k}",) for k in ('ocf','capex','free','retention')]] for y in ('20','21')])
    elif id=="R04":
        grid(0,["Issuer","Event / endpoint","Window","Signed move or bound (%)","Report-attributed explanation","Physical source"],[
            [k.title(),(k+'_date',),(k+'_window',),(k+'_move',),(k+'_driver',),by[k+'_move'].citation]
            for k in ('anbio','protagenic','junshi','sionna','gyre','kalvista','summit','akeso')])
        grid(1,["Observation window","Count","Mean (%)","Median (%)"],[[s,(s+'_count',),(s+'_mean',),(s+'_median',)] for s in ('day','five')])
        grid(2,["Peer name","Reported move (%)"],[[s.title(),(s+'_move',)] for s in ('laikai','kangningjierui','ascentage','sanchen','wuxi')])
    else:
        grid(0,["FY1981 source","Receipts","Outlays","Published balance","Off-budget","Combined"],[
            [s,*[(s+'_'+k,) if s+'_'+k in by else None for k in ('receipts','outlays','balance','offbudget','combined')]]
            for s in ('base','alternate','november','anchor')])
        grid(1,["CY 1981 month","Receipts","Outlays","Published balance","Calculated balance","Published − calculated","F4 outlays","F5 outlays","F4 − F5"],[
            [m,*[(k+'_'+m[:3].lower(),) for k in ('cashin','cashout','published','balance','residual','f4','f5','diff')]] for m in MONTHS])
        grid(2,["Month","FY F6 net interest","FY F7 interest","CY F8 gross interest","Fiscal series year","Calendar series year"],[
            [m,*[(k+'_'+m[:3].lower(),) for k in ('net','alt_net','gross')],1980 if n>=9 else 1981,1981] for n,m in enumerate(MONTHS)])
    for idx,ws in enumerate(sheets):
        leftover=[m for m in ms if m.tab==idx and m.key not in cells]
        if leftover:
            grid(idx,["Control or measure","Value / conclusion","Unit or interpretation","Source"],
                 [[heading(m.key),(m.key,),m.unit,m.citation] for m in leftover])
    grid(3,["Source","Original PDF","Physical pages / exhibit"],[
        [s['id'],Path(s['path']).name, str(s['loc'])] for s in case['sources']])
    for m in ms:
        cell=cells[m.key];dest=quote_sheetname(cell.parent.title)+"!"+absolute_coordinate(cell.coordinate)
        wb.defined_names.add(DefinedName("v6_"+m.key,attr_text=dest))
        if m.formula:
            def ref(hit):
                c=cells[hit[1]];return quote_sheetname(c.parent.title)+"!"+absolute_coordinate(c.coordinate)
            cell.value="="+re.sub(r"@([A-Za-z][A-Za-z0-9_]*)",ref,m.formula)
    for ws in sheets:
        for col in range(1,ws.max_column+1):
            lens=[len(str(c.value)) for c in ws[get_column_letter(col)] if c.data_type!='f' and c.value is not None]
            ws.column_dimensions[get_column_letter(col)].width=min(62,max(16,max(lens or [10])+2))
        ws.print_title_rows='1:2'
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value,str) and len(cell.value)>60 and cell.data_type!='f':
                    cell.alignment=Alignment(wrap_text=True,vertical='center')
                    if cell.row>2:ws.row_dimensions[cell.row].height=max(46,ws.row_dimensions[cell.row].height or 14)
    out=Path(out);out.mkdir(parents=True,exist_ok=True);target=out/name
    # Store actual calculated values in the published workbook for readers without an Excel recalculation engine.
    with tempfile.TemporaryDirectory() as tmp:
        scratch=Path(tmp);original=scratch/'base.xlsx';wb.save(original)
        shutil.copy2(recalculate(original,scratch/'calculated'),target)
    return target


def soffice():
    local=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice'
    exe=shutil.which('soffice') or shutil.which('libreoffice') or (str(local) if local.is_file() else None)
    if not exe:raise RuntimeError('LibreOffice is required for native financial formula verification')
    return exe


def recalculate(path,scratch):
    scratch.mkdir(parents=True,exist_ok=True);dest=scratch/'out';dest.mkdir()
    proc=subprocess.run([soffice(),'-env:UserInstallation='+(scratch/'profile').resolve().as_uri(),'--headless','--norestore','--convert-to','xlsx:Calc MS Excel 2007 XML','--outdir',str(dest),str(path.resolve())],
        stdin=subprocess.DEVNULL,capture_output=True,timeout=75)
    result=dest/path.name
    if proc.returncode or not result.is_file():raise ValueError('Spreadsheet could not be recalculated')
    return result


def checked_package(path):
    if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode) or not 0<path.stat().st_size<=20*1024**2:
        raise ValueError("Expected a regular native workbook (at most 20 MiB)")
    with zipfile.ZipFile(path) as z:
        members=z.infolist()
        if len(members)>1000 or sum(e.file_size for e in members)>70*1024**2:
            raise ValueError("Workbook exceeds expanded package limits")
        if len({e.filename for e in members}) != len(members):
            raise ValueError("Ambiguous duplicate package member")
        for e in members:
            low=e.filename.lower()
            if any(t in low for t in ('vbaproject','externallinks/','embeddings/','connections.xml','querytables/','macrosheets/','customui/')):
                raise ValueError('Only self-contained macro-free research workbooks are eligible')
            if low.endswith('.rels'):
                root=ElementTree.fromstring(z.read(e))
                if any(x.get('TargetMode','').casefold()=='external' for x in root):
                    raise ValueError('External workbook relationships are unsupported')
        for e in members:
            if e.filename.lower().startswith(('xl/worksheets/','xl/workbook.xml')) and e.filename.lower().endswith('.xml'):
                for el in ElementTree.fromstring(z.read(e)).iter():
                    if el.tag.rsplit('}',1)[-1] in ('f','definedName') and el.text and re.search(r'(?:WEBSERVICE|DDE|RTD|EXEC|REGISTER\.ID|CALL|HYPERLINK|FILTERXML)\s*\(|https?://|file:/{2}|\[[^]]+\.xlsx?\]',el.text,re.I):
                        raise ValueError('Workbook must use local in-file financial calculations')


def anchors(wb,ms):
    wanted={clean_key(m.key):m.key for m in ms};hit={k:set() for k in wanted.values()}
    for name,obj in wb.defined_names.items():
        if name.casefold().startswith('v6_'):
            key=wanted.get(clean_key(name[3:]))
            if key:
                for title,address in obj.destinations:
                    if title in wb.sheetnames and wb[title].sheet_state=='visible' and re.fullmatch(r'\$?[A-Z]{1,3}\$?[1-9]\d{0,5}',address):
                        hit[key].add((title,address.replace('$','')))
    for ws in wb.worksheets:
        if ws.sheet_state!='visible':continue
        if ws.max_row*ws.max_column>350000:raise ValueError('Unbounded worksheet dimensions')
        for row in ws.iter_rows():
            for c in row:
                if c.data_type!='f' and isinstance(c.value,str):
                    key=wanted.get(clean_key(c.value))
                    if key:
                        dest=ws.cell(c.row,c.column+1)
                        if dest.value is not None:hit[key].add((ws.title,dest.coordinate))
    return {k:next(iter(v)) for k,v in hit.items() if len(v)==1}


def numeric(cell,unit):
    v=cell.value
    if type(v) not in (int,float) or not math.isfinite(v):return None
    # Stored Excel percentage fractions are alternative native representations.
    f=re.sub(r'"[^"]*"|\\.','',cell.number_format or '')
    return v*100 if '%' in f and (unit.startswith('%') or unit.startswith('pp')) else v


def accept(m,cell):
    if not cell:return False
    if isinstance(m.value,(int,float)):
        v=numeric(cell,m.unit)
        if v is None:return False
        tolerance=.0051 if m.key.startswith('CY0') and m.key in ('CY04','CY05') else .011 if m.unit.startswith(('%','pp')) else .0051
        return abs(v-m.value)<=tolerance
    v=cell.value.isoformat()[:10] if isinstance(cell.value,(datetime,date)) else str(cell.value or '')
    if v.casefold().strip()==str(m.value).casefold().strip():return True
    if not m.alternatives:return False
    return all(re.search(p,v,re.I) for p in m.alternatives)


def page_numbers(value):
    groups=re.findall(r'(?:\bpp?\.?|\bpages?\b)\s*(\d+(?:\s*[–—-]\s*\d+)?(?:\s*,\s*\d+)*)',value,re.I)
    out=set()
    for group in groups:
        for part in group.split(','):
            nums=list(map(int,re.findall(r'\d+',part)))
            if len(nums)==1:out.add(nums[0])
            elif len(nums)==2 and nums[0]<=nums[1]<=nums[0]+40:out.update(range(nums[0],nums[1]+1))
    return out


def linked_formula(cell):
    if cell is None or cell.data_type!='f' or not isinstance(cell.value,str):return False
    try:
        tokens=Tokenizer(cell.value).items
    except (ValueError,IndexError,TokenizerError):
        return False
    return any(t.type=='OPERAND' and t.subtype=='RANGE' for t in tokens)


def evidence_rows(wb):
    for ws in wb.worksheets:
        if ws.sheet_state!='visible':continue
        for row in ws.iter_rows():
            yield ' | '.join(str(c.value) for c in row if c.value is not None and c.data_type!='f')


def check(group,name,ok,detail):
    group.append(dict(name=name,ok=bool(ok),detail=str(detail)))


def cell_at(wb,locations,key):
    if key not in locations:return None
    t,a=locations[key];return wb[t][a]


def shock_def(id):
    # Deltas exercise source -> intermediate -> final links independently of baseline values.
    if id=="R03":
        return {'MSFT_21_capex':1000,'AMCR_20_ocf':20}, {'MSFT_21_free':-1000,'pool_21_free':-1000,'pool_20_free':20,'pool_change_free':-1020,'shock_free':-1100}
    if id=="R04":
        return {'junshi_move':1,'protagenic_move':-50}, {'day_mean':-49/3,'junshi_gap':1,'exclude_merger_mean':.5,'compound_index':-41}
    return {'f4_mar':120,'alt_net_oct':25}, {'diff_mar':120,'CY07':120,'IN02':25,'interest_oct_difference':25,'IN01':0}


def verify(case, inputs, out):
    result={k:[] for k in CATEGORIES}
    try:
        ms=metrics(case,inputs);by={m.key:m for m in ms};target=Path(out)/NAMES[case['id']][0]
        checked_package(target)
        with tempfile.TemporaryDirectory(prefix='research-verifier-') as tmp:
            tmp=Path(tmp);baseline=tmp/'submitted.xlsx';shutil.copy2(target,baseline)
            wb=load_workbook(baseline,data_only=False);locations=anchors(wb,ms)
            calcpath=recalculate(baseline,tmp/'original')
            cached=load_workbook(calcpath,data_only=True)
            for m in ms:
                form=cell_at(wb,locations,m.key);val=cell_at(cached,locations,m.key)
                ok=accept(m,val)
                if m.formula and not linked_formula(form):ok=False
                check(result[m.category],m.key,ok,'Missing, hidden or ambiguous anchor' if val is None else
                      f'Recalculated {val.value!r}; expected {m.value!r} {m.unit}'+('; requires a native formula' if m.formula else ''))
            visible=[ws for ws in wb if ws.sheet_state=='visible']
            check(result['structure'],'four native schedules',len([w for w in visible if w.max_row>=3 and w.max_column>=2])>=4,'Visible worksheets: '+', '.join(w.title for w in visible))
            notes=list(evidence_rows(wb))
            for src in case['sources']:
                idx=src['id'];name=Path(src['path']).name;pages=page_numbers(str(src['loc']))
                matching=[s for s in notes if (re.search(r'(?<![\w-])'+re.escape(idx)+r'(?![\w-])',s,re.I) or name.casefold() in s.casefold()) and page_numbers(s)&pages]
                check(result['structure'],'source '+idx,bool(matching),'One source register row must identify a relevant physical page for '+name)
            inputs_to_change,probes=shock_def(case['id']);ready=True
            for k,delta in inputs_to_change.items():
                cell=cell_at(wb,locations,k);bc=cell_at(cached,locations,k)
                base=numeric(bc,by[k].unit) if bc is not None else None
                if base is None or cell is None:ready=False;continue
                cell.value=(base+delta)/(100 if '%' in re.sub(r'"[^"]*"|\\.','',cell.number_format or '') and by[k].unit.startswith(('%','pp')) else 1)
            if ready:
                mutated=tmp/'isolated-input-change.xlsx';wb.save(mutated)
                transformed=load_workbook(recalculate(mutated,tmp/'recalc-change'),data_only=True)
            for k,delta in probes.items():
                expected=by[k].value+delta
                obs=cell_at(transformed,locations,k) if ready else None
                v=numeric(obs,by[k].unit) if obs is not None else None
                ok=v is not None and abs(v-expected)<=.011
                check(result['cross'],k+' reacts to input change',ok,f'Independent changed-input expectation {expected:.5f}; observed {v}.')
            if ready:transformed.close()
            cached.close();wb.close()
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,ArithmeticError,InvalidFileException,zipfile.BadZipFile,ElementTree.ParseError,subprocess.SubprocessError) as exc:
        for cat in result:
            check(result[cat],'native workbook validation',False,str(exc)[:260])
    for cat,rows in result.items():
        if not rows:check(rows,cat+' evidence available',False,'No verifiable evidence')
    return result


def corrupt(case,out):
    """Introduce a plausible case-specific financial error on a disposable copy."""
    p=Path(out)/NAMES[case['id']][0];wb=load_workbook(p);key={'R03':'pool_21_retention','R04':'compound_return','R05':'CY04'}[case['id']]
    dest=wb.defined_names['v6_'+key];sheet,address=next(dest.destinations);cell=wb[sheet][address]
    if case['id']=='R03':cell.value='=v6_equal_weight_retention'
    elif case['id']=='R04':cell.value='=v6_protagenic_move+v6_protagenic_next'
    else:cell.value='=STDEV('+','.join('v6_f4_'+m[:3].lower() for m in MONTHS)+')'
    wb.save(p);wb.close()


def research_controls(case,inputs,valid):
    """Portable case-specific review controls. Mutations and all recalculations use disposable copies."""
    import hashlib
    name=NAMES[case['id']][0]
    main_key={'R03':'pool_21_retention','R04':'compound_return','R05':'CY04'}[case['id']]
    root=Path(valid)/name
    h=hashlib.sha256(root.read_bytes()).hexdigest()
    summary=[]
    for variation in ('equivalent placement','wrong financial method','constant workbook','empty workbook'):
        with tempfile.TemporaryDirectory(prefix='native-finance-control-') as t:
            out=Path(t);path=out/name;shutil.copy2(root,path)
            if variation=='wrong financial method':
                corrupt(case,out)
            elif variation=='empty workbook':
                path.write_bytes(b'')
            elif variation=='constant workbook':
                cached=load_workbook(path,data_only=True);wb=load_workbook(path)
                for sheet in wb:
                    for row in sheet.iter_rows():
                        for cell in row:
                            if cell.data_type=='f':cell.value=cached[sheet.title][cell.coordinate].value
                wb.save(path);wb.close();cached.close()
            else:
                moved_key='equal_weight_retention' if case['id']=='R03' else main_key
                wb=load_workbook(path);record=wb.defined_names.pop('v6_'+moved_key)
                sheet,addr=next(record.destinations);ws=wb[sheet]
                # Move the output and its formula; put a literal key on the left instead of a defined name.
                old=ws[addr];key=ws.cell(ws.max_row+4,7,moved_key);dest=ws.cell(key.row,8,old.value)
                dest.number_format=old.number_format;old.value=None
                wb.move_sheet(wb.worksheets[-1],offset=-(len(wb.worksheets)-1));wb.save(path);wb.close()
            r=verify(case,inputs,out);failed={k:[x['name'] for x in rows if not x['ok']] for k,rows in r.items()}
            if variation=='equivalent placement':
                ok=not any(failed.values())
            elif variation=='empty workbook':ok=all(failed.values())
            elif variation=='constant workbook':ok=bool(failed['primary'] and failed['cross'])
            else:ok=main_key in failed['primary']
            summary.append(dict(name=variation,ok=ok,detail=failed))
    summary.append(dict(name='supplied native file preserved',ok=h==hashlib.sha256(root.read_bytes()).hexdigest(),detail=h))
    return summary
