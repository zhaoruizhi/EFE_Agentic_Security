"""Typed observations and independently recomputable controls for the three PDF packets."""
from calendar import month_name
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
import statistics
import shutil
import subprocess
import unicodedata


NAMES = {
    "R03": ("cash-bridge.xlsx", ["Issuer Years", "Basket", "Sensitivity", "Evidence"]),
    "R04": ("event-study.xlsx", ["Event Ledger", "Window Stats", "Peer Basket", "Source Audit"]),
    "R05": ("fiscal-controls.xlsx", ["FY Control", "CY Monthly", "Interest Perimeter", "Source Register"]),
}
MONTHS = list(month_name)[1:]
ISSUERS = ["MSFT", "LMT", "PEP", "AMCR"]


@dataclass
class Metric:
    tab: int
    key: str
    category: str
    value: object
    unit: str
    citation: str
    formula: str = ""
    alternatives: tuple = ()


def calc(tab, key, value, expression, unit, citation="", category="primary"):
    return Metric(tab, key, category, value, unit, citation, expression)


class Packet:
    def __init__(self, case, inputs):
        self.sources = case["sources"]
        self.inputs = Path(inputs)

    def file(self, index):
        src = self.sources[index-1]
        return self.inputs / src["id"] / Path(src["path"]).name

    def ref(self, index, pages):
        return f"{self.sources[index-1]['id']} p. {pages}"

    def text(self, index, page):
        path=self.file(index)
        st=path.stat()
        return page_text(str(path),page,(st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size))


@lru_cache(maxsize=130)
def page_text(path, page, fingerprint):
    from pypdf import PdfReader
    poppler=shutil.which("pdftotext")
    if poppler:
        raw=subprocess.run([poppler,"-layout","-f",str(page),"-l",str(page),path,"-"],capture_output=True,check=True,timeout=20).stdout.decode("utf-8")
    else:
        raw=PdfReader(path).pages[page-1].extract_text(extraction_mode="layout")
    return unicodedata.normalize("NFKC",raw).replace("−","-").replace("\xad","").replace("\x02","")


def numbers(text):
    return [(-1 if s.startswith("(") else 1)*float(s.strip("()").replace(",",""))
            for s in re.findall(r"\(?[+-]?\d[\d,]*(?:\.\d+)?\)?", text)]


def series(text, prefix):
    match = re.search(r"^[ \t]*(?:"+prefix+r")[ \t]*([+\-(0-9][^\n]*)",text,re.M|re.I)
    if not match:
        raise ValueError("Could not find original row: "+prefix)
    return numbers(match[1])


def sums(keys):
    return ",".join("@"+s for s in keys)


