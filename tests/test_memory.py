from local_agent.models.memory import MemoryItem, MemoryKind
from local_agent.storage.sqlite_memory import SQLiteMemoryProvider


def test_sqlite_memory_add_and_recall(tmp_path):
    memory = SQLiteMemoryProvider(tmp_path / "memory.sqlite3")
    stored = memory.add(
        MemoryItem(
            kind=MemoryKind.PREFERENCE,
            content="我喜欢简洁但有温度的中文回复",
            importance=0.9,
        )
    )

    recalled = memory.recall("中文 回复", limit=3)

    assert stored.id is not None
    assert [item.id for item in recalled] == [stored.id]

