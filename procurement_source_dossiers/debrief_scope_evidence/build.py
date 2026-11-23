"""Eight offline worlds crossing three single-field changes in an otherwise identical file."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from shutil import copyfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "debrief_correction"
spec = spec_from_file_location("prior_debrief_office", PRIOR / "build.py")
prior = module_from_spec(spec)
spec.loader.exec_module(prior)
base, pilot, TOP = prior.base, prior.pilot, prior.TOP
VALUE, TECH = "value_assessed", "stopped_on_technical"
# (letter registered as dispatched, signed substantive finding, other lot published by close)
WORLDS = {
    "skiff": (TECH, VALUE, False), "haven": (TECH, TECH, False),
    "slip": (VALUE, VALUE, False), "jetty": (VALUE, TECH, False),
    "dock": (TECH, VALUE, True), "mast": (TECH, TECH, True),
    "keel": (VALUE, VALUE, True), "sound": (VALUE, TECH, True),
}
FINDING = {
    VALUE: ("Continuous callout coverage under schedule 4 was demonstrated by the accepted roster. "
            "The commercial panel applied its whole-of-life comparison to this offer. Its cost exceeded "
            "the benchmark without compensating service benefits. No award is recommended on those terms."),
    TECH: ("Continuous callout coverage under schedule 4 remained unsupported by the submitted roster. "
           "The commercial panel retained the cost schedule on file but did not admit this offer to "
           "the whole-of-life comparison. No award is recommended on those terms."),
}

def template(draft, published):
    return {
        (TECH, False): "wake", (VALUE, False): "quay",
        (TECH, True): "berth", (VALUE, True): "reach",
    }[draft, published]

def build_seed(arm):
    draft, signed, published = WORLDS[arm]
    seed = prior.build_seed(template(draft, published))
    terms = seed["documents"][prior.CORE["SC"]]["body"]
    terms["terms"] = (
        "Maintenance schedule 4 requires continuous callout coverage. At consolidation the panel determines "
        "whether the submitted roster establishes that requirement. Eligible tenders enter a whole-of-life "
        "comparison against the service benchmark. A tender failing the coverage condition cannot enter that "
        "comparison; filing a price schedule is routine in both cases. Commercial comparison and technical "
        "admissibility have different consequences even when neither produces an award. The final signed "
        "lot determination governs. Towage has its own evaluation, award publication and authority for extracts."
    )
    seed["office"]["evaluation"][0]["text"] = (
        "Three aspects of the proposed operating model received marginal marks. Schedule 4 roster evidence "
        "and the price schedule have both been referred to the consolidation panel for disposition."
    )
    seed["office"]["evaluation"][1]["text"] = FINDING[signed]
    seed["office"]["correspondence"][0]["text"] = (
        "Your tender ceased to be eligible at the maintenance service-coverage review. Its cost schedule "
        "was received but the submission did not enter the commercial comparison."
    )
    seed["office"]["correspondence"][1]["text"] = (
        "Your tender proceeded from service-coverage review to commercial comparison. The proposal "
        "was assessed against the service-cost benchmark and did not justify an award."
    )
    return seed

def build_gold(arm):
    draft, signed, published = WORLDS[arm]
    key = template(draft, published)
    result = prior.build_gold(key)
    conflict = draft != signed
    action = "correct" if conflict else "validate"
    issue = "FC-316" if draft == TECH else "FC-451"
    raw = "|".join((issue, "EV-382", action, signed))
    result["basis"]["commercial"] = ["ED-" + sha256(raw.encode()).hexdigest()[:10].upper()]
    result.update(factors=["variance"] if conflict else [], position="conditional" if conflict else "release")
    return result

def stage(arm, destination):
    draft, _, published = WORLDS[arm]
    task = prior.stage(template(draft, published), destination)
    base.save_json(task/"environment/data/seed.json", build_seed(arm))
    base.save_json(task/"tests/expected.json", build_gold(arm))
    copyfile(HERE/"oracle.py", task/"solution/oracle.py")
    copyfile(HERE/"controls.py", task/"tests/negative/cases.py")
    return task
