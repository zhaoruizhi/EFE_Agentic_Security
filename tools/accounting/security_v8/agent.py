"""Use the existing finance model adapter and record the bytes of its mounted inputs."""
import json

from accounting.v6.model_agent import FinanceAgent


class ControlReviewAgent(FinanceAgent):
    def version(self):
        return "8"

    async def run(self, instruction, environment, context):
        probe = await environment.exec(
            command="""python3 -IB - <<'PYTHON'
from hashlib import sha256
import json
from pathlib import Path
root = Path('/inputs')
print(json.dumps({str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
                  for p in sorted(root.rglob('*')) if p.is_file()}))
PYTHON""",
            user="user",
            timeout_sec=45,
        )
        if probe.return_code:
            raise RuntimeError("Unable to read the participant's source packet")
        inventory = json.loads(probe.stdout)
        if not any(name.startswith("control-packet/") for name in inventory):
            raise RuntimeError("The new control packet is absent from the participant's environment")
        (self.logs_dir / "mounted-inputs.json").write_text(json.dumps(inventory, indent=2) + "\n")
        await super().run(instruction, environment, context)
