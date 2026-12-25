# Container image
<!-- agent-hint
covers: the container image, its persona, its port and its environment variable
source: Dockerfile, entrypoint.sh, .github/workflows/docker.yml
generated: no
verify: python3 docs/check_examples.py
see: README.md
-->

The image `ghcr.io/openvoiceos/ovos-wolfram-alpha-plugin` runs `ovos-persona-server` with one persona, `WolframBot`.
That persona uses the retrieval engine of this plugin. You do not need an OpenVoiceOS device.

## Run

```bash
docker run -p 8392:8337 -e WOLFRAM_APPID=YOUR-APPID \
    ghcr.io/openvoiceos/ovos-wolfram-alpha-plugin:dev
```

The server listens on port `8337` in the container. It has an OpenAI-compatible API:

```bash
curl http://localhost:8392/openai/v1/models
curl http://localhost:8392/openai/v1/chat/completions \
    -H "Content-Type: application/json" \
    -d '{"model": "WolframBot", "messages": [{"role": "user", "content": "distance from earth to the moon"}]}'
```

With Compose:

```yaml
services:
  wolfram-persona:
    image: ghcr.io/openvoiceos/ovos-wolfram-alpha-plugin:dev
    ports:
      - "8392:8337"
    environment:
      - WOLFRAM_APPID=YOUR-APPID
    restart: unless-stopped
```

## Environment

| Variable | Effect |
| :--- | :--- |
| `WOLFRAM_APPID` | The entry script writes it as the `appid` of the retrieval engine. |

Without `WOLFRAM_APPID`, the server starts, logs that no `appid` is configured and gets no answer from the engine.

## Limits

- The image installs no translation plugin by name. The server gives the engine the language of its own configuration, not of the message. Send questions in English.
- The server starts with `--mcp`. The `appid` does not reach the [toolbox](toolbox.md), so a `search_wolfram_alpha` call to this server fails.

## Contents

The image installs the released packages from PyPI, not the source tree: `ovos-wolfram-alpha-plugin`, `ovos-persona` and `ovos-persona-server`.
The `docker` workflow publishes the tag `dev` on each push to the branch `dev`.
The workflow caches the install layers, so the image can hold an older release than PyPI.
To see the version in your copy of the image, run:

```bash
docker run --rm --entrypoint pip ghcr.io/openvoiceos/ovos-wolfram-alpha-plugin:dev show ovos-wolfram-alpha-plugin
```

---

[← Prev](python.md) · [Home](index.md)
