# gsnorna-design

Design **ACA19 / ACA36 guide-snoRNA (gsnoRNA)** candidates for a chosen U (RNA)
or T (DNA) site in a target transcript, and rank them with ViennaRNA
secondary-structure screening.

One codebase, two ways to run it:

* **standalone** — a local Python web server plus a browser page, no DSH needed;
* **DSH plugin** — the same page inside a DeepSeek Harness sidebar panel.

The target sequence is never modified: the designer only changes the four
`TARGET` guide slots of the ACA19/ACA36 scaffold.

## What it does

For one 1-based target position, the engine:

1. locks the input target (DNA or RNA) and the TN/UN dinucleotide pocket;
2. enumerates every left/right guide-arm length pair in the requested range and
   fills the four scaffold `TARGET` slots;
3. screens each candidate fold with ViennaRNA — at least two hairpin loops with
   the guide region forced open, each pocket's expected paired fraction below
   0.50, and at least 90% retention of the fixed scaffold base pairs;
4. optionally retests a bounded set of single G:U wobble variants on the best
   arm combinations;
5. ranks the survivors (lower score is better) and returns the top candidates.

The pocket metric is the expected number of paired guide bases from the
ViennaRNA base-pair probability matrix, averaged over both pockets. Catalytic
edge unpaired probability, guide-open ΔMFE and wobble count are secondary terms.

## Quickstart 1 — standalone web app

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
. .venv/bin/activate
pip install -r requirements.txt      # ViennaRNA wheel (only external dependency)

python server/app.py
# gSnoRNA design: http://127.0.0.1:8768
```

Open the printed URL, paste a target sequence, set the 1-based U/T position and
press **设计并筛选** (design and screen). The page is served from
[web/design.html](web/design.html) and its UI text is Chinese, ported as-is.

A request/response pair you can replay is in
[examples/example_request.json](examples/example_request.json) and
[examples/expected_output.sample.json](examples/expected_output.sample.json).

## Quickstart 2 — DSH plugin

1. Install the Python environment as above and note the interpreter path
   (`venv/bin/python` or `venv\\Scripts\\python.exe`).
2. Add the block from [cordis.patch.yml](cordis.patch.yml) to your DSH cordis
   patch file and restart DSH.
3. Open the "gSnoRNA design" panel in the sidebar.

Host configuration keys (all optional, shown with defaults):

```yaml
- insert:
    - id: dsh-gsnorna-design
      name: dsh-gsnorna-design
      config:
        projectRoot: /path/to/gsnorna-design   # defaults to the plugin checkout
        python: /path/to/venv/bin/python       # defaults to GSNORNA_PYTHON or "python"
        stateDir: /tmp/dsh-gsnorna-design      # scratch dir for the sidecar
```

The DSH sidecar adds a per-launch shared-secret header and binds a random
loopback port. The standalone server never requires a token.

## Input rules

| rule | detail |
| --- | --- |
| alphabet | DNA (A/C/G/T) or RNA (A/C/G/U); FASTA headers, whitespace and digits are ignored; T and U must not be mixed |
| target lock | the target sequence is used verbatim; no local opening, no synonymous edits, no site substitution |
| site | `position` is 1-based and must already be T/U, and one more base must follow it (the TN/UN pocket) |
| region | `unknown` / `coding` / `noncoding`; `coding` additionally needs a 1-based `coding_start` and is used only to show amino acids |
| arms | `min_arm` and `max_arm` satisfy 4 ≤ min ≤ max ≤ 12 |
| scaffolds | `ACA19` and/or `ACA36`; `ACA19-WT` and `ACA19-5addCU` are reference-only and rejected for design |
| search | `search_mode` = `balanced` (4 wobble seeds per scaffold) or `thorough` (8) |

## HTTP API

| method | path | purpose |
| --- | --- | --- |
| GET | `/` , `/design.html` | the designer page |
| GET | `/health` | `{"status":"ok","module":"gsnorna"}` |
| POST | `/api/design` | run a design; JSON body as in `examples/example_request.json` |
| POST | `/api/cleanup` | drop a session's cached structure plots (body: session id) |
| GET | `/api/structure/<session>/<n>.svg` | ViennaRNA RNAplot SVG for candidate `n` |

Under the DSH plugin the same routes live under `/gsnorna-api/gsnorna/`, for example
`GET /gsnorna-api/gsnorna/` and `POST /gsnorna-api/gsnorna/api/design`.

## CLI and environment

| item | default | meaning |
| --- | --- | --- |
| `python server/app.py` | port 8768 | start the standalone server |
| `python server/app.py --port 0` | — | bind any free port and print the real URL (handy for smoke tests) |
| `--host`, `--port` | `GSNORNA_HOST` / `GSNORNA_PORT` | explicit flags override the environment |
| `python -m unittest discover -s tests -v` | — | run the test suite (~7 s) |
| `GSNORNA_HOST` | `127.0.0.1` | bind address; keep it loopback unless you add your own access control |
| `GSNORNA_PORT` | `8768` | bind port; `0` asks the OS for a free port |
| `GSNORNA_PYTHON` | `python` | interpreter the DSH plugin launches for `server/bridge.py` |
| `GSNORNA_TOKEN` | — | shared secret set by the plugin for the sidecar; never needed standalone |

## Tests

```bash
python -m unittest discover -s tests -v
```

Covers the DNA/RNA normaliser, scaffold slot filling for both scaffolds, the
refusal to design on the wild-type/comparator scaffolds, target immutability,
the structure gates, and folding of the six published reference constructs in
[examples/reference_constructs.fasta](examples/reference_constructs.fasta).

## Repository layout

```
core/engine.py     ViennaRNA design engine (scaffolds, arm enumeration, screening)
server/app.py      standalone HTTP server + JSON API
server/bridge.py   authenticated sidecar used by the DSH plugin
web/design.html    single-page UI (no build step, no bundler)
dsh/*.js           DSH host plugin, sidebar client, embed adapter, sidecar launcher
examples/          curated public inputs, one expected-output sample, provenance
tests/             stdlib unittest suite
docs/ARCHITECTURE.md  how the three layers fit together
```

## Licence

MIT — see [LICENSE](LICENSE).

## Sources and citation

The scaffolds, guide-arm search and structure screening are ported from the
authors' design code used with these papers; the example sequences come from
their public supplementary tables:

* Song et al. (2022) *CRISPR-free, programmable RNA pseudouridylation to suppress
  premature termination codons.* Mol Cell. <https://doi.org/10.1016/j.molcel.2022.11.011>
* Liu et al. (2025) *RNA codon expansion via programmable pseudouridine editing
  and decoding.* Nature. <https://doi.org/10.1038/s41586-025-09165-x>
* ViennaRNA: Lorenz et al. (2011) *ViennaRNA Package 2.0.* Algorithms Mol Biol.
  <https://doi.org/10.1186/1748-7188-6-26>

If this tool contributes to published work, cite the papers above and the
ViennaRNA package; see [examples/README.md](examples/README.md) for the exact
table each sequence came from.

## Disclaimer

All scores, gates and rankings are **heuristic secondary-structure screens**
computed from ViennaRNA folding and base-pair probabilities. They are not
predictions of editing efficiency, pseudouridylation yield, off-target activity
or any experimental outcome, and nothing here replaces wet-lab validation.
Use the candidate list as a shortlist for testing, not as evidence of function.
