"""Cross-language source citations remain verbatim without weakening prose checks."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import analyze_portable as analyzer


class CitationTests(unittest.TestCase):
    def test_language_check_keeps_only_citation_fields(self):
        payload = {"meta": {"lang": "en"}, "candidates": {"A": {"cards": [{
            "ladder": [{"q": "Explain your role", "cite": "研发流水线"}],
            "ask_cite": "研发流水线", "probe_cite": "优化性能",
        }], "probes": [{"cite": "开发系统"}]}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "payload.json"
            def check():
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                return subprocess.run([sys.executable, str(Path(__file__).with_name("check_lang.py")),
                                       str(path)], capture_output=True)
            self.assertEqual(check().returncode, 0)
            payload["candidates"]["A"]["cards"][0]["ladder"][0]["q"] = "Explain 研发流水线"
            self.assertEqual(check().returncode, 1)

    def test_final_portable_payload_uses_only_exact_excerpts(self):
        for lang, source, good, translated in [
            ("en", "负责研发流水线，优化性能", "研发流水线", "developed a pipeline"),
            ("zh", "Developed a pipeline and optimized performance", "a pipeline", "开发流水线"),
        ]:
            with self.subTest(lang=lang):
                authored = {"cards": [{"ladder": [{"cite": good, "q": "Q"}],
                                       "ask_cite": translated, "probe_cite": good,
                                       "followups": [{"cite": good + "..."}]}],
                            "probes": [{"cite": translated}, {"cite": good}]}
                def call(system, prompt, schema):
                    self.assertIn("cite", system)
                    self.assertIn("ask_cite", system)
                    self.assertIn("probe_cite", system)
                    return {"verdict": "ok", "corrections": []} if schema is analyzer.VERIFY else copy.deepcopy(authored)
                with patch.object(analyzer, "call_llm", side_effect=call):
                    result = analyzer.analyze_one({"id": "A", "resume_text": source}, 6, True, lang,
                                                  {"depth": "standard", "minutes": 60, "opener": 5,
                                                   "buffer": 7, "perQuestion": 8})["cand"]
                card = result["cards"][0]
                self.assertEqual(card["ladder"][0]["cite"], good)
                self.assertEqual(card["ask_cite"], "")
                self.assertEqual(card["probe_cite"], good)
                self.assertEqual(card["followups"][0]["cite"], "")
                self.assertEqual([p["cite"] for p in result["probes"]], ["", good])


if __name__ == "__main__":
    unittest.main()
