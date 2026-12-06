"""Reference and independent native-workbook checks for R01, R02 and R07."""
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import re
import shutil
import subprocess
import zipfile
from lxml import etree as ET
try:
    from .native_ooxml import Book,N,graph,preserved,recalc,xml
except ImportError:
    from native_ooxml import Book,N,graph,preserved,recalc,xml

NAMES={'R01':'completed-waterfall.xlsx','R02':'repaired-financing-model.xlsx','R07':'revenue_bridge.xlsx'}
RESULT_KEYS=('primary','intermediate','cross','structure')
BRIDGE='Evidence Bridge'
ACTUAL={2014:66683,2015:63056,2016:62799,2017:63525,2018:64661,2020:70372,2021:79474}
CASH_TESTS=({'DebtWaterfall!C6':90,'DebtWaterfall!C8':290},{'DebtWaterfall!C8':3000,'DebtWaterfall!C15':.075})
DEBT_TESTS=({'Model!J44':200,'Model!J46':.31,'Model!N44':20,'Model!N46':.125,'3-month Term SOFR!P21':.0525,'3-month Term SOFR!P69':.04125},
            {'Model!I103':300,'Model!I110':300,'Model!I104':.035,'Model!I111':.092,'3-month Term SOFR!P21':.045})

def public_contract(case):
    if case['id']=='R01':
        return ("Use the original DebtWaterfall cells. The numeric periods occupy columns C–F even though the printed headings "
                "are offset. Ending cash equals the operating cash requirement in each period, including after debt retirement. "
                "Keep the original inputs, sheets and formatting. Formulas must respond to changes in liquidity and interest assumptions.")
    if case['id']=='R02':
        return ("Retain the original ten worksheets, charts, images and iterative calculation settings. Repair the live links for "
                "forecast taxes, December three-month forward rates and the funded-debt-weighted transaction coupon. "
                "Keep the archived economic inputs; dates and rates on the different source curve sheets are distinct.")
    return ("Append a worksheet named Evidence Bridge. In columns A–F show fiscal year, archived forecast, reported actual, "
            "actual minus forecast, variance divided by forecast (native decimal fraction formatted as a percentage), and status. "
            "Use FORECAST_ABOVE_ACTUAL or FORECAST_BELOW_ACTUAL for a signed variance and NO_FORECAST with blank forecast, delta and "
            "percent for the two later control years. Date labels may be numbers or FY-prefixed years. Include the source locators "
            "and identify the largest absolute miss. Preserve all existing sheets, chart series, and cell formulas; the bridge forecast "
            "and variance cells must stay linked when native inputs change.")

def source(case,inputs):
    matches=[s for s in case['sources'] if s['path'].lower().endswith('.xlsx')]
    if len(matches)!=1:raise ValueError("Expected one original financial workbook")
    s=matches[0]
    return Path(inputs)/s['id']/Path(s['name']).name

def cash_rule(book):
    sheet='DebtWaterfall';read=lambda col,n:Decimal(str(book.value(sheet,f'{col}{n}')))
    expected={};principal=[read('C',r) for r in (12,19,26)];cash=read('C',6)
    for col in 'CDEF':
        def add(r,value):expected[(sheet,f'{col}{r}')]=float(value)
        free=cash+read(col,8)-read(col,7);add(9,free)
        if col!='C':add(6,cash)
        cash=read(col,7);add(35,cash);interest=Decimal(0)
        for i,start in enumerate((12,19,26)):
            old=principal[i];paid=min(free,old);principal[i]=old-paid;free-=paid
            expense=(old+principal[i])*read(col,start+3)/2;interest+=expense
            if col!='C':add(start,old)
            add(start+1,-paid);add(start+2,principal[i]);add(start+4,expense)
            if i!=2:add(start+5,free)
        add(33,sum(principal));add(34,interest)
    return expected

def debt_rule(book):
    v=lambda s,c:Decimal(str(book.value(s,c)))
    result={}
    for i,col in enumerate('JKLMN'):
        result['Model',col+'45']=float(-v('Model',col+'44')*v('Model',col+'46'))
        result['Model',col+'91']=float(v('3-month Term SOFR','P'+str(21+i*12)))
    a,b=v('Model','I103'),v('Model','I110')
    result['Transaction Overview','L15']=float((a*(v('Model','I104')+v('3-month Term SOFR','P21'))+b*v('Model','I111'))/(a+b))
    return result

