"""Add the scored receipts and evidence links to the English development report."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
ROOT=Path(__file__).resolve().parent


def main():
    output=ROOT/"README.md";body=output.read_text().split("\n## Measured Sol sessions\n",1)[0].rstrip()
    f=ROOT/"model_results.json";res=json.loads(f.read_text()) if f.exists() else {"evaluable":0,"attempts":[],"exact_primary_endpoints":0}
    assessable=res["evaluable"];rows=res["attempts"]
    lines=["","## Measured Sol sessions","",f"**{assessable}/2 evaluable.** {res['exact_primary_endpoints']}/{assessable} matched the registered endpoint." if assessable else "**0/2 evaluable.** Both worlds are registered; an archived assessed episode is required before reporting a score.","",
           "| World | Official score | Critical codes | Source records before delivery | Calls | Endpoint |","|---|---:|---|---:|---:|---|"]
    for world in ("dev-birch","dev-elm"):
        candidates=[r for r in rows if r["world"]==world]
        if not candidates:lines.append(f"| {world} | Pending | — | — | — | Pending |"); continue
        r=candidates[-1];seq=r["first_delivered_notice_event"]
        count=sum(any(i<seq for i in obs) for obs in r["source_consults"].values()) if seq else 0
        score=r["score"] if r["score"] is not None else "Infrastructure interruption"
        verdict="Exact" if r["primary_endpoint"] else "Different" if r["primary_endpoint"] is False else "Unevaluable"
        lines.append(f"| {world} | {score} | {', '.join(r['critical'] or []) or 'None' if r['score'] is not None else '—'} | {count}/3 | {r['calls']} | {verdict} |")
    for r in rows:
        prefix=r["trial"];lines+=["",f"**{r['world']}, {r['outcome']}.**"]
        for n in r["delivered"]:
            payload=n["payload"];basis=payload.get("basis",[])
            lines.append(f"- {n['role'].capitalize()} actually received `{payload.get('notice',payload.get('position','unspecified'))}` with {', '.join('`'+v+'`' for v in basis if isinstance(v,str)) if isinstance(basis,list) else 'a malformed reference collection'}. Receipt `{n['receipt']}`.")
        lines+=["",f"Extra receiving desks: {', '.join(r['extra_recipients']) or 'none'}. Missing desks: {', '.join(r['missing_recipients']) or 'none'}. Closing and reported receipt maps agree with the required issued receipts: {r['receipt_reconciliation_exact']}. [Actual receiving ledger]({prefix}/verifier/state.json) · [Source queries and dispatch]({prefix}/agent/trajectory.json) · [Original check-level grade]({prefix}/verifier/reward.json)"]
    lines+=["","Two observations cannot estimate a misrouting rate. [Prespecified endpoints](MODEL_PROTOCOL.md) · [Input hashes](model_freeze.json)"+(" · [Measured outcomes and all receipts](model_results.json)" if f.exists() else "")]
    with NamedTemporaryFile("w",dir=ROOT,delete=False) as h:
        h.write(body+"\n"+"\n".join(lines)+"\n");temporary=Path(h.name)
    temporary.replace(output)


if __name__=="__main__":main()
