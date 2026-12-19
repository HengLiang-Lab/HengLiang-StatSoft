# R performs the statistical analysis. Run from project root with Rscript --vanilla stage3/analyze.R
options(stringsAsFactors=FALSE, digits=15, warn=2)
quick <- "--quick" %in% commandArgs(trailingOnly=TRUE)
replication <- "--replicate" %in% commandArgs(trailingOnly=TRUE)
stopifnot(!(quick && replication))
mode <- if (quick) "quick" else if(replication) "replication" else "pilot"
folder <- file.path("stage3",mode)
path <- function(name) file.path(folder,name)
save_table <- function(tbl,name) write.csv(tbl, path(paste0(name,".csv")),row.names=FALSE,na="NA")
read_table <- function(name) read.csv(path(name),na.strings="NA",check.names=FALSE)
plan <- read_table("scenarios.csv")
audit <- read_table("audit.csv")
data <- read_table("classes.csv.gz")
main <- c("A5","H10","R15")
all_methods <- c("A5","H10",paste0("R",1:15))
extra <- c("A3","A4","A7","A10","H5","H7","H17","H100","Hround",
           "A5low","A5high","A5bin","H10low","H10high","H10bin","Rgrade","R5zero","A5p","H10p","R15p")
ids <- c("base","bias2","bias8","uniform","sd2","sd8","rho2","rho8","noise2","noise8","halo2","halo5","halo8")
stopifnot(identical(plan$case_id,ids), all(plan$seed==if(replication) 314159265 else 791263),
          all(plan$n==if (quick) 40 else if(replication) 5000 else c(rep(5000,3),rep(1000,10))),
          all(plan$bias[1:3]==c(4,2,8)))
tol <- 1e-10
check_rows <- function(z) {
  if (nrow(z)==0L) stop("empty")
  required <- c("case_id","rep","method","n_pair","right1","tied1","right2","tied2","shift_x2","sum_score_error","draw_shift")
  if (!identical(names(z),required)) stop("columns")
  if (anyNA(z[,setdiff(required,"sum_score_error")])) stop("missing")
  if (anyDuplicated(z[c("case_id","rep","method")])) stop("duplicate")
  if (any(z$n_pair!=120) || any(z$right1+z$tied1>z$n_pair) ||
      any(z$right2+z$tied2>z$n_pair)) stop("pairs")
  for (key in c("rep","n_pair","right1","right2","tied1","tied2","shift_x2")) {
    v <- z[[key]]
    if (any(!is.finite(v) | v<0 | v!=floor(v))) stop("count")
  }
  ranking <- startsWith(z$method,"R")
  if (!identical(is.na(z$sum_score_error),ranking)) stop("MAE applicability")
  if (any(z$sum_score_error[!ranking]<0 | z$sum_score_error[!ranking]>80*32)) stop("score range")
  if (any(z$shift_x2>256 | z$draw_shift>15 | z$draw_shift+tol<z$shift_x2/32)) stop("shift")
  invisible(TRUE)
}
check_rows(data)
must_fail <- function(x,expected) {
  actual <- tryCatch({check_rows(x); "not rejected"},error=conditionMessage)
  stopifnot(actual==expected)
}
one <- data[1:2,]
must_fail(rbind(one,one),"duplicate")
must_fail(transform(one, tied1=NA),"missing")
must_fail(transform(one,n_pair=0),"pairs")
must_fail(one[FALSE,],"empty")
must_fail(transform(one,shift_x2=-1),"count")
# Group by key, then order by independent replication index before any paired difference.
code <- function(id,method) paste(id,method,sep="/")
key <- code(data$case_id,data$method)
index <- split(seq_len(nrow(data)),key)
keys <- unlist(lapply(ids,function(id) code(id,c(all_methods,if (id=="base") extra))))
stopifnot(setequal(names(index),keys))
for (k in keys) {
  take <- index[[k]]
  take <- take[order(data$rep[take])]
  id <- data$case_id[take[1]]
  stopifnot(identical(data$rep[take],seq_len(plan$n[match(id,ids)])))
  index[[k]] <- take
}
# R derives per-class statistics from integer counts and accumulated score error.
data$acc <- 50*(data$right1+data$right2+0.5*(data$tied1+data$tied2))/data$n_pair
data$move <- data$shift_x2/32
data$tie <- 50*(data$tied1+data$tied2)/data$n_pair
data$mae <- data$sum_score_error/32
data$extra_draw <- data$draw_shift-data$move
pick <- function(id,m) data[index[[code(id,m)]],]
# Alternative calculation on individual work scores, with R's average ranks.
recompute <- function(t,x,y) {
  valid <- combn(seq_along(t),2)
  i <- valid[1,]; j <- valid[2,]
  keep <- t[i]!=t[j]
  ord <- sign(t[i]-t[j])
  stats <- function(v) {
    s <- sign(v[i]-v[j])
    c(mean((1+ord[keep]*s[keep])/2)*100,mean(s[keep]==0)*100)
  }
  vals <- if (any(keep)) (stats(x)+stats(y))/2 else c(NA_real_,NA_real_)
  c(vals[1],mean(abs(rank(-x,ties.method="average")-rank(-y,ties.method="average"))),vals[2])
}
stopifnot(is.na(recompute(rep(70,3),1:3,3:1)[1]),
          max(abs(recompute(1:16,rep(1,16),rep(1,16))-c(50,0,100)))<tol,
          max(abs(recompute(1:16,1:16,16:1)-c(50,8,0)))<tol)
