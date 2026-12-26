# Run from the repository root: Rscript r/run.R input.png [output-directory]
source("r/anpr.R")
args <- commandArgs(trailingOnly=TRUE)
if (length(args)<1) stop("Usage: Rscript r/run.R input.png [output-directory]")
out <- if(length(args)>=2) args[2] else "output/r"
dir.create(out,recursive=TRUE,showWarnings=FALSE)
r <- anpr(png::readPNG(args[1]),load_templates("shared/templates.csv"))
res <- r$result
write.csv(data.frame(status=res$status,text=res$text,mean_similarity=res$mean_similarity,
                     bbox_xyxy=paste(res$bbox_xyxy,collapse=" "),format_valid=res$format_valid,
                     elapsed_ms=res$elapsed_ms),file.path(out,"result.csv"),row.names=FALSE)
draw <- function(m,title,invert=FALSE) {
  plot.new(); title(main=title,line=.4)
  if (is.null(m)) return(invisible(NULL))
  if (invert) m <- 1-m
  rasterImage(as.raster(m),0,0,1,1,interpolate=FALSE)
}
png(file.path(out,"pipeline.png"),width=1350,height=760,res=110)
par(mfrow=c(2,3),mar=c(1,1,2,1),oma=c(0,0,3,0))
draw(r$original,"1. Input / localization")
if (!is.null(res$bbox_xyxy)) {
  b<-res$bbox_xyxy; h<-dim(r$gray)[1]; w<-dim(r$gray)[2]
  rect(b[1]/w,1-b[4]/h,b[3]/w,1-b[2]/h,border="springgreen3",lwd=2)
}
draw(r$gray,"2. Grayscale"); draw(r$enhanced,"3. Contrast stretch")
draw(r$found$plate,"4. Plate"); draw(r$found$mask,"5. Character mask",TRUE)
strip<-if(is.null(r$found)) NULL else do.call(cbind,lapply(r$found$glyphs,function(g)cbind(g,matrix(FALSE,24,3))))
draw(strip,"6. Normalized glyphs",TRUE)
mtext(paste(res$status,res$text),outer=TRUE,cex=1.5,font=2)
invisible(dev.off())
print(res)
