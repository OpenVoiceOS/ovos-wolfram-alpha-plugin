# Retrieval engine
<!-- agent-hint
covers: the request path of WolframAlphaRetrievalEngine.query, translation, units, location and failures
source: ovos_wolfram_alpha_plugin/__init__.py
generated: no
verify: python3 docs/check_examples.py
see: README.md, docs/python.md
-->

This page tells you what happens between a question and the answer of `WolframAlphaRetrievalEngine`.
The [README](../README.md#configuration) holds the persona file and the configuration keys.

## Request path

`query` sends the question to the Wolfram Alpha Spoken Results API.

```mermaid
flowchart TD
    Q[query] --> L{Language is English?}
    L -->|no| T[Translate the question to English]
    T -->|fails| N[Empty list]
    L -->|yes| W[Spoken Results API]
    T --> W
    W -->|no answer or request error| N
    W -->|answer in English| B{Language is English?}
    B -->|yes| A["[(answer, 0.9)]"]
    B -->|no| R[Translate the answer]
    R -->|fails| N
    R --> A
```

The engine reads only the first part of the language tag: `pt-BR` and `pt-PT` are both `pt`.
Without a `lang` argument, the engine takes the question as English.

In a persona, the next handler of the list gets the question when the list from `query` is empty.

## Translation

The engine loads a translation plugin for the first request that is not in English.
That request waits for the load. English requests do not load a plugin.

The plugin ID comes from `translate_plugin`, else from `language.translation_module` in `mycroft.conf`.
The default is `ovos-translate-plugin-server`, from the package `ovos-translate-server-plugin`.
This package does not depend on a translation plugin, so install one:

```bash
uv pip install --prerelease=allow ovos-translate-server-plugin
```

`--prerelease=allow` is necessary: the stable release of that package does not accept `ovos-plugin-manager` 3.

The settings of the translation plugin go under its ID in the `language` section:

```json
{
  "language": {
    "translation_module": "ovos-translate-plugin-server",
    "ovos-translate-plugin-server": {}
  }
}
```

A request that is not in English gets an answer in its language, or no answer:

| Condition | What happens |
| :--- | :--- |
| `enable_tx` is `false` | Nothing goes to Wolfram Alpha. |
| The translation plugin is not installed, or its import fails | Nothing goes to Wolfram Alpha. The engine does not try to load it again. |
| The translation plugin raises an error while it starts | Nothing goes to Wolfram Alpha. The engine tries again on a request 60 seconds or more later. |
| The question cannot be translated | Nothing goes to Wolfram Alpha. |
| The answer cannot be translated | The answer is dropped. |

A translation fails when the plugin raises an error or returns nothing.

## No answer

`query` also returns an empty list in these conditions:

- Wolfram Alpha replies `No spoken result available` or `Wolfram Alpha did not understand your input`.
- No `appid` is configured. The engine logs an error and sends no request.
- The request fails. The engine logs the error type and the HTTP status.

The engine waits up to 10 seconds for each read of a spoken reply.

## Units and location

`query` sends the `units` key of the engine. Without it, `system_unit` in `mycroft.conf` applies, then `metric`.

Each question carries the coordinates from `location.coordinate` in `mycroft.conf`.
OpenVoiceOS has a default location, so set your own:

```json
{
  "location": {
    "coordinate": {
      "latitude": 0.0,
      "longitude": 0.0
    }
  }
}
```

---

[Home](index.md) · [Next →](toolbox.md)
