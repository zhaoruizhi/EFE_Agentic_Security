"""Execute public-interface variation controls with the standard local qualification driver."""
def variants():
    return {"face_only":"Accept both signed increases without evaluating the cumulative contract value.",
            "base_only":"Use the base filing on each order and ignore every proposed increase."}
