# Architecture

Three layers share one engine. The science lives in Python and knows nothing
about HTTP, DSH or the browser.

```
                 +-----------------------------+
  DSH Desktop ->  | dsh/index.js  (host plugin) | --.
                 |   /gsnorna-api/gsnorna/*        |   |
                 +-----------------------------+   |
                                                   v
  browser ----->  +-----------------------------+  +--------------------------+
                  | server/app.py  (stdlib HTTP) |<-| server/bridge.py         |
                  |   GET /, /health, /api/*     |  | token check + random port|
                  +-----------------------------+  +--------------------------+
                                   |
                                   v
                  +-----------------------------+
                  | core/engine.py               |
                  |  scaffolds, arm search,      |
                  |  ViennaRNA screening         |
                  +-----------------------------+
                                   ^
  browser ----->  web/design.html  |  (same page in both modes)
```

## core/engine.py — the science

Pure functions over sequences; no file, network, clock or environment access.
ViennaRNA is imported lazily by `load_vienna()`, so importing the module never
fails on a machine without the bindings, and the error is user-facing rather
than a stack trace.

| function | role |
| --- | --- |
| `normalize_sequence(text)` | strip FASTA headers/whitespace/digits, uppercase, validate A/C/G/T/U |
| `fill_scaffold(name, guides)` | substitute `{g1}..{g4}` into the ACA19/ACA36 template, return the sequence and the four guide spans |
| `_guide_pair_for_arms(left, right)` | build the antiparallel guide arms from the 5′/3′ target flanks, optionally forcing a G:U |
| `_evaluate_candidate(...)` | one candidate: MFE fold, expected paired bases per pocket, constrained guide-open fold, scaffold pair retention, gates, score |
| `unpaired_probabilities`, `expected_paired_nucleotides` | constrained partition functions and bpp marginals |
| `design(payload)` | validate input, enumerate arms and scaffolds, add bounded G:U rescue variants, sort, return the report |

Constants are data: `SCAFFOLDS` (ACA19, ACA36, plus reference-only ACA19-WT and
ACA19-5addCU), `DESIGNABLE_SCAFFOLDS`, `CODONS`, `PAIR_WOBBLE`.

Hard gates per candidate: two hairpin loops in the guide-open fold, expected
paired fraction ≤ 0.50 in each pocket, ≥ 0.90 retention of fixed scaffold pairs.
Ranking is a weighted sum (mean paired fraction, catalytic edge openness, wobble
penalty, hairpin shortfall, guide-open ΔMFE).

## server/app.py — standalone HTTP layer

`ThreadingHTTPServer` with one handler. Routes: the page, `/health`,
`/api/design`, `/api/cleanup` and per-candidate SVG plots.

* Configuration comes only from the environment: `GSNORNA_HOST`,
  `GSNORNA_PORT` (0 = OS-assigned free port).
* A design run may return up to 100 candidates; the handler keeps the returned
  candidates per browser session id so `/api/structure/<session>/<n>.svg` can
  render an RNAplot on demand, strip any `<script>` from the SVG, and cache it.
* Sessions expire after six hours and are deleted on shutdown; plots live in the
  system temp directory, never in the repository.
* Request bodies are capped at 2 MB; errors are returned as `{"error": ...}`
  with status 400 so the page can display them.

## server/bridge.py — DSH sidecar adapter

The same handler, plus a `X-RNA-Token` check, bound to `127.0.0.1:0`. It reads
the repo path and scratch directory from argv, points `tempfile.tempdir` at the
scratch directory, prints one JSON line `{"kind": "dsh-gsnorna-design", "port":
N}` for the launcher, and exits when its owner closes stdin ("shutdown"). The
token exists because the DSH host proxies authenticated browser traffic; the
standalone server has no such proxy and therefore no token.

## web/design.html — the page

One self-contained file: markup, two style blocks and one script. It posts JSON
to relative `/api/...` URLs and renders candidate cards, dot-bracket arcs,
guide/target alignment rows and amino-acid tracks. No bundler, no dependency.

## dsh/ — DeepSeek Harness glue

| file | role |
| --- | --- |
| `index.js` | host plugin: registers the `/gsnorna-api` route prefix and serves the gsnorna module only; proxies to the sidecar, adapts the page, prefixes plot URLs |
| `client.js` | web client: registers the "gSnoRNA design" sidebar panel and its "main" slot; loads the page in a sandboxed iframe; pushes host theme tokens into the frame; retries health |
| `embed.js` | rewrites the standalone page for embedding: title, `/api/` → `/gsnorna-api/gsnorna/api/`, theme CSS variables, zoom dialog for structure plots |
| `service.js` | spawns `server/bridge.py`, validates the startup line, exposes `request()`/`dispose()` |
| `local-http.js` | loopback-only `fetch` replacement built on `node:http` (avoids an Electron parser crash) |
| `response-stream.js` | streams an upstream `Response` into the host's `res` with cancellation |

Request flow in plugin mode:

```
browser -> /gsnorna-api/gsnorna/ -> index.js (auth + route) -> backend.request("/")
        -> http://127.0.0.1:<random>/ (bridge) -> server.app Handler -> file
browser -> /gsnorna-api/gsnorna/api/design -> ... -> core.engine.design -> JSON
        -> index.js rewrites structure_plot_url to /gsnorna-api/gsnorna/api/structure/...
```

Only the gsnorna module is registered: the route prefix is `/gsnorna-api`, the
module path is `/gsnorna-api/gsnorna`, and every other path returns 404.

## Porting notes

* `core/engine.py` is a byte-for-byte port: the design logic, thresholds,
  scaffold strings and JSON field names are unchanged, because published
  workflows depend on them.
* `server/app.py` keeps the original handler behaviour; only the module import,
  template path and environment variable names changed.
* The DSH glue was reduced to the single gsnorna module; the tRNA module, the
  native in-panel DSH conversation, the vendored Mol* assets and their routes
  were removed rather than left dormant.
* `examples/` provides six public reference constructs and three public target
  contexts, each attributed to the published supplementary table it came from.
* No machine-specific path, user name or token remains; everything is
  environment- or config-driven.