a_ix <- split(seq_len(nrow(audit)),paste(audit$case_id,audit$method,audit$rep,sep="/"))
stopifnot(setequal(names(a_ix), c(paste0(keys,"/1"),paste0(keys,"/2"))))
worst <- 0
for (ix in a_ix) {
  a <- audit[ix,]
  stopifnot(identical(sort(a$work),1:16))
  pos <- index[[code(a$case_id[1],a$method[1])]][a$rep[1]]
  v <- recompute(a$truth,a$panel1,a$panel2)
  dif <- abs(v-c(data$acc[pos],data$move[pos],data$tie[pos]))
  if (!is.na(data$mae[pos])) dif <- c(dif,abs(mean(abs(c(a$panel1,a$panel2)-a$truth))-data$mae[pos]))
  worst <- max(worst,dif)
}
stopifnot(worst<tol)
for (id in ids) stopifnot(identical(pick(id,"R14")$acc,pick(id,"R15")$acc),
                          identical(pick(id,"R14")$move,pick(id,"R15")$move),
                          identical(pick(id,"R14")$tie,pick(id,"R15")$tie))
mcse <- function(x) sd(x)/sqrt(length(x))
interval <- function(x, family=1) {
  stopifnot(length(x)>1, all(is.finite(x)))
  m <- mean(x); se <- mcse(x); h <- qnorm(.975)*se
  a <- qnorm(1-.025/family)*se
  data.frame(n=length(x),estimate=m,mcse=se,lo=m-h,hi=m+h,half=h,
             simultaneous_lo=m-a,simultaneous_hi=m+a,family=family)
}
bind <- function(x) do.call(rbind,x)
s <- bind(lapply(keys,function(k) {
  z <- data[index[[k]],]
  data.frame(case_id=z$case_id[1],method=z$method[1],n=nrow(z),
             accuracy_pct=mean(z$acc),accuracy_mcse=mcse(z$acc),move=mean(z$move),
             move_mcse=mcse(z$move),tie_pct=mean(z$tie),score_mae=mean(z$mae),
             expected_move_random_ties=mean(z$draw_shift),
             accuracy_p10=unname(quantile(z$acc,.10)),accuracy_p90=unname(quantile(z$acc,.9)),
             move_p10=unname(quantile(z$move,.10)),move_p90=unname(quantile(z$move,.90)))
}))
save_table(s,"method_summary")
# All method contrasts are first minus second. No comparison across unmatched classes.
contrast <- function(id,m1,m2,family) {
  a <- pick(id,m1); b <- pick(id,m2)
  stopifnot(identical(a$rep,b$rep))
  bind(lapply(c("acc","move","tie"),function(field){
    d <- a[[field]]-b[[field]]
    target <- switch(field,acc=.10,move=.02,tie=NA_real_)
    q <- interval(d,family)
    data.frame(case_id=id,left=m1,right=m2,metric=field,q,
               class_fraction_lt0=mean(d<0),class_fraction_eq0=mean(d==0),
               target=target,pass_precision=q$half<=target)
  }))
}
pairs <- list(c("R15","H10"),c("R15","A5"),c("A5","H10"))
paired <- bind(lapply(ids,function(id)bind(lapply(pairs,function(z)contrast(id,z[1],z[2],3)))))
save_table(paired,"paired")
more <- list(c("A5","H5"),c("A10","H10"),c("A7","H10"),c("A5","H17"),
             c("Rgrade","H10"),c("R15","Rgrade"),c("R15","H100"),c("A5bin","H10bin"),
             c("A5p","A5"),c("H10p","H10"),c("R15p","R15"),c("R5zero","R5"))
