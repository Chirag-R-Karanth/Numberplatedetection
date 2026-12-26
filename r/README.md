# R implementation

Independent native R matrix processing: percentile normalization, Otsu threshold,
binary closing, 8-connected components, projection segmentation and Hamming
agreement with the shared 24×16 raster bank. No Python subprocess or OCR service.

From the repository root:

```r
install.packages("png")
```

```sh
Rscript r/run.R shared/fixtures/night.png output/r
Rscript r/test.R
```

The runner writes `result.csv` and a six-stage `pipeline.png`; the regression
suite writes `output/r_benchmark.csv` and requires exact fixture text, IoU ≥ 0.8,
and rejection of the scene without a plate. Use PNG input; convert other formats
to PNG first. Native R flood fill is intentionally readable rather than fast.
