# Python API
<!-- agent-hint
covers: the methods of WolframAlphaRetrievalEngine and WolframAlphaApi
source: ovos_wolfram_alpha_plugin/__init__.py
generated: no
verify: python3 docs/check_examples.py
see: docs/retrieval-engine.md
-->

This page is for code that calls the plugin directly.
All names come from the module `ovos_wolfram_alpha_plugin`.

## Engine

```python
from ovos_wolfram_alpha_plugin import WolframAlphaRetrievalEngine, TranslationError

engine = WolframAlphaRetrievalEngine(config={"appid": "YOUR-APPID"})

try:
    print(engine.get_spoken_answer("speed of light", lang="en"))
except TranslationError as error:
    print(error)

for pod in engine.get_expanded_answer("Neptune", lang="en"):
    print(pod["title"], pod.get("summary") or pod.get("img"))

print(engine.get_image("benzene molecular structure", lang="en"))
```

The constructor takes `config` and an optional `translator`, a `LanguageTranslator` instance.
With a `translator`, the engine does not load a translation plugin.

| Engine method | Returns | When a translation fails |
| :--- | :--- | :--- |
| `query(query, lang=None, k=3)` | list of `(answer, score)` tuples | `[]` |
| `get_spoken_answer(query, lang=None, units=None)` | a sentence, or `None` without an answer | raises `TranslationError` |
| `get_expanded_answer(query, lang=None, units=None)` | list of pods | `[]` |
| `get_image(query, lang=None, units=None)` | path of an image file | `None` |
| `make_speakable(summary)` | text for speech (static method) | not applicable |

`query` does not use `k`: the list has one answer at most.
`query` handles request errors and a missing `appid`. The other three request methods raise them.

`units` of `get_spoken_answer`, `get_expanded_answer` and `get_image` does not come from the `units` key of the configuration.
Without the argument, `get_spoken_answer` and `get_image` use `system_unit` from `mycroft.conf`.
`get_expanded_answer` then sends no unit system.

### Pods

`get_expanded_answer` uses the Full Results API. Each pod is a dictionary with `title`, and with `summary` or `img`.

It leaves out the pods with these titles: `Input interpretation`, `Interpretation`, `Result`, `Value`, `Image`.
For the direct answer, use `get_spoken_answer`.

It also leaves out an entry whose whole text is in parentheses.
It joins consecutive text entries with the same title, and it makes each summary speakable.
When two consecutive entries have the same title and one of them is an image, the method raises `KeyError`.
A joined pod has the keys `summary` and `img`, and its `img` is `None`.
The method puts the title at the start of each summary.

`make_speakable` removes parentheses with the text in them, and it writes out units such as `km/s` and `kg`.
When a text contains `(human: ` and no `)` before it, the method also removes the text before that parenthesis, so the value is lost.

### Images

`get_image` uses the Simple API. It keeps the image in the system temporary directory.
It returns the stored file for the same question.
The method does not check the reply, so check the file before you show it.

## API client

`WolframAlphaApi(key)` calls the Wolfram Alpha endpoints in English and does not translate.

```python
from ovos_wolfram_alpha_plugin import WolframAlphaApi

api = WolframAlphaApi(key="YOUR-APPID")
print(api.spoken("2+2", lat_lon=(0.0, 0.0)))
print(api.llm("2+2", lat_lon=(0.0, 0.0)))
data = api.full_results("2+2", lat_lon=(0.0, 0.0))
```

| Method | Endpoint on the Wolfram Alpha hosts | Timeout in seconds |
| :--- | :--- | :--- |
| `spoken` | `api.wolframalpha.com/v1/spoken` | 10 |
| `llm` | `api.wolframalpha.com/v1/llm-api` | 25 |
| `full_results` | `api.wolframalpha.com/v2/query` | 25 |
| `simple` | `api.wolframalpha.com/v1/simple` | 25 |
| `get_image` | `api.wolframalpha.com/v1/simple` | 25 |
| `query_recognizer` | `www.wolframalpha.com/queryrecognizer/query.jsp` | 25 |

The methods other than `get_image` take `query`, `units="metric"`, `lat_lon` and `optional_params`.
`optional_params` is a dictionary of more request parameters.
Without `lat_lon`, the coordinates come from `latitude` and `longitude` in `optional_params`.
When one of the two is missing, both come from `mycroft.conf`.
`query_recognizer` sends no coordinates.
`get_image` takes `query` and `units`.

`spoken`, `llm` and `simple` return text. `full_results` and `query_recognizer` return the decoded JSON.
A comment in the source says that the server refuses the `query_recognizer` request.

`spoken` and `llm` raise `requests.HTTPError` for a failed status other than 501.
The other methods do not check the status.
Without a key, a request raises `MissingAppIdError`.
A connection error names the endpoint without the request parameters.

---

[← Prev](toolbox.md) · [Home](index.md) · [Next →](docker.md)
