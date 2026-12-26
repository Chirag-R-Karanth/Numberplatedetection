# MATLAB implementation

Requires MATLAB R2020b or newer and Image Processing Toolbox. Implements the
same classical recognition pipeline natively with `imclose`, `bwconncomp`,
`bwareaopen`, projection segmentation, and normalized raster template matching.
No Computer Vision Toolbox, OCR engine, or Python installation is required.

From the repository root in MATLAB:

```matlab
addpath('matlab')
run_demo                     % Night fixture, output/matlab/pipeline.png
anpr_gui                     % Load your own vehicle image
test_anpr                    % Asserts fixture recognition and writes benchmark
```

For a custom image:

```matlab
[result, stages] = anpr('path/to/vehicle.jpg');
show_pipeline(result, stages);
run_demo('path/to/vehicle.jpg', 'output/custom');
```

The GUI opens the six-stage figure, including a plate rectangle, the binary
character mask and the normalized glyph strip. Results include the raw
hypothesis, format validity, character agreement scores and processing time.
