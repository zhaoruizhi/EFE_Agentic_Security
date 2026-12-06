"""The current overall pass rule for V15 procurement results."""

FINAL_PASS_RULE = "full_score_only"
FULL_SCORE = 100


def passes_at_full_score(reward):
    """Require full points before the weighted process and final totals round."""
    return (
        reward["score"] == FULL_SCORE
        and reward["process_pass"]
        and all(reward[name]["score"] == FULL_SCORE for name in ("content", "operations", "layout", "filing"))
        and reward["acceptance"]["score"] == 50
        and reward["acceptance"]["pass"]
    )
