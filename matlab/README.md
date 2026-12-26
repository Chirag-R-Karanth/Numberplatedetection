# MATLAB preprocessing stage

MATLAB does grayscale contrast enhancement (1st/99th percentile stretch).
Python supplies EXIF-corrected grayscale, runs localization and template
recognition on MATLAB's enhanced pixels, then exports the annotated image,
six-stage pipeline and JSON. MATLAB is not a second recognition program.

Use MATLAB R2020b or later with a working license and `matlab` on PATH (base
MATLAB is sufficient for this script). Or specify the executable path via
`MATLAB_EXECUTABLE` (e.g. the path to matlab.exe on Windows).
The headless job takes absolute `ANPR_INPUT` and `ANPR_ENHANCED` paths and
returns a 16-bit grayscale PNG. No Engine API, GUI or MATLAB Runtime required.

From repository root:

```sh
python python/pipeline.py run shared/fixtures/night.png --backend matlab
python -m unittest discover -s tests -p 'test_matlab.py' -v
```

A MATLAB license is required on the host, not the phone. If unavailable,
explicitly select `--backend python`; no silent fallback occurs.
The live MATLAB smoke test skips if MATLAB is missing; don't claim native
validation until it passes. Legacy MATLAB detector/UI is preserved in
`rebuild/matlab`.
