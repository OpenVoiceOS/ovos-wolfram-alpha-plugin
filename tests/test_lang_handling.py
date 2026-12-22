"""
Language-handling tests for WolframAlphaRetrievalEngine.

Wolfram Alpha is English-only. Translation is a per-plugin, flag-gated,
lazily-loaded, gracefully-degrading capability:

- enabled by default (``enable_tx``, default True);
- a translator is loaded lazily, only on the first non-English query;
- English queries never load a translator;
- a missing/broken translate plugin logs a warning and falls back to
  querying Wolfram Alpha in the original text — it never raises.

All network calls and OVOS config are mocked.
"""
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from ovos_wolfram_alpha_plugin import WolframAlphaRetrievalEngine


class TestLangHandling(unittest.TestCase):

    def _make_engine(self, config=None):
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            return WolframAlphaRetrievalEngine(config=config or {"appid": "TEST"})

    # -- construction / flag -------------------------------------------------

    def test_translate_enabled_by_default(self):
        engine = self._make_engine()
        self.assertTrue(engine.translate)

    def test_translate_flag_can_be_disabled(self):
        engine = self._make_engine(config={"appid": "TEST", "enable_tx": False})
        self.assertFalse(engine.translate)

    def test_no_translator_loaded_on_construction(self):
        # construction must never eagerly load a translation plugin
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load:
            self._make_engine()
        mock_load.assert_not_called()

    def test_injected_translator_is_used_without_loading(self):
        translator = MagicMock()
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
             patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load:
            engine = WolframAlphaRetrievalEngine(config={"appid": "TEST"},
                                                 translator=translator)
            self.assertIs(engine._ensure_translator(), translator)
        mock_load.assert_not_called()

    # -- lazy loading --------------------------------------------------------

    def test_english_query_never_loads_translator(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "Mercury is the smallest planet."
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load, \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            result = engine.query("mercury", lang="en")
        mock_load.assert_not_called()
        self.assertEqual(result, [("Mercury is the smallest planet.", 0.9)])

    def test_non_english_query_lazily_loads_translator(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "Mercury is a planet."
        tx = MagicMock()
        tx.translate.side_effect = lambda text, target, source: f"[{target}]{text}"
        clazz = MagicMock(return_value=tx)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=clazz) as mock_load, \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            result = engine.query("mercúrio", lang="pt")
        mock_load.assert_called_once()
        self.assertEqual(result, [("[pt]Mercury is a planet.", 0.9)])

    def test_translator_loaded_only_once(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "Mercury is a planet."
        tx = MagicMock()
        tx.translate.side_effect = lambda text, target, source: text
        clazz = MagicMock(return_value=tx)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=clazz) as mock_load, \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            engine.query("mercúrio", lang="pt")
            engine.query("vénus", lang="pt")
        mock_load.assert_called_once()

    # -- graceful degradation: no translate plugin installed -----------------

    def test_missing_plugin_does_not_crash_and_queries_in_original_text(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "resposta"
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=None), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            result = engine.query("mercúrio", lang="pt")
        # original (untranslated) query went to Wolfram, answer returned as-is
        engine.api.spoken.assert_called_once()
        self.assertEqual(engine.api.spoken.call_args[0][0], "mercúrio")
        self.assertEqual(result, [("resposta", 0.9)])

    def test_plugin_load_raising_does_not_crash(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "resposta"
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", side_effect=RuntimeError("boom")), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            result = engine.query("mercúrio", lang="pt")
        self.assertEqual(engine.api.spoken.call_args[0][0], "mercúrio")
        self.assertEqual(result, [("resposta", 0.9)])

    def test_translate_disabled_skips_loading_for_non_english(self):
        engine = self._make_engine(config={"appid": "TEST", "enable_tx": False})
        engine.api = MagicMock()
        engine.api.spoken.return_value = "resposta"
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load, \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            result = engine.query("mercúrio", lang="pt")
        mock_load.assert_not_called()
        self.assertEqual(engine.api.spoken.call_args[0][0], "mercúrio")
        self.assertEqual(result, [("resposta", 0.9)])

    # -- non-English image / expanded paths must not None-deref --------------

    def test_get_image_non_english_without_plugin_does_not_crash(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.get_image.return_value = "/tmp/x.gif"
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=None), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            path = engine.get_image("mercúrio", lang="pt")
        self.assertEqual(engine.api.get_image.call_args[0][0], "mercúrio")
        self.assertEqual(path, "/tmp/x.gif")

    def test_get_expanded_answer_non_english_without_plugin_does_not_crash(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.full_results.return_value = {"queryresult": {"pods": []}}
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=None), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            steps = engine.get_expanded_answer("mercúrio", lang="pt")
        self.assertEqual(engine.api.full_results.call_args[0][0], "mercúrio")
        self.assertEqual(steps, [])

    # -- translator failures -------------------------------------------------

    def _engine_with(self, translator):
        engine = WolframAlphaRetrievalEngine(config={"appid": "TEST"},
                                             translator=translator)
        engine.api = MagicMock()
        engine.api.spoken.return_value = "Mercury is a planet."
        engine.api.get_image.return_value = "/tmp/x.gif"
        engine.api.full_results.return_value = {"queryresult": {"pods": [
            {"title": name, "subpods": [{"title": "", "img": {"alt": f"{name} value", "title": ""}}]}
            for name in ("Mass", "Radius", "Orbit")]}}
        return engine

    def test_translate_error_text_is_not_logged(self):
        tx = MagicMock()
        error = RuntimeError("401 for url: http://user:SECRETPASS@host/v1")
        for side_effect in (error, ["mercury", error]):
            tx.translate.side_effect = side_effect
            engine = self._engine_with(tx)
            with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
                 patch("ovos_wolfram_alpha_plugin.LOG") as log:
                engine.query("mercúrio", lang="pt")
            self.assertIn("RuntimeError", str(log.warning.call_args))
            self.assertNotIn("SECRETPASS", str(log.mock_calls))

    def test_load_error_text_is_not_logged(self):
        engine = self._make_engine()
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin",
                   side_effect=RuntimeError("http://user:SECRETPASS@host")), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
             patch("ovos_wolfram_alpha_plugin.LOG") as log:
            engine._ensure_translator()
        self.assertIn("RuntimeError", str(log.warning.call_args))
        self.assertNotIn("SECRETPASS", str(log.mock_calls))

    def test_empty_translation_of_query_uses_original(self):
        for empty in (None, ""):
            tx = MagicMock()
            tx.translate.return_value = empty
            engine = self._engine_with(tx)
            with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
                spoken = engine.get_spoken_answer("mercúrio", lang="pt")
                engine.get_image("mercúrio", lang="pt")
                steps = engine.get_expanded_answer("mercúrio", lang="pt")
            self.assertEqual(engine.api.spoken.call_args[0][0], "mercúrio")
            self.assertEqual(engine.api.get_image.call_args[0][0], "mercúrio")
            self.assertEqual(engine.api.full_results.call_args[0][0], "mercúrio")
            self.assertEqual(spoken, "Mercury is a planet.")
            self.assertEqual(steps[0]["title"], "Mass")

    def test_empty_translation_of_answer_uses_english(self):
        for empty in (None, ""):
            tx = MagicMock()
            tx.translate.side_effect = ["mercury", empty]
            engine = self._engine_with(tx)
            with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
                result = engine.query("mercúrio", lang="pt")
            self.assertEqual(result, [("Mercury is a planet.", 0.9)])

    def test_failed_query_translation_stops_translation_for_the_request(self):
        tx = MagicMock()
        tx.translate.side_effect = RuntimeError("down")
        engine = self._engine_with(tx)
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            engine.get_spoken_answer("mercúrio", lang="pt")
            self.assertEqual(tx.translate.call_count, 1)
            engine.get_expanded_answer("mercúrio", lang="pt")
        # one call per request: the next request tries again
        self.assertEqual(tx.translate.call_count, 2)

    def test_failure_in_the_answer_keeps_the_rest_original(self):
        tx = MagicMock()
        tx.translate.side_effect = ["mercury", "Massa", RuntimeError("down")]
        engine = self._engine_with(tx)
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            steps = engine.get_expanded_answer("mercúrio", lang="pt")
        self.assertEqual(tx.translate.call_count, 3)
        self.assertEqual([s["title"] for s in steps], ["Massa", "Radius", "Orbit"])
        self.assertEqual(steps[1]["summary"], "Radius.\nRadius value")

    # -- loading -------------------------------------------------------------

    def test_requests_during_a_slow_load_are_all_translated(self):
        engine = self._make_engine()
        engine.api = MagicMock()
        engine.api.spoken.return_value = "answer"
        tx = MagicMock()
        tx.translate.side_effect = lambda text, target, source: f"[{target}]{text}"

        def slow_load(config):
            time.sleep(0.5)
            return tx

        clazz = MagicMock(side_effect=slow_load)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=clazz), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            threads = [threading.Thread(target=engine.get_spoken_answer,
                                        args=(f"q{i}", "pt")) for i in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(clazz.call_count, 1)
        self.assertEqual(sorted(c[0][0] for c in engine.api.spoken.call_args_list),
                         ["[en]q0", "[en]q1", "[en]q2", "[en]q3"])

    def test_failed_load_is_retried_after_a_pause(self):
        engine = self._make_engine()
        tx = MagicMock()
        clazz = MagicMock(side_effect=[ConnectionError("down"), tx])
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=clazz), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
             patch("ovos_wolfram_alpha_plugin.monotonic", create=True) as clock:
            clock.return_value = 1000
            self.assertIsNone(engine._ensure_translator())
            clock.return_value = 1059
            self.assertIsNone(engine._ensure_translator())
            self.assertEqual(clazz.call_count, 1)
            clock.return_value = 1060
            self.assertIs(engine._ensure_translator(), tx)


if __name__ == "__main__":
    unittest.main()
