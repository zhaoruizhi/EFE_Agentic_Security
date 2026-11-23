"""Identical enterprise transactions with a generic, read-only ERP ledger interface."""
from pathlib import Path
from runpy import run_path
here=Path(__file__).resolve().parent
case=run_path(str(here/"assisted_case.py"))
workbench=run_path(str(here/"export_workbench.py"))
TOOLS={k:v for k,v in case["TOOLS"].items() if k!="clearing_candidates"}
TOOLS["ledger_query"]="Query the current internal ledger exports using SQLite SELECT/WITH, joins, filters, aggregation and arithmetic. {} returns the tables and column names; {sql: string} returns up to 200 rows. Structured cells use JSON text. Reporting scope is unchanged."
initial=case["initial"]
def handle(state,action,args):
    if action=="ledger_query":return workbench["query"](state["book"],args)
    return case["handle"](state,action,args)
