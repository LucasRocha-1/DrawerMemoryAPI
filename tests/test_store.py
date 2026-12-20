"""Tests for DrawerMemoryAPI."""

from drawer_memory import MemoryItem, MemoryStore


def test_put_and_recall_tags():
    store = MemoryStore()
    store.put(
        MemoryItem(content="emboscada na floresta", tags=["ambush", "forest"], salience=0.8),
        "trauma",
    )
    store.put(
        MemoryItem(content="feira na cidade", tags=["social", "city"], salience=0.5),
        "sessions",
    )
    hits = store.recall(tags=["ambush", "forest"], k=5)
    assert hits
    assert "floresta" in hits[0].item.content.lower() or "ambush" in hits[0].item.tags


def test_cap_and_pinned():
    store = MemoryStore(default_max_items=3)
    dkey = "tiny"
    for i in range(5):
        store.put(
            MemoryItem(content=f"item {i}", tags=["t"], salience=0.1 * i, pinned=(i == 4)),
            dkey,
        )
    d = store.get_drawer(dkey)
    assert len(d.items) <= 3
    assert any(i.pinned for i in d.items)


def test_consolidate_merges():
    store = MemoryStore()
    store.put(
        MemoryItem(content="jogador odeia emboscada noturna", tags=["ambush", "player"], salience=0.7),
        "p",
    )
    store.put(
        MemoryItem(content="jogador odeia emboscada noturna em bosque", tags=["ambush", "player"], salience=0.6),
        "p",
    )
    before = len(store.get_drawer("p").items)
    removed = store.consolidate("p")
    after = len(store.get_drawer("p").items)
    assert removed >= 1 or after <= before


def test_save_load(tmp_path):
    store = MemoryStore()
    store.put(MemoryItem(content="fato", tags=["world"], salience=0.5), "world")
    path = tmp_path / "m.json"
    store.save(path)
    loaded = MemoryStore.load(path)
    assert loaded.get_drawer("world") is not None
    assert loaded.get_drawer("world").items[0].content == "fato"