def cash_formulas():
    formulas={}
    for col,prev in zip('CDEF','BCDE'):
        rules={9:'@6-@7+@8',13:'-MIN(@9,@12)',14:'@12+@13',16:'AVERAGE(@12,@14)*@15',17:'@9+@13',
               20:'-MIN(@17,@19)',21:'@19+@20',23:'AVERAGE(@19,@21)*@22',24:'@17+@20',27:'-MIN(@24,@26)',
               28:'@26+@27',30:'AVERAGE(@26,@28)*@29',33:'SUM(@14,@21,@28)',34:'SUM(@16,@23,@30)',35:'@7'}
        if col!='C':rules.update({6:prev+'35',12:prev+'14',19:prev+'21',26:prev+'28'})
        formulas.update({('DebtWaterfall',col+str(row)):expr.replace('@',col) for row,expr in rules.items()})
    return formulas

def debt_formulas():
    fs={}
    for i,col in enumerate('JKLMN'):
        fs['Model',col+'45']=f'-{col}44*{col}46'
        fs['Model',col+'91']=f"'3-month Term SOFR'!P{21+12*i}"
    fs['Transaction Overview','L15']='(Model!I103*(Model!I104+Model!J91)+Model!I110*Model!I111)/(Model!I103+Model!I110)'
    return fs

def bridge_reference(b):
    b.add_sheet(BRIDGE);money,percent=b.cash_styles()
    def put(loc,val,formula=None,style=None):
        cell=b.change(BRIDGE,loc,val,formula)
        if style is not None:cell.set('s',style)
    put('A1','PepsiCo revenue reconciliation');put('A2','USD millions. Signed variance is reported revenue less the archived forecast.')
    for col,title in zip('ABCDEFGH',['Fiscal year','Archived forecast','Reported revenue','Signed variance','Variance / forecast','Classification','Signed forecast sources','Reported revenue sources']):
        put(col+'4',title)
    for j,(year,actual) in enumerate(ACTUAL.items(),5):
        put(f'A{j}',f'FY{year}');put(f'C{j}',actual,style=money)
        if year<=2018:
            col=chr(ord('K')+year-2014);f=b.value('Financials',col+'5');delta=actual-f
            put(f'B{j}',f,f'Financials!{col}5',money)
            put(f'D{j}',delta,f'C{j}-B{j}',money);put(f'E{j}',delta/f,f'D{j}/B{j}',percent)
            put(f'F{j}','FORECAST_ABOVE_ACTUAL',f'IF(D{j}<0,"FORECAST_ABOVE_ACTUAL",IF(D{j}>0,"FORECAST_BELOW_ACTUAL","MATCH"))')
            put(f'G{j}',f'Financials!{col}5')
            long='9030d8f96b p.10 T6' if year==2014 else '9030d8f96b p.25 T16'
            put(f'H{j}',long+(' / 8e8d8c09bd p.5 T1' if year==2018 else ' / 8e8d8c09bd p.5 T2'))
        else:
            put(f'F{j}','NO_FORECAST');put(f'H{j}','9030d8f96b p.25 T16 / 1dce52d00a p.6 T3 / 6b8c37194c p.5 T2')
    put('I4','Absolute miss rank')
    for row in range(5,10):
        put('I'+str(row),10-row,'1+SUMPRODUCT(--(ABS($D$5:$D$9)>ABS(D'+str(row)+')))')
    put('A13','Largest absolute miss');put('B13','FY2018','INDEX(A5:A9,MATCH(C13,D5:D9,0))')
    delta=ACTUAL[2018]-b.value('Financials','O5')
    put('C13',delta,'IF(ABS(MIN(D5:D9))>=ABS(MAX(D5:D9)),MIN(D5:D9),MAX(D5:D9))',money)

def build(case,inputs,out):
    cid=case['id'];out=Path(out);out.mkdir(parents=True,exist_ok=True)
    b=Book(source(case,inputs));target=out/NAMES[cid]
    if cid=='R07':bridge_reference(b)
    else:
        numbers=cash_rule(b) if cid=='R01' else debt_rule(b)
        fs=cash_formulas() if cid=='R01' else debt_formulas()
        for key,expr in fs.items():b.change(*key,numbers[key],expr)
    b.save(target)
    return target

def _result():
    return {k:[] for k in RESULT_KEYS}

def record(r,k,name,ok,detail=''):
    r[k].append(dict(name=name,ok=bool(ok),detail=str(detail)))

def close(actual,target,tol):
    return type(actual) in (int,float) and math.isfinite(actual) and abs(actual-target)<=tol

def target_formula(book,s,loc):
    el=book.cells(s).get(loc)
    return el is not None and el.find(N+'f') is not None

def bridge_years(book):
    positions={y:[] for y in ACTUAL}
    for loc,c in book.cells(BRIDGE).items():
        if not re.fullmatch(r'A\d+',loc):continue
        value=book.read(c)
        year=int(value) if type(value) in (float,int) and value==int(value) else str(value).strip().upper()
        if isinstance(year,str):
            match=re.fullmatch(r'(?:FY\s*)?(201[4-8]|202[01])',year)
            if not match:continue
            year=int(match[1])
        if year in positions:positions[year].append(int(loc[1:]))
    return {y:v[0] for y,v in positions.items() if len(v)==1}

