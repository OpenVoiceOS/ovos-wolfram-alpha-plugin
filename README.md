# ovos-wolfram-alpha-plugin
<!-- agent-hint
covers: what the plugin does, the install, the persona configuration and one Python example
source: ovos_wolfram_alpha_plugin/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: docs/index.md
-->

This [OpenVoiceOS](https://openvoiceos.org) plugin answers factual and computation questions with [Wolfram Alpha](https://www.wolframalpha.com/).
It gives a persona a retrieval engine, and it gives an agent a tool.

The plugin needs an internet connection and a Wolfram Alpha appid. It has no built-in appid.
Get an appid at [developer.wolframalpha.com](https://developer.wolframalpha.com/).

## Install

```bash
uv pip install --prerelease=allow ovos-wolfram-alpha-plugin
```

`--prerelease=allow` is necessary: PyPI has only prereleases of this package, and it needs a prerelease of `ovos-plugin-manager`.
Run the command in the environment that runs OpenVoiceOS, then restart OpenVoiceOS.

For voice commands without a persona, install [ovos-skill-wolfie](https://github.com/OpenVoiceOS/ovos-skill-wolfie):

```bash
uv pip install --prerelease=allow ovos-skill-wolfie
```

`--prerelease=allow` is necessary: the stable release of the skill does not use this plugin.
The prerelease uses the retrieval engine of this plugin. Put your `appid` in the settings of the skill.

The plugin registers two entry points:

| Group | Name | Class |
| :--- | :--- | :--- |
| `opm.agents.retrieval` | `ovos-wolfram-alpha-plugin` | `WolframAlphaRetrievalEngine` |
| `opm.agents.toolbox` | `ovos-wolfram-alpha-tools` | `WolframAlphaToolbox` |

## Configuration

A persona file configures the retrieval engine. Install [ovos-persona](https://github.com/OpenVoiceOS/ovos-persona) as well:

```bash
uv pip install --prerelease=allow ovos-wolfram-alpha-plugin ovos-persona
```

Save this file as `~/.config/ovos_persona/wolfram.json`:

```json
{
  "name": "Wolfram",
  "handlers": ["ovos-wolfram-alpha-plugin"],
  "ovos-wolfram-alpha-plugin": {
    "appid": "YOUR-APPID"
  }
}
```

The engine reads these keys:

| Key | Default | Effect |
| :--- | :--- | :--- |
| `appid` | none | Your Wolfram Alpha appid. Without it, the engine gives no answer. |
| `units` | none | `metric` or `imperial`, for `query`. Without it, `system_unit` in `mycroft.conf` applies. |
| `enable_tx` | `true` | Translation of requests that are not in English. When `false`, such a request gets no answer. |
| `translate_plugin` | none | The translation plugin. Without it, `language.translation_module` in `mycroft.conf` applies. |

Wolfram Alpha works in English. A request in another language needs a translation plugin.
See [Retrieval engine](docs/retrieval-engine.md#translation).

## Example

```python
from ovos_wolfram_alpha_plugin import WolframAlphaRetrievalEngine

engine = WolframAlphaRetrievalEngine(config={"appid": "YOUR-APPID"})
print(engine.query("100 miles in kilometers", lang="en"))
```

`query` returns a list of `(answer, score)` tuples. It holds one tuple with the score `0.9`.
The list is empty when there is no answer.

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Retrieval engine](docs/retrieval-engine.md) | What a request does, translation, units, location and the cases with no answer |
| [Agent toolbox](docs/toolbox.md) | The `search_wolfram_alpha` tool, a persona with a reasoning loop and the bus topics |
| [Python API](docs/python.md) | The methods of the engine and of the API client |
| [Container image](docs/docker.md) | An HTTP server with one Wolfram Alpha persona |
| [OVOS technical manual](https://openvoiceos.github.io/beta-technical-manual/agent-plugins-reference/) | The entry of this plugin among the agent plugins |

## License

Apache 2.0.
