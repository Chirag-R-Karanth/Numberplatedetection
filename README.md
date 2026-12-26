# Number Plate Detection

One local, single-photo classical image-processing pipeline. MATLAB and Python
now cooperate instead of running two separate recognition systems.

![Measured Python output on the original synthetic low-light fixture](results/night_pipeline.jpg)

## Architecture

```mermaid
flowchart LR
    A[Phone photo or local inbox] --> B[Python job runner: decode and orient]
    B --> C[MATLAB: percentile contrast stretch]
    B -. explicit Python-only mode .-> D[Python contrast stretch]
    C --> E[Python: locate plate and segment glyphs]
    D --> E
    E --> F[Template matching and format check]
    F --> G[Annotated image, pipeline visual, enhanced PNG and JSON]
```

MATLAB receives a grayscale PNG and writes a 16-bit enhanced PNG. Python
actually consumes that image for morphology, region selection, glyph
normalization and template matching. It is not a parallel demonstration.
No remote inference, external OCR service or MATLAB Engine dependency.

## 1. Install

From the repository root:

```sh
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS (instead):
# source .venv/bin/activate
python -m pip install -r python/requirements.txt
```

For hybrid mode, install licensed MATLAB R2020b+ on the PC and make its
executable available on PATH. Base MATLAB is sufficient. If needed, set
`MATLAB_EXECUTABLE` to its full executable path. Hybrid mode fails explicitly
if MATLAB is unavailable; choose Python-only mode to run without it.

## 2. Mobile wrapper

```sh
python mobile/server.py --bind 0.0.0.0 --backend matlab
# On a host without MATLAB:
# python mobile/server.py --bind 0.0.0.0 --backend python
```

Connect the PC and phone to the same trusted Wi-Fi, then open the private
URL printed by the server on the phone (use the PC LAN IP if needed).
Choose **Take photo** or **Choose file**, then **Process photo**. The host
stores the original in its inbox, runs the same backend, and returns the
annotated image, registration prediction, pipeline visualization and JSON.
No native APK or cloud compute is required. See [mobile instructions](mobile/README.md).

HTTP on a local network is not encrypted. Do not expose the service
publicly. The default loopback bind is available for PC-only testing.

## 3. Automatic folder processing

```sh
python python/pipeline.py watch --backend matlab
# Without MATLAB:
# python python/pipeline.py watch --backend python
```

Drop an image into `output/jobs/inbox/` (JPEG, PNG, WebP or BMP; at most
20 MiB and 12 million pixels). The watcher processes new or changed files
after they are stable across two polls. For safest transfer, copy to a
temporary filename and rename once complete.

Each image produces its own folder, for example:

```text
output/jobs/
├── inbox/
│   └── night.png                       # source remains untouched
├── results/
│   └── night-matlab-<content-hash>/
│       ├── annotated.png               # source with proposed plate outlined
│       ├── enhanced.png                # exact 16-bit enhancement handoff
│       ├── pipeline.png                # six stages and predicted characters
│       └── result.json                 # text, bbox, backend and timings
└── errors/                             # per-input errors, if any
```

Outputs are published atomically and keyed by backend and image content;
rerunning an identical named image returns the existing complete result.
Inputs are never deleted automatically. On error, check the terminal or
`errors/`. Restart the watcher to retry unchanged inputs.

For a single image without the watcher:

```sh
python python/pipeline.py run shared/fixtures/night.png --backend matlab
# Optional: --workspace path/to/jobs
# Python-only:
python python/pipeline.py run shared/fixtures/night.png --backend python
```

## 4. Test and benchmark

```sh
python -m unittest discover -s python -v
python -m unittest discover -s tests -v
python python/benchmark.py
```

The original Python regression covers day, simulated low-light, overcast
and no-plate scenes. The integration suite checks actual artifact creation,
folder watching, mobile HTTP upload/download, idempotence, validity checks and that recognizer output
changes when the MATLAB stage returns different pixels. An actual MATLAB
integration test runs when a MATLAB executable is installed; without it,
only the handoff contract (mocked MATLAB pixels) is tested.

| Existing synthetic fixture | Expected | Previous measured Python output | IoU |
|---|---|---|---:|
| Day | KA05KE1234 | KA05KE1234 | 1.00 |
| Simulated low light | MH12AB5678 | MH12AB5678 | 1.00 |
| Simulated overcast | DL08CP2046 | DL08CP2046 | 1.00 |
| No plate | — | No detection | — |

The previous measured CSV and pipeline previews remain under `results/`.
These four synthetic cases are regression tests, not real-world accuracy.
The templates use font-derived raster glyphs. Template agreement is not a
calibrated probability. Designed for single-row, roughly horizontal,
light-background plates with dark separated characters. Severe blur, tilt,
small/distant plates, multi-line layouts and occlusion can fail. Use
permitted photos only; do not make enforcement or identification decisions
from a prediction.

## Repository layout

| Path | Purpose |
|---|---|
| `matlab/preprocess_job.m` | Single headless MATLAB preprocessing stage |
| `matlab/anpr.m`, `r/` | Preserved legacy experiments (not used by active pipeline) |
| `python/anpr.py` | Recognition core and legacy Python-only CLI |
| `python/pipeline.py` | Hybrid orchestration, file watcher and artifacts |
| `mobile/` | Responsive photo capture wrapper and local upload server |
| `shared/` | Shared raster templates and original synthetic fixtures |
| `tests/` | Integration and folder-processing tests |
| `tools/` | Reproducible fixture generation |
| `results/` | Historical measured Python benchmark and output examples |

The previous standalone MATLAB detector/GUI and R experiments are preserved
at their original paths on `main` and in the existing `rebuild/matlab` and
`rebuild/r` branches. They are legacy experiments, not part of the active
photo-processing workflow. See [MATLAB stage setup](matlab/PREPROCESS.md).
Dedicated camera and STM32 variants are deferred.
