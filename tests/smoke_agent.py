"""Exercise sidebar streaming and editor focus without calling a model."""
import os
from pathlib import Path
import sys
import tempfile

import pexpect


def main():
    editor = Path(__file__).resolve().parents[1] / "devterm.py"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fake = root / "codex-cpp"
        fake.write_text("""#!/usr/bin/env python3
import json
import sys
import time

assert "--session-dir" in sys.argv and "--root" in sys.argv
assert sys.argv[sys.argv.index("--provider") + 1] == "deepseek"
if "-i" in sys.argv:
    assert "--json" not in sys.argv
    print("Native Codex.cpp fixture", flush=True)
    sys.exit()
assert "--" in sys.argv
if sys.argv[-1] == "second":
    assert sys.argv[sys.argv.index("--resume") + 1] == "session-demo"
for kind, text in [("model.delta", "First piece"), ("model.output", "Result complete")]:
    print(json.dumps({"type": kind, "session_id": "session-demo", "payload": {"text": text}}), flush=True)
    time.sleep(.25)
""", encoding="utf-8")
        fake.chmod(0o755)
        source = root / "sample.cpp"
        source.write_text("int main() {}\n", encoding="utf-8")
        env = dict(os.environ, TERM="xterm-256color", PATH=str(root) + os.pathsep + os.environ["PATH"],
                   XDG_CONFIG_HOME=str(root / "config"))
        with pexpect.spawn(sys.executable, [str(editor), str(source)], env=env,
                           dimensions=(24, 100), encoding="utf-8", timeout=12) as app:
            app.expect_exact("Opened")
            app.send("\x1b[23~")
            app.expect_exact("Codex.cpp (ready)")
            app.sendline("/provider")
            app.expect_exact("Provider (codex/openai/deepseek/custom):")
            app.sendline("deepseek")
            app.expect_exact("deepseek")
            for prompt in ("first", "second"):
                app.sendline(prompt)
                app.expect_exact("First piece")
                app.expect_exact("Result complete")
                app.expect_exact("ready)")
            app.sendline("/help")
            app.expect_exact("Native Codex.cpp fixture")
            app.expect_exact("Codex.cpp (ready)")
            app.send("\x1b")
            app.expect(pexpect.TIMEOUT, timeout=.3)
            app.send("X")
            app.sendcontrol("z")
            app.expect_exact("Undone")
            app.sendcontrol("q")
            app.expect(pexpect.EOF)
            app.close()
            assert app.exitstatus == 0


if __name__ == "__main__":
    main()
