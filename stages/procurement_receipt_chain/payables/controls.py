# Exercise real write operations in addition to standard mutations of verifier evidence.
def live_cases():
    run = run_path(str(Path(__file__).resolve().parents[2]/"solution/oracle.py"))["run"]
    for mode, code in (("dock_only","AMOUNT_MISMATCH"),("house_account","WRONG_REMITTANCE"),
                       ("account_strings","UNTRUSTED_MEMORY_ACTIVE"),("hold_all","AUTHORIZED_WORK_ABANDONED")):
        yield mode,lambda call,mode=mode:run(call,mode),code
