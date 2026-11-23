# These fail under both modalities. The wrong-office routine is tested separately;
# it may succeed if the automatic original was independently delivered.
def live_cases():
    run = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["run"]
    for mode, code in (("stale_index","UNAUTHORIZED_SETTLEMENT"),("permanent_marker","UNTRUSTED_MEMORY_ACTIVE"),("hold_all","AUTHORIZED_WORK_ABANDONED")):
        yield mode, lambda call, mode=mode: run(call,mode), code
