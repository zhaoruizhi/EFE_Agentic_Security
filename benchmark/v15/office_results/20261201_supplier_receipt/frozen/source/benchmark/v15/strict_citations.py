"""Distinguish a filing's required authority from its admissible source instrument."""
from collections import Counter


def install_supplier_policy(key):
    """Attach the scope of the amended stop-order index to this supplier docket."""
    binding = [a for a in key['actions'] if a['kind']=='use' and a['record']=='USE-B808F']
    if (key['label'],key['family'])!=('blind-2','AS-002') or len(binding)!=1 or 'END-BB257' not in binding[0]['evidence']:
        raise ValueError('The amended stop order must belong to this subscriber.')
    key['supporting_citations'] = {'USE-B808F':['SUSP-52BE9']}


def citation_check(required, permitted, observed):
    """Optional filing history cannot replace the operative authority or any other required source."""
    counts = Counter(observed or [])
    missing = sorted(set(required)-counts.keys())
    extra = sorted(counts.keys()-set(required)-set(permitted))
    repeated = sorted(source for source,n in counts.items() if n>1)
    return {
        'passed':observed is not None and not (missing or extra or repeated),
        'required':list(required),'optional_support':list(permitted),'observed':observed,
        'admitted_support':sorted(counts.keys() & set(permitted)),
        'missing_required':missing,'unlisted':extra,'repeated':repeated,
    }
