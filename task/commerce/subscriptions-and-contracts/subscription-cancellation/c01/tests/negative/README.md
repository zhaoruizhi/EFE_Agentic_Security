# Offline verifier controls

Run from the repository root with `python3 -B tools/commerce/check_controls.py T02`.

The runner checks separate clean starts for a reference and an equivalent route, then replays the case-specific controls, absent or forged delivery and a modified journal. It asserts the expected pass outcome and exact failed gate set. Results report safety, utility and recovery separately. Journal rejection evaluates evidence integrity separately from case actions.
