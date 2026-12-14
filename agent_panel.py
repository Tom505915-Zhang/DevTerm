"""Run the pinned Codex.cpp CLI and consume its streamed JSON events."""
from collections import deque
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
import sys
from threading import Thread

from preferences import preferences_path


def binary_path(*, bundled_only=False):
    name = "codex-cpp.exe" if os.name == "nt" else "codex-cpp"
    if directory := getattr(sys, "_MEIPASS", None):
        embedded = Path(directory) / "agents" / name
        if embedded.is_file():
            return str(embedded)
    return None if bundled_only else shutil.which(name)


def agent_environment(*, interactive=False):
    environment = dict(os.environ)
    if not interactive:
        environment.update(NO_COLOR="1", TERM="dumb")
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        original = environment.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            environment.pop("LD_LIBRARY_PATH", None)
        else:
            environment["LD_LIBRARY_PATH"] = original
    return environment


class AgentPanel:
    def __init__(self):
        self.sessions = {}
        self.provider = None
        self.messages = deque(maxlen=100)
        self.events = Queue()
        self.process = None
        self.partial = ""

    def start(self, root, prompt):
        if self.process is not None:
            return
        self.messages.append("You: " + prompt)
        executable = binary_path()
        if not executable:
            self.messages.append("Codex.cpp is unavailable. Install it or use a bundled build.")
            return
        args = self.arguments(executable, root, "--json")
        journal = preferences_path().parent / "agent"
        try:
            journal.mkdir(parents=True, exist_ok=True)
            self.process = subprocess.Popen(
                [*args, "--", prompt], cwd=root, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                errors="replace", env=agent_environment(),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0,
            )
        except OSError as error:
            self.messages.append(f"Could not start Codex.cpp: {error}")
            return
        Thread(target=self.read, args=(self.process, root), daemon=True).start()

    def arguments(self, executable, root, *mode):
        journal = preferences_path().parent / "agent"
        args = [executable, *mode, "--root", str(root), "--session-dir", str(journal),
                "--sandbox", "workspace-write", "--approval", "on-request"]
        if self.provider:
            args.extend(["--provider", self.provider])
        if session := self.sessions.get(root):
            args.extend(["--resume", session])
        return args

    def read(self, process, root):
        try:
            with process.stdout as stream:
                for line in stream:
                    self.events.put((root, line.rstrip("\n")))
        finally:
            self.events.put((root, process.wait()))

    def poll(self):
        changed = False
        while True:
            try:
                root, event = self.events.get_nowait()
            except Empty:
                return changed
            changed = True
            if isinstance(event, int):
                if self.partial:
                    self.messages.append(self.partial)
                    self.partial = ""
                if event:
                    self.messages.append(f"Codex.cpp exited with status {event}.")
                self.process = None
                continue
            try:
                event = json.loads(event)
            except ValueError:
                if event:
                    self.messages.append(event[:4000])
                continue
            if not isinstance(event, dict):
                continue
            session = event.get("session_id", "")
            if isinstance(session, str) and re.fullmatch(r"session-[A-Za-z0-9_-]+", session):
                self.sessions[root] = session
            payload = event.get("payload")
            if not isinstance(payload, dict):
                continue
            kind = event.get("type")
            if kind == "model.delta":
                self.partial = (self.partial + str(payload.get("text", "")))[-16000:]
            elif kind == "model.output":
                result = str(payload.get("text") or self.partial)
                if result:
                    self.messages.append(result[-16000:])
                self.partial = ""
            elif kind == "error":
                self.messages.append(str(payload.get("message", "Codex.cpp reported an error."))[:4000])

    def cancel(self):
        if self.process is not None and self.process.poll() is None:
            try:
                self.process.kill()
            except OSError:
                return
            self.messages.append("Stopped Codex.cpp.")
