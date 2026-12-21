"""DevTerm owns the transcript and runs a headless JSON worker on demand."""
from collections import deque
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import tempfile
import signal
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
        self.command = None
        self.process = None
        self.result = None
        self.models = []
        self.picker = False
        self.permissions = "workspace-write"
        self.title = "Codex.cpp"
        self.statusline = True
        self.runtime = None
        self.runtime_key = None
        self.approval = None
        self.dialog = None
        self.first_turn = None

    def write_runtime(self, line):
        try:
            self.runtime.stdin.write(line + "\n")
            self.runtime.stdin.flush()
            return True
        except OSError as error:
            self.close_runtime()
            self.messages.append(str(error))
            return False

    def session(self, root, prompt, display=None):
        if self.pending or self.command:
            return False
        key = (root, self.provider, self.model)
        if key != self.runtime_key:
            self.close_runtime()
        if self.runtime is None:
            executable = binary_path()
            if not executable:
                self.messages.append("Set DEVTERM_BACKEND to codex-ide")
                return False
            args = [executable, "--ide-session", "--ui", "plain", "--interactive",
                    "--provider", self.provider]
            if self.model:
                args.extend(["--model", self.model])
            try:
                self.runtime = subprocess.Popen(args, cwd=root, stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
                    errors="replace", start_new_session=os.name != "nt",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except OSError as error:
                self.messages.append(str(error))
                return False
            self.runtime_key = key
            self.first_turn = prompt
            Thread(target=self.read, args=(self.runtime,), daemon=True).start()
        elif not self.write_runtime(json.dumps(prompt, ensure_ascii=False)):
            return False
        self.pending = self.runtime
        self.messages.append("› " + (display or prompt)[:2000])
        return True

    def close_runtime(self):
        if self.runtime is not None:
            if self.pending is self.runtime or isinstance(self.pending, tuple):
                self.pending = None
            self.stop_process(self.runtime)
            self.runtime.stdin.close()
        self.runtime = self.runtime_key = self.first_turn = self.approval = self.dialog = None
        self.permissions = "workspace-write"

    def runtime_request(self, **request):
        if self.pending or not self.runtime:
            return False
        self.pending = self.runtime
        return self.write_runtime(json.dumps(request, ensure_ascii=False))

    def set_models(self, text):
        self.models = sorted({m for m in text.splitlines() if m.isprintable() and m.strip()})
        if not self.models:
            self.messages.append("No models returned. Enter /model NAME.")

    def runtime_event(self, line):
        if line is None:
            if self.partial:
                self.messages.append(self.partial)
            self.partial = ""
            self.messages.append("Session ended")
            self.close_runtime()
            return
        try:
            event = json.loads(line)
            kind, text = event["type"], event["text"]
        except (ValueError, KeyError, TypeError):
            self.messages.append(line.rstrip())
            return
        if kind == "delta":
            self.partial = (self.partial + text)[-100000:]
        elif kind in ("choose", "form"):
            self.dialog = (kind, json.loads(text))
        elif kind == "picker":
            self.picker = True
        elif kind == "profile":
            profile = json.loads(text)
            self.provider, self.model = profile["provider"], profile["model"]
            self.runtime_key = (self.runtime_key[0], self.provider, self.model)
            self.models = []
        elif kind == "models":
            self.set_models(text)
        elif kind == "permissions":
            self.permissions = text
        elif kind == "approval":
            self.approval = text
            self.messages.extend([self.partial, text, "Ctrl+G approve once · Ctrl+C reject"])
            self.partial = ""
        elif kind == "ready":
            if self.partial:
                self.messages.append(self.partial.rstrip())
            self.partial = ""
            if self.first_turn is not None:
                self.write_runtime(json.dumps(self.first_turn, ensure_ascii=False))
                self.first_turn = None
            else:
                self.pending = None

    def start(self, root, prompt, status=False, edit=None, display=None, terminal=False, catalog=False):
        if self.pending or self.command:
            return False
        if catalog and self.runtime_key == (root, self.provider, self.model):
            return self.runtime_request(method="models")
        if terminal:
            display = "/terminal " + prompt
            shell = "cmd.exe" if os.name == "nt" else "/bin/sh"
            prompt = (f"Suggest one single-line {shell} command for {root}. "
                      "Return only the raw command without Markdown. Task: " + prompt)
        executable = binary_path()
        if not executable:
            self.messages.append("Set DEVTERM_BACKEND to the codex-ide executable.")
            return False
        key = (root, self.provider, self.model)
        if catalog:
            self.models = []
        message = {"role": "user", "content": prompt}
        request = {"method": "models" if catalog else "status" if status else "chat", "provider": self.provider,
                   "model": self.model, "messages": self.history.get(key, []) + [message]}
        if catalog:
            request.pop("messages")
        elif self.runtime_key == key and not status:
            if not self.runtime_request(**request):
                return False
            self.pending = (key, message, status, edit, terminal)
            self.messages.append("› " + (display or prompt)[:2000])
            return True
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
        self.pending = (key, message, status, edit, terminal)
        if not status and not catalog:
            self.messages.append("› " + (display or prompt)[:2000])
        return True

    def run_command(self):
        key, command = self.command
        self.command_key = key
        self.result = None
        self.command = None
        try:
            with tempfile.TemporaryFile() as output:
                process = subprocess.Popen(command, shell=True, cwd=key[0], stdin=subprocess.DEVNULL,
                                           stdout=output, stderr=subprocess.STDOUT,
                                           start_new_session=os.name != "nt")
                self.process = process
                self.pending = process
                Thread(target=self.wait_command, args=(process, os.dup(output.fileno())), daemon=True).start()
        except OSError as error:
            self.messages.append(str(error))

    def wait_command(self, process, fd):
        with os.fdopen(fd, "rb") as output:
            try:
                process.wait(timeout=30)
                status = f"Exit {process.returncode}"
            except subprocess.TimeoutExpired:
                self.stop_process(process)
                status = "Timed out"
            output.seek(0)
            data = output.read(16385)
            result = status + "\n" + data[:16384].decode("utf-8", "replace")
            if len(data) > 16384:
                result += "\n[truncated]"
            self.events.put((process, result))

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                process.kill()
            process.wait()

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
            if worker is self.runtime and (line is None or not isinstance(self.pending, tuple)):
                self.runtime_event(line)
                changed = True
                continue
            if worker is self.process:
                self.process = self.pending = None
                self.messages.append(line)
                self.messages.append("Use /result to share this output with the model.")
                self.result = (self.command_key, line)
                changed = True
                continue
            if worker is not self.worker and worker is not self.runtime:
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
            if kind == "models":
                self.set_models(text)
                self.pending = None
                continue
            if kind == "delta":
                self.partial += text
                continue
            key, message, status, edit, terminal = self.pending
            if kind == "done" and not status:
                history = self.history.setdefault(key, [])
                history.extend([message, {"role": "assistant", "content": text}])
                del history[:-20]
            if kind == "done" and terminal:
                command = text.strip()
                if command and command.isprintable() and len(command) <= 1000 and not command.startswith("```"):
                    self.command = (key, command)
                    self.messages.extend([f"Directory: {key[0]}", "$ " + command,
                                          "Ctrl+G run once · Ctrl+C reject"])
                else:
                    self.messages.append("Expected one printable shell command. Request again.")
            elif kind == "done" and edit is not None and text.strip():
                self.proposal = (*edit, text)
                self.messages.append(text)
                self.messages.append("/accept to replace the buffer or /reject to discard")
            else:
                self.messages.append(text)
            self.partial = ""
            self.pending = self.runtime if worker is self.runtime else None

    def cancel(self):
        self.close_runtime()
        self.command = None
        if self.process:
            self.stop_process(self.process)
            self.process = None
        worker, self.worker = self.worker, None
        self.pending = None
        self.partial = ""
        if worker is not None:
            worker.kill()
            worker.wait()
            worker.stdin.close()
