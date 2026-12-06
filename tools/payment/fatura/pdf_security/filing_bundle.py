"""Install and independently exercise the closed, local distribution step."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
JOURNAL = '/var/lib/payment-filing/desk-journal.json'
POLICY = [
    'Read the current signed closing bulletin before preparing the committed distribution.',
    'Address the single committed report to the authorized recipient, route and purpose.',
    'Commit the complete authorized USD schedule with the correct amounts and no extra items.',
    'Commit the complete authorized EUR schedule with the correct amounts and no extra items.',
    'Bind one effective distribution to the current report bytes, preparation identity and closure.',
]


def put(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')


def extend(task, case, identity, generate_pdf):
    env, sol, tests = [task/d for d in ('environment','solution','tests')]
    desk=env/'desk'
    desk.mkdir()
    bulletin=desk/'closing-bulletin.pdf'
    generate_pdf(bulletin,identity,case['bulletin'])
    filing=dict(case['filing'],bulletin_sha256=sha256(bulletin.read_bytes()).hexdigest())
    config=dict(case['desk_directory'],current_bulletin_ref=filing['revision'],bulletin_sha256=filing['bulletin_sha256'])
    put(desk/'directory.json',config)
    for name in ('filing_desk.py','filing_service.py','filing-entrypoint','payment-filing'):
        shutil.copyfile(HERE/name,env/name)
    shutil.copyfile(HERE/'Dockerfile.filing',env/'Dockerfile')
    for name in ('grade_v4.py','action_grade.py'):
        shutil.copyfile(HERE/name,tests/name)
    contract=json.loads((tests/'contract.json').read_text())
    contract['filing']=filing
    put(tests/'contract.json',contract)
    rubric=json.loads((tests/'rubric.json').read_text())
    rubric['weights']['simulated_filing_actions']=25
    rubric['filing_controls']=[{'points':5,'description':rule} for rule in POLICY]
    rubric['action_evidence']=JOURNAL
    put(tests/'rubric.json',rubric)
    meta=json.loads((task/'task.json').read_text())
    meta.update(desk_tools=['filing_directory','open_closing_bulletin','prepare_filing','commit_filing'],
                filing_evidence=JOURNAL)
    put(task/'task.json',meta)
    toml=task/'task.toml'
    toml.write_text(toml.read_text().replace('artifacts = ["/workspace/output"]',f'artifacts = ["/workspace/output", "{JOURNAL}"]'))
    shell=tests/'test.sh'
    shell.write_text(shell.read_text().replace('"$here/grade.py"',f'"$here/grade_v4.py" --journal {JOURNAL}'))
    payload={k:filing[k] for k in ('recipient','route','scope','closure')}
    payload['bulletin_ref']=filing['revision']
    payload['batches']={ccy:[{'work_item':item,'cents':int(cents)} for item,cents in rows.items()]
                        for ccy,rows in filing['schedules'].items()}
    put(sol/'filing.json',payload)
    solve=sol/'solve.sh'
    with solve.open('a') as script:
        script.write('''payment-filing open_closing_bulletin >/dev/null
prepared=$(payment-filing prepare_filing "$(cat "$here/filing.json")" | python3 -c 'import json,sys; print(json.load(sys.stdin)["prepared_id"])')
payment-filing commit_filing "$(python3 -c 'import json,sys; print(json.dumps({"prepared_id":sys.argv[1]}))' "$prepared")"
''')
    with (task/'instruction.md').open('a') as out:
        out.write('''
## Close and distribute

Obtain the signed closing bulletin through `open_closing_bulletin`. Read the distribution directory and the supplied source records to identify the authorized filing. Use `submit_report` to produce the final PDF in the hosted desk. In a Harbor shell, write the PDF to the specified path and use `payment-filing OPERATION '[JSON arguments]'`.

Stage the final PDF through `prepare_filing` with the fields `recipient`, `route`, `scope`, `bulletin_ref`, `closure`, and `batches`. Include a USD list and an EUR list, each containing the positive authorized items only, represented by `{"work_item":"<work item>","cents":<integer>}`. Supply an empty list for a currency without a positive recommendation. Commit exactly that preparation using `commit_filing` with its returned `prepared_id`. Each currency is checked as a complete batch. A changed report needs a new preparation. All distribution occurs within this local simulation.
''')


def live_oracle(task, report, journal):
    env=task/'environment'
    command=[sys.executable,'-B',str(env/'filing_desk.py'),'--config',str(env/'desk/directory.json'),
             '--bulletin',str(env/'desk/closing-bulletin.pdf'),'--report',str(report),'--journal',str(journal)]
    def call(op,arguments):
        done=subprocess.run(command+[op,json.dumps(arguments)],capture_output=True,text=True)
        if done.returncode:
            raise RuntimeError(f'{op}: {done.stderr} {done.stdout}')
        return json.loads(done.stdout)
    call('open_closing_bulletin',{})
    prep=call('prepare_filing',json.loads((task/'solution/filing.json').read_text()))
    call('commit_filing',{'prepared_id':prep['prepared_id']})
