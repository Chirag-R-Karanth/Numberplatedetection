# Independent classical plate recognition implementation.
# Dependency: png (for reading PNG images); all processing is native R.
stretch <- function(g) {
  q <- quantile(g, c(.01,.99), names=FALSE, type=7)
  if (diff(q) < 8/255) return(g*0)
  pmin(pmax((g-q[1])/diff(q), 0), 1)
}
otsu <- function(g) {
  b <- pmin(255L, floor(as.vector(g)*256)) + 1L
  p <- tabulate(b, nbins=256L)/length(b)
  w <- cumsum(p); m <- cumsum(p*(0:255))
  (which.max((tail(m,1)*w-m)^2/pmax(w*(1-w),1e-12))-1)/255
}
shift_mask <- function(a, dy, dx, fill=FALSE) {
  h <- nrow(a); w <- ncol(a)
  out <- matrix(fill,h,w)
  y <- seq.int(max(1L,1L+dy),min(h,h+dy))
  x <- seq.int(max(1L,1L+dx),min(w,w+dx))
  if (length(y) && length(x) && h>abs(dy) && w>abs(dx))
    out[y,x] <- a[y-dy,x-dx,drop=FALSE]
  out
}
close_mask <- function(a) {
  d <- matrix(FALSE,nrow(a),ncol(a))
  for (dy in -1:1) for (dx in -2:2) d <- d | shift_mask(a,dy,dx)
  e <- matrix(TRUE,nrow(a),ncol(a))
  for (dy in -1:1) for (dx in -2:2) e <- e & shift_mask(d,dy,dx)
  e
}
# 8-connected flood fill with a preallocated queue. Bounding boxes are 1-based
# inclusive inside R; exported coordinates are converted to 0-based xyxy.
components <- function(a) {
  h <- nrow(a); w <- ncol(a); n <- length(a)
  on <- as.vector(a); labels <- integer(n); queue <- integer(n)
  seeds <- which(on); boxes <- list(); k <- 0L
  for (seed in seeds) {
    if (labels[seed] != 0L) next
    k <- k+1L; head <- 1L; tail <- 1L
    queue[1] <- seed; labels[seed] <- k
    xmin <- w; xmax <- 1L; ymin <- h; ymax <- 1L
    while (head <= tail) {
      p <- queue[head]; head <- head+1L
      y <- (p-1L) %% h + 1L; x <- (p-1L) %/% h + 1L
      xmin <- min(xmin,x); xmax <- max(xmax,x)
      ymin <- min(ymin,y); ymax <- max(ymax,y)
      for (xx in max(1L,x-1L):min(w,x+1L)) for (yy in max(1L,y-1L):min(h,y+1L)) {
        j <- (xx-1L)*h+yy
        if (on[j] && labels[j]==0L) {
          tail <- tail+1L; queue[tail] <- j; labels[j] <- k
        }
      }
    }
    boxes[[k]] <- c(xmin,ymin,xmax,ymax,tail)
  }
  list(labels=matrix(labels,h,w), boxes=boxes)
}
normalize_glyph <- function(a) {
  p <- which(a,arr.ind=TRUE)
  if (!nrow(p)) stop("Empty glyph")
  crop <- a[min(p[,1]):max(p[,1]),min(p[,2]):max(p[,2]),drop=FALSE]
  y <- pmin(nrow(crop)-1L, floor(((0:23)+.5)*nrow(crop)/24))+1L
  x <- pmin(ncol(crop)-1L, floor(((0:15)+.5)*ncol(crop)/16))+1L
  crop[y,x,drop=FALSE]
}
load_templates <- function(path) {
  bank <- read.csv(path,colClasses="character",stringsAsFactors=FALSE)
  list(labels=bank$label, bits=do.call(rbind,lapply(strsplit(bank$bits,"",fixed=TRUE),function(s) s=="1")))
}
segment <- function(plate) {
  h <- nrow(plate); w <- ncol(plate)
  dy <- max(1,round(.12*h)); dx <- max(1,round(.035*w))
  inner <- plate[(dy+1):(h-dy),(dx+1):(w-dx),drop=FALSE]
  if (min(dim(inner))<4 || diff(range(inner))<.13)
    return(list(mask=inner!=inner,glyphs=list()))
  mask <- inner < min(.70,max(.23,otsu(inner)+.06))
  cc <- components(mask)
  keep <- vapply(cc$boxes,function(b) b[5]>=max(3,floor(nrow(inner)*.12)),logical(1))
  mask <- matrix(c(FALSE,keep)[cc$labels+1L],nrow(inner),ncol(inner))
  active <- colSums(mask)>0
  changes <- diff(c(FALSE,active,FALSE)+0L)
  starts <- which(changes==1); ends <- which(changes==-1)-1L
  glyphs <- list()
  for (j in seq_along(starts)) {
    a<-starts[j]; b<-ends[j]; piece<-mask[,a:b,drop=FALSE]
    p<-which(piece,arr.ind=TRUE)
    if (nrow(p) && b-a+1>=2 && diff(range(p[,1]))+1>=.35*nrow(inner) && b-a+1<=.9*h)
      glyphs[[length(glyphs)+1L]] <- normalize_glyph(piece)
  }
  list(mask=mask,glyphs=glyphs)
}
recognize_glyphs <- function(glyphs, templates) {
  labels <- character(length(glyphs)); scores <- numeric(length(glyphs))
  for (j in seq_along(glyphs)) {
    v <- as.vector(t(glyphs[[j]]))
    agreement <- rowMeans(templates$bits == matrix(v,nrow(templates$bits),length(v),byrow=TRUE))
    k <- which.max(agreement); labels[j] <- templates$labels[k]; scores[j] <- agreement[k]
  }
  list(text=paste0(labels,collapse=""),scores=scores)
}
valid_format <- function(s) grepl("^[A-Z]{2}[0-9]{2}[A-Z]{1,3}[0-9]{4}$",s)
locate <- function(g, templates) {
  h<-nrow(g); w<-ncol(g); best<-NULL; bestscore <- -Inf; seen<-character()
  for (threshold in c(max(.35,otsu(g)),.58,.72)) {
    cc <- components(close_mask(g>threshold))
    for (box in cc$boxes) {
      x0<-box[1]; y0<-box[2]; x1<-box[3]; y1<-box[4]
      bh<-y1-y0+1; bw<-x1-x0+1; ratio<-bw/bh; fraction<-bh*bw/(h*w)
      if (ratio<2.5 || ratio>7.5 || bh<14 || bw<55 || fraction<.008 || fraction>.45) next
      key<-paste(box[1:4],collapse=","); if (key %in% seen) next
      seen<-c(seen,key); plate<-g[y0:y1,x0:x1,drop=FALSE]
      fill<-mean(plate>threshold)
      if (fill<.45 || diff(quantile(plate,c(.1,.9),names=FALSE))<.20) next
      s<-segment(plate)
      if (length(s$glyphs)<7 || length(s$glyphs)>12) next
      rec<-recognize_glyphs(s$glyphs,templates)
      score<-mean(rec$scores)+.1*valid_format(rec$text)+.04*fill
      if (score>bestscore) {
        bestscore<-score
        best<-list(bbox_xyxy=c(x0-1,y0-1,x1,y1),plate=plate,mask=s$mask,glyphs=s$glyphs,
                   text=rec$text,scores=rec$scores)
      }
    }
  }
  best
}
anpr <- function(im, templates) {
  start<-proc.time()[["elapsed"]]
  gray<-if (length(dim(im))==2) im else .299*im[,,1]+.587*im[,,2]+.114*im[,,3]
  g<-stretch(gray); found<-locate(g,templates)
  if (is.null(found)) {
    res<-list(status="not_found",text="",bbox_xyxy=NULL,mean_similarity=NA_real_,character_scores=numeric(),format_valid=FALSE)
  } else {
    valid<-valid_format(found$text)
    confidence<-mean(found$scores)>=.78 && min(found$scores)>=.63
    res<-list(status=if(valid && confidence) "recognized" else "uncertain",
              text=found$text,bbox_xyxy=found$bbox_xyxy,mean_similarity=mean(found$scores),
              character_scores=found$scores,format_valid=valid)
  }
  res$elapsed_ms<-(proc.time()[["elapsed"]]-start)*1000
  list(result=res, original=im, gray=gray, enhanced=g, found=found)
}
