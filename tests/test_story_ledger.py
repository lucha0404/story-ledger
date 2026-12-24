from __future__ import annotations

import json

import pytest

from story_ledger import StoryLedger, StoryLedgerError


def test_story_ledger_persists_complete_chapter_state(tmp_path):
    path = tmp_path / "story-ledger.json"
    ledger = StoryLedger(path)
    ledger.apply_chapter_update(
        1,
        {
            "summary": "两人完成第一次权力交锋。",
            "characters": {"甲": {"psychology": "警惕", "knowledge": ["乙的真实身份"]}},
            "relationships": [{"pair": ["甲", "乙"], "state": "互相试探"}],
            "objects": {"钥匙": {"holder": "甲", "state": "完好"}},
            "open_threads": ["钥匙来源"],
            "facts": ["地点仍是旧宅"],
        },
    )

    loaded = StoryLedger(path)
    loaded.load()
    assert loaded.data["chapters"]["1"]["summary"] == "两人完成第一次权力交锋。"
    assert loaded.data["characters"]["甲"]["psychology"] == "警惕"
    assert loaded.data["objects"]["钥匙"]["holder"] == "甲"
    assert "钥匙来源" in loaded.data["open_threads"]
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 2


def test_story_ledger_rejects_update_without_summary(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    with pytest.raises(StoryLedgerError, match="summary"):
        ledger.apply_chapter_update(1, {"characters": {}})


def test_story_ledger_context_is_not_arbitrarily_truncated(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    long_fact = "尾部事实" + "甲" * 6000
    ledger.apply_chapter_update(1, {"summary": "摘要", "facts": [long_fact]})
    assert long_fact in ledger.to_prompt_context()


def test_story_ledger_requires_substantive_record_for_every_chapter(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    ledger.apply_chapter_update(1, {"summary": "第一章状态"})

    with pytest.raises(StoryLedgerError, match="缺少第 2 章"):
        ledger.require_chapters([1, 2])

    ledger.data["chapters"]["2"] = {"summary": ""}
    with pytest.raises(StoryLedgerError, match="第 2 章.*summary"):
        ledger.require_chapters([1, 2])


def test_story_ledger_rebuilds_after_replacing_earlier_chapter(tmp_path):
    path = tmp_path / "story-ledger.json"
    ledger = StoryLedger(path)
    ledger.apply_chapter_update(
        1,
        {
            "summary": "第一章旧稿。",
            "characters": {"甲": {"psychology": "警惕"}},
            "open_threads": ["旧线索"],
        },
    )
    ledger.apply_chapter_update(
        2,
        {
            "summary": "第二章延续。",
            "characters": {"甲": {"psychology": "动摇"}},
            "open_threads": ["新线索"],
            "resolved_threads": ["旧线索"],
        },
    )

    ledger.replace_chapter_update(
        1,
        {
            "summary": "第一章编辑稿。",
            "characters": {"甲": {"psychology": "克制"}},
            "open_threads": ["替代线索"],
        },
    )

    assert ledger.data["chapters"]["2"]["resolved_threads"] == ["旧线索"]
    assert ledger.data["characters"]["甲"]["psychology"] == "动摇"
    assert ledger.data["open_threads"] == ["替代线索", "新线索"]


def test_story_ledger_rejects_v1_file_and_requests_rebuild(tmp_path):
    path = tmp_path / "story-ledger.json"
    path.write_text(
        json.dumps({"version": 1, "chapters": {}}, ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(StoryLedgerError, match=r"version 1.*重建"):
        StoryLedger(path).load()


def test_story_ledger_treats_reversed_character_pair_as_same_relationship(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    ledger.apply_chapter_update(1, {
        "summary": "初识。",
        "relationships": [{"pair": ["甲", "乙"], "state": "陌生"}],
    })
    ledger.apply_chapter_update(2, {
        "summary": "关系改变。",
        "relationships": [{"pair": ["乙", "甲"], "state": "同盟"}],
    })

    assert ledger.data["relationships"] == [
        {"pair": ["乙", "甲"], "state": "同盟"}
    ]


def test_story_ledger_can_retract_a_wrong_or_obsolete_fact(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    ledger.apply_chapter_update(1, {
        "summary": "旧判断。", "facts": ["钥匙在甲手中"]
    })
    ledger.apply_chapter_update(2, {
        "summary": "查明真相。",
        "retracted_facts": ["钥匙在甲手中"],
        "facts": ["钥匙一直在乙手中"],
    })

    assert ledger.data["facts"] == ["钥匙一直在乙手中"]


def test_prompt_context_hides_replay_deltas_but_keeps_every_chapter_summary(tmp_path):
    ledger = StoryLedger(tmp_path / "story-ledger.json")
    ledger.apply_chapter_update(1, {
        "summary": "第一章摘要", "open_threads": ["已经解决的旧线索"]
    })
    ledger.apply_chapter_update(2, {
        "summary": "第二章摘要", "resolved_threads": ["已经解决的旧线索"]
    })

    context = json.loads(ledger.to_prompt_context())

    assert context["chapter_summaries"] == {
        "1": "第一章摘要", "2": "第二章摘要"
    }
    assert "chapters" not in context
    assert "已经解决的旧线索" not in context["open_threads"]


def test_fresh_writer_keeps_saved_chapters(tmp_path):
    path = tmp_path / "story.json"
    StoryLedger(path).apply_chapter_update(1, {"summary": "Find the key."})
    writer = StoryLedger(path)
    writer.apply_chapter_update(2, {"summary": "Open the door."})
    writer.require_chapters([1, 2])


def test_bad_update_preserves_saved_story(tmp_path):
    path = tmp_path / "story.json"
    ledger = StoryLedger(path)
    ledger.apply_chapter_update(1, {"summary": "Find the key."})
    original = path.read_bytes()
    with pytest.raises(StoryLedgerError):
        ledger.apply_chapter_update(True, {"summary": "Invalid index."})
    with pytest.raises(StoryLedgerError):
        ledger.apply_chapter_update(2, {"summary": "Typo.", "fact": ["key"]})
    with pytest.raises(StoryLedgerError):
        ledger.apply_chapter_update(2, {
            "summary": "Incomplete.", "relationships": [{"pair": ["Mira", "Sol"]}]
        })
    assert path.read_bytes() == original


def test_failed_save_preserves_current_state(tmp_path):
    ledger = StoryLedger(tmp_path / "story.json")
    ledger.apply_chapter_update(1, {"summary": "Find the key."})
    with pytest.raises(TypeError):
        ledger.apply_chapter_update(2, {
            "summary": "Cannot serialize.", "objects": {"key": {"holder": object()}}
        })
    assert list(ledger.data["chapters"]) == ["1"]


def test_load_rebuilds_aggregate_and_rejects_ambiguous_chapter_ids(tmp_path):
    path = tmp_path / "story.json"
    ledger = StoryLedger(path)
    ledger.apply_chapter_update(1, {"summary": "Find the key.", "open_threads": ["Key"]})
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["open_threads"] = []
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert ledger.load()
    assert ledger.data["open_threads"] == ["Key"]
    raw["chapters"]["01"] = raw["chapters"]["1"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(StoryLedgerError):
        ledger.load()
