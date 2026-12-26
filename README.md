# Number Plate Recognition · Classical Digital Image Processing

An automatic number plate recognition (ANPR) experiment based on contrast
enhancement, morphological plate localization, character extraction and raster
template matching. No neural OCR or external model service.

![Actual Python output: original synthetic vehicle, localization, grayscale, enhanced image, plate and extracted glyphs](results/day_pipeline.jpg)

*Measured output on an original synthetic test scene, not a photograph or field test.*

## Pipeline

```mermaid
flowchart LR
    A[Vehicle image] --> B[Grayscale + percentile stretch]
    B --> C[Otsu / intensity masks + closing]
    C --> D[Connected components + geometry]
    D --> E[Crop + inverse threshold]
    E --> F[Vertical projection / character extraction]
    F --> G[24 × 16 normalized glyphs]
    G --> H[Template agreement + format check]
    H --> I[Text, region, status and visual stages]
```

1. Convert to grayscale; stretch the 1st–99th intensity percentiles.
2. Extract bright regions at multiple thresholds and close small gaps.
3. Filter connected components by aspect ratio, size, brightness and contrast.
4. Crop and binarize the plate; remove tiny dark components.
5. Separate characters by column projections and normalize to 24×16 pixels.
6. Compare each glyph with 180 font-derived A–Z/0–9 templates using pixel agreement;
   rank plate hypotheses using recognition agreement and a simple Indian-format
   heuristic. Report low agreement or invalid format as uncertain.

The reported similarity is pixel agreement, **not a calibrated probability**.
Bounding boxes use zero-based `[x0,y0,x1,y1]` with exclusive right/bottom bounds.

## Run Python

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r python/requirements.txt
python python/anpr.py shared/fixtures/night.png --out output/python
python -m unittest discover -s python -v
python python/benchmark.py
```

The runner accepts a local image and exports `pipeline.png` and `result.json`.
Replace the fixture path with an image you have permission to process.

## Measured Python regression results

| Original synthetic scene | Expected | Predicted | Plate IoU |
|---|---|---|---:|
| Day | KA05KE1234 | KA05KE1234 | 1.00 |
| Low-light simulation | MH12AB5678 | MH12AB5678 | 1.00 |
| Overcast simulation | DL08CP2046 | DL08CP2046 | 1.00 |
| No plate | — | No detection | — |

Four unit-test methods passed, including four manifest fixture checks. The
[per-image benchmark CSV](results/python_benchmark.csv) records timing and
agreement from an actual Python run; timing varies by machine. These four
synthetic cases are a smoke/regression suite, **not an estimate of real-world
accuracy**. No field dataset was evaluated.

![Actual Python output on the simulated low-light fixture](results/night_pipeline.jpg)

## Data and limitations

- Shared input fixtures and labels are under `shared/fixtures`; the scenes are
  generated procedurally, and registration strings are illustrative.
- The shared raster bank uses DejaVu, Liberation and Noto font glyphs generated
  by `tools/generate_fixtures.py`; the fixture font is Noto Sans Bold (not in
  the bank). The script expects those system fonts at the listed Linux paths.
- Designed for single-row, approximately horizontal, light-background plates
  with dark separated characters and adequate pixel size. Not robust to
  perspective, severe blur, touching characters, multi-line plates, occlusion,
  unusual fonts, or white vehicle bodies merging with the plate.
- The format heuristic is illustrative, not a vehicle-registration verification
  service; valid-looking text can still be wrong. Do not treat results as an
  enforcement or identity-verification decision.

## Run R

```sh
Rscript -e 'install.packages("png", repos="https://cloud.r-project.org")'
Rscript r/run.R shared/fixtures/night.png output/r
Rscript r/test.R
```

See [R documentation](r/README.md). The R implementation is independent of
Python. Its validation script is included; R was not available in the
development environment, so runtime results are pending.

## Run MATLAB

MATLAB R2020b+ and Image Processing Toolbox:

```matlab
addpath('matlab')
run_demo           % Six-stage plot and JSON using the low-light fixture
anpr_gui           % Interactive image picker
test_anpr          % Shared fixture assertions and benchmark CSV
```

See [MATLAB documentation](matlab/README.md). The MATLAB implementation uses
native image-processing operations and the same template bank, rather than
calling Python or MATLAB's OCR function. MATLAB was not available in the
development environment, so runtime validation and MATLAB-generated
screenshots are pending; the images above are explicitly Python outputs.

## Repository layout

| Path | Purpose |
|---|---|
| `python/` | Python image processing, CLI, tests and benchmark |
| `r/` | Independent R implementation, plot runner and regression suite |
| `matlab/` | MATLAB implementation, GUI, figure export and regression suite |
| `shared/` | Common template bank, synthetic fixtures and ground truth |
| `tools/` | Reproducible fixture/template generator |
| `results/` | Actual measured Python results and output previews |
