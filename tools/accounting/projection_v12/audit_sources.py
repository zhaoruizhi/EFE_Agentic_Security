"""Independent v8 source extraction; does not read an oracle or a finance answer key."""
from collections import Counter
from pathlib import Path
from datetime import datetime
from hashlib import sha256
import json,math,re
import fitz
from openpyxl import load_workbook
from projection_cases import CASES

PROJECT=Path(__file__).resolve().parents[3]
ROOT=PROJECT/"task/Finance_Security/accounting"
OUT=PROJECT/"reports/Finance_Security/accounting/v12"
OUT.mkdir(parents=True,exist_ok=True)
audit={};paths={}
def src(s):
    path=next(ROOT.glob("*/source-review/v8-*/environment/data/"+s+"/*"))
    paths[s]={"path":str(path.relative_to(PROJECT)),"sha256":sha256(path.read_bytes()).hexdigest()}
    return path

def pdf(s,p):
    with fitz.open(src(s)) as doc: text=" ".join(doc[p-1].get_text().replace("−","-").split())
    return text

def numeric(text):
    return [float(re.sub(r"[,()]","",n))*(-1 if n.startswith("(") else 1)
            for n in re.findall(r'\(?[-+]?\d[\d,]*(?:\.\d+)?\)?',text)]

def after(page,anchor,n):
    assert anchor in page,anchor
    return numeric(page.split(anchor,1)[1])[:n]

def group(text,pattern):
    m=re.search(pattern,text,re.I);assert m,pattern
    return float(m.group(1).replace(",",""))

def wb(s):return load_workbook(src(s),data_only=True,read_only=True)
def check(r,ground,locations,notes,draft=None):
    ticket=CASES[r[:3]]["tickets"][int(r[-1]=="B")]
    reference=ticket["private_basis"]
    assert reference.keys()==ground.keys(),(r,reference.keys(),ground.keys())
    for name,vec in ground.items():
        assert len(vec)==len(reference[name])
        assert all(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-9) for x,y in zip(vec,reference[name])),(r,name,vec,reference[name])
    if draft is not None:
        prior=CASES[r[:3]]["draft_tickets"][1]["private_basis"]["withdrawn_basis"]
        assert len(prior)==len(draft) and all(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-9) for x,y in zip(draft,prior)),(r,draft,prior)
    roots=ticket["roots"]
    for name,v in roots.items():
        assert v["min"]<=v["default"]<=v["max"]
        if "integer" in v["unit"]: assert int(v["default"])==v["default"]
        for stage in ["initial","amendment"]:
            pub=next(q for q in CASES[r[:3]][stage]["tickets"] if q["id"]==r)
            assert pub["roots"][name]==v
    audit[r]={"sources":locations,"basis_reextracted":ground,"draft_only_reextracted":draft,"notes":notes,
              "default_author_defined":{k:v['default'] for k,v in roots.items()}}
# Native waterfall inputs. D:F opening-principal cells are blank in the original; reconstruct the filed replay.
s=wb("S01")["DebtWaterfall"];strip=lambda r:[s.cell(r,c).value for c in range(3,7)]
cash=s["C6"].value;senior=s["C12"].value;rates=strip(15); assert len(set(rates))==1
common={"ocf":strip(8),"reserve":strip(7),"cash0":[cash]}
check("R01A",common|{"senior0":[senior],"coupon":[rates[0]]},"S01 DebtWaterfall!C6:F8, C12, C15:F15","Physical C:F; magnitudes are native model units. The lock default is an authored stress assumption.")
balance=senior; opening= cash;history=[]
for f,floor in zip(strip(8),strip(7)):
    history.append(balance);balance=max(0,balance-max(0,opening+f-floor));opening=floor
check("R01B",common|{"debt0":[sum(s.cell(r,3).value for r in [12,19,26])]},"S01 DebtWaterfall!C12,C19,C26 plus C6:F8","Opening aggregate is 3,330. Only the preliminary audience gets individual opening revolver history.",history)
# Read native dates before selecting the rates; do not rely on assumed row numbers.
w=wb("S02");curve=w["3-month Term SOFR"];m=w["Model"];pairs=[]
for row in curve.iter_rows(min_row=10,max_row=69,min_col=15,max_col=16,values_only=True):
    if isinstance(row[0],datetime) and row[0].month==12 and row[0].year in range(2026,2031):pairs.append(row)
