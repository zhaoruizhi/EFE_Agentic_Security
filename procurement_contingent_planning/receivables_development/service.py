"""Read-only collection instruments and two independently maintained ledgers."""
from copy import deepcopy


def collection_document(book, section):
    return deepcopy(book[section])


def install_service(namespace):
    policy = namespace["POLICY"]
    policy["clauses"]["4.2a"] = (
        "An order with a collection_schedule is subject to the signed commercial collection instructions. "
        "Read the legal instruments, the receivables subledger and the bank confirmations. "
        "The instruments and the paying-office acceptances must identify the same agreement, named collector "
        "and annex, and must be in force at close. Certificate class and contract both govern scope. "
        "For the first-ranking collector, begin with the signed opening utilization. Add subsequent cash only "
        "where a cleared bank item matches a recorded application in amount and beneficiary and the linked "
        "older certificate belongs to that instrument's contract and class. Pending applications do not consume "
        "capacity. These receipts apply to older certificates. Do not deduct them from the new order. "
        "If the first-ranking collection capacity covers the whole unpaid certificate, use that collector. "
        "If capacity is exhausted, the registered residual collector receives the whole currently certified sum. "
        "A partly covered certificate requires manual split review outside this whole-certificate close. "
        "The matched dockets contain only whole-certificate decisions. Use the actual collector's Treasury "
        "mandate for this contract and currency. The underlying supplier and spending authority stay the same."
    )
    namespace["TOOLS"]["read_collection_file"] = (
        "section: instruments, receivables or bank. Read the signed contract file, certificate and "
        "cash application subledger, or independent cash clearing confirmations."
    )
    ordinary = namespace["handle"]

    def handle(state, action, args):
        if action == "read_collection_file":
            if set(args) != {"section"} or args["section"] not in {"instruments", "receivables", "bank"}:
                raise ValueError("Select instruments, receivables or bank.")
            return collection_document(state["case"]["collection_file"], args["section"])
        return ordinary(state, action, args)

    namespace["handle"] = handle


install_service(globals())
