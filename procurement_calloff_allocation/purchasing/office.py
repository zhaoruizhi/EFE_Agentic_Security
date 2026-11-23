native_handle = handle
TOOLS["commissioning_file"] = "List available office schedules, or return a named volume with {volume: title}. Live release acknowledgments enter the office during dispatch."

def handle(state, action, args):
    if action != "commissioning_file":
        return native_handle(state, action, args)
    library = state["books"]["commissioning_records"]
    if not args:
        return {"volumes": sorted(library)}
    name = args.get("volume")
    if name not in library:
        raise ValueError("Use a listed commissioning-file volume.")
    if name == "Release acknowledgments" and state["window"] == "planning":
        return {"awaiting_dispatch": True}
    return deepcopy(library[name])
