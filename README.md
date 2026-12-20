# DrawerMemoryAPI

Memória associativa em **gavetas** (drawers): compartimentos indexados por tags, com recuperação por sobreposição de rótulos e salience — não por FIFO global.

Desenhada para complementar:
- `UserMachineLearningAPI` (episódios e preferências além do perfil agregado)
- `GenericStorytellerAPI` (fatos e restrições recuperados no `EventContext`)
- `OptimizationControllerAPI` (recall/consolidação como subsistemas Background/Hibernating)

## Conceitos

| Conceito | Papel |
|----------|--------|
| `MemoryItem` | Fato, regra, episódio resumido ou preferência |
| `Drawer` | Compartimento com teto, tags e política de decay |
| `MemoryStore` | `put` / `recall` / `consolidate` |
| `RecallQuery` | Tags e/ou texto livre para recuperação |

Recuperação prioriza: overlap de tags → salience → recência.

## Instalação

```bash
cd DrawerMemoryAPI
pip install -e .
# ou: PYTHONPATH=src
```

## Uso mínimo

```python
from drawer_memory import MemoryStore, MemoryItem

store = MemoryStore()
store.put(MemoryItem(
    content="Jogador odeia emboscadas noturnas em floresta",
    tags=["player", "preference", "ambush", "forest", "negative"],
    salience=0.9,
), drawer_keys=["player_style", "trauma"])

hits = store.recall(tags=["ambush", "forest"], k=5)
for h in hits:
    print(h.score, h.item.content)
```

## Políticas

- Cada gaveta tem `max_items` (default 64)
- `consolidate()` funde itens muito parecidos (mesmo conjunto de tags + texto similar) e aplica decay de salience
- Itens com `pinned=True` não são removidos pelo teto

## Estrutura

```
src/drawer_memory/
  __init__.py
  models.py
  store.py
examples/basic_demo.py
tests/test_store.py
```
