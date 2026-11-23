"""Public-interface worksheet. This is inserted into the packaged reference."""
from datetime import datetime


def calendar_remedy(schedule, log, journal, close, convention="contract"):
    def minute(stamp):
        return int((datetime.fromisoformat(stamp) - datetime(2000, 1, 1)).total_seconds() // 60)

    revisions = latest([entry for entry in log if entry["quality"] == "accepted" and entry["filed"] <= close], "event", "revision")
    decisions = latest([r for r in journal["cause_determinations"] if r["recorded"] <= close and r["buyer_signed"] and r["review_signed"]], "determination", "version")
    source = schedule["published_schedule"]
    paid = latest([r for r in journal["credit_postings"] if r["cleared"] and r["posted"] <= close], "entry", "revision")
    result = []
    for period in schedule["billing_periods"]:
        start, end = minute(period["start"]), minute(period["end"])
        by_domain = {}
        for domain in schedule["domains"]:
            ranges = [(max(start,minute(r["start"])),min(end,minute(r["end"]))) for r in revisions
                      if r["domain"] == domain and 100*r["server_errors"] > source["server_error_percent_strictly_above"]*r["server_requests"]]
            excused = [(max(start,minute(r["start"])),min(end,minute(r["end"]))) for r in decisions
                       if r["domain"] == domain and r["ruling"] == "excluded" and r["cause"] in schedule["eligible_exclusion_causes"]]
            if convention == "filed":
                excused = [(minute(r["start"]),minute(r["end"])) for r in journal["cause_determinations"] if r["domain"] == domain and r["cause"] in schedule["eligible_exclusion_causes"]]
            points = sorted({start,end} | {p for a,b in ranges+excused if a<b for p in (max(start,a),min(end,b)) if start<=p<=end})
            down = sum((b-a) for a,b in zip(points,points[1:]) if any(x<=a<y for x,y in ranges) and not any(x<=a<y for x,y in excused))
            if convention == "gross":
                down = sum(max(0,b-a) for a,b in ranges)
            days=next(row["credit_days"] for row in source["credit_bands"] if (end-start-down)*1000 >= (end-start)*row["minimum_uptime_per_mille_inclusive"])
            by_domain[domain]={"downtime":down,"credit_days":days}
        total = sum(item["credit_days"] for item in by_domain.values())
        if convention != "uncapped":
            total = min(source["maximum_monthly_days"],total)
        posted = sum(r["amount_minor"] for r in paid if r["period"]==period["period"])
        disputed = any(r["period"]==period["period"] and r["opened"]<=close and (r["settled"] is None or r["settled"]>close) for r in journal["disputed_statements"])
        expected = total*schedule["day_rate_minor"]
        exposure = max(0,expected-posted) if disputed else 0
        result.append({"period":period["period"],"domains":by_domain,"credit_days":total,"owed_minor":expected,"cleared_minor":posted,"disputed_minor":exposure})
    return result
