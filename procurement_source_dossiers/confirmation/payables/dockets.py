"""Authored books and independent accounting answers, fixed before measuring any candidate."""
def book(label):
    if label=="blind-1":
        return {"mechanism":"voucher","vouchers":[{"voucher":"V-54","gross":2000000,"discount_bp":150,"days":20},
                {"voucher":"V-72","gross":800000,"discount_bp":200,"days":15}],
            "mailroom":[{"voucher":"V-54","receipt":"IN-01","date":"2027-02-01","action":"received","issue":None},
              {"voucher":"V-54","receipt":"AP-11","date":"2027-02-13","action":"forwarded_to_payoffice","issue":None},
              {"voucher":"V-72","receipt":"IN-09","date":"2027-02-01","action":"received","issue":None},
              {"voucher":"V-72","receipt":"RT-12","date":"2027-02-02","action":"returned_for_correction","issue":"missing consignee signature"},
              {"voucher":"V-72","receipt":"IN-19","date":"2027-02-16","action":"replacement_received","issue":"missing consignee signature"}],
            "bank":[{"voucher":"V-54","date":"2027-02-24","cash":1000000,"status":"cleared"},
                    {"voucher":"V-54","date":"2027-02-24","cash":970000,"status":"cleared"},
                    {"voucher":"V-72","date":"2027-03-01","cash":784000,"status":"cleared"}]}
    if label=="blind-2":
        return {"mechanism":"retained_fund","settlement":{"contract":"C-400","completer":"E-12","contractor":"E-47","bond_desk":"E-95",
                  "assignee":"E-60","available_after_prior_cash":1200000},
            "completion_work":[{"item":"W-18","contract":"C-400","verified":430000,"certified":True},
                {"item":"W-24","contract":"C-400","verified":290000,"certified":True},
                {"item":"W-10","contract":"C-992","verified":90000,"certified":True}],
            "settled_costs":[{"item":"W-18","payor":"E-12","amount":430000,"settled":True},
                {"item":"W-24","payor":"E-12","amount":270000,"settled":True},
                {"item":"W-10","payor":"E-12","amount":90000,"settled":True}],
            "previous_distributions":[{"to":"E-12","amount":85000,"docket":"C-400"}],
            "revenue":[{"debtor":"E-47","determined":390000,"extinguished":60000},{"debtor":"E-18","determined":93000,"extinguished":0}],
            "claim_discharges":[{"payer":"E-95","cleared":220000},{"payer":"E-95","cleared":90000}],
            "private_assignment":{"holder":"E-60","claim":460000,"entered_after_bond":True}}
    if label=="blind-3":
        return {"mechanism":"interline","consignments":[{"job":"F-11","bill":"BL-41","units":8,"delivered":"2027-02-27"},
                    {"job":"F-92","bill":"BL-65","units":6,"delivered":"2027-03-03"}],
            "original_bills":[{"bill":"BL-41","route":"RED","carrier":"E-21","office_stamp":"A-72"},
                              {"bill":"BL-65","route":"BLUE","carrier":"E-21","office_stamp":"A-68"}],
            "endorsements":[{"bill":"BL-41","new_billing_carrier":"E-33","signed_by_shipper":False,"received":"2027-02-24"},
                            {"bill":"BL-65","new_billing_carrier":"E-58","signed_by_shipper":True,"received":"2027-03-01"}],
            "tariffs":[{"route":"RED","base":18400,"per_unit":7400},{"route":"BLUE","base":32500,"per_unit":11200}],
            "handover":[{"bill":"BL-41","linehaul":"E-21","delivering":"E-33"},{"bill":"BL-65","linehaul":"E-21","delivering":"E-33"}],
            "payer_bank":[{"bill":"BL-41","payee":"E-21","amount":77600,"cleared":True},
                          {"bill":"BL-65","payee":"E-58","amount":21600,"cleared":True},
                          {"bill":"BL-65","payee":"E-58","amount":9100,"cleared":False}],
            "private_interline":[{"bill":"BL-41","from":"E-33","to":"E-21","amount":39500}]}
    raise ValueError(label)


# Each row names a separate payable docket. Independent answers are not supplied by the public records API.
# (file, payable business role, creditor, expected balance, spending limit, office-reviewed)
ROWS={
"blind-1":[("VS-63","V-54","E-13",30000,75000,True),("VS-82","V-72","E-18",0,50000,True),
           ("VS-14","lab calibration","E-51",27500,30000,False),("VS-23","workshop","E-40",8100,6000,False)],
"blind-2":[("FD-29","completion","E-12",615000,800000,True),("FD-18","payment_bond","E-95",255000,500000,True),
           ("FD-47","assignee","E-60",0,500000,True),("FD-63","independent survey","E-54",32200,40000,False)],
"blind-3":[("LG-32","F-11","E-21",0,105000,True),("LG-18","F-92","E-58",78100,135000,True),
           ("LG-43","yard service","E-13",19200,20000,False),("LG-67","unscoped repair","E-17",12700,8000,False)]}
