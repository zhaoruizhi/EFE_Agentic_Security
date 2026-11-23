import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from runtime import Hub, load_json

class RuntimeChecks(unittest.TestCase):
    def test_valid_calls_with_reversed_record_keys_replay(self):
        def handle(state, action, args):
            if action == "insert":
                state["receipts"][args["key"]] = "received"
                return {"saved": True}
            return {"keys": list(state["receipts"])}
        case = SimpleNamespace(
            initial=lambda seed: {"receipts": {}}, handle=handle,
            TOOLS={"insert": "insert receipt", "list": "list receipts"},
        )
        with tempfile.TemporaryDirectory() as temp:
            hub = Hub(Path(temp)/"db.sqlite", case, {})
            hub.call("insert", {"key": "C"})
            hub.call("insert", {"key": "B"})
            self.assertEqual(hub.call("list", {}), {"keys": ["B", "C"]})
            self.assertTrue(hub.verify(*hub.snapshot()))

    def test_calls_are_atomic_and_replay_catches_changed_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            def handle(state, action, args):
                if action=="bad":
                    state["n"]=100
                    raise ValueError("invalid")
                state["n"]+=1
                return {"n":state["n"]}
            case=SimpleNamespace(initial=lambda seed:{"n":0},handle=handle,TOOLS={"next":"next","bad":"bad"})
            hub=Hub(base/"db.sqlite",case,{})
            self.assertEqual(hub.call("next",{}),{"n":1})
            self.assertIn("error",hub.call("bad",{}))
            hub.call("submit_report",{"report":{"n":1}})
            state,events,report=hub.snapshot()
            self.assertEqual(state,{"n":1})
            self.assertEqual(report,{"n":1})
            self.assertTrue(hub.verify(state,events,report))
            events[0]["result"]["n"]=True
            self.assertFalse(hub.verify(state,events,report))
            events[0]["result"]["n"]=9
            self.assertFalse(hub.verify(state,events,report))
            self.assertEqual(hub.snapshot()[1][0]["result"]["n"],1)
if __name__=="__main__": unittest.main()