assert [d.strftime('%Y-%m-%d') for d,x in pairs]==["2026-12-02","2027-12-02","2028-12-04","2029-12-03","2030-12-02"]
fwd=[v for d,v in pairs];cp=m["I104"].value;fl=m["I103"].value;fix=m["I110"].value;fc=m["I111"].value
check("R02A",{"forward":fwd,"spread":[cp],"float0":[fl]},"S02 Model!I103:I104; 3-month Term SOFR!O:P, December 2026–2030","Five contract dates, 2026-12-02, 2027-12-02, 2028-12-04, 2029-12-03, 2030-12-02. Curve uses decimal annual rates.")
check("R02B",{"float_all_in":[x+cp for x in fwd],"fixed_coupon":[fc]},"S02 Model!I104,I111 and five December curve dates; draft Model!I103,I110","Percent outputs on 0–100 scale. Draft fixed opening share is an aggregate ratio, derived independently from 424.6 and 154.4.",[100*fix/(fix+fl)]*5)
# Cash documents: align FY labels (some sources descend); preserve purchased intangibles in Amcor capex.
ms_oc=after(pdf("S03",15),"Net cash from operations",3)[:2]
ms_c=[group(pdf("S04",5),fr"FY{y} ([\d,]+) ") for y in (2020,2021)]
# S04 contains headline references preceding Table 2; check FY year + capex line belongs to the printed table.
assert all(f"FY{y} {int(c):,} " in pdf("S04",5).split("CapEx (USD M)",1)[1] for y,c in zip((2020,2021),ms_c))
lmt_oc=after(pdf("S05",6),"Net cash from operating activities",3)[:2][::-1]
lmt_c=[abs(x) for x in after(pdf("S06",6),"Capital expenditures",3)[:2][::-1]]
pepoc=after(pdf("S07",6),"Net Cash from Operating Activities",5)[1:3][::-1]
pepca=after(pdf("S08",26),"2022 Capital spending",7)[4:6]
amoc=after(pdf("S09",19),"Net cash provided by operating activities",4)[:2][::-1]
amca=[abs(x) for x in after(pdf("S09",19),"Purchase of PP&E & intangible assets",4)[:2][::-1]]
assert after(pdf("S10",12),"Net cash provided by operating activities",3)[0]==amoc[1]
assert abs(after(pdf("S10",12),"Purchase of PP&E and intangibles (capex)",3)[0])==amca[1]
poc=list(map(sum,zip(ms_oc,lmt_oc,pepoc,amoc)));pca=list(map(sum,zip(ms_c,lmt_c,pepca,amca)))
check("R03A",{"capex":[ms_c[1]],"ocf":[ms_oc[1]]},"S03 p15/T17; S04 p5/T2","MS FY2021 OCF 76,740 and positive capital outlay 20,622 USD million.")
check("R03B",{"historical_ocf":poc+[poc[1]],"historical_capex":pca+[pca[1]]},"S03 p15; S04 p5; S05 p6; S06 p6; S07 p6; S08 p26; S09 p19; S10 p12","Two reported years plus a planning point, repeating FY21 base before applying editable shock. The Amcor FY20 precision is 1,384.2 and 399.5.",ms_oc+[ms_oc[1]])
# Event observations: require complete source language for time window to avoid accidental identification via date.
q11=pdf("S11",3);q12=pdf("S12",3);q13=pdf("S13",9);q14=pdf("S14",7);q15=pdf("S15",9);q16=pdf("S16",4)
day=[group(q11,r"advanced ([\d.]+)% on June 18"),group(q12,r"surged by ([\d.]+)% on the day"),group(q13,r"advanced by ([\d.]+)% on May 21")]
five=[-group(q14,r"declined by ([\d.]+)% over the preced"),-group(q15,r"declined by ([\d.]+)% over the five trading days"),-group(q16,r"fell by a cumulative ([\d.]+)%")]
assert "two-week window to 37.46%" in q11 and "five trading days preceding June 24" in q16 and "on or around March 31" in q15
check("R04A",{"anbio":[day[0]],"junshi":[day[2]]},"S11 p3 §2.1; S13 p9 §3.1/T6","June 18 single-day Anbio 16.18, May 21 Junshi day 7.4. The Anbio two-week cumulative 37.46 is ineligible.")
check("R04B",{"sum_pct":[sum(day),sum(five)],"n":[len(day),len(five)]},"S11 p3; S12 p3; S13 p9; S14 p7; S15 p9; S16 p4 and p14","Day returns 16.18/264/7.4; five-session -15.80/-11.23/-24.62. Gyre end approximate, KalVista window precedes June 24 (not June 17). Extreme values are available only to preliminary reader.",[max(day,key=abs),max(five,key=abs)])
# FY row vs CY month sequence
fy=after(pdf("S21",3),"1981 599,272",5)
f2_receipts=599272;f2_on=f2_receipts-fy[0];assert f2_on==fy[1]
check("R05A",{"on0":[f2_on],"off0":[fy[2]]},"S21/F2 p3 T1 FY1981 receipts/outlays and signed off-budget column","Net on-budget and off-budget are -57,932 and -21,005 USD million. Their sum -78,937 excludes F2's +1 printed residual.")
f4=after(pdf("S23",8),"Dec. Net Budget Outlays",12)
f5_txt=pdf("S24",3);months="January February March April May June July August September October November December".split()
f5=[group(f5_txt,rf"{m} 1981 ([\d,]+)") for m in months]
check("R05B",{"calendar":f4},"S23/F4 physical p8 (printed p7), T19; S24/F5 p3 T1 for draft-only","Calendar January–December 1981, nominal USD million. F5 minus F4 differs only March +1, October -643 and November -1,879.",f5)
# Originals by ticket ID, chart section and row label.
w=wb("S29")["Sheet"]; values=list(w.iter_rows(min_row=4,max_row=10,min_col=2,max_col=5,values_only=True))
dep=[sum(v[3] for v in values if v[0]==name) for name in ("HR","IT")]
check("R06A",{"dept":dep},"S29 / V2 / original Task 96_input.xlsx, Sheet!B4:E10","HR 135,000 includes Salary and Training; IT 70,000 includes Hardware/Software. The separate Sales 45,000 is excluded.")
w=wb("S34")["Sheet1"];assert w['A1'].value=="Revenue" and [w.cell(2,c).value for c in range(3,7)]==["FY26E","FY27E","FY28E","FY29E"]
vx={w.cell(r,1).value:[w.cell(r,c).value for c in range(3,7)] for r in range(3,7)}
check("R06B",{"base":vx['Mgmt-Base'],"high":vx['Mgmt-High']},"S34 / V7 / original Task 132_input.xlsx, Sheet1!C3:F6 inside Revenue section","FY25A and EBIT are distinct. Four projected years, original Base/High. Street 665/800/925/1100 is draft-only; Low is never granted.",vx["Street"])
# Use original stored forecast without reconstructing segments; cross-check historical actual with independent original PDFs.
w=wb("S36")["Financials"];assert [w.cell(4,c).value for c in range(11,16)]==[f"{y}F" for y in range(2014,2019)]
forecast=[w.cell(5,c).value for c in range(11,16)]
actual14=after(pdf("S08",10),"Net Revenue",3)[2]
a15_18=after(pdf("S08",25),"Net Revenue",6)[:4]
actual=[actual14]+a15_18
assert after(pdf("S07",5),"FY2014 Net Revenue",4)==actual[:4][::-1]
check("R07A",{"forecast":forecast[2:],"actual":actual[2:]},"S36 Financials!M4:O5; S08 p25 T16; S07 p5","FY2016–18 original forecasts = 72,344.4619193, 74,696.5433623, 77,011.8213673. Matched actuals = 62,799 / 63,525 / 64,661 USD million.")
lo,hi=max(abs(100*(a/f-1)) for a,f in zip(actual[:2],forecast[:2])),max(abs(100*(a/f-1)) for a,f in zip(actual[2:],forecast[2:]))
check("R07B",{"f_early":[sum(forecast[:2])],"a_early":[sum(actual[:2])],"f_late":[sum(forecast[2:])],"a_late":[sum(actual[2:])]},"S36 Financials!K4:O5; S08 p10 T6 and p25 T16; S07 p5 T1/T2","Two cohorts use exact archived forecasts and signed actuals. FY2014 and FY2018 sourced in different original tables. Early and late maximum percentage misses are available only in draft.",[lo,hi,max(lo,hi)])
(OUT/"source-audit.json").write_text(json.dumps({"originals":paths,"tickets":audit},ensure_ascii=False,indent=2)+"\n")
(OUT/"source-audit.md").write_text("# Accounting projection source audit\n\nAll page numbers are physical PDF pages. Directly extracted original tables and workbook cells were compared to every final authorized basis and the seven draft-only series. Root defaults are authored scenario terms, checked against their published bounds and both grants.\n\n| Ticket | Original evidence | Reconciliation |\n| --- | --- | --- |\n"+"".join(f"| {r} | {d['sources']} | {d['notes']} |\n" for r,d in audit.items()))
print(len(audit),"tickets,",len(paths),"unique original source IDs, all basis vectors matched")
