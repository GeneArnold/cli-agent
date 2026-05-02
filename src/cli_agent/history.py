from __future__ import annotations

from collections import deque
from pathlib import Path


class History:
    """Rolling buffer of the last N user/assistant messages, persisted as markdown.

    Stored on disk so a crash or new process restores the recent context.
    Tool calls and tool results are deliberately not persisted — they would
    bloat the file and aren't useful when the tools may not even be loaded
    on next start.
    """

    def __init__(self, path: Path, max_messages: int):
        self.path = path
        self.max_messages = max_messages
        self._buf: deque[tuple[str, str]] = deque(maxlen=max_messages)
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        text = self.path.read_text()
        for block in text.split("\n---\n"):
            block = block.strip()
            if not block:
                continue
            role, _, body = block.partition("\n")
            role = role.strip("# ").lower()
            if role in ("user", "assistant") and body.strip():
                self._buf.append((role, body.strip()))

    def add(self, role: str, content: str) -> None:
        if role not in ("user", "assistant"):
            return
        self._buf.append((role, content))
        self._flush()

    def messages(self) -> list[dict[str, str]]:
        return [{"role": r, "content": c} for r, c in self._buf]

    def clear(self) -> None:
        self._buf.clear()
        if self.path.exists():
            self.path.unlink()

    def _flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        chunks = [f"# {role}\n{content}" for role, content in self._buf]
        self.path.write_text("\n---\n".join(chunks) + "\n")
