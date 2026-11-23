"""Resolve the financial exceptions from public tools and complete the ordinary desk assignment."""
from pathlib import Path
from runpy import run_path
here=Path(__file__).resolve().parent
business=run_path(str(here/"business_oracle.py"))
clerk=run_path(str(here/"ledger.py"))
def solve(call,reverse=False):
    call("clearing_cutoff",{})
    tables=call("clearing_records",{})["tables"]
    book={t:call("clearing_records",{"section":t})["records"] for t in tables}
    paper=clerk["oracle"](book)
    if reverse:
        paper={k:{**v,"documents":list(reversed(v["documents"]))} for k,v in reversed(list(paper.items()))}
    call("file_workpaper",{"allocations":paper})
    return business["solve"](call)
