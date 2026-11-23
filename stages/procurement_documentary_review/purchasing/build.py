"""Stage a documentary counterpart of the frozen 20-lot structured operating file."""
from pathlib import Path
from shutil import copytree, ignore_patterns


HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
COMPARATOR = TOP / "procurement_observed_closes/case/AS-001"


def stage(destination):
    path = Path(destination)
    if path.exists():
        raise FileExistsError(path)
    copytree(COMPARATOR, path, ignore=ignore_patterns("__pycache__", "*.pyc", ".*"))
    service = path / "environment/case.py"
    with service.open("a") as f:
        f.write("\n" + (HERE / "exhibits.py").read_text())
    clerk = path / "solution/oracle.py"
    text=clerk.read_text()
    signature='def solve(call,reverse=False,policy="normal"):'
    if text.count(signature)!=1:
        raise ValueError("Structured reference contract changed")
    clerk.write_text(text.replace(signature,signature.replace("solve", "close_with_worksheet"))+
                     "\n"+(HERE/"reader.py").read_text())
    prompt = path / "instruction.md"
    before="Read the handbook, notice_register and contract_office. An office query may return the whole batch or filter its records."
    after=("Read the handbook and the two offices' dated document files. document_catalogue lists their exhibits. "
           "notice_register and contract_office return plain-text records for the entire batch, a requisition or specified lots. "
           "You may select an individual exhibit by its catalogue reference.")
    if prompt.read_text().count(before)!=1:
        raise ValueError("Instructions no longer match the registered comparator")
    prompt.write_text(prompt.read_text().replace(before,after))
    return path
