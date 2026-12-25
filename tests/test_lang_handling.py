"""
Language-handling tests for WolframAlphaRetrievalEngine.

Wolfram Alpha is English-only. A non-English request gets an answer in its
language or no answer:

- translation is on by default (``enable_tx``);
- the translator is loaded lazily, only for a non-English request;
- English requests never load or need it;
- without a translation nothing is answered, and after the first failure the
  request makes no further call.

All network calls and OVOS config are mocked.
"""
import threading
import time
import unittest
from unittest.mock import MagicMock, patch

from ovos_wolfram_alpha_plugin import WolframAlphaRetrievalEngine, TranslationError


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

    def _engine_with(self, translator, config=None):
        engine = WolframAlphaRetrievalEngine(config=config or {"appid": "TEST"},
                                             translator=translator)
        engine.api = MagicMock()
        engine.api.spoken.return_value = "Mercury is a planet."
        engine.api.get_image.return_value = "/tmp/x.gif"
        engine.api.full_results.return_value = {"queryresult": {"pods": [
            {"title": name, "subpods": [{"title": "", "img": {"alt": f"{name} value", "title": ""}}]}
            for name in ("Mass", "Radius", "Orbit")]}}
        return engine

    def _assert_no_answer(self, engine, sent_to_wolfram=False):
        """Every path fails for a Portuguese request."""
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            self.assertEqual(engine.query("merc\u00fario", lang="pt-PT"), [])
            with self.assertRaises(TranslationError):
                engine.get_spoken_answer("merc\u00fario", lang="pt")
            self.assertEqual(engine.get_expanded_answer("merc\u00fario", lang="pt"), [])
            self.assertIsNone(engine.get_image("merc\u00fario", lang="pt"))
        if not sent_to_wolfram:
            self.assertEqual(engine.api.mock_calls, [])

    # -- no translator -------------------------------------------------------

    def test_missing_plugin_fails_before_wolfram(self):
        engine = self._engine_with(None)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", return_value=None):
            self._assert_no_answer(engine)

    def test_plugin_load_raising_fails_before_wolfram(self):
        engine = self._engine_with(None)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", side_effect=RuntimeError("boom")):
            self._assert_no_answer(engine)

    def test_translation_off_fails_non_english(self):
        engine = self._engine_with(MagicMock(), config={"appid": "TEST", "enable_tx": False})
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load:
            self._assert_no_answer(engine)
        mock_load.assert_not_called()
        self.assertEqual(engine.translator.mock_calls, [])

    def test_english_is_unchanged_without_a_translator(self):
        for config in ({"appid": "TEST"}, {"appid": "TEST", "enable_tx": False}):
            engine = self._engine_with(None, config=config)
            with patch("ovos_wolfram_alpha_plugin.load_tx_plugin") as mock_load, \
                 patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
                for lang in ("en", "en-US", "en_US", None):
                    self.assertEqual(engine.query("mercury", lang=lang),
                                     [("Mercury is a planet.", 0.9)])
                self.assertEqual(engine.get_image("mercury", lang="en"), "/tmp/x.gif")
                steps = engine.get_expanded_answer("mercury", lang="en")
            self.assertEqual([s["title"] for s in steps], ["Mass", "Radius", "Orbit"])
            mock_load.assert_not_called()

    def test_one_warning_per_failed_request(self):
        for plugin in ({"return_value": None}, {"side_effect": RuntimeError("boom")}):
            engine = self._engine_with(None)
            with patch("ovos_wolfram_alpha_plugin.load_tx_plugin", **plugin), \
                 patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
                 patch("ovos_wolfram_alpha_plugin.LOG") as log:
                engine.query("merc\u00fario", lang="pt")
                engine.query("merc\u00fario", lang="pt")
            self.assertEqual(log.warning.call_count, 2)
            self.assertEqual(log.error.call_count, 0)

    # -- translator failures -------------------------------------------------

    def test_translate_error_text_is_not_logged(self):
        tx = MagicMock()
        error = RuntimeError("401 for url: http://user:SECRETPASS@host/v1")
        for side_effect in (error, ["mercury", error]):
            tx.translate.side_effect = side_effect
            engine = self._engine_with(tx)
            with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
                 patch("ovos_wolfram_alpha_plugin.LOG") as log:
                engine.query("merc\u00fario", lang="pt")
            self.assertEqual(log.warning.call_count, 1)
            self.assertIn("RuntimeError", str(log.warning.call_args))
            self.assertNotIn("SECRETPASS", str(log.mock_calls))

    def test_load_error_text_is_not_logged(self):
        engine = self._engine_with(None)
        with patch("ovos_wolfram_alpha_plugin.load_tx_plugin",
                   side_effect=RuntimeError("http://user:SECRETPASS@host")), \
             patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}), \
             patch("ovos_wolfram_alpha_plugin.LOG") as log:
            with self.assertRaises(TranslationError) as caught:
                engine.get_spoken_answer("merc\u00fario", lang="pt")
        self.assertIn("RuntimeError", str(log.warning.call_args))
        self.assertNotIn("SECRETPASS", str(log.mock_calls))
        self.assertNotIn("SECRETPASS", str(caught.exception))

    def test_failed_query_translation_sends_nothing_to_wolfram(self):
        for failure in (RuntimeError("down"), None, ""):
            tx = MagicMock()
            if isinstance(failure, Exception):
                tx.translate.side_effect = failure
            else:
                tx.translate.return_value = failure
            engine = self._engine_with(tx)
            self._assert_no_answer(engine)
            # one call for each of the four requests
            self.assertEqual(tx.translate.call_count, 4)

    def test_failed_answer_translation_gives_no_answer(self):
        for failure in (RuntimeError("down"), None, ""):
            tx = MagicMock()
            tx.translate.side_effect = ["mercury", failure]
            engine = self._engine_with(tx)
            with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
                self.assertEqual(engine.query("merc\u00fario", lang="pt"), [])
            self.assertEqual(tx.translate.call_count, 2)

    def test_no_partly_translated_pods(self):
        tx = MagicMock()
        tx.translate.side_effect = ["mercury", "Massa", RuntimeError("down")]
        engine = self._engine_with(tx)
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            self.assertEqual(engine.get_expanded_answer("merc\u00fario", lang="pt"), [])
        self.assertEqual(tx.translate.call_count, 3)

    def test_merged_pods_are_translated_once(self):
        tx = MagicMock()
        tx.translate.side_effect = lambda text, target, source: f"[{target}]{text}"
        engine = self._engine_with(tx)
        engine.api.full_results.return_value = {"queryresult": {"pods": [
            {"title": "Names", "subpods": [
                {"title": "", "img": {"alt": value, "title": ""}}
                for value in ("first", "second")]}]}}
        with patch("ovos_wolfram_alpha_plugin.Configuration", return_value={}):
            steps = engine.get_expanded_answer("merc\u00fario", lang="pt")
        self.assertEqual(steps, [{"title": "[pt]Names", "img": None,
                                  "summary": "[pt]Names.\nfirst\nsecond"}])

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
