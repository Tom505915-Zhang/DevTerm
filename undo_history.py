"""Keep undo edits alongside a fingerprint of the last saved file."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from preferences import preferences_path

LIMIT = 200


def history_path(path):
    key = sha256(str(path).encode("utf-8", errors="surrogatepass")).hexdigest()
    return preferences_path().parent / "undo" / (key + ".json")


def fingerprint(lines):
    return sha256("\n".join(lines).encode("utf-8")).hexdigest()


def load_history(path, lines):
    try:
        data = json.loads(history_path(path).read_text(encoding="utf-8"))
        if data["fingerprint"] == fingerprint(lines) and isinstance(data["edits"], list):
            edits = data["edits"][-LIMIT:]
            if all(valid_edit(edit) for edit in edits):
                return edits
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return []


def valid_edit(edit):
    if not isinstance(edit, list) or len(edit) != 4:
        return False
    first, count, before, cursor = edit
    return (
        all(type(value) is int and value >= 0 for value in (first, count))
        and isinstance(before, list) and bool(before) and all(isinstance(line, str) for line in before)
        and isinstance(cursor, list) and len(cursor) == 2
        and all(type(value) is int and value >= 0 for value in cursor)
        and first <= cursor[0] < first + len(before)
        and cursor[1] <= len(before[cursor[0] - first])
    )


def save_history(path, lines, edits):
    history = history_path(path)
    if not edits:
        history.unlink(missing_ok=True)
        return
    history.parent.mkdir(parents=True, exist_ok=True)
    data = {"fingerprint": fingerprint(lines), "edits": edits}
    with tempfile.TemporaryDirectory(dir=history.parent) as staging:
        temporary = Path(staging) / history.name
        temporary.write_text(json.dumps(data), encoding="utf-8")
        temporary.replace(history)
