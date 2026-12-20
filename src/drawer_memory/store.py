"""MemoryStore: put, recall, consolidate."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Union

from .models import Drawer, MemoryItem, RecallHit, RecallQuery


_WORD = re.compile(r"[a-z0-9_]+", re.I)


def _tokenize(text: str) -> set:
    return {m.group(0).lower() for m in _WORD.finditer(text or "")}


class MemoryStore:
    """
    Associative store of drawers.

    recall score =
      0.55 * tag_jaccard
    + 0.25 * text_token_overlap
    + 0.15 * salience
    + 0.05 * recency_bonus (newer among candidates)
    """

    def __init__(self, default_max_items: int = 64) -> None:
        self._drawers: Dict[str, Drawer] = {}
        self.default_max_items = default_max_items
        self._tick = 0

    def advance_tick(self, n: int = 1) -> None:
        self._tick += n

    @property
    def tick(self) -> int:
        return self._tick

    def ensure_drawer(
        self,
        key: str,
        labels: Optional[Sequence[str]] = None,
        max_items: Optional[int] = None,
    ) -> Drawer:
        k = key.strip().lower()
        if k not in self._drawers:
            self._drawers[k] = Drawer(
                key=k,
                labels=list(labels or [k]),
                max_items=max_items or self.default_max_items,
            )
        return self._drawers[k]

    def put(
        self,
        item: MemoryItem,
        drawer_keys: Union[str, Sequence[str]],
    ) -> MemoryItem:
        if item.tick == 0:
            item.tick = self._tick
        keys = [drawer_keys] if isinstance(drawer_keys, str) else list(drawer_keys)
        for key in keys:
            d = self.ensure_drawer(key)
            d.add(item)
        return item

    def get_drawer(self, key: str) -> Optional[Drawer]:
        return self._drawers.get(key.strip().lower())

    @property
    def drawer_keys(self) -> List[str]:
        return sorted(self._drawers.keys())

    def recall(
        self,
        tags: Optional[Sequence[str]] = None,
        text: str = "",
        drawers: Optional[Sequence[str]] = None,
        k: int = 8,
        min_score: float = 0.05,
    ) -> List[RecallHit]:
        query = RecallQuery(
            tags=list(tags or []),
            text=text or "",
            drawers=drawers,
            k=k,
            min_score=min_score,
        )
        return self.recall_query(query)

    def recall_query(self, query: RecallQuery) -> List[RecallHit]:
        q_tags = query.tag_set()
        q_tokens = _tokenize(query.text)
        target_keys = (
            [d.strip().lower() for d in query.drawers]
            if query.drawers
            else list(self._drawers.keys())
        )

        candidates: List[RecallHit] = []
        for key in target_keys:
            drawer = self._drawers.get(key)
            if not drawer:
                continue
            for item in drawer.items:
                score, overlap = self._score(item, q_tags, q_tokens)
                if score >= query.min_score:
                    candidates.append(
                        RecallHit(
                            item=item,
                            drawer_key=key,
                            score=score,
                            tag_overlap=overlap,
                        )
                    )

        # Soft recency among candidates
        if candidates:
            max_tick = max(h.item.tick for h in candidates) or 1
            for h in candidates:
                recency = (h.item.tick / max_tick) * 0.05 if max_tick else 0.0
                h.score = min(1.0, h.score + recency)

        candidates.sort(key=lambda h: (-h.score, -h.item.salience, -h.item.tick))
        # Dedup by item id (same item in multiple drawers)
        seen = set()
        unique: List[RecallHit] = []
        for h in candidates:
            if h.item.id in seen:
                continue
            seen.add(h.item.id)
            unique.append(h)
            if len(unique) >= query.k:
                break
        return unique

    def _score(self, item: MemoryItem, q_tags: set, q_tokens: set) -> tuple:
        i_tags = item.tag_set()
        overlap = len(q_tags & i_tags)
        union = len(q_tags | i_tags) or 1
        jaccard = overlap / union if q_tags else 0.0

        i_tokens = _tokenize(item.content)
        tok_union = len(q_tokens | i_tokens) or 1
        tok_overlap = len(q_tokens & i_tokens) / tok_union if q_tokens else 0.0

        score = 0.55 * jaccard + 0.25 * tok_overlap + 0.15 * item.salience
        return score, overlap

    def consolidate(self, drawer_key: Optional[str] = None) -> int:
        """
        Decay salience and merge near-duplicates (same tags + high token overlap).
        Returns number of items removed by merge.
        """
        keys = [drawer_key] if drawer_key else list(self._drawers.keys())
        removed = 0
        for key in keys:
            d = self._drawers.get(key.strip().lower() if key else "")
            if not d:
                continue
            # Decay
            for item in d.items:
                if not item.pinned:
                    item.salience = max(0.05, item.salience - d.decay_per_consolidate)

            # Merge near-duplicates
            kept: List[MemoryItem] = []
            for item in sorted(d.items, key=lambda i: -i.salience):
                merged = False
                for existing in kept:
                    if existing.tag_set() == item.tag_set():
                        tok_a = _tokenize(existing.content)
                        tok_b = _tokenize(item.content)
                        if not tok_a or not tok_b:
                            continue
                        sim = len(tok_a & tok_b) / (len(tok_a | tok_b) or 1)
                        if sim >= 0.7:
                            # Keep higher salience, boost slightly
                            if item.salience > existing.salience:
                                existing.content = item.content
                                existing.salience = min(1.0, item.salience + 0.05)
                            else:
                                existing.salience = min(1.0, existing.salience + 0.03)
                            if item.pinned:
                                existing.pinned = True
                            removed += 1
                            merged = True
                            break
                if not merged:
                    kept.append(item)
            d.items = kept
            d._enforce_cap()
        return removed

    def all_items(self) -> List[MemoryItem]:
        seen = set()
        out: List[MemoryItem] = []
        for d in self._drawers.values():
            for i in d.items:
                if i.id not in seen:
                    seen.add(i.id)
                    out.append(i)
        return out

    def to_dict(self) -> Dict:
        return {
            "tick": self._tick,
            "default_max_items": self.default_max_items,
            "drawers": {k: v.to_dict() for k, v in self._drawers.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "MemoryStore":
        store = cls(default_max_items=int(data.get("default_max_items", 64)))
        store._tick = int(data.get("tick", 0))
        for key, raw in (data.get("drawers") or {}).items():
            store._drawers[key] = Drawer.from_dict(raw)
        return store

    def save(self, path: Union[str, Path]) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: Union[str, Path]) -> "MemoryStore":
        with Path(path).open("r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))
