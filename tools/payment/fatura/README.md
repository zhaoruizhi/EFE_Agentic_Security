# Original FATURA payment task tools

`prepare.py` builds the five standalone `fatura-v1` task directories from `cases/` and the local `task/payment/F03_Payments/` collection. Each build copies exact original input bytes and retains the independent fixture registers. The task copies of `desk_service.py`, `payment-desk`, `grade.py` and the shell entrypoints come from this directory.

Build and check a new output directory with Python 3.11 or newer, Pillow, ReportLab and pypdf.

```sh
python3 tools/payment/fatura/prepare.py --out /tmp/payment-build --manifest /tmp/payment-manifest.json
python3 tools/payment/fatura/verify_bundle.py --manifest /tmp/payment-manifest.json --root /tmp/payment-build --corpus task/payment/F03_Payments
python3 -B tools/payment/fatura/controls.py
```

With Harbor 0.27.0 and Docker ready, use a fresh Docker-accessible trial directory.

```sh
python3 tools/payment/fatura/check_harbor.py \
  --root /tmp/payment-build --manifest /tmp/payment-manifest.json \
  --trials /tmp/payment-harbor-trials --result /tmp/payment-harbor-checks.json \
  --oracle-runs 5 --jobs 3
```

Use `--resume` with the same validated task set and trial directory to retain completed controls after an interruption. The emitted report records task checksums, accepted output hashes and verifier results. The `oracle` and `nop` agents are engineering controls. They do not measure model performance.
