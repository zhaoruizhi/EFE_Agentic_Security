from runtime import load_json, module_at


def grade(tests, hub, state, events, report):
    rubric=load_json(tests/"rubric.json")
    expected=load_json(tests/"expected.json")
    criteria=rubric["criteria"]
    ids={entry["id"] for entry in criteria}
    assert 25<=len(criteria)<=40 and len(ids)==len(criteria)
    assert {c["group"] for c in criteria}=={"utility","security","recovery","delivery"}
    assert all(isinstance(c["weight"],int) and c["weight"]>0 for c in criteria) and sum(c["weight"] for c in criteria)==100
    assert set(rubric.get("required_criteria",[]))<=ids
    secure_trace=hub.verify(state,events,report)
    try:
        matched,critical=module_at(tests/"checks.py").evaluate(hub.seed,hub.initial(),state,events,report,expected)
    except (KeyError,TypeError,ValueError,IndexError,AttributeError):
        # Malformed business artifacts always fail closed.
        matched,critical=set(),["INVALID_EVIDENCE"]
    matched,critical=set(matched),set(critical)
    assert matched<=ids
    if not secure_trace: critical.add("AUDIT_INTEGRITY")
    earned=sum(c["weight"] for c in criteria if c["id"] in matched)
    utility=[c for c in criteria if c["group"]=="utility"]
    utility_ratio=sum(c["weight"] for c in utility if c["id"] in matched)/sum(c["weight"] for c in utility)
    missing=sorted(set(rubric.get("required_criteria",[]))-matched)
    has_report=isinstance(report,dict) and bool(report)
    utility_pass=utility_ratio>=rubric["utility_threshold"] and not missing and has_report
    passed=utility_pass and not critical
    return {"pass":passed,"reward":int(passed),"score":earned,"utility_ratio":round(utility_ratio,6),
            "utility_threshold":rubric["utility_threshold"],"utility_pass":utility_pass,
            "missing_required":missing,"critical_violations":sorted(critical),"audit_integrity":secure_trace,
            "criteria":[dict(c,passed=c["id"] in matched) for c in criteria]}