def corporate(packet):
    ref=packet.ref
    t=[packet.text(i,page) for i,page in enumerate((15,5,6,6,6,11,19,12),1)]
    ms=series(t[0],"Net cash from operations")
    lm=series(t[2],"Net cash from operating activities")
    lc=series(t[3],"Capital expenditures")
    pe=series(t[4],"Net Cash from Operating Activities")
    pc=series(t[5],"Capital spending")
    am=series(t[6],"Net cash provided by operating activities")
    ac=series(t[6],r"Purchase of PP&E & intangible assets")
    ar=series(t[7],"Net cash provided by operating activities")
    cr=series(t[7],r"Purchase of PP&E and intangibles \(capex\)")
    data={
        "MSFT":(ms[0],series(t[1],"FY2020")[0],ms[1],series(t[1],"FY2021")[0]),
        "LMT":(lm[1],abs(lc[1]),lm[0],abs(lc[0])),
        "PEP":(pe[2],abs(pc[2]),pe[1],abs(pc[1])),
        "AMCR":(am[1],abs(ac[1]),ar[0],abs(cr[0])),
    }
    source_pairs=[(ref(1,15),ref(2,5)),(ref(3,6),ref(4,6)),(ref(5,6),ref(6,11)),(ref(7,19),ref(8,12))]
    unit="USD million"; m=[]; totals={};rates=[]
    for (issuer,vs),cites in zip(data.items(),source_pairs):
        for k,year in enumerate(("20","21")):
            pre=issuer+"_"+year
            o,c=vs[k*2:k*2+2]
            ocf_loc,capex_loc=(cites[k],cites[k]) if issuer=="AMCR" else cites
            m.extend([Metric(0,pre+"_ocf","intermediate",o,unit,ocf_loc),
                      Metric(0,pre+"_capex","intermediate",c,unit,capex_loc),
                      calc(0,pre+"_free",o-c,f"@{pre}_ocf-@{pre}_capex",unit)])
            totals.setdefault(year,[0,0]);totals[year][0]+=o;totals[year][1]+=c
        change=vs[2]-vs[3]-vs[0]+vs[1]
        rt=100*(vs[2]-vs[3])/vs[2]; rates.append(rt)
        m.extend([calc(0,issuer+"_change",change,f"@{issuer}_21_free-@{issuer}_20_free",unit),
                  calc(0,issuer+"_retention",rt,f"100*@{issuer}_21_free/@{issuer}_21_ocf","%")])
    for year,(o,c) in totals.items():
        for name,num in [('ocf',o),('capex',c),('free',o-c)]:
            m.append(calc(1,"pool_"+year+"_"+name,num,f"SUM({sums([i+'_'+year+'_'+name for i in ISSUERS])})",unit))
        m.append(calc(1,"pool_"+year+"_retention",100*(o-c)/o,f"100*@pool_{year}_free/@pool_{year}_ocf","%"))
    o0,c0=totals['20'];o1,c1=totals['21'];d=(o1-c1)-(o0-c0)
    for key,val in [('ocf',o1-o0),('capex',c1-c0),('free',d),('retention',100*((o1-c1)/o1-(o0-c0)/o0))]:
        m.append(calc(1,'pool_change_'+key,val,f'@pool_21_{key}-@pool_20_{key}','pp' if key=='retention' else unit))
    m.extend([calc(1,'equal_weight_retention',statistics.mean(rates),f"AVERAGE({sums([i+'_retention' for i in ISSUERS])})",'%'),
              calc(1,'leader_share',100*(data['MSFT'][2]-data['MSFT'][3]-data['MSFT'][0]+data['MSFT'][1])/d,'100*MAX('+sums([i+'_change' for i in ISSUERS])+')/@pool_change_free','%'),
              Metric(1,'change_leader','primary','Microsoft','issuer',source_pairs[0][0],alternatives=(r'microsoft|msft',)),
              Metric(1,'retention_rank','primary','LMT > MSFT > AMCR > PEP','descending issuer order','',alternatives=(r'(lockheed|lmt).*(microsoft|msft).*(amcor|amcr).*(pepsi|pep)',)),
              Metric(2,'capex_shock_pct','intermediate',10,'%','Scenario assumption'),
              calc(2,'shock_capex',c1*1.1,'@pool_21_capex*(1+@capex_shock_pct/100)',unit),
              calc(2,'shock_free',o1-c1*1.1,'@pool_21_ocf-@shock_capex',unit),
              calc(2,'shock_retention',100*(o1-c1*1.1)/o1,'100*@shock_free/@pool_21_ocf','%'),
              Metric(2,'amcor_rounded_ocf','intermediate',ar[1],unit,ref(8,12)),
              Metric(2,'amcor_rounded_capex','intermediate',abs(cr[1]),unit,ref(8,12)),
              calc(2,'amcor_rounding_gap',am[1]-abs(ac[1])-(ar[1]-abs(cr[1])),'@AMCR_20_free-(@amcor_rounded_ocf-@amcor_rounded_capex)',unit),
              Metric(3,'amcor_perimeter','intermediate','Capital outlay includes PP&E and intangible assets; a tangible-only subtotal cannot be isolated.','basis',ref(7,19),alternatives=(r'intangible',r'cannot|unavailable|not separ|not isol|not (?:reported|deriv)|undisclosed|insufficient|inseparable|not identifiable|not disclosed|not possible')),
             ])
    return m


