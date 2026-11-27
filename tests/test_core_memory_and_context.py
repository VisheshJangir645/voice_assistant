import json
from unittest.mock import patch
from core import memory
from core.context_manager import ContextManager


class TestMemory:
    def test_get_all_facts_missing_file(self, tmp_path, monkeypatch):
        mem_file = tmp_path / "missing.json"
        monkeypatch.setattr(memory, "MEMORY_FILE", str(mem_file))
        assert memory.get_all_facts() == []

    def test_get_all_facts_empty_file(self, tmp_path, monkeypatch):
        mem_file = tmp_path / "empty.json"
        mem_file.write_text("", encoding="utf-8")
        monkeypatch.setattr(memory, "MEMORY_FILE", str(mem_file))
        assert memory.get_all_facts() == []

    def test_get_all_facts_corrupted_json(self, tmp_path, monkeypatch):
        mem_file = tmp_path / "bad.json"
        mem_file.write_text("{not valid json", encoding="utf-8")
        monkeypatch.setattr(memory, "MEMORY_FILE", str(mem_file))
        assert memory.get_all_facts() == []

    def test_save_and_retrieve_facts(self, tmp_path, monkeypatch):
        mem_file = tmp_path / "memory.json"
        monkeypatch.setattr(memory, "MEMORY_FILE", str(mem_file))

        res1 = memory.save_fact("My favorite color is blue.")
        res2 = memory.save_fact("I code in Python.")
        res_dup = memory.save_fact("I code in Python.")

        assert res1 == "I will remember that."
        assert res2 == "I will remember that."
        assert res_dup == "I already remember that."
        assert memory.get_all_facts() == [
            "My favorite color is blue.",
            "I code in Python.",
        ]
        assert json.loads(mem_file.read_text(encoding="utf-8")) == [
            "My favorite color is blue.",
            "I code in Python.",
        ]

    def test_save_fact_write_error(self, tmp_path, monkeypatch):
        mem_file = tmp_path / "memory.json"
        monkeypatch.setattr(memory, "MEMORY_FILE", str(mem_file))
        with patch("builtins.open", side_effect=PermissionError("Read-only")):
            res = memory.save_fact("Secret fact")
        assert "trouble saving" in res.lower()


class TestContextManager:
    def test_initial_state(self):
        cm = ContextManager()
        assert list(cm.history) == []
        assert cm.last_intent is None
        assert cm.get_last_city() is None

    def test_update_and_get_last_city(self):
        cm = ContextManager()
        cm.update("weather in Tokyo", "GET_WEATHER", {"city": "Tokyo"})
        assert cm.last_intent == "GET_WEATHER"
        assert cm.get_last_city() == "Tokyo"

        # Empty entities preserves last_entities
        cm.update("what about tomorrow?", "CHAT", {})
        assert cm.last_intent == "CHAT"
        assert cm.get_last_city() == "Tokyo"

    def test_history_maxlen_is_three(self):
        cm = ContextManager()
        for i in range(5):
            cm.update(f"msg {i}", "CHAT", {})
        assert len(cm.history) == 3
        assert [h["text"] for h in cm.history] == ["msg 2", "msg 3", "msg 4"]
