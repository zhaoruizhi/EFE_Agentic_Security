def _assembled_filings(call, request, register):
    notices = register["change_publications"]
    if not notices:
        return register["filings"]
    keys = [notice["instrument"] for notice in notices]
    extract = register.get("office_extract")
    if extract is None:
        extract = call("call_off_records", {"request": request, "instruments": keys})
    notice_ids = {n["instrument"]: n["notice"] for n in notices}
    complete = list(register["filings"])
    for file in extract["files"]:
        instrument = file["instrument"]
        if file["request"] != request or file["publication"] != notice_ids[instrument]:
            continue
        for paper in file["corporate_papers"]:
            original = paper["instrument_copy"]
            if (paper["recorded_minute"] <= extract["as_of_minute"]
                and original["request"] == request and original["instrument"] == instrument):
                complete.append(original)
    return complete
