# Rscript r/test.R (run from repository root)
source("r/anpr.R")
bank <- load_templates("shared/templates.csv")
stopifnot(length(unique(bank$labels))==36, ncol(bank$bits)==384)
manifest <- read.csv("shared/fixtures/manifest.csv",stringsAsFactors=FALSE,na.strings="NA")
iou <- function(a,b) {
  inter <- max(0,min(a[3],b[3])-max(a[1],b[1]))*max(0,min(a[4],b[4])-max(a[2],b[2]))
  area <- function(x) (x[3]-x[1])*(x[4]-x[2])
  inter/(area(a)+area(b)-inter)
}
rows <- lapply(seq_len(nrow(manifest)),function(i) {
  c <- manifest[i,]
  result <- anpr(png::readPNG(file.path("shared/fixtures",c$file)),bank)$result
  expected <- ifelse(is.na(c$expected),"",c$expected)
  positive <- nzchar(expected)
  overlap <- if (positive && !is.null(result$bbox_xyxy))
    iou(result$bbox_xyxy,as.numeric(unlist(c[c("x0","y0","x1","y1")]))) else NA_real_
  pass <- identical(result$text,expected) &&
    (if (positive) result$status=="recognized" && !is.na(overlap) && overlap>=.8 else result$status=="not_found")
  data.frame(file=c$file,expected=expected,predicted=result$text,status=result$status,
             iou=overlap,exact=pass,similarity=result$mean_similarity,elapsed_ms=result$elapsed_ms)
})
results <- do.call(rbind,rows)
dir.create("output",showWarnings=FALSE)
write.csv(results,"output/r_benchmark.csv",row.names=FALSE)
print(results)
stopifnot(all(results$exact))
stopifnot(anpr(matrix(0,200,300),bank)$result$status=="not_found")
