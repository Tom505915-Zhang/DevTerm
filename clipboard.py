"""Desktop clipboard commands available to the current terminal session."""
import os
import shutil


def linux_clipboard_commands(*, paste):
    if os.environ.get("WAYLAND_DISPLAY"):
        command = ["wl-paste", "--no-newline"] if paste else ["wl-copy"]
        if shutil.which(command[0]):
            yield command
    if os.environ.get("DISPLAY"):
        commands = (
            ["xclip", "-selection", "clipboard", "-o" if paste else "-i"],
            ["xsel", "--clipboard", "--output" if paste else "--input"],
        )
        for command in commands:
            if shutil.which(command[0]):
                yield command
