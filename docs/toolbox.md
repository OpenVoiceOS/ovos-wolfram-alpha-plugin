# Agent toolbox
<!-- agent-hint
covers: the search_wolfram_alpha tool, its arguments, a persona with the ReAct loop and the bus topics
source: ovos_wolfram_alpha_plugin/__init__.py, pyproject.toml
generated: no
verify: python3 docs/check_examples.py
see: docs/retrieval-engine.md
-->

`WolframAlphaToolbox` lets a language model ask Wolfram Alpha while it works on an answer.
Its entry point name is `ovos-wolfram-alpha-tools`, and it has one tool, `search_wolfram_alpha`.

## Use from Python

```python
from ovos_wolfram_alpha_plugin import WolframAlphaToolbox, SearchWolframAlphaArgs

tb = WolframAlphaToolbox(config={"appid": "YOUR-APPID"})
output = tb.search_wolfram(SearchWolframAlphaArgs(query="France population"))
print(output.result)
```

## A persona with a reasoning loop

The ReAct loop of [ovos-agentic-loop](https://github.com/OpenVoiceOS/ovos-agentic-loop) can call the tool.
A chat engine is the language model of the loop. This example uses `ovos-openai-plugin`, a dependency of `ovos-persona`.

```bash
uv pip install --prerelease=allow ovos-wolfram-alpha-plugin ovos-persona ovos-agentic-loop
```

Save this file as `~/.config/ovos_persona/wolfram-agent.json`:

```json
{
  "name": "Wolfram Agent",
  "handlers": ["ovos-react-loop"],
  "ovos-react-loop": {
    "brain": "ovos-chat-openai-plugin",
    "toolboxes": ["ovos-wolfram-alpha-tools"],
    "ovos-wolfram-alpha-tools": {
      "appid": "YOUR-APPID"
    },
    "ovos-chat-openai-plugin": {
      "api_url": "http://localhost:11434/v1",
      "model": "YOUR-MODEL",
      "allow_system_prompts": true
    }
  }
}
```

- Put the `appid` of the toolbox in the block of the loop, under `ovos-wolfram-alpha-tools`.
- Give `api_url` as the `/v1` base of an OpenAI-compatible server. The chat engine adds `/chat/completions`.

- Set `model` to a model of your server. Without it, the chat engine asks for `gpt-4o-mini`.
- Set `allow_system_prompts` to `true`. Without it, the chat engine drops the system message that describes the tools.

## The tool

| Argument | Default | Meaning |
| :--- | :--- | :--- |
| `query` | required | The question or expression, in English |
| `units` | `metric` | `metric` or `imperial` |

The output has one field, `result`, with the text of the [Wolfram Alpha LLM API](https://products.wolframalpha.com/llm-api/documentation).

The toolbox reads one configuration key, `appid`. It does not translate.
It sends the coordinates from `location.coordinate`, as the [retrieval engine](retrieval-engine.md#units-and-location) does.

When Wolfram Alpha has no answer (HTTP status 501), the text of that reply is the result.
A missing `appid`, a refused request or a connection error makes the tool call fail.
The toolbox waits up to 25 seconds for each read of a reply.

## Bus topics

A host that gives the toolbox a message bus gets these topics from the `ToolBox` base class of `ovos-plugin-manager`.
Each reply uses the request topic with `.response` at the end.

| Request topic | Request data | Reply data |
| :--- | :--- | :--- |
| `ovos.persona.tools.discover` | none | `tools`, `toolbox_id` |
| `ovos.persona.tools.ovos-wolfram-alpha-tools.call` | `name`, `kwargs` | `result` or `error`, and `toolbox_id` |
| `ovos.persona.tools.call` | `toolbox_id`, `name`, `kwargs` | `result` or `error`, and `toolbox_id` |

The topic `ovos.persona.tools.call` needs `ovos-plugin-manager` 3.0.1a1 or a later version.

---

[← Prev](retrieval-engine.md) · [Home](index.md) · [Next →](python.md)
