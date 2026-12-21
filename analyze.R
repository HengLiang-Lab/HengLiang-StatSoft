# Paired round estimates and one-sided acceptable loss boundaries. No CRAN dependencies.
args=commandArgs(trailingOnly=TRUE)
root=args[1];out=args[2]
dir.create(out,recursive=TRUE,showWarnings=FALSE)
options(warn=2,digits=15,scipen=12)
saveTable=function(v,f)write.csv(v,file.path(out,paste0(f,'.csv')),row.names=FALSE,na='NA')
read=function(f)read.csv(f,stringsAsFactors=FALSE)
S=read(file.path(root,'scenarios.csv'))
stopifnot(nrow(S)==16,!anyDuplicated(S$scenario),all(S$seed==17012027),all(S$reps==S$reps[1]))
stats=function(x,fam){
 n=length(x); se=sd(x)/sqrt(n); d=mean(x); h=qnorm(1-.025/fam)*se
 data.frame(mean=d,mcse=se,hw=qnorm(.975)*se,family=fam,lower=d-h,upper=d+h)
}
compare=function(X,k,z){
 pairs=list(c(k[3],k[2]),c(k[3],k[1]),c(k[1],k[2]))
 do.call(rbind,lapply(pairs,function(b)do.call(rbind,lapply(c('acc','move'),function(t){
 i=X[[t]][,b[1]]-X[[t]][,b[2]]
 data.frame(left=b[1],right=b[2],metric=t,stats(i,z))
 }))))
}
M=C=L=G=F=Q=list()
for (i in seq_len(nrow(S))){
 s=S[i,];case=s$scenario; cat(case,'\n')
 getfile=function(f)file.path(root,case,f)
 h=gzfile(getfile('rounds.csv.gz'),'rt'); d=read.csv(h,stringsAsFactors=FALSE,colClasses=c('character','integer','character',rep('integer',7),'numeric'));close(h);rules=read(getfile('rules.csv'));m=if(s$n==16)15 else 12
 r=paste0("R",m);k=c("A5","H10",r);N=s$reps
 stopifnot(nrow(d)==s$rows,nrow(d)==N*nrow(rules),!anyDuplicated(rules$method),all(d$scenario==case),all(d$seed==s$seed),all(d$pairs==s$pairs),all(d$right1+d$tie1<=s$pairs),all(d$right2+d$tie2<=s$pairs),all(d$move2>=0 & d$move2<=2*s$n*(s$n-1)),all(d$mae[!is.na(d$mae)]>=0 & d$mae[!is.na(d$mae)]<=80))
 key=match(d$method,rules$method)
 stopifnot(!anyNA(key),all(d$round>=1 & d$round<=N),!anyDuplicated((key-1)*N+d$round),all(is.na(d$mae)==(rules$aggregation[key]=='Borda')))
 ord=order(key,d$round)
 tab=function(x)matrix(x[ord],N,nrow(rules),dimnames=list(NULL,rules$method))
 X=list(acc=tab((d$right1+d$right2+(d$tie1+d$tie2)/2)*50/s$pairs),move=tab(d$move2/(2*s$n)),tie=tab((d$tie1+d$tie2)*50/s$pairs),mae=tab(d$mae))
 stopifnot(all(is.finite(X$acc)),all(X$acc>=0 & X$acc<=100),all(X$acc[,r]==X$acc[,paste0('R',m-1)]))
 if(case=="base"){
   # A single candidate per family. Save paired standard errors for preselected pairs.
   pairs=utils::combn(grep("^[ABHR][0-9]",rules$method,value=TRUE),2)
   group=matrix(substr(pairs,1,1),2)
   group[group=="B"]="A"
   pairs=pairs[,group[1,]!=group[2,],drop=FALSE]
   pairSE=function(M) apply(M[,pairs[1,],drop=FALSE]-M[,pairs[2,],drop=FALSE],2,sd)/sqrt(N)
   pp=data.frame(left=pairs[1,],right=pairs[2,],se_acc=pairSE(X$acc),se_move=pairSE(X$move),row.names=NULL)
   stopifnot(nrow(pp)==1577,all(is.finite(pp$se_acc)),all(is.finite(pp$se_move)))
   saveTable(pp,'paired')
 }
 mu=sapply(X,colMeans)
 M[[case]]=data.frame(scenario=case,rules,mu,acc_se=apply(X$acc,2,sd)/sqrt(N),move_se=apply(X$move,2,sd)/sqrt(N))
 C[[case]]=data.frame(scenario=case,compare(X,k,if(s$n==16)39 else 9))
 Q[[case]]=data.frame(scenario=case,compare(X,k,3))
 ids=grep('^[ABHR][0-9]',rules$method,value=TRUE)
 for(ref in c('within','all_R15')){
  fr=ifelse(ref=='within' & !startsWith(ids,'R'),'raw',r)
  delta=(X$acc[,fr]-X$acc[,ids])*s$pairs/100
  avg=colMeans(delta);se=apply(delta,2,sd)/sqrt(N);fam=length(ids)-1
  L[[paste(case,ref)]]=data.frame(scenario=case,design=ref,method=ids,reference=fr,loss=avg,se=se,family=fam,
   one_lower=avg-qnorm(1-.05/fam)*se,upper=avg+qnorm(1-.05/fam)*se,across=avg+qnorm(1-.05/(fam*ifelse(s$n==16,13,3)))*se,row.names=NULL)
 }
 if(case %in% c('base','bias2','bias8')){
   for(j in 0:6){
     rank=if(j==0)r else paste0('S',j)
     kk=c('A5','H10',rank)
     z=compare(X,kk,63)
     z$left[z$left==rank]=r
     G[[paste(case,j)]]=data.frame(bias=s$bias,extra=j,z)
   }
 }
 for(t in c('acc','move')){
   w=X[[t]]
   x=w[,'A5']-w[,'H5'];y=w[,'A10']-w[,'H10']
   tests=list(A5_H5=x,A10_H10=y,interaction=y-x,A5_H17=w[,'A5']-w[,'H17'],H6_H5=w[,'H6']-w[,'H5'],H10_raw=w[,'H10']-w[,'raw'],graded_H10=w[,'graded']-w[,'H10'],full_raw=w[,r]-w[,'raw'],graded_full=w[,'graded']-w[,r])
   F[[paste(case,t)]]=do.call(rbind,lapply(seq_along(tests),function(j)data.frame(scenario=case,metric=t,test=names(tests)[j],stats(tests[[j]],if(j<=3)3 else 6))))
 }
}
bind=function(a)do.call(rbind,a)
saveTable(bind(M),'summary');saveTable(bind(C),'contrasts');saveTable(bind(Q),'single');saveTable(bind(F),'factors');saveTable(bind(G),'stress')
lv=bind(L);saveTable(lv,'levels')
lv$type=substr(lv$method,1,1)
mn=list();j=0
for (b in split(lv,list(lv$scenario,lv$design,lv$type),drop=TRUE)){
 b$num=as.integer(substring(b$method,2));b=b[order(b$num),]
 for(f in c('upper','across'))for(tol in 1:3){
  ok=b[[f]]<=tol
  j=j+1;mn[[j]]=data.frame(scenario=b$scenario[1],design=b$design[1],type=b$type[1],correction=f,tol=tol,first=b$num[which(ok)[1]],sustained=b$num[which(rev(cumprod(rev(ok)))==1)[1]])
 }
}
saveTable(bind(mn),'minimum')
grDevices::pdf(file.path(out,'bounds.pdf'),width=9,height=6)
for(case in S$scenario){
 a=lv[lv$scenario==case & lv$design=='within',];par(mfrow=c(2,2),mar=c(4.1,4,3,1))
 for(t in c('H','B','A','R')){
  z=a[a$type==t,];x=as.numeric(substring(z$method,2))
  plot(x,z$upper,type='o',pch=19,col='#00685f',main=paste(case,t,'/ n =',N),xlab=if(t=='R')'Places listed' else 'Categories per field',ylab='Upper bound (additional pair errors)',ylim=range(0,2,z$upper))
  abline(h=2,lty=2,col='#903600')
 }
}
invisible(dev.off())
capture.output(sessionInfo(),file=file.path(out,'sessionInfo.txt'))
cat('PASS',sum(S$rows),'round-rule rows;',nrow(lv),'loss rows and',j,'minimum rows\n')

