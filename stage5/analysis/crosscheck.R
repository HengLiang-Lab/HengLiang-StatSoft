# Run with Rscript --vanilla stage5/analysis/crosscheck.R in the project root.
# Reads only the compact Python round scores, not the Python function implementations.
d <- "stage5/evidence"
read <- function(file) read.csv(file.path(d, paste0(file, ".csv")), stringsAsFactors=FALSE)
x <- read.csv(gzfile(file.path(d,"reps.csv.gz")))
stopifnot(nrow(x)==10000L, identical(x$rep,seq_len(10000L)), ncol(x)==63L, !anyNA(x))
score <- function(b,method,metric) {
  code <- if(method=="R15") "S0" else method
  accuracy <- metric=="accuracy_pp"
  y <- x[[paste0("b",b,"_",code,"_",if(accuracy)"hits2" else "shift2")]]
  stopifnot(length(y)==10000L,all(y>=0),max(y)<=if(accuracy)480 else 256)
  if(accuracy) 100*y/480 else y/32
}
err <- c()
verify <- function(r,v,m) {
  se <- sd(v)/sqrt(length(v))
  q <- qnorm(1-.05/(2*m))
  ref <- c(mean(v),se,qnorm(.975)*se,mean(v)-q*se,mean(v)+q*se)
  observed <- c(r$estimate,r$mcse,r$half95,r$sim_lo,r$sim_hi)
  stopifnot(r$n==length(v),r$family==m,max(abs(ref-observed))<1e-10)
  err <<- c(err,abs(ref-observed))
}
each <- function(tb,fun) for(i in seq_len(nrow(tb))) fun(tb[i,])
each(read("factor_means"), function(r) verify(r,score(4,r$method,r$metric),1))
each(read("factor_contrasts"),function(r){
  y <- function(k) score(4,k,r$metric)
  p <- strsplit(r$contrast,"-",fixed=TRUE)[[1]]
  v <- if(length(p)==2) y(p[1])-y(p[2]) else (y("R15")-y("Rgrade"))-(y("Hraw")-y("H10"))
  verify(r,v,if(r$block=="levels") 3 else 6)
})
each(read("grid_interaction"), function(r) {
  y <- function(b,k) score(b,paste0("S",k),r$metric)
  verify(r,(y(8,3)-y(2,3))-(y(8,0)-y(2,0)),2)
})
each(read("grid_contrasts"),function(r){
  y <- function(k) score(r$bias_sd, if(k=="R15") paste0("S",r$rank_sd) else k, r$metric)
  verify(r,y(r$left)-y(r$right),63)
})
wins <- character()
each(read("grid_summary"),function(r){
  codes <- c("A5","H10","R15")
  answer <- c()
  precise <- TRUE
  for(k in c("accuracy_pp","move_ranks")){
    a <- k=="accuracy_pp"
    v <- sapply(c("A5","H10",paste0("S",r$rank_sd)), function(m) score(r$bias_sd,m,k))
    stopifnot(max(abs(colMeans(v)-as.numeric(unlist(r[paste0(codes,"_",k)]))))<1e-10)
    if(!a) v <- -v
    # Test all three candidates rather than assuming the largest point estimate wins.
    supported <- sapply(1:3,function(j) all(sapply(setdiff(1:3,j),function(h){
      w <- v[,j]-v[,h]
      mean(w)>qnorm(1-.025/63)*sd(w)/sqrt(nrow(v))
    })))
    maxhalf <- max(combn(1:3,2,function(z) sd(v[,z[1]]-v[,z[2]])))*qnorm(.975)/sqrt(nrow(v))
    precise <- precise && (maxhalf<=if(a) .10 else .02)
    answer <- c(answer,if(any(supported)) codes[supported] else "unclear")
  }
  if(!precise) answer[] <- "insufficient_precision"
  stopifnot(precise==as.logical(r$precision),all(answer==c(r$winner_accuracy_pp,r$winner_move_ranks)))
  wins <<- c(wins,answer)
})
stopifnot(length(wins)==42L,length(err)==810L)
cat(R.version.string,"\n")
cat("PASS",length(err),"mean, MCSE, half-width and interval values. Maximum difference",max(err),"tolerance 1e-10\n")
cat("PASS all",length(wins),"grid decisions, including",sum(wins=="unclear"),"inconclusive cases.\n")
cat("Independent analysis of saved round metrics. Generation and ballot aggregation checked separately.\n")
