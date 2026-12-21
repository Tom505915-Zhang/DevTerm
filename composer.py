"""Sidebar composer. Folded pastes and file references occupy one editing position."""
from dataclasses import dataclass
import os
from pathlib import Path
import re


@dataclass
class Token:
    label: str
    text: str
    path: Path | None = None


COMMANDS = {
    "/title": "Sidebar title", "/statusline": "Toggle sidebar status", "/mouse": "Toggle mouse",
    "/clear": "New conversation",
    "/provider": "Choose provider", "/model": "Set model", "/status": "Show connection",
    "/new": "Clear chat", "/file": "Ask about buffer", "/edit": "Suggest edits",
    "/accept": "Apply edit", "/reject": "Discard edit", "/terminal": "Request command",
    "/result": "Share terminal output", "/help": "Show commands",
}


NATIVE_COMMANDS = {
    "/web": "Web interface", "/team": "Team settings", "/settings": "Codex settings", "/undo": "Undo agent file change",
    "/copy": "Copy response", "/memory": "Project memory", "/personality": "Communication style",
    "/plugin-permissions": "Plugin permissions", "/update": "Check runtime updates",
    "/sessions": "List sessions", "/resume": "Resume session", "/fork": "Fork session",
    "/rename": "Rename session", "/archive": "Archive session", "/delete": "Delete session",
    "/continue": "Continue turn", "/compact": "Compact context", "/review": "Review changes",
    "/diff": "Show changes", "/plan": "Toggle planning", "/goal": "Set goal",
    "/design": "Design mode", "/permissions": "Permission profile", "/init": "Create AGENTS.md",
    "/mention": "Attach file", "/image": "Attach image", "/mcp": "MCP servers",
    "/plugins": "List plugins", "/plugin": "Plugin controls", "/skills": "Skills",
    "/auth": "Authentication", "/login": "Sign in", "/logout": "Sign out",
    "/history": "Conversation history", "/quit": "Close session",
}
COMMANDS.update(NATIVE_COMMANDS)


class Composer:
    def __init__(self):
        self.items = []
        self.pos = 0
        self.choice = 0
        self.hidden = False
        self.files = None
        self.root = None

    def insert(self, text):
        items = list(text) if isinstance(text, str) else [text]
        self.items[self.pos:self.pos] = items
        self.pos += len(items)
        self.changed()

    def changed(self):
        self.hidden = False
        self.choice = 0

    def paste(self, raw):
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        count = len(text.splitlines())
        if count > 10 or len(text) > 1000:
            self.insert(Token(f"[Pasted {count} Lines]", text))
        else:
            self.insert(text)

    def display(self, end=None):
        return "".join(i.label if isinstance(i, Token) else i for i in self.items[:end])

    def expand(self, root):
        parts, attachments = [], []
        for item in self.items:
            if isinstance(item, str):
                parts.append(item)
                continue
            parts.append(item.text)
            if item.path:
                path = item.path.resolve(strict=True)
                if not path.is_relative_to(root.resolve()) or not path.is_file() or path.stat().st_size > 131072:
                    raise ValueError("Reference must be a project file up to 128 KiB")
                text = path.read_text(encoding="utf-8")
                if "\0" in text:
                    raise ValueError("Binary file")
                attachments.append(item.label + "\n" + text)
        return "".join(parts) + "".join("\n\n" + a for a in attachments)

    def menu(self, root, models=()):
        if self.hidden:
            return []
        prefix = self.display(self.pos)
        if prefix.startswith("/") and not any(c.isspace() for c in prefix):
            return sorted(((cmd, desc) for cmd, desc in COMMANDS.items() if cmd.startswith(prefix)),
                          key=lambda item: item[0] != prefix)
        if prefix.startswith("/model "):
            return [("/model " + name, "") for name in models if prefix[7:].casefold() in name.casefold()]
        if prefix.startswith("/provider "):
            return [("/provider " + name, "") for name in ("codex","openai","deepseek","custom")
                    if ("/provider " + name).startswith(prefix)]
        match = re.search(r"(?<!\S)@(\S*)$", prefix)
        if not match:
            return []
        if self.files is None or root != self.root:
            self.root = root
            self.files = []
            for folder, dirs, names in os.walk(root):
                dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in ("node_modules","build","__pycache__"))
                for name in sorted(names):
                    path = Path(folder) / name
                    if not name.startswith(".") and not path.is_symlink() and path.is_file():
                        self.files.append(path.relative_to(root).as_posix())
                    if len(self.files) >= 3000:
                        break
                if len(self.files) >= 3000:
                    break
        return [("@" + f, "") for f in self.files if match[1].casefold() in f.casefold()]

    def choose(self, root, name):
        start = self.pos - len(self.display(self.pos).rsplit("@", 1)[-1]) - 1 if name.startswith("@") else 0
        del self.items[start:self.pos]
        self.pos = start
        if name.startswith("@"):
            self.insert(Token(name, name, root / name[1:]))
            self.insert(" ")
        else:
            self.insert(name + (" " if name in ("/provider","/model","/edit","/file","/terminal","/rename","/resume","/goal","/mention","/image","/permissions") else ""))
            self.hidden = name not in ("/provider", "/model")