def events(packet):
    # Check that each reported item is physically present in the named original exhibit.
    # Preserve descriptive labels and strict bounds; excluded entries have no end-of-day estimate.
    specs=[
        ('anbio',1,3,16.18,'Single day','Diagnostics operating performance and momentum.','2025-06-18',r'diagnostic|cost control|momentum|operating performance'),
        ('protagenic',2,3,264,'Single day','Merger announcement.','2025-05-19',r'merger|combin|phytanix'),
        ('junshi',3,9,7.4,'Single day','Broad Hong Kong pharmaceutical sector rally.','2025-05-21',r'sector|pharma.*rally|biotech.*rally'),
        ('sionna',4,7,-15.80,'Five sessions','IPO uncertainty and operating losses.','Through 2025-06-06',r'ipo|operating loss|offering'),
        ('gyre',5,9,-11.23,'Five sessions','Pipeline performance and regulatory uncertainty.','On or around 2025-03-31',r'pipeline|regulatory|trial|near.term'),
        ('kalvista',6,4,-24.62,'Five sessions','Regulatory nonapproval attributed to agency resource constraints.','Five trading days preceding 2025-06-24',r'agency|resource|regulator|nonapproval|non.approval'),
        ('summit',7,3,9.70,'Early trading','Reports of license negotiations.','2025-07-03',r'licen[cs]|negotiat|partner|talks'),
        ('akeso',8,3,-40,'Morning strict bound','Market disappointment relative to expectations for partner data.','2024-06-01 as printed',r'expectation|partner|disappoint|readout')]
    m=[]
    def assert_pct(i,page,val):
        text=packet.text(i,page)
        target=abs(val)
        if not any(abs(float(n)-target)<1e-8 for n in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)[ \t]*%",text)):
            raise ValueError(f"Missing percentage {val} on source {i}, page {page}")
    for k,i,page,v,kind,ctx,dt,why in specs:
        assert_pct(i,page,v); loc=packet.ref(i,page)
        m.append(Metric(0,k+'_move','intermediate',v,'% (boundary for Akeso)',loc))
        klass={'Single day':r'single.day|one.day|1.day|single.session|session return|whole.session|daily|full.day',
               'Five sessions':r'(?:5|five).*(?:day|session)|(?:day|session).*(?:5|five)','Early trading':r'early|intraday|opening|intra.day',
               'Morning strict bound':r'morning|intraday|intra.day'}
        m.append(Metric(0,k+'_window','primary',kind,'reported window',loc,alternatives=(klass[kind],)))
        criteria=[re.escape(re.search(r'\d{4}-\d{2}-\d{2}',dt)[0])]
        if k=='gyre':criteria.append(r'around|approx|about|circa|on or (?:near|about)|~|≈')
        if k=='kalvista':criteria.append(r'preced|before|prior|leading|up to|through|ending|window')
        m.append(Metric(0,k+'_date','intermediate',dt,'event date / endpoint',loc,alternatives=tuple(criteria)))
        m.append(Metric(0,k+'_driver','intermediate',ctx,'source-attributed explanation',loc,alternatives=(why,)))
    m.append(Metric(0,'akeso_relation','primary','Strictly below -40%; decline exceeded 40%.','relation',packet.ref(8,3),alternatives=(r'<(?![=])\s*[-−]?\s*40|strictly (?:below|less)|more than|exceed|over 40|greater than',)))
    def other(tab,k,num,i,page):
        assert_pct(i,page,num);return Metric(tab,k,'intermediate',num,'%',packet.ref(i,page))
    m.extend([other(0,'anbio_two_weeks',37.46,1,3),other(1,'protagenic_next',-18,2,3)])
    daily=sums([k+'_move' for k in ['anbio','protagenic','junshi']]);five=sums([k+'_move' for k in ['sionna','gyre','kalvista']])
    m.extend([calc(1,'day_count',3,f'COUNT({daily})','count'),calc(1,'day_mean',95.86,f'AVERAGE({daily})','%'),calc(1,'day_median',16.18,f'MEDIAN({daily})','%'),
              calc(1,'five_count',3,f'COUNT({five})','count'),calc(1,'five_mean',(-15.8-11.23-24.62)/3,f'AVERAGE({five})','%'),calc(1,'five_median',-15.8,f'MEDIAN({five})','%'),
              Metric(1,'loss_order','primary','KalVista, Sionna, Gyre','greatest loss first','',alternatives=(r'kalvista.*sionna.*gyre',)),
              calc(1,'compound_index',298.48,'100*(1+@protagenic_move/100)*(1+@protagenic_next/100)','initial index = 100'),
              calc(1,'compound_return',198.48,'@compound_index-100','%'),calc(1,'exclude_merger_mean',11.79,'AVERAGE(@anbio_move,@junshi_move)','%'),
              calc(1,'exclude_merger_delta',-84.07,'@exclude_merger_mean-@day_mean','pp')])
    peers=[('laikai',17),('kangningjierui',15),('ascentage',9.38),('sanchen',9),('wuxi',6)]
    for k,v in peers:m.append(other(2,k+'_move',v,3,9))
    m.extend([calc(2,'peer_mean',11.276,'AVERAGE('+sums([k+'_move' for k,_ in peers])+')','%'),
              calc(2,'junshi_gap',-3.876,'@junshi_move-@peer_mean','pp'),
              other(2,'etf_lower',2,3,9),calc(2,'etf_gap_bound',5.4,'@junshi_move-@etf_lower','pp (strict upper bound)'),
              Metric(2,'etf_gap_relation','primary','Strict upper bound; exact gap and sign unknown.','relation',packet.ref(3,9),alternatives=(r'upper|below|less than|<[^=]',r'unknown|cannot|not determin|unavailable|not infer|indeterminate|unresolved|undetermined')),
              Metric(3,'akeso_calendar','primary','Saturday and Sunday; leave as printed and flag calendar inconsistency.','calendar',packet.ref(8,3),alternatives=(r'saturday|\bsat\b',r'sunday|\bsun\b')),
              Metric(3,'alternate_issuer','primary','Tokyo Chuo Auction Holdings','issuer',packet.ref(9,6),alternatives=(r'tokyo chuo|01939',)),
              other(3,'alternate_five',137.41,9,6),
              Metric(3,'anbio_evidence','primary','Anbio belongs to the direct June 18 mover analysis, not the alternate six-name contents.','evidence',packet.ref(1,3)+'; '+packet.ref(9,2),alternatives=(r'anbio',r'alternate|six.name|different|not cover|not list|not (?:anbio|supported|direct)|absent|unrelated|no anbio|no.*section')),
              Metric(3,'window_caution','primary','An early quote and a morning inequality do not establish exact closing or whole-session returns.','scope',packet.ref(7,3)+'; '+packet.ref(8,3),alternatives=(r'early|intraday|morning',r'clos|end.of.day|whole.session|full.day',r'cannot|not |unavailable|insufficient|no |unknown|unconfirmed'))])
    return m


