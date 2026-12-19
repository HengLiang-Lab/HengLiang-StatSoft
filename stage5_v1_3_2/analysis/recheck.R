# Base R only, run at project root after calculation.py. No data are downloaded.
options(stringsAsFactors=FALSE, digits=13)
folder <- 'stage5_v1_3_2/evidence'
input <- 'stage3/replication'
results <- read.csv(file.path(folder, 'decision_values.csv'))
plan <- read.csv(file.path(input, 'scenarios.csv'))
stopifnot(nrow(results)==26, !anyNA(results), !anyDuplicated(results[c("case_id","metric")]))
stopifnot(setequal(plan$case_id,results$case_id))
keys <- c("A5","H10","R15")
# Keep relevant methods only while streaming all rows, total vs analysed sample are reported separately.
con <- gzfile(file.path(input,"classes.csv.gz"),"rt")
header <- strsplit(readLines(con,1),",",fixed=TRUE)[[1]]
stopifnot(identical(header[1:9], c("case_id","rep","method","n_pair","right1","tied1","right2","tied2","shift_x2")))
parts <- list()
n <- 0L
repeat {
  block <- readLines(con, n=50000)
  if (!length(block)) break
  n <- n+length(block)
  a <- grep("^[^,]+,[0-9]+,(A5|H10|R15),",block,value=TRUE)
  if (length(a)>0) parts[[length(parts)+1L]] <- read.csv(text=a,header=FALSE,col.names=header)
}
close(con)
d <- do.call(rbind,parts)
stopifnot(n==1205000, nrow(d)==195000,all(d$n_pair==120),!anyNA(d[1:9]),
          !anyDuplicated(d[c("case_id","rep","method")]),setequal(d$case_id,plan$case_id))
stopifnot(all(d$right1+d$tied1<=120), all(d$right2+d$tied2<=120),
          all(as.matrix(d[5:9])>=0),all(d$shift_x2<=16*2*15))
d$acc <- (d$right1+d$right2+(d$tied1+d$tied2)/2)/2
d$move <- d$shift_x2/32
differences <- numeric(0)
for(i in seq_len(nrow(results))){
  x <- results[i,]
  z <- d[d$case_id==x$case_id,]
  M <- sapply(keys,function(name){
    r <- z[z$method==name,]
    stopifnot(identical(sort(r$rep),1:5000))
    r[order(r$rep),x$metric]
  })
  # Orient both metrics so positive means improvement. Accuracy is already in pairs.
  if(x$metric=="move")M <- -M
  ord <- order(colMeans(M),decreasing=TRUE)
  stopifnot(keys[ord[1]]==x$first,keys[ord[2]]==x$next_id)
  delta <- M[,ord[1]]-M[,ord[2]]
  m <- mean(delta)
  ci <- m+c(-1,1)*qnorm(1-0.05/6)*sd(delta)/sqrt(nrow(M))
  differences <- c(differences,abs(c(x$gain,x$lower,x$upper)-c(m,ci)))
  if(x$case_id=="base" && x$metric=="acc")base <- c(m,ci)
}
stopifnot(max(differences)<1e-9,length(differences)==78L)
states <- sapply(c(1,1.6,2),function(v)if(base[2]>v)"met" else if(base[3]<v)"short" else "uncertain")
stopifnot(identical(states,c("met","uncertain","short")))
# Independent cross-setting check on the historical scan and the author's tie example.
df <- read.csv("rank-noise-guide/selection-730413.csv",fileEncoding="UTF-8-BOM")
a <- df[df$record=="mean" & df$metric=="acc",]
stopifnot(nrow(a)==21,!anyDuplicated(a[c("method","rankNoise")]))
mat <- xtabs(estimate~rankNoise+method,data=a)
stopifnot(identical(as.numeric(rownames(mat)),as.numeric(0:6)),ncol(mat)==3)
stopifnot(which.max(colMeans(mat[1:4,]))==3,which.max(colMeans(mat))==2,which.max(apply(mat,2,min))==2)
manual <- rbind(c(92,94,97),c(92,94,95),c(92,94,90))
stopifnot(identical(colMeans(manual),c(92,94,94)))
report <- c(R.version.string,
 sprintf("PASS raw %d rows, analysed %d. Unique (case_id, rep, method). 13 x 5000 x 3.",n,nrow(d)),
 sprintf("PASS Web vs raw independent R. 26 method orders, 78 values, max absolute difference %.4g < 1e-9.",max(differences)),
 sprintf("PASS baseline gain %.8f pairs, simultaneous 95%% [%.8f, %.8f].",base[1],base[2],base[3]),
 paste("PASS thresholds 1, 1.6, 2 pairs:",paste(states,collapse=", ")),
 sprintf("PASS equally weighted rank noise 0-3 R %.6f%%, 0-6 R %.6f%%, H %.6f%%. Worst H wins.",mean(mat[1:4,3]),mean(mat[,3]),mean(mat[,2])),
 "PASS arithmetic tie: 92%, 94%, 94%. Not a simulation.",capture.output(sessionInfo()))
writeLines(report,file.path(folder,"R.txt"))
cat(paste(head(report,7),collapse="\n"),"\n")
