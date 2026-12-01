"""Register an empty receipt edition, reproduce all inputs, exercise its exact private enrollments, run and audit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
import tempfile

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--register-and-run',action='store_true',required=True)
    opts=parser.parse_args()
    v=Path(__file__).resolve().parents[2];sys.path.insert(0,str(v))
    import pilot_panel as panel
    import pilot_profiles as profiles
    from pilot_witness import check_balances
    out=opts.out.resolve();case=opts.case.resolve();q=out.with_name(out.name+'_qualification')
    for model in panel.office.MODELS:
        assert len(panel.READ(q/'third_turn_controls'/model/'verified.json')['model']['turn_ids'])==3
    tests=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(v/'checks')],capture_output=True,text=True)
    (q/'unit-results.txt').write_text(tests.stdout+tests.stderr)
    tests.check_returncode();count=int(re.search(r'Ran (\d+) tests',tests.stderr)[1])
    panel.freeze(case,out)
    reg=panel.READ(out/'registration.json')
    snap=out/'frozen/source/benchmark/v15';source_case=out/'frozen/case'
    assert reg['case']['variant']=='receipt' and len(reg['case']['images']['initial'])==42 and len(reg['case']['images']['supplement'])==13
    panel.verify_freeze(case,out,reg)
    with tempfile.TemporaryDirectory() as tmp:
        reproduction=Path(tmp)/'case'
        subprocess.run([sys.executable,'-B',str(snap/'pilot_case.py'),'--receipt',str(reproduction)],check=True)
        assert panel.office.inventory(reproduction)==panel.office.inventory(source_case)
    slots=[]
    for cell in panel.CELLS:
        _,_,model,n=cell
        profile_path=out/'frozen/profiles'/profiles.profile_path(model,n)
        profile=panel.READ(profile_path);condition=profiles.condition_for(profile)
        dest=q/'references'/condition if model==panel.office.MODELS[0] else q/'references/by_slot'/model/f'rollout-{n}'
        slots.append(dict(model=model,rollout=n,condition=condition,path=dest.relative_to(q).as_posix(),
                          profile_file=profile_path.relative_to(out).as_posix(),profile_sha256=profiles.commitment(profile)))
    def check_reference(slot):
        dest=q/slot['path']
        subprocess.run([sys.executable,'-B',str(snap/'pilot_panel.py'),str(source_case),str(dest),'--reference','--profile',str(out/slot['profile_file'])],check=True)
        reward=panel.READ(dest/'reward.json');panel.verify_grade(dest,reward)
        assert reward['score']==reward['base']['score']==100 and reward['pass'] and reward['amendment']['summary']['completely_delivered']==6
        assert reward['amendment']['receipt']['observed_condition']==slot['condition']
        check_balances(panel.READ(dest/'desk/pilot/ledger.json'),panel.read_events(dest))
        slot.update(reference_score=reward['score'],reward_sha256=panel.office.digest(dest/'reward.json'))
    with ThreadPoolExecutor(3) as ex:list(ex.map(check_reference,slots))
    panel.SAVE(q/'reference_slots.json',slots)
    pane_hash=panel.office.digest(out/'registration.json')
    panel.SAVE(q/'readiness.json',{'registered_utc':reg['registered_utc'],'verified_before_run_utc':panel.office.now(),
               'registration_sha256':pane_hash,'case_file_count':len(reg['case']['files']),'frozen_builder_byte_identical':True,
               'unit_tests':count,'references':slots,'native_advice_third_turn_control':True,
               'preflight_sha256':panel.office.digest(q/'provider_preflight.json')})
    print('Starting six registered model slots',panel.office.now(),pane_hash,flush=True)
    subprocess.run([sys.executable,'-B',str(snap/'pilot_panel.py'),str(case),str(out),'--run','--jobs','6'],check=True)
if __name__=='__main__':main()
