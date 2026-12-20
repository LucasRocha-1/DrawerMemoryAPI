#!/usr/bin/env python3
"""Demo: drawers, recall by tags, consolidate."""

from drawer_memory import MemoryItem, MemoryStore


def main() -> None:
    store = MemoryStore()

    store.put(
        MemoryItem(
            content="Jogador evita emboscadas noturnas em floresta",
            tags=["player", "preference", "ambush", "forest", "negative"],
            salience=0.9,
            source="player",
        ),
        drawer_keys=["player_style", "trauma"],
    )
    store.put(
        MemoryItem(
            content="Regra: testes de Percepção em floresta densa têm DC 15",
            tags=["rules", "perception", "forest", "dnd"],
            salience=0.8,
            source="rules",
            pinned=True,
        ),
        "rules_dnd",
    )
    store.put(
        MemoryItem(
            content="Sessão 3: emboscada de goblins na trilha norte falhou e irritou o grupo",
            tags=["session", "ambush", "goblin", "forest", "negative"],
            salience=0.7,
            source="session",
            tick=3,
        ),
        ["sessions", "trauma"],
    )
    store.put(
        MemoryItem(
            content="NPC Elara oferece informações sobre a torre antiga",
            tags=["npc", "elara", "quest", "tower"],
            salience=0.6,
            source="session",
        ),
        "world_facts",
    )

    print("Drawers:", store.drawer_keys)
    print("\nRecall ambush+forest:")
    for h in store.recall(tags=["ambush", "forest"], k=5):
        print(f"  {h.score:.2f} [{h.drawer_key}] {h.item.content[:60]}")

    print("\nRecall text 'goblins trilha':")
    for h in store.recall(text="goblins trilha", k=3):
        print(f"  {h.score:.2f} [{h.drawer_key}] {h.item.content[:60]}")

    # Near-duplicate to test consolidate
    store.put(
        MemoryItem(
            content="Jogador evita emboscadas noturnas em floresta densa",
            tags=["player", "preference", "ambush", "forest", "negative"],
            salience=0.85,
            source="player",
        ),
        "player_style",
    )
    removed = store.consolidate("player_style")
    print(f"\nConsolidate removed={removed}")
    print("player_style items:", len(store.get_drawer("player_style").items))

    path = "/tmp/drawer_demo.json"
    store.save(path)
    loaded = MemoryStore.load(path)
    print("Reloaded drawers:", loaded.drawer_keys)


if __name__ == "__main__":
    main()
