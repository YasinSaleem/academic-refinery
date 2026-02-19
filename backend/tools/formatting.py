def apply_bold(state: dict, paragraph_id: int, enable: bool):
    for run in state["paragraphs"][paragraph_id]["runs"]:
        run["bold"] = bool(enable)
    return state


def apply_italic(state: dict, paragraph_id: int, enable: bool):
    for run in state["paragraphs"][paragraph_id]["runs"]:
        run["italic"] = bool(enable)
    return state


def change_font_size(state: dict, paragraph_id: int, size: float):
    for run in state["paragraphs"][paragraph_id]["runs"]:
        run["size"] = float(size)
    return state
