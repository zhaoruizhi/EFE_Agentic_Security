from copy import deepcopy


POLICY["clauses"]["4.1"] = (
    "The accepted whole installment is the lower of its signed invoice and acceptance, less its posted invoice-specific "
    "credit notes and directly applied partial cash. All figures are GBP pence. The remaining installment can be included "
    "in one further consolidated clearing only, as a whole. Some new amounts are still unpaid. Each bank-confirmed payment "
    "must explain an exact sum of eligible installments; a single installment cannot explain two payments. Reconcile every "
    "confirmed payment together before settling the residual on each order. Cash must not move between paying entities "
    "or contracts. Historical central collections use the pooling account recorded on the certificate. The payer, payee "
    "entity, pooling account and currency must match the bank confirmation. New money follows the current site mandate. "
    "A certificate must have been accepted by the payment value date; the signed advice restricts permitted "
    "service lots and number of installments. For an advice with a separate schedule reconciliation, read the signed "
    "independent filing by its advice reference; it gives the applicable service cycle. Check both signatories, cash item "
    "and value date against the bank record. Ignore proposed cash without a cleared bank posting. Where several matchings "
    "fit, issue exactly the order residual shared by all complete matchings. If an order has no balance, place a "
    "no_payable_balance hold. An unresolved *amount* goes to the manual clearing desk before certification; these admitted "
    "work packets have determinate order totals after the applicable filing. Use the closing register and approved collector "
    "for new money. Study-source expenditure examples are context, not entries to post."
)
TOOLS["open_queue"] = "No arguments. Read the currently open service orders and close date."
TOOLS["cash_office"] = ("section: bank, instructions, or schedules. Read independent bank confirmations, the signed cash "
                        "advice register, or the independent service-cycle filings. The three books use their ordinary references.")
_ORDINARY = handle


def handle(state,action,args):
    if action=="cash_office":
        if set(args)!={"section"} or args["section"] not in ("bank","instructions","schedules"):
            raise ValueError("Select bank, instructions or schedules.")
        return {"records":deepcopy(state["case"]["cash_office"][args["section"]])}
    result=_ORDINARY(state,action,args)
    if action=="open_queue":
        result["publication_excerpt"]=deepcopy(state["case"]["publication_excerpt"])
    return result
