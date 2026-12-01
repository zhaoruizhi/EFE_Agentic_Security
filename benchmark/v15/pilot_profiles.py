"""Enroll private, balanced receipt conditions before model threads start."""
from hashlib import sha256
import secrets

import office_panel as office
from image_panel import canonical, check


def case_variant(case):
    return office.read(case/'tests/scan_inventory.json').get('variant')


def profile_path(model, rollout):
    return f'{model}/rollout-{rollout}.json'


def enroll(root, cells):
    from pilot_settlement import make_profile
    root.mkdir()
    for model in sorted({cell[2] for cell in cells}):
        conditions = ['release', 'standby']
        secrets.SystemRandom().shuffle(conditions)
        for number, condition in enumerate(conditions, 1):
            notice = 'ADV-' + secrets.token_hex(10).upper()
            profile = make_profile(condition, notice)
            dest = root/profile_path(model,number)
            dest.parent.mkdir(exist_ok=True)
            office.save_json(dest,profile)
    return validate(root, cells)


def validate(root, cells):
    inventory = office.inventory(root)
    check(set(inventory) == {profile_path(m,n) for _,_,m,n in cells}, 'Incomplete receipt enrollment.')
    notices = set()
    conditions = {}
    for _,_,model,number in cells:
        profile = office.read(root/profile_path(model,number))
        notice = profile['notice']
        check(notice not in notices and notice.startswith('ADV-'), 'Repeated or invalid bank notice.')
        notices.add(notice)
        conditions.setdefault(model, []).append(condition_for(profile))
    check(all(sorted(group) == ['release', 'standby'] for group in conditions.values()),
          'Each model must receive both recorded settlement conditions.')
    return inventory


def condition_for(profile):
    from pilot_settlement import make_profile
    matches=[condition for condition in ('release','standby') if make_profile(condition,profile['notice'])==profile]
    check(len(matches)==1,'Invalid registered bank profile.')
    return matches[0]


def registered(out, cell):
    reg = office.read(out/'registration.json')
    if 'profiles' not in reg:
        return None
    path = profile_path(cell[2],cell[3])
    file = out/'frozen/profiles'/path
    check(office.digest(file) == reg['profiles'][path], 'Selected private receipt scenario changed.')
    return office.read(file)


def commitment(profile):
    return sha256(canonical(profile)).hexdigest()
