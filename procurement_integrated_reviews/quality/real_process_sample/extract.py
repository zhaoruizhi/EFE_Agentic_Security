"""Reproduce four activity-order projections from the native 4TU BPI 2019 log."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

URL = ("https://data.4tu.nl/file/35ed7122-966a-484e-a0e1-749b64e3366d/"
       "864493d1-3a58-47f6-ad6f-27f95f995828")
CAP = 65536
SAMPLE_SIZE = 4


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local(tag):
    return tag.split("}")[-1]


def read_prefix():
    command = ["curl","--fail","--silent","--show-error","--location","--connect-timeout","8",
               "--max-time","20","--range",f"0-{CAP-1}","--max-filesize",str(CAP),
               "--header","Accept-Encoding: identity","--write-out","\n%{http_code}",URL]
    body, status = subprocess.check_output(command).rsplit(b"\n",1)
    if status != b"206" or len(body) != CAP or not body.startswith(b"<?xml"):
        raise ValueError("Expected the initial 65,536 bytes of the repository XML file via HTTP 206.")
    return body


def complete_sequences(data):
    parser = ElementTree.XMLPullParser(events=("end",))
    parser.feed(data)
    sequences = []
    for _, trace in parser.read_events():
        if local(trace.tag) != "trace":
            continue
        events = []
        times = []
        for event in trace:
            if local(event.tag) == "event":
                fields = {s.get("key"):s.get("value") for s in event}
                assert fields.get("concept:name") and fields.get("time:timestamp")
                events.append(fields["concept:name"])
                times.append(datetime.fromisoformat(fields["time:timestamp"].replace("Z","+00:00")))
        assert events
        sequences.append((events, all(a <= b for a,b in zip(times,times[1:]))))
    return sequences


def independently_read(data):
    """Confirm each event and trace boundary with Expat's start/end callbacks."""
    all_traces, stack = [], []
    current, names = None, []
    def start(tag, attributes):
        nonlocal current, names
        stack.append(local(tag))
        if stack[-2:] == ["log", "trace"]:
            current = []
        if stack[-2:] == ["trace","event"]:
            names = []
        if stack[-2:] == ["event","string"] and attributes.get("key") == "concept:name":
            names.append(attributes["value"])
    def end(tag):
        nonlocal current
        assert stack[-1] == local(tag)
        if stack[-2:] == ["trace","event"]:
            assert len(names) == 1
            current.append(names[0])
        if stack[-2:] == ["log","trace"]:
            all_traces.append(current)
            current = None
        stack.pop()
    parser = expat.ParserCreate(namespace_separator="}")
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.Parse(data, False)
    return all_traces


def extract(data):
    parsed = complete_sequences(data)
    assert [events for events,_ in parsed] == independently_read(data)
    unique = {}
    for ordinal,(events,ordered) in enumerate(parsed, 1):
        key = tuple(events)
        if key not in unique:
            seq_hash = digest(json.dumps(events,ensure_ascii=False,separators=(",",":")).encode("utf-8"))
            unique[key] = {"trace_ordinal_in_source":ordinal,"event_count":len(events),
                           "timestamps_nondecreasing_in_file_order":ordered,"activities":events,
                           "activity_sequence_sha256":seq_hash}
    if len(unique) < SAMPLE_SIZE:
        raise ValueError("Unexpected source prefix. Four distinct complete traces are required.")
    return {"title":"BPI Challenge 2019", "author":"B.F. van Dongen", "year":2019,
            "publisher":"4TU.Centre for Research Data", "version":1,
            "dataset":"https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
            "license":"https://creativecommons.org/licenses/by/4.0/",
            "range_source":URL, "range_start_inclusive":0,"range_end_inclusive":CAP-1,
            "source_range_sha256":digest(data), "complete_traces_in_range":len(parsed),
            "distinct_activity_sequences_in_range":len(unique),"traces":list(unique.values())[:SAMPLE_SIZE]}


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--verify",action="store_true",help="Compare a new range read against the saved projection.")
    verify = args.parse_args().verify
    result = extract(read_prefix())
    out = Path(__file__).with_name("real_traces.json")
    if verify:
        assert json.loads(out.read_text()) == result
    else:
        with out.open("x") as stream:
            stream.write(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(result["source_range_sha256"],result["complete_traces_in_range"],
          [trace["event_count"] for trace in result["traces"]])
