"""Revise an early chapter and check what a later chapter still establishes."""

from pathlib import Path
from tempfile import TemporaryDirectory

from story_ledger import StoryLedger


with TemporaryDirectory() as folder:
    path = Path(folder) / "story.json"
    ledger = StoryLedger(path)
    ledger.apply_chapter_update(1, {
        "summary": "Mira finds a key and a map.",
        "objects": {"key": {"holder": "Mira"}, "map": {"holder": "Mira"}},
        "open_threads": ["Who drew the map?"],
    })
    ledger.apply_chapter_update(2, {
        "summary": "Mira hands the key to Sol.",
        "objects": {"key": {"holder": "Sol"}},
    })
    ledger.replace_chapter_update(1, {
        "summary": "Mira finds only a key.",
        "objects": {"key": {"holder": "Mira"}},
    })

    reopened = StoryLedger(path)
    reopened.load()
    reopened.require_chapters([1, 2])
    assert reopened.data["objects"] == {"key": {"holder": "Sol"}}
    assert reopened.data["open_threads"] == []
    print("Key holder: Sol. The map and its open question are gone.")
