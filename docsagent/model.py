"""Composite deseni: belge ağacı (Section = bileşik, Paragraph = yaprak)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterator


class DocComponent(ABC):
    @abstractmethod
    def to_text(self) -> str: ...

    def walk(self) -> Iterator["DocComponent"]:
        yield self


@dataclass
class Paragraph(DocComponent):
    text: str
    fmt: str = "md"   # kaynak biçimi: HTML üretiminde hangi adapter kullanılacak

    def to_text(self) -> str:
        return self.text


@dataclass
class Section(DocComponent):
    title: str
    level: int = 0
    children: list[DocComponent] = field(default_factory=list)

    def add(self, child: DocComponent) -> DocComponent:
        self.children.append(child)
        return child

    def to_text(self) -> str:
        return "\n\n".join(c.to_text() for c in self.children)

    def walk(self) -> Iterator[DocComponent]:
        yield self
        for c in self.children:
            yield from c.walk()
