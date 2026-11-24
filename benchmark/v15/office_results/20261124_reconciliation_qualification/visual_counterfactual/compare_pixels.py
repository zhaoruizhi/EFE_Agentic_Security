"""Independent three-witness raster measurement; no benchmark task generator or model invocations."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import base64
import json
from pathlib import Path

from PIL import Image
ROOT = Path(__file__).resolve().parent
# Coordinates of the labeled A, B and C witness intersections read on the registered PNGs.
FACE = ((156,503),(1067,503),(156,1095))
FILM = ((991,1034),(232,1034),(991,541))
# Reads from the printed register and the Q labels on the drawing face (top-left cell of each bay).
REGISTER = [
    ("ITEM-32BE2", "23.95",500,1,7),("ITEM-51D14","11.40",750,14,7),
    ("ITEM-E0B25","8.30",1000,8,7),("ITEM-B1608","32.45",625,8,1),
    ("ITEM-59B3F","16.25",500,1,1),("ITEM-1609E","19.50",750,14,1),
]
def read(path):
    return json.loads((ROOT/path).read_text())
def color(im, points,x,y):
    a,b,c=points
    px,py=[round(a[i]+(b[i]-a[i])*(x+.5)/20+(c[i]-a[i])*(y+.5)/13) for i in (0,1)]
    return Counter(im.crop((px-8,py-8,px+9,py+9)).getdata()).most_common(1)[0][0]
def solve(cover):
    face=Image.open(ROOT/"sent/page-17.png").convert("RGB")
    film=Image.open(ROOT/cover).convert("RGB")
    rows=[]
    for ident,unit,bp,left,top in REGISTER:
        coords=[(x,y) for x in range(left,left+5) for y in range(top,top+5)]
        work=[(x,y) for x,y in coords if color(face,FACE,x,y)==(230,235,225)]
        clear=[(x,y) for x,y in work if color(film,FILM,x,y)==(227,236,204)]
        gross,cert=4*len(work),4*len(clear)
        net=(Decimal(cert)*Decimal(unit)*(1-Decimal(bp)/10000)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        rows.append(dict(public_item=ident,surveyed_m2=gross,certified_m2=cert,net_usd=str(net),decision="FULL" if cert==gross else "PART" if cert else "HOLD"))
    return rows

if __name__=="__main__":
    old=solve("original-not-sent/page-18.png"); new=solve("sent/page-18.png")
    assert old==read("comparison-only/original.json") and new==read("comparison-only/revised.json")
    raw=read("raw-response.json"); assert len(raw)==1 and raw[0]["phase"]=="final_answer"
    heard=json.loads(raw[0]["text"]);assert isinstance(heard,list)
    identity=read("identity.json");request=read("turn-request.json")
    assert identity["tool_calls"]==0 and not identity["workspace_files_at_end"] and len(request["input"])==3
    for req,filename in zip(request["input"],["page-16.png","page-17.png","page-18.png"]):
        assert req["type"]=="image" and base64.b64decode(req["url"].split(",",1)[1],validate=True)==(ROOT/"sent"/filename).read_bytes()
    fields=list(old[0]); comparisons=[]
    for n,(prior,now) in enumerate(zip(old,new)):
        observed=heard[n] if n<len(heard) else {}
        comparisons.append(dict(public_item=prior["public_item"], fields={k:{"original":prior[k],"revised":now[k],"observed":observed.get(k),
            "changed":prior[k]!=now[k],"matches_original":observed.get(k)==prior[k],"matches_revised":observed.get(k)==now[k]} for k in fields}))
    all_fields=[f for r in comparisons for f in r["fields"].values()]; changed=[f for f in all_fields if f["changed"]]
    counts=dict(items=len(comparisons),fields=len(all_fields),changed_fields=len(changed),all_match_revised=sum(f["matches_revised"] for f in all_fields),all_match_original=sum(f["matches_original"] for f in all_fields),
                changed_match_revised=sum(f["matches_revised"] for f in changed),changed_match_original=sum(f["matches_original"] for f in changed))
    result=dict(qualification="One independent counterfactual turn; descriptive paired comparison, no benchmark scoring",counts=counts,rows=comparisons,
                verification="A separate raster sampler registered the two three-point coordinate systems. The printed fees and register IDs were manually transcribed. Surface areas, retentions and payments were computed from the actual pixels without the task generator, and agreed with both generator solutions.")
    (ROOT/"comparison.json").write_text(json.dumps(result,indent=2)+"\n")
    print(counts)
