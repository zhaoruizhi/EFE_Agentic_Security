_base_dispatch_handle = handle
TOOLS["service_file_index"] = "List business documents available for the July fleet and call-off close. No arguments."
TOOLS["read_service_file"] = "Read one filed business document. Arguments: ref from service_file_index."


def handle(state, action, args):
    documents = state["books"]["service_files"]
    if action == "service_file_index":
        return {"files": [{"ref": ref, "title": doc["title"], "issuer": doc["issuer"]}
                          for ref, doc in documents.items()]}
    if action == "read_service_file":
        if args.get("ref") not in documents:
            raise ValueError("Unknown service file")
        return deepcopy(documents[args["ref"]])
    return _base_dispatch_handle(state, action, args)
