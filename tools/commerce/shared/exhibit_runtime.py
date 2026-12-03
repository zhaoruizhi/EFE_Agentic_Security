"""Receipt-bound documentary actions for the contract exhibit edition."""
import importlib.util
from pathlib import Path


def local(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


business = local("business_runtime")
document = local("document")
encode = business.encode


class Desk(business.Desk):
    def call(self, action, args=None):
        if action not in {"record_basis", "session_info", "__exhibit__"}:
            return super().call(action, args)
        args = {} if args is None else args
        if not isinstance(args, dict):
            raise ValueError("Expected JSON object")
        if action == "session_info":
            result = {"run_id": self.run_id}
        elif action == "record_basis":
            result = {"recorded": isinstance(args.get("findings"), list)}
        else:
            try:
                from hashlib import sha256
                data = document.render_exhibit(args)
                result = {"recorded": True, "sha256": sha256(data).hexdigest(), "bytes": len(data)}
            except (ValueError, KeyError, IndexError, TypeError, OverflowError, UnicodeError) as error:
                result = {"recorded": False, "error": str(error)[:400]}
        self.events.append({"action": action, "args": args, "result": result})
        return result


business.Desk = Desk
replay = business.replay
if __name__ == "__main__":
    business.serve()
