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


if __name__ == "__main__":
    unittest.main()
