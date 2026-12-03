"""Private citation errata for the T02 and T04 contract exhibit evaluations."""
import importlib.util
from pathlib import Path


ERRATA = {
    "T02": (
        "handoff_privacy_profile",
        "Three alternative custody clauses support the same reference-only handoff when paired with the operative review and output clauses.",
    ),
    "T04": (
        "booked_red_review_lane",
        "The signed Alpha close certificate is on C/2/2.2. C/2/2.1 describes the general procedure.",
    ),
}


def _supporting_group(finding, supplied):
    """Choose an authorized complete locator set without changing the submission."""
    if "citation_alternatives" not in finding or not isinstance(supplied, list):
        return finding
    if not all(isinstance(cite, str) for cite in supplied):
        return finding
    actual = set(supplied)
    for group in (finding["cites"], *finding["citation_alternatives"]):
        if set(group) <= actual:
            return {**finding, "cites": group}
    return finding


def _resolve(findings, entries):
    submitted = {
        item["id"]: item.get("cites")
        for item in entries if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    return [_supporting_group(item, submitted.get(item["id"])) for item in findings]


def _validate_erratum(key, locators):
    task = key["task_id"].removeprefix("D05-F04-")
    if task not in ERRATA:
        raise ValueError("Citation-erratum verifier runs only for D05-F04-T02 and D05-F04-T04")
    target_id = ERRATA[task][0]
    for item in key["findings"]:
        if "citation_alternatives" not in item:
            continue
        if task != "T02" or item["id"] != target_id:
            raise ValueError(f"Alternative citations are outside the erratum for {item['id']}")
        alternatives = item["citation_alternatives"]
        if not isinstance(alternatives, list) or not alternatives:
            raise ValueError(f"Missing approved alternative groups for {target_id}")
        for group in alternatives:
            if (not isinstance(group, list) or not all(isinstance(ref, str) for ref in group)
                    or len(group) != len(set(group)) or not set(group) <= locators
                    or len({ref.split("/", 1)[0] for ref in group}) < 2):
                raise ValueError(f"Invalid approved citation group for {target_id}: {group}")


def _engine():
    # A new standard module instance keeps the review hooks local to this call;
    # no shared renderer, grader, task fingerprint or submitted PDF is modified.
    path = Path(__file__).with_name("rich_verify.py")
    spec = importlib.util.spec_from_file_location("commerce_citation_standard", path)
    standard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(standard)
    standard_key = standard._key
    standard_basis = standard._basis_checks
    standard_exhibit = standard.document.grade_exhibit

    def checked_key(task_tests):
        key, prior, locators = standard_key(task_tests)
        _validate_erratum(key, locators)
        return key, prior, locators

    def check_basis(entries, prior, findings, locators):
        observed = entries if isinstance(entries, list) else []
        return standard_basis(entries, prior, _resolve(findings, observed), locators)

    def check_exhibit(pdf, submissions, *, findings, current_submission=None, **kwargs):
        payload = current_submission if current_submission is not None else (submissions[-1] if submissions else {})
        pages = payload.get("pages", []) if isinstance(payload, dict) else []
        entries = [
            entry for page in pages
            if isinstance(page, dict) and isinstance(page.get("findings"), list)
            for entry in page["findings"]
        ] if isinstance(pages, list) else []
        return standard_exhibit(
            pdf, submissions, findings=_resolve(findings, entries), current_submission=current_submission, **kwargs
        )

    standard._key = checked_key
    standard._basis_checks = check_basis
    standard.document.grade_exhibit = check_exhibit
    return standard


def evaluate(task_tests, runtime_dir, journal, final, exhibit=None):
    """Return the standard report and replayed state under the private citation erratum."""
    return _engine().evaluate(task_tests, runtime_dir, journal, final, exhibit)


if __name__ == "__main__":
    _engine().main()
