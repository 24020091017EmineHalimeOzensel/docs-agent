"""Adapter deseni: farklı kaynak biçimleri (Markdown, AsciiDoc) -> ortak Section ağacı."""
from __future__ import annotations

import html as _html
import re
from abc import ABC, abstractmethod
from pathlib import Path

import markdown as _md

from .model import Paragraph, Section


class SourceAdapter(ABC):
    fmt = "md"
    extensions: tuple = ()
    heading_re: re.Pattern
    fence_prefixes: tuple = ()

    def parse(self, text: str, name: str) -> Section:
        root = Section(title=name, level=0)
        stack = [root]
        buf: list[str] = []
        in_fence = False

        def flush() -> None:
            para = "\n".join(buf).strip()
            if para:
                stack[-1].add(Paragraph(para, self.fmt))
            buf.clear()

        for line in text.splitlines():
            if line.startswith(self.fence_prefixes):
                in_fence = not in_fence
            m = None if in_fence else self.heading_re.match(line)
            if m:
                flush()
                level = len(m.group(1))
                while stack[-1].level >= level:
                    stack.pop()
                sec = Section(m.group(2).strip(), level)
                stack[-1].add(sec)
                stack.append(sec)
            elif not line.strip() and not in_fence:
                flush()
            else:
                buf.append(line)
        flush()
        return root

    @abstractmethod
    def to_html(self, text: str) -> str:
        """Bu biçime ait bir paragraf bloğunu HTML'e çevirir."""


class MarkdownAdapter(SourceAdapter):
    extensions = (".md", ".markdown")
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
    fence_prefixes = ("```", "~~~")

    def to_html(self, text: str) -> str:
        return _md.markdown(text, extensions=["fenced_code", "tables", "sane_lists"])


class AsciiDocAdapter(SourceAdapter):
    extensions = (".adoc", ".asciidoc")
    heading_re = re.compile(r"^(={1,6})\s+(.+)$")
    fence_prefixes = ("----",)
    fmt = "adoc"

    def to_html(self, text: str) -> str:
        out = []
        for i, part in enumerate(re.split(r"^-{4,}\s*$", text, flags=re.M)):
            part = part.strip("\n")
            if not part.strip():
                continue
            if i % 2:                                   # ---- ile çevrili listeleme bloğu
                out.append("<pre><code>" + _html.escape(part) + "</code></pre>")
            else:
                out.append(self._text_block(part))
        return "\n".join(out)

    @staticmethod
    def _inline(t: str) -> str:
        t = _html.escape(t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"<strong>\1</strong>", t)
        return re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", t)

    def _text_block(self, part: str) -> str:
        lines = [l for l in part.splitlines() if l.strip()]
        if all(l.lstrip().startswith(("* ", "- ")) for l in lines):
            return "<ul>" + "".join(f"<li>{self._inline(l.lstrip()[2:])}</li>" for l in lines) + "</ul>"
        return "<p>" + self._inline(" ".join(l.strip() for l in lines)) + "</p>"


ADAPTERS: list[SourceAdapter] = [MarkdownAdapter(), AsciiDocAdapter()]


def adapter_for(fmt: str) -> SourceAdapter:
    return next(a for a in ADAPTERS if a.fmt == fmt)


def get_adapter(path: Path):
    for a in ADAPTERS:
        if path.suffix.lower() in a.extensions:
            return a
    return None


def load_docs(root: Path) -> list[Section]:
    docs = []
    for p in sorted(root.rglob("*")):
        adapter = get_adapter(p) if p.is_file() else None
        if adapter:
            docs.append(adapter.parse(p.read_text(encoding="utf-8-sig"),
                                      p.relative_to(root).as_posix()))
    return docs