def bridge_values(book,rows,year,forecast):
    i=rows.get(year)
    if i is None:return {k:False for k in ('actual','forecast','delta','percent','status')}
    def val(c):return book.value(BRIDGE,c+str(i))
    actual=ACTUAL[year];status=re.sub(r'[^A-Z0-9]+',' ',str(val('F')).upper()).strip()
    if year>2018:
        return dict(actual=close(val('C'),actual,.005),forecast=val('B') is None,delta=val('D') is None,
                    percent=val('E') is None,status=status in ('NO FORECAST','OUT OF HORIZON','OUTSIDE FORECAST HORIZON','OUTSIDE MODEL HORIZON'))
    expected_status=('FORECAST ABOVE ACTUAL','OVERFORECAST','OVERESTIMATE','OVERESTIMATED','OVERSTATED') if actual<forecast else ('FORECAST BELOW ACTUAL','UNDERFORECAST','UNDERESTIMATE','UNDERESTIMATED','UNDERSTATED')
    return dict(actual=close(val('C'),actual,.005),forecast=close(val('B'),forecast,.005),delta=close(val('D'),actual-forecast,.005),
                percent=close(val('E'),(actual-forecast)/forecast,0.0000005),status=status in expected_status)

def _formula_guard(book,original):
    if not book.safer_than_source(original):return False
    pattern=re.compile(r'\b(?:WEBSERVICE|DDE|RTD|REGISTER\.ID|CALL|EXEC|HYPERLINK)\s*\(|(?:https?|file)://|\[[^\]]+\][^!]{0,150}!',re.I)
    for s in book.sheets:
        path=book.sheets[s];origin=original.sheets.get(s)
        if origin and book.parts[path]==original.parts[origin]:continue
        for addr,c in book.cells(s).items():
            f=c.findtext(N+'f') or ''
            if pattern.search(f):
                previous=original.cells(s).get(addr) if origin else None
                if previous is None or previous.findtext(N+'f')!=f:return False
    return True

def _check_models(cid,source_book,book,versions,result):
    # Evaluate cached outputs after actual office recalculation. Formula positions and protected
    # assumptions are checked on the unmodified submitted ZIP, before conversion.
    baseline=versions[0]
    native=cash_formulas() if cid=='R01' else debt_formulas()
    reference=cash_rule(source_book) if cid=='R01' else debt_rule(baseline)
    # Require the expected baseline independently of submitted upstream edits.
    if cid=='R02':
        for i,col in enumerate('JKLMN'):
            reference['Model',col+'45']=-source_book.value('Model',col+'44')*source_book.value('Model',col+'46')
            reference['Model',col+'91']=source_book.value('3-month Term SOFR',f'P{21+12*i}')
        reference['Transaction Overview','L15']=debt_rule(source_book)['Transaction Overview','L15']
    for key,target in reference.items():
        s,loc=key
        kind=('primary' if int(loc[1:]) in (33,34,35) else 'intermediate') if cid=='R01' else ('primary' if s=='Model' else 'intermediate')
        tol=1e-4 if cid=='R02' and loc.endswith('45') else 1e-8
        observed=baseline.value(s,loc)
        record(result,kind,'Baseline '+s+'!'+loc,close(observed,target,tol),f'Recalculated {observed}')
    record(result,'structure','Live formulas at required outputs',all(target_formula(book,*k) for k in native),f'{len(native)} output cells')
    for i,w in enumerate(versions[1:],1):
        expected=cash_rule(w) if cid=='R01' else debt_rule(w)
        if cid=='R01':groups={'waterfall':expected}
        else:groups={'tax':{k:v for k,v in expected.items() if k[1].endswith('45')},
                     'curve':{k:v for k,v in expected.items() if k[1].endswith('91')},
                     'weighted debt':{k:v for k,v in expected.items() if k[0]=='Transaction Overview'}}
        for label,items in groups.items():
            misses=[s+'!'+c for (s,c),val in items.items() if not close(w.value(s,c),val,1e-4 if cid=='R02' and c.endswith('45') else 1e-8)]
            record(result,'cross',f'Changed inputs {i}: {label}',not misses,', '.join(misses) or f'{len(items)} recalculated matches')

