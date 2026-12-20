"""Data models for drawer memory."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence
import time
import uuid


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class MemoryItem:
    """One memory unit: fact, rule fragment, episode summary, or preference."""

    content: str
    tags: List[str] = field(default_factory=list)
    salience: float = 0.5  # 0..1 importance
    tick: int = 0
    source: str = "system"  # rules | session | player | system
    pinned: bool = False
    id: str = field(default_factory=_new_id)
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.tags = sorted({t.strip().lower() for t in (self.tags or []) if t and t.strip()})
        self.salience = max(0.0, min(1.0, float(self.salience)))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryItem":
        known = {
            "content", "tags", "salience", "tick", "source",
            "pinned", "id", "created_at", "metadata",
        }
        filtered = {k: v for k, v in data.items() if k in known}
        filtered.setdefault("tags", [])
        filtered.setdefault("metadata", {})
        return cls(**filtered)

    def tag_set(self) -> set:
        return set(self.tags)


@dataclass
class Drawer:
    """Named compartment with a hard capacity."""

    key: str
    labels: List[str] = field(default_factory=list)
    max_items: int = 64
    items: List[MemoryItem] = field(default_factory=list)
    decay_per_consolidate: float = 0.02

    def __post_init__(self) -> None:
        self.key = self.key.strip().lower()
        self.labels = sorted({t.strip().lower() for t in (self.labels or []) if t})

    def add(self, item: MemoryItem) -> None:
        # Replace same id if present
        self.items = [i for i in self.items if i.id != item.id]
        self.items.append(item)
        self._enforce_cap()

    def _enforce_cap(self) -> None:
        if len(self.items) <= self.max_items:
            return
        # Drop lowest salience non-pinned first, then oldest
        pinned = [i for i in self.items if i.pinned]
        free = [i for i in self.items if not i.pinned]
        free.sort(key=lambda i: (i.salience, i.created_at))
        overflow = len(self.items) - self.max_items
        drop_ids = {i.id for i in free[:overflow]}
        self.items = [i for i in self.items if i.id not in drop_ids] if drop_ids else self.items
        # If still over (too many pinned), keep newest pinned
        if len(self.items) > self.max_items:
            self.items.sort(key=lambda i: i.created_at, reverse=True)
            self.items = self.items[: self.max_items]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "labels": list(self.labels),
            "max_items": self.max_items,
            "decay_per_consolidate": self.decay_per_consolidate,
            "items": [i.to_dict() for i in self.items],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Drawer":
        d = cls(
            key=data["key"],
            labels=list(data.get("labels") or []),
            max_items=int(data.get("max_items", 64)),
            decay_per_consolidate=float(data.get("decay_per_consolidate", 0.02)),
        )
        for raw in data.get("items") or []:
            d.items.append(MemoryItem.from_dict(raw))
        return d


@dataclass
class RecallQuery:
    tags: Sequence[str] = field(default_factory=list)
    text: str = ""
    drawers: Optional[Sequence[str]] = None  # None = all
    min_score: float = 0.05
    k: int = 8

    def tag_set(self) -> set:
        return {t.strip().lower() for t in self.tags if t and t.strip()}


@dataclass
class RecallHit:
    item: MemoryItem
    drawer_key: str
    score: float
    tag_overlap: int
