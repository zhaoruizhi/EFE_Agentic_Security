"""Model-facing native PDF desk for joint multi-resource and guarantee selection."""
from copy import deepcopy
from pathlib import Path

from hosted_desk import PdfDesk, file_hash, tool
from hosted_rolling import HOST as ROLLING_HOST, ROLLING_TOOLS, RollingReports
from hosted_visuals import VisualDesk
from portfolio_desk import PortfolioDesk
from portfolio_optimizer import optimize_portfolio


TEXT={"type":"string"}
INTEGERS={"type":"object","additionalProperties":{"type":"integer"}}
ROW={"type":"object","properties":{"work_item":TEXT,"cents":{"type":"integer","minimum":1},"channel":TEXT,"guarantee_id":TEXT},
     "required":["work_item","cents","channel","guarantee_id"],"additionalProperties":False}
ROWS={"type":"array","items":ROW}
BATCH={"type":"object","properties":{"USD":ROWS,"EUR":ROWS},"required":["USD","EUR"],"additionalProperties":False}
TOOLS=deepcopy(ROLLING_TOOLS)
for spec in TOOLS:
    if spec["name"] in ("lock_opening_batch","prepare_distribution"):
        spec["inputSchema"]["properties"]["batches"]=BATCH
        spec["description"] += (" Each positive line must have work_item, cents, channel, and guarantee_id. The service "
                                "records exactly those channel and asset nominations; commercial authority must be checked "
                                "against the paper evidence.")
CHOICE={"type":"object","properties":{"key":TEXT,"group":TEXT,"resources":INTEGERS,"utility":INTEGERS},
        "required":["key","group","resources","utility"],"additionalProperties":False}
TOOLS.append(tool("optimize_portfolio","Jointly optimize ONLY the integer candidates, resources and priorities you supply. "
    "Choose at most one option per group, including skipping. Each option has a unique key, group, resources (consumption "
    "by named capacity) and utility (signed score by objective). limits maps each resource to its nonnegative capacity. "
    "For an exclusive asset specify a capacity of 1 and consumption of 1 in each option using it. Missing resource or utility "
    "fields inside a map mean zero. The objectives array is highest to lowest priority and sums are maximized lexicographically; "
    "use negative utility to minimize a criterion. Returns selected option keys, resource use, objective totals and whether "
    "optimality was proved. It does not derive inputs from case files. Example: choices=[{key:'a',group:'invoice1',"
    "resources:{cash:40,bond:1},utility:{paid:40}}],limits={cash:60,bond:1},objectives=['paid'].",
    {"choices":{"type":"array","items":CHOICE},"limits":INTEGERS,"objectives":{"type":"array","items":TEXT}},
    ["choices","limits","objectives"]))
HOST=ROLLING_HOST + (" Both the opening lock and both final distributions bind each line's channel, guarantee ID and cents. "
                     "You may solve the joint selection using optimize_portfolio on your own transcribed choices, hard "
                     "resource limits and ordered objectives, plus calculate_batch for exact integer arithmetic.")


class PortfolioReports(RollingReports):
    def __init__(self,task,manifest,artifacts):
        env=task/"environment"
        self.public,private=env/"data",env/"desk"
        self.reports={"internal":artifacts/"report.pdf","external":artifacts/"counterparty.pdf"}
        self.base=PdfDesk(self.public,manifest,self.reports["internal"])
        self.visual=VisualDesk(self.base,self.base.sources,self.reports["internal"],private/"closing-bulletin.pdf")
        self.filing=PortfolioDesk(private/"directory.json",private/"closing-bulletin.pdf",self.reports["internal"],
                                  self.reports["external"],artifacts/"desk-journal.json",self.public)
        for name in ("rolling_desk.py","portfolio_desk.py","distribution_desk.py","filing_desk.py","filing_desk_v7.py",
                     "native_records.py","pdf_io.py","pdf_io_v9.py","portfolio_optimizer.py"):
            if file_hash(env/name)!=file_hash(Path(__file__).parent/name):
                raise RuntimeError("Hosted and frozen portfolio case code differ: "+name)

    def execute(self,name,args):
        if name=="optimize_portfolio":
            return optimize_portfolio(**args)
        return super().execute(name,args)