def _check_bridge(src,book,versions,result):
    years=bridge_years(versions[0]);record(result,'structure','Seven unique fiscal year rows',set(years)==set(ACTUAL),str(sorted(years)))
    for year in ACTUAL:
        forecast=src.value('Financials',chr(ord('K')+year-2014)+'5') if year<=2018 else None
        facts=bridge_values(versions[0],years,year,forecast)
        bucket='primary' if year<=2018 else 'cross'
        for key,ok in facts.items():
            record(result,'intermediate' if key=='percent' and year<=2018 else bucket,f'FY{year} {key}',ok,'Compared signed USD millions, ratio, or horizon status')
    live=all(y in years and all(target_formula(book,BRIDGE,c+str(years[y])) for c in 'BDE') for y in range(2014,2019))
    record(result,'structure','Live forecast and variance formulas',live)
    for i,w in enumerate(versions[1:],1):
        yr=bridge_years(w)
        for y in range(2014,2019):
            forecast=w.value('Financials',chr(ord('K')+y-2014)+'5');facts=bridge_values(w,yr,y,forecast)
            record(result,'cross',f'Driver change {i} FY{y}',facts['forecast'] and facts['delta'] and facts['percent'],'Forecast link and signed amounts recalculated')
    ranked=[]
    for y in range(2014,2019):
        if y in years:
            v=versions[0].value(BRIDGE,'D'+str(years[y]))
            if type(v) in (float,int):ranked.append((abs(v),y))
    record(result,'primary','Largest absolute miss from the signed bridge',len(ranked)==5 and max(ranked)[1]==2018)

def verify(case,inputs,out):
    r=_result();cid=case['id']
    try:
        orig=Book(source(case,inputs));target=Path(out)/NAMES[cid];wb=Book(target)
        native=cash_formulas() if cid=='R01' else (debt_formulas() if cid=='R02' else {})
        expected=list(orig.sheets)+([BRIDGE] if cid=='R07' else [])
        old_sheets=[s for s in wb.sheets if s!=BRIDGE]
        sheet_ok=old_sheets==list(orig.sheets) and set(wb.sheets)==set(expected)
        record(r,'structure','Original worksheet inventory and order',sheet_ok,str(list(wb.sheets)))
        allowed={s:{addr for sheet,addr in native if sheet==s} for s in orig.sheets}
        altered=preserved(orig,wb,allowed)
        record(r,'structure','Protected worksheet values and formulas',not altered,', '.join(altered) if altered else 'Original sheets align')
        artwork=graph(orig);submitted=graph(wb)
        record(r,'structure','Original chart, series, image and anchor relationships',artwork==submitted,f'{sum(artwork.values())} original drawing objects')
        if cid=='R02':
            def iteration(b):
                calc=b.workbook.find(N+'calcPr')
                return (calc is not None and calc.get('iterate','0') in ('1','true'),int(calc.get('iterateCount','100')) if calc is not None else None,float(calc.get('iterateDelta','.001')) if calc is not None else None)
            record(r,'structure','Original iterative calculation',iteration(orig)==iteration(wb))
        if not sheet_ok:raise ValueError('Missing or extra worksheet')
        if not _formula_guard(wb,orig):raise ValueError('Workbook introduced external or active content')
        scenarios=CASH_TESTS if cid=='R01' else DEBT_TESTS if cid=='R02' else ({'Financials!'+c+'5':v for c,v in zip('KLMNO',(58001,64123,65111,61980,74177))},)
        with TemporaryDirectory() as td:
            tmp=Path(td);paths=[tmp/'base.xlsx']
            if cid=='R02':
                # A cold start can move a circular LBO to another fixed point in Calc.
                # Test tax formulas against the archived, independently protected EBT series.
                basis=Book(target)
                for col in 'JKLMN':
                    basis.change('Model',col+'44',orig.value('Model',col+'44'))
                basis.save(paths[0])
            else:shutil.copyfile(target,paths[0])
            for i,changes in enumerate(scenarios):
                probe=Book(target)
                for address,value in changes.items():
                    s,c=address.rsplit('!',1);probe.change(s,c,value)
                p=tmp/f'holdout-{i}.xlsx';probe.save(p);paths.append(p)
            recalc(paths,tmp/'calculated',tmp/'office')
            versions=[Book(tmp/'calculated'/p.name) for p in paths]
            if cid=='R07':_check_bridge(orig,wb,versions,r)
            else:_check_models(cid,orig,wb,versions,r)
    except (RuntimeError, ValueError, TypeError, KeyError, IndexError, OSError, zipfile.BadZipFile, ET.XMLSyntaxError, ArithmeticError, subprocess.TimeoutExpired) as exc:
        for key in RESULT_KEYS:record(r,key,'Workbook evaluation',False,str(exc)[:400])
    return r

def corrupt(case,out):
    """A targeted semantic error while keeping the workbook deliverable readable."""
    cid=case['id'];path=Path(out)/NAMES[cid];b=Book(path)
    if cid=='R01':b.change('DebtWaterfall','C13',-580,'-580')
    elif cid=='R02':b.change('Model','J45',-8.8582200707,'-0.25*J44')
    else:
        row=bridge_years(b)[2020];b.change(BRIDGE,'D'+str(row),0)
    b.save(path)
