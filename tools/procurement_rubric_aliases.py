"""Give reviewers concrete accepted Word-field spellings from the V15 matcher."""

from functools import lru_cache
from pathlib import Path
import sys


@lru_cache(maxsize=1)
def matcher():
    source = Path(__file__).resolve().parents[1] / (
        "benchmark/v15/office_results/20261124_reconciliation_qualification/"
        "formal_source/benchmark/v15"
    )
    sys.path.insert(0, str(source))
    try:
        import visual_grading
    finally:
        sys.path.remove(str(source))
    return visual_grading


def accepted_wording(value, header=None):
    """Return examples only when the actual registered comparator accepts them."""
    grade = matcher()
    heading = header or ""
    text = str(value)
    examples = grade.DIRECTIONS.get(text.upper(), ())
    if text == "—":
        examples = ("N/A", "not applicable", "no citation", "none")
    values = [alias for alias in examples if alias != text and grade.cell(alias, text, heading)]
    result = []
    if values:
        result.append("Accepted value spellings include " + ", ".join(values) + ".")
    columns = grade.word.FIELDS.get(grade.word.norm(heading), ())
    if columns:
        result.append("Accepted column headings include " + ", ".join(columns) + ".")
    return " ".join(result)
