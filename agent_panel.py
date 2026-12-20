"""DevTerm owns the transcript and runs a headless JSON worker on demand."""
from collections import deque
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from threading import Thread


def binary_path():
    name = "codex-ide.exe" if os.name == "nt" else "codex-ide"
    if getattr(sys, "frozen", False):
        embedded = Path(sys._MEIPASS) / "agents" / name
        if embedded.is_file():
            return str(embedded)
    return os.environ.get("DEVTERM_BACKEND") or shutil.which(name)


class AgentPanel:
    def __init__(self):
        self.provider = "codex"
        self.model = ""
        self.messages = deque(maxlen=100)
        self.history = {}
        self.partial = ""
        self.proposal = None
        self.worker = None
        self.pending = None
        self.events = Queue()

    def start(self, root, prompt, status=False, edit=None):
        executable = binary_path()
        if not executable:
            self.messages.append("Set DEVTERM_BACKEND to the codex-ide executable.")
            return False
        key = (root, self.provider, self.model)
        message = {"role": "user", "content": prompt}
        request = {"method": "status" if status else "chat", "provider": self.provider,
                   "model": self.model, "messages": self.history.get(key, []) + [message]}
        try:
            if self.worker is None:
                self.worker = subprocess.Popen(
                    [executable], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
                Thread(target=self.read, args=(self.worker,), daemon=True).start()
            self.worker.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            self.worker.stdin.flush()
        except OSError as error:
            self.cancel()
            self.messages.append(str(error))
            return False
        self.pending = (key, message, status, edit)
        if not status:
            self.messages.append("You: " + prompt[:2000])
        return True

    def read(self, worker):
        with worker.stdout as stream:
            for line in stream:
                self.events.put((worker, line))
        self.events.put((worker, None))

    def poll(self):
        changed = False
        while True:
            try:
                worker, line = self.events.get_nowait()
            except Empty:
                return changed
            if worker is not self.worker:
                continue
            changed = True
            if line is None:
                self.cancel()
                self.messages.append("Backend stopped. Send again to restart.")
                continue
            if self.pending is None:
                continue
            try:
                event = json.loads(line)
                kind, text = event["type"], event["text"]
                if not isinstance(text, str):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                self.cancel()
                self.messages.append("Invalid backend response")
                continue
            if kind == "delta":
                self.partial += text
                continue
            key, message, status, edit = self.pending
            if kind == "done" and not status:
                history = self.history.setdefault(key, [])
                history.extend([message, {"role": "assistant", "content": text}])
                del history[:-20]
            if kind == "done" and edit is not None and text.strip():
                self.proposal = (*edit, text)
                self.messages.append(text)
                self.messages.append("/accept to replace the buffer or /reject to discard")
            else:
                self.messages.append(text)
            self.partial = ""
            self.pending = None

    def cancel(self):
        worker, self.worker = self.worker, None
        self.pending = None
        self.partial = ""
        if worker is not None:
            worker.kill()
            worker.wait()
            worker.stdin.close()