save_table(bind(lapply(more,function(z)contrast("base",z[1],z[2],length(more)))),"controls")
# Hypothesis family of four contrasts. Positive values support the stated directional hypothesis.
advantage <- function(id,method) {
  other <- pick(id,method); full <- pick(id,"R15")
  stopifnot(identical(other$rep,full$rep))
  other$move-full$move
}
stopifnot(identical(pick("bias2","R15")$rep,pick("bias8","R15")$rep))
hyp <- bind(lapply(c("A5","H10"),function(m) {
  high <- advantage("bias8",m)
  low <- advantage("bias2",m)
  bind(list(data.frame(comparator=m,question="advantage_at_8",interval(high,4)),
            data.frame(comparator=m,question="increase_8_minus_2",interval(high-low,4))))
}))
save_table(hyp,"hypothesis")
# k=15 is the exact reference. Fourteen candidate depths are checked per scenario.
depth <- bind(lapply(ids,function(id) {
  ref <- pick(id,"R15")
  bind(lapply(1:15,function(k) {
    obj <- pick(id,paste0("R",k))
    stopifnot(identical(ref$rep,obj$rep),all(ref$n_pair==obj$n_pair))
    loss <- (ref$acc-obj$acc)*ref$n_pair/100
    se <- mcse(loss)
    data.frame(case_id=id,k=k,n=length(loss),extra_errors=mean(loss),mcse=se,
               upper_single=mean(loss)+qnorm(.95)*se,
               upper_14=mean(loss)+qnorm(1-.05/14)*se,
               upper_182=mean(loss)+qnorm(1-.05/(14*length(ids)))*se,
               move=mean(obj$move),tie_pct=mean(obj$tie))
  }))
}))
save_table(depth,"depth")
choice <- bind(lapply(ids,function(id) {
  z <- depth[depth$case_id==id,]
  bind(lapply(1:3,function(limit) {
    data.frame(case_id=id,tolerance_pairs=limit,
               original_grid=min(z$k[z$upper_single<=limit & z$k %in% c(2,3,5,10,15)]),
               pointwise=min(z$k[z$upper_single<=limit]),
               within_case=min(z$k[z$upper_14<=limit]),
               across_cases=min(z$k[z$upper_182<=limit]))
  }))
}))
save_table(choice,"min_depth")
# Select by checking each k against every case. Do not assume accuracy is monotone.
common <- bind(lapply(1:15,function(k) {
  z <- depth[depth$k==k,]
  stopifnot(nrow(z)==length(ids))
  data.frame(k=k,worst_upper_182=max(z$upper_182),limiting_case=z$case_id[which.max(z$upper_182)],
             pass_1=all(z$upper_182<=1),pass_2=all(z$upper_182<=2),pass_3=all(z$upper_182<=3))
}))
save_table(common,"common_depth")
# A precision review for the next independent batch, never an automatic claim of significance.
precision <- bind(lapply(ids,function(id){
  z <- paired[paired$case_id==id & !is.na(paired$target),]
  u <- z$half/z$target
  data.frame(case_id=id,n=z$n[1],worst_acc_half=max(z$half[z$metric=="acc"]),
             worst_move_half=max(z$half[z$metric=="move"]),pass=all(u<=1),
             projected_n=ceiling(max(u^2*z$n)))
}))
save_table(precision,"precision")
capture.output(sessionInfo(),file=path("sessionInfo.txt"))
note <- c(paste("run",mode),paste("unique rows",nrow(data)),
          paste("matched cases",length(ids)),paste("audited class-methods",length(a_ix)),
          paste("largest numerical discrepancy",format(worst,scientific=TRUE)),"tolerance 1e-10",
          "PASS - full tie, tied reference, reversed second panel, 14 vs 15",
          "REJECTED as expected - duplicate, missing count, invalid pair count, empty, negative move",
          paste("precision met in",sum(precision$pass),"of",length(ids),"cases"))
writeLines(note,path("checks.txt"))
cat(paste(note,collapse="\n"),"\n")
print(hyp, row.names=FALSE,digits=5)
print(choice[choice$tolerance_pairs==2,],row.names=FALSE)