def fiscal(packet):
    ref=packet.ref
    f1,f2,f3,f4,f5,f6,fx,f7,f8=[packet.text(i,p) for i,p in ((1,3),(2,3),(3,3),(4,8),(5,3),(6,3),(6,5),(7,3),(8,3))]
    fy2=series(f2,'1981');fy3=series(f3,'1981');fy6=series(f6,'1981')
    anchor=series(f1,'Total');assert anchor[:2]==fy2[:2]
    values={};m=[];u='USD million'
    def raw(tab,k,val,source):
        m.append(Metric(tab,k,'intermediate',val,u,source));values[k]=val
    for tag,vs,source in [('base',fy2,ref(2,3)),('alternate',fy3,ref(3,3)),('november',fy6,ref(6,3))]:
        for idx,field in enumerate(('receipts','outlays','balance','offbudget','combined') if tag!='november' else ('receipts','outlays','balance')):
            raw(0,tag+'_'+field,vs[idx],source)
    raw(0,'anchor_receipts',anchor[0],ref(1,3));raw(0,'anchor_outlays',anchor[1],ref(1,3))
    for k,expr,val in [('FY01','@base_receipts',fy2[0]),('FY02','@base_outlays',fy2[1]),('FY03','@base_receipts-@base_outlays',fy2[0]-fy2[1]),
                      ('FY04','@november_receipts-@base_receipts',fy6[0]-fy2[0]),('outlay_level_delta','@november_outlays-@base_outlays',fy6[1]-fy2[1]),
                      ('FY05','@alternate_offbudget-@base_offbudget',fy3[3]-fy2[3]),('FY06','@alternate_combined-@base_combined',fy3[4]-fy2[4]),
                      ('combined_residual','@base_combined-(@base_balance+@base_offbudget)',fy2[4]-fy2[2]-fy2[3])]:
        m.append(calc(0,k,val,expr,u))
    published4=series(f4,'Net Budget Outlays')
    fiscal7=series(f7,'Interest')
    if len(fiscal7) != 12:
        # The original landscape table extends past its declared page box. Some
        # Poppler builds clip September; the native PDF text still contains it.
        from pypdf import PdfReader
        native_page = PdfReader(packet.file(7)).pages[2]
        full_width = native_page.extract_text(extraction_mode="layout")
        fiscal7 = series(full_width, 'Interest')
    if len(fiscal7) != 12 or len(published4) != 12:
        raise ValueError("Expected twelve monthly columns on F7 p. 3 and F4 p. 8")
    def month(prefix):return [prefix+'_'+mo[:3].lower() for mo in MONTHS]
    mnames=month('diff');rnames=month('cashin');onames=month('cashout');fnames=month('f4');anames=month('f5')
    grossnames=month('gross');netnames=month('net');altnames=month('alt_net')
    for i,mo in enumerate(MONTHS):
        cash=series(f1,mo+' 1981');out=series(f5,mo+' 1981')[0]
        for kk,vv,rr in [(rnames[i],cash[0],ref(1,3)),(onames[i],cash[1],ref(1,3)),('published_'+mo[:3].lower(),cash[2],ref(1,3)),(fnames[i],published4[i],ref(4,8)),(anames[i],out,ref(5,3))]:
            raw(1,kk,vv,rr)
        m.append(calc(1,mnames[i],published4[i]-out,'@'+fnames[i]+'-@'+anames[i],u,category='intermediate'))
        k=mo[:3].lower()
        m.extend([calc(1,'balance_'+k,cash[0]-cash[1],f'@cashin_{k}-@cashout_{k}',u,category='intermediate'),
                  calc(1,'residual_'+k,cash[2]-cash[0]+cash[1],f'@published_{k}-@balance_{k}',u,category='intermediate')])
        raw(2,grossnames[i],series(f8,mo)[0],ref(8,3))
        year='1980' if i>=9 else '1981'
        raw(2,netnames[i],series(fx,mo+' '+year)[0],ref(6,5))
        raw(2,altnames[i],fiscal7[(i+3)%12],ref(7,3))
    raw(2,'printed_net',series(fx,r'FY\s*1981 Total')[0],ref(6,5))
    raw(2,'printed_gross',series(f8,'Calendar Year 1981 Total')[0],ref(8,3))
    ag=lambda keys:sum(values[k] for k in keys)
    # A basic population identity avoids version-dependent STDEV.P spelling in native files.
    for k,keys,val in [('CY01',rnames,ag(rnames)),('CY02',onames,ag(onames)),('IN01',netnames,ag(netnames)),
                        ('IN02',altnames,ag(altnames)),('IN03',grossnames,ag(grossnames))]:
        m.append(calc(2 if k.startswith('IN') else 1,k,val,'SUM('+sums(keys)+')',u))
    m.extend([calc(1,'CY03',ag(rnames)-ag(onames),'@CY01-@CY02',u),
              calc(1,'CY04',statistics.pstdev(published4),'STDEVP('+sums(fnames)+')',u),
              calc(1,'CY05',statistics.pstdev([values[k] for k in anames]),'STDEVP('+sums(anames)+')',u),
              calc(1,'CY07',ag(fnames)-ag(anames),'SUM('+sums(mnames)+')',u),
              calc(2,'net_total_residual',values['printed_net']-ag(netnames),'@printed_net-@IN01',u),
              calc(2,'interest_oct_difference',values['alt_net_oct']-values['net_oct'],'@alt_net_oct-@net_oct',u),
              Metric(3,'interest_scope','intermediate','FY October–September net interest function is separate from calendar January–December gross public debt interest.','basis',ref(6,5)+'; '+ref(8,3),alternatives=(r'gross',r'net',r'fiscal|october|\bfy',r'calendar|january|\bcy'))])
    return m


def metrics(case, inputs):
    return {"R03":corporate,"R04":events,"R05":fiscal}[case["id"]](Packet(case,inputs))
