"""Persistent, structured story state shared by drafting and review stages."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any


class StoryLedgerError(ValueError):
    """A ledger update is malformed or cannot be applied safely."""


LEDGER_UPDATE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "minLength": 1},
        "characters": {
            "type": "object",
            "additionalProperties": {"type": "object"},
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "pair": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1},
                        "minItems": 2,
                        "maxItems": 2,
                    },
                    "state": {"type": "string"},
                },
                "required": ["pair", "state"],
                "additionalProperties": False,
            },
        },
        "objects": {
            "type": "object",
            "additionalProperties": {"type": "object"},
        },
        "open_threads": {"type": "array", "items": {"type": "string"}},
        "resolved_threads": {"type": "array", "items": {"type": "string"}},
        "facts": {"type": "array", "items": {"type": "string"}},
        "retracted_facts": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "summary",
        "characters",
        "relationships",
        "objects",
        "open_threads",
        "resolved_threads",
        "facts",
        "retracted_facts",
    ],
    "additionalProperties": False,
}


def _empty_ledger() -> dict[str, Any]:
    return {
        "version": 2,
        "chapters": {},
        "characters": {},
        "relationships": [],
        "objects": {},
        "open_threads": [],
        "facts": [],
    }


class StoryLedger:
    """Keep every confirmed story fact without summary slicing."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.data: dict[str, Any] = _empty_ledger()

    def load(self) -> bool:
        if not self.path.exists():
            return False
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("version") == 1:
            raise StoryLedgerError(
                "story ledger version 1 不保留完整章节增量，必须从章节产物重建"
            )
        if not isinstance(raw, dict) or raw.get("version") != 2:
            raise StoryLedgerError("story ledger version 无效")
        missing = set(_empty_ledger()) - set(raw)
        if missing:
            raise StoryLedgerError("story ledger 缺少字段: " + ", ".join(sorted(missing)))
        if not isinstance(raw["chapters"], dict):
            raise StoryLedgerError("story ledger 的 chapters 不是 object")
        self.data = self._replay(raw["chapters"])
        return True

    @staticmethod
    def parse_update(response: str) -> dict[str, Any]:
        text = response.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].lstrip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        try:
            update = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StoryLedgerError("story ledger 更新不是合法 JSON") from exc
        if not isinstance(update, dict):
            raise StoryLedgerError("story ledger 更新必须是 JSON object")
        return update

    @staticmethod
    def validate_update(update: dict[str, Any]) -> dict[str, Any]:
        """Validate and normalize one complete chapter delta."""
        if not isinstance(update, dict):
            raise StoryLedgerError("ledger update 必须是 object")
        summary = update.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise StoryLedgerError("ledger update.summary 必须是非空字符串")

        validators = {
            "characters": dict,
            "relationships": list,
            "objects": dict,
            "open_threads": list,
            "resolved_threads": list,
            "facts": list,
            "retracted_facts": list,
        }
        unexpected = update.keys() - LEDGER_UPDATE_JSON_SCHEMA["properties"].keys()
        if unexpected:
            raise StoryLedgerError(f"未知章节字段: {sorted(unexpected)}")
        for key, expected in validators.items():
            if key in update and not isinstance(update[key], expected):
                raise StoryLedgerError(f"ledger update.{key} 必须是 {expected.__name__}")

        normalized = {
            "summary": summary.strip(),
            "characters": copy.deepcopy(update.get("characters", {})),
            "relationships": copy.deepcopy(update.get("relationships", [])),
            "objects": copy.deepcopy(update.get("objects", {})),
            "open_threads": copy.deepcopy(update.get("open_threads", [])),
            "resolved_threads": copy.deepcopy(update.get("resolved_threads", [])),
            "facts": copy.deepcopy(update.get("facts", [])),
            "retracted_facts": copy.deepcopy(update.get("retracted_facts", [])),
        }
        for name, state in normalized["characters"].items():
            if not isinstance(name, str) or not name.strip() or not isinstance(state, dict):
                raise StoryLedgerError("characters 必须是角色名到状态 object 的映射")
        for name, state in normalized["objects"].items():
            if not isinstance(name, str) or not name.strip() or not isinstance(state, dict):
                raise StoryLedgerError("objects 必须是物件名到状态 object 的映射")
        for relation in normalized["relationships"]:
            if (
                not isinstance(relation, dict)
                or relation.keys() != {"pair", "state"}
                or not isinstance(relation["state"], str)
                or not isinstance(relation.get("pair"), list)
                or len(relation["pair"]) != 2
                or not all(isinstance(name, str) and name.strip() for name in relation["pair"])
            ):
                raise StoryLedgerError("relationships 每项必须含两个角色名的 pair 列表和字符串 state")
        for key in ("open_threads", "resolved_threads", "facts", "retracted_facts"):
            if not all(isinstance(item, str) and item.strip() for item in normalized[key]):
                raise StoryLedgerError(f"ledger update.{key} 每项必须是非空字符串")
        return normalized

    def apply_chapter_update(self, chapter_index: int, update: dict[str, Any]) -> None:
        self.replace_chapter_update(chapter_index, update)

    def replace_chapter_update(self, chapter_index: int, update: dict[str, Any]) -> None:
        """Replace one chapter delta and deterministically replay every aggregate."""
        if type(chapter_index) is not int or chapter_index < 1:
            raise StoryLedgerError("chapter_index 必须是正整数")
        normalized = self.validate_update(update)
        # Protect an existing story even if the caller forgot to load it first.
        if not self.data["chapters"]:
            self.load()
        chapters = copy.deepcopy(self.data["chapters"])
        chapters[str(chapter_index)] = normalized
        rebuilt = self._replay(chapters)
        self._write(rebuilt)
        self.data = rebuilt

    @classmethod
    def _replay(cls, chapters: dict[str, Any]) -> dict[str, Any]:
        rebuilt = _empty_ledger()
        ordered: list[tuple[int, dict[str, Any]]] = []
        for raw_index, raw_update in chapters.items():
            try:
                index = int(raw_index)
            except (TypeError, ValueError) as exc:
                raise StoryLedgerError(f"无效章节编号: {raw_index!r}") from exc
            if index < 1 or str(index) != raw_index:
                raise StoryLedgerError(f"无效章节编号: {raw_index!r}")
            ordered.append((index, cls.validate_update(raw_update)))

        for index, update in sorted(ordered):
            rebuilt["chapters"][str(index)] = copy.deepcopy(update)
            for name, state in update["characters"].items():
                existing = rebuilt["characters"].get(name, {})
                rebuilt["characters"][name] = {**existing, **copy.deepcopy(state)}
            for name, state in update["objects"].items():
                existing = rebuilt["objects"].get(name, {})
                rebuilt["objects"][name] = {**existing, **copy.deepcopy(state)}
            for relation in update["relationships"]:
                pair = tuple(sorted(relation["pair"]))
                rebuilt["relationships"] = [
                    item for item in rebuilt["relationships"]
                    if tuple(sorted(item.get("pair", []))) != pair
                ]
                rebuilt["relationships"].append(copy.deepcopy(relation))
            resolved = set(update["resolved_threads"])
            rebuilt["open_threads"] = [
                item for item in rebuilt["open_threads"] if item not in resolved
            ]
            for thread in update["open_threads"]:
                if thread not in rebuilt["open_threads"]:
                    rebuilt["open_threads"].append(thread)
            retracted_facts = set(update["retracted_facts"])
            rebuilt["facts"] = [
                fact for fact in rebuilt["facts"] if fact not in retracted_facts
            ]
            for fact in update["facts"]:
                if fact not in rebuilt["facts"]:
                    rebuilt["facts"].append(fact)
        return rebuilt

    def save(self) -> None:
        self._write(self.data)

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)

    def require_chapters(self, expected_numbers: list[int]) -> None:
        """Fail unless every expected chapter has a non-empty summary record."""
        records = self.data.get("chapters")
        if not isinstance(records, dict):
            raise StoryLedgerError("story ledger 的 chapters 不是 object")
        missing: list[int] = []
        invalid: list[int] = []
        for number in expected_numbers:
            record = records.get(str(number))
            if record is None:
                missing.append(number)
            elif (
                not isinstance(record, dict)
                or not isinstance(record.get("summary"), str)
                or not record["summary"].strip()
            ):
                invalid.append(number)
        if missing:
            joined = ", ".join(str(number) for number in missing)
            raise StoryLedgerError(f"story ledger 缺少第 {joined} 章记录")
        if invalid:
            joined = ", ".join(str(number) for number in invalid)
            raise StoryLedgerError(
                f"story ledger 第 {joined} 章记录无有效 summary"
            )

    def to_prompt_context(self) -> str:
        prompt_view = {
            key: copy.deepcopy(self.data[key])
            for key in (
                "version", "characters", "relationships", "objects",
                "open_threads", "facts",
            )
        }
        prompt_view["chapter_summaries"] = {
            number: record["summary"]
            for number, record in sorted(
                self.data["chapters"].items(), key=lambda item: int(item[0])
            )
        }
        return json.dumps(prompt_view, ensure_ascii=False, indent=2)
