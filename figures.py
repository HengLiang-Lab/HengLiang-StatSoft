import sys, csv, os, re, math, json, zipfile, hashlib
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from pypdf import PdfReader
here=Path(__file__).parent
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
from assemble import assemble
data=assemble(here/'results');lv=data['levels']['within'];gg=data['grid']
doc=out/'G10_Figures.pdf'
W,H=832,552
X=38
R=W-X
L=R-X
ink='#10372D'; teal='#145844'; amber='#854C1D'; mid='#3D564D'; low='#4E6259'
pale='#F1F4EB'; line='#D8DCCC'; sand='#FBF0D9'; mist='#F8F7F0'; blank='#FFFFFF'; sky='#EEE9DA'
fonts={}
for n,f in [('N','msjh.ttc'),('B','msjhbd.ttc')]:
    fonts[n]=TTFont(n,'C:/Windows/Fonts/'+f)
    registerFont(fonts[n])
c=canvas.Canvas(str(doc),pagesize=(W,H),pageCompression=1)
c.setTitle('怎麼評、評到什麼程度才夠？｜衡量・評選制度研究圖表')
c.setSubject('分項給分、整體給分與直接排序之模擬比較')
c.setAuthor('G10 程毓庭')
C=HexColor
def rect(x,t,w,h,col):
    c.setFillColor(C(col));c.rect(x,H-t-h,w,h,stroke=0,fill=1)
def rule(x,t,x2,t2,col=line,width=.65):
    c.setStrokeColor(C(col));c.setLineWidth(width);c.line(x,H-t,x2,H-t2)
def wid(s,sz,b=False):return stringWidth(str(s),'B' if b else 'N',sz)
def text(x,t,s,sz=11,col=ink,b=False,align='l',lim=None):
    s=str(s)
    font='B' if b else 'N'
    for ch in s:
        if ord(ch) not in fonts[font].face.charWidths: print('missing glyph',repr(ch))
    w=wid(s,sz,b)
    if lim is not None and w>lim+.8: print('length problem',pn,s,round(w,1),lim)
    if align=='r': x-=w
    if align=='c': x-=w/2
    if x<23 or x+w>W-23:print('bad margins',pn,s)
    c.setFont(font,sz)
    c.setFillColor(C(col))
    c.drawString(x,H-t-sz*.89,s)
def wrap(s,w,sz,b=False):
    parts=re.findall(r'[A-Za-z0-9_.%+\-×/]+|.',str(s))
    lines=[]; buf=''
    for v in parts:
        if not buf and v.isspace():continue
        if wid(buf+v,sz,b)>w and buf:
            if v in '。』」）、，；？．的】！％':
                lines.append(buf[:-1].rstrip());buf=buf[-1]
            elif buf[-1] in '《「（【':
                lines.append(buf[:-1].rstrip());buf=buf[-1]
            else:lines.append(buf.rstrip());buf=''
        if buf or not v.isspace():buf+=v
    if buf:lines.append(buf.rstrip())
    return lines
def para(x,t,s,w=L,sz=11,lead=17,col=mid,b=False):
    for ll in wrap(s,w,sz,b):
        text(x,t,ll,sz,col,b,lim=w+1)
        t+=lead
    return t

blue='#8A5D17'; clay='#984729'; grey='#D7DCCD'; sand='#FBF0E2';neutral='#F6F4ED'; wht='#FFFFFF'; light='#E7F0E8'
def dot(x,y,r,col,sh='o'):
    c.setFillColor(C(col))
    if sh=='o': c.circle(x,H-y,r,stroke=0,fill=1)
    elif sh=='s': rect(x-r,y-r,2*r,2*r,col)
    else:
        p=c.beginPath();p.moveTo(x,H-y+r*1.25);p.lineTo(x+r*1.25,H-y);p.lineTo(x,H-y-r*1.25);p.lineTo(x-r*1.25,H-y);p.close()
        c.drawPath(p,stroke=0,fill=1)
def dash(x,y,x1,y1,color=low,width=1.1):
    c.saveState();c.setDash(5,4);rule(x,y,x1,y1,color,width);c.restoreState()
def linegraph(ps,co=teal,r=3.75,sh='o',dotted=False):
    for u,w in zip(ps,ps[1:]):
        (dash if dotted else rule)(*u,*w,co,2.1)
    for u in ps:dot(*u,r,co,sh)
def mark(x,y,txt,co=ink,sh='o'):
    dot(x,y+5,4.2,co,sh);text(x+11,y-1,txt,11.3,co,True)
def start(n,kind,tag,title,sub):
    global pn
    pn=n
    c.bookmarkPage('P'+str(n));c.addOutlineEntry(str(n)+'  '+kind,'P'+str(n),0,False)
    rect(0,0,W,4,ink);rect(0,4,W,1.6,'#BD9651');text(X,21,'衡量    /    第 10 組  程毓庭      /      合成資料    v2.1.2-r4.1',10.8,'#78551E',True)
    text(R,21,'圖 %02d    /    '%pn+kind+'     ·     '+tag,10.8,mid,True,'r')
    rule(X,45,R,45)
    text(X,59,title,23.3,ink,True,lim=L)
    text(X,97,sub,12.1,mid,False,lim=L)
def end(heading,body,src):
    rect(X,416,L,68,light);rect(X,416,3,68,"#B79049")
    text(X+14,426,heading,12.4,teal,True,lim=L-30)
    endline=para(X+14,449,body,L-28,11,15,ink)
    assert endline<=482,(pn,endline)
    text(X,498,'2026 年 12 月    /    合成資料    /    16 件作品，每批 40 位評審，每人評 15 件    /    10,000 輪，種子 17012027',10,low,lim=L)
    text(X,519,'來源    '+src,9.55,low,lim=L-65)
    text(R,515,'%02d   /   08'%pn,11,ink,True,'r')
    c.showPage()
def xys(xa,xb,ya,yb,left=99,right=766,top=161,bottom=351):
    return (lambda v:left+(right-left)*(v-xa)/(xb-xa)),(lambda v:bottom-(bottom-top)*(v-ya)/(yb-ya))
def axes(fx,fy,xt,yt,xname,yname,ff=lambda x:str(x),gf=lambda y:str(y),left=99,right=766,top=161,bottom=351,baseline=False):
    text(X,128,yname,11.9,ink,True)
    for val in yt:
        y=fy(val)
        rule(left,y,right,y,low if (baseline and val==0) else line,1.15 if (baseline and val==0) else .7)
        text(left-11,y-6,gf(val),10.75,mid,False,'r')
    for val in xt:
        x=fx(val)
        rule(x,bottom,x,bottom+4,mid,.6)
        text(x,bottom+10,ff(val),10.7,mid,False,'c')
    text((left+right)/2,386,xname,11.3,ink,True,'c')
def tag(x,y,tx,color=teal,fl=light,sz=11.5):
    w=wid(tx,sz,True)+17
    rect(x-w/2,y-11,w,22,fl);text(x,y-6.2,tx,sz,color,True,'c')
def whisk(x,y1,y2,col=ink,half=3):
    rule(x,y1,x,y2,col,1.25);rule(x-half,y1,x+half,y1,col,1.1);rule(x-half,y2,x+half,y2,col,1.1)
def note(x,y,co,txt):
    text(x,y,txt,11,co,True)
srcgrid='第 10 組補充分析 stress.csv、summary.csv。每項指標校正 21 個情境的 63 組比較。'
srcA='第 10 組正式複驗 levels.csv、minimum.csv。給分與未分級平均分比較，排序與完整排序比較。'
srcL='第 10 組正式複驗 levels.csv，團隊基準。圖中顯示各設定的平均值。'


start(1,'研究流程圖','研究方法','同一批作品與評審，換三種選票','一輪只生成一組作品。兩批評審各自觀察，同一批的三種評法共用相同判斷。')
def node(x,y,w,h,hd,sub,col=teal,bg=light):
    rect(x,y,w,h,bg)
    text(x+w/2,y+11,hd,13.3,col,True,'c',w-8)
    text(x+w/2,y+36,sub,10.9,ink,False,'c',w-9)
def arrow(x,y,x2):
    rule(x,y,x2-4,y,low,1.1);rule(x2-9,y-4,x2-3,y,low,1.1);rule(x2-9,y+4,x2-3,y,low,1.1)
for x,s in [(38,'01    生成作品'),(210,'02    更換評審'),(406,'03    比較規則'),(630,'04    檢查排名')]:
    text(x,141,s,11.65,mid,True)
    rule(x,163,x+139,163,line,1.25)
node(38,245,137,68,'16 件作品','四面向等權平均',ink,neutral)
node(210,245,158,68,'兩批獨立評審','每批 40 人，排除自評',ink,neutral)
arrow(175,279,210)
for yy,hd,sub,co,bg in [(176,'整體給分','每件一欄，2 至 20 級',blue,'#F5EACA'),(246,'分項給分','每件兩欄或四欄，2 至 20 級',teal,light),(316,'直接排序','依序列前 1 至 15 名',clay,sand)]:
    node(406,yy,184,64,hd,sub,co,bg)
    arrow(385,yy+32,406);rule(590,yy+32,610,yy+32,low,1.1)
rule(368,279,385,279,low,1.1);rule(385,208,385,348,low,1.1);rule(610,208,610,348,low,1.1);arrow(610,279,630)
rect(630,225,164,107,ink)
for j,v in enumerate(['配對準確率（%）','名次變動（名）','同分率（%）']):text(712,240+30*j,v,12.6,wht,True,'c')
text(38,338,'品質真值用來判斷先後。',10.8,mid)
text(38,358,'換評審時，作品維持相同。',10.8,mid)
end('以一整輪評選為分析單位','16 件作品形成 120 對。它們共用作品和評審，所以先在每輪內計算各評法的差異，再跨輪估計平均差與模擬誤差。','第 10 組四項等權模型與固定複驗。流程為設計示意，頁尾輪數對應本冊的數值圖。')

start(2,'配對差異與信賴區間圖','評選方式比較','基準情境下，完整排序比整體十級多排對約 1.59 對','完整排序的配對準確率為 97.36%，整體十級為 96.04%。兩者相差 1.322 個百分點，以每 120 對作品換算。')
text(X,140,'前者減後者',11.8,ink,True);text(421,140,'準確率差（百分點）',11.8,ink,True,'c');text(R,140,'平均差  [95% 同時信賴區間]',11.8,ink,True,'r')
x=lambda n:213+(n+1)*127
for n in [-1,-.5,0,.5,1,1.5,2]:
    xx=x(n);rule(xx,167,xx,349,low if n==0 else line,1.25 if n==0 else .65);text(xx,359,'%g'%n,10.5,mid,False,'c')
for j,(nam,v) in enumerate(zip(['完整排序 - 整體十級','完整排序 - 四欄五級','四欄五級 - 整體十級'],gg['4_0']['tests'][0::2])):
    y=198+60*j
    a,l,u=v[3:6];col=teal if a>0 else clay
    text(X,y-7,nam,12.25,ink,True)
    rule(x(l),y,x(u),y,col,2.6)
    for xx in [x(l),x(u)]:rule(xx,y-7,xx,y+7,col,1.6)
    dot(x(a),y,4.5,col,'o' if a>0 else 'd')
    text(R,y-7.2,f'{a:+.3f}  [{l:+.3f}, {u:+.3f}]',12.1,col,True,'r')
text(213,384,'負值表示後者較準',10.8,mid);text(594,384,'正值表示前者較準',10.8,mid,False,'r')
end('圖上的點是平均差，橫線是模擬不確定性','這裡比較三套現成規則。若區間橫跨零，便無法確認誰較準。四欄五級和整體十級同時改變欄數與級數，分項效果需看下一張圖。',srcgrid)

start(3,'交互作用圖','欄數與級數','固定五級或十級時，四欄給分的配對準確率較高','四欄相對一欄的準確率優勢，在五級時為 0.711 個百分點，在十級時為 0.872 個百分點。')
fx,fy=xys(0,1,94.5,97.4,158,655)
axes(fx,fy,[0,1],[94.5,95,95.5,96,96.5,97],'每欄可選的級數','配對準確率（%）',lambda k:['五級','十級'][k],lambda k:f'{k:.1f}',left=94,right=747)
mark(545,130,'四欄分項',teal);mark(659,130,'一欄整體',blue,'s')
for ch,co,s,off in [('A',teal,'o',-25),('H',blue,'s',9)]:
    pts=[(fx(i),fy(lv[ch+str(k)][0])) for i,k in enumerate([5,10])]
    linegraph(pts,co,5,s,ch=='H')
    for (xx,yy),k in zip(pts,[5,10]):
        text(xx,yy+off,f"{lv[ch+str(k)][0]:.2f}%",12.5,co,True,'c')
for i in range(2):
    xx=fx(i)+(-32 if i==0 else 32)
    a=fy(lv['A'+str([5,10][i])][0]);b=fy(lv['H'+str([5,10][i])][0])
    whisk(xx,a,b,low,4)
    text(xx+(-9 if i==0 else 9),(a+b)/2-6,f"+{data['interact'][i][0]:.3f}",11.2,mid,True,'r' if i==0 else 'l')
v,l,u,_=data['interact'][2]
end('分項優勢隨級數改變多少？',f'兩個差值再相減為 {v:.3f} 個百分點，同時 95% 區間為 [{l:.3f}, {u:.3f}]。這是新種子下的複驗，量尺切點與表單欄數都可能改變排名。','第 10 組 factors.csv。用同一輪的四個結果重算兩組差與交互作用，三個對照以 Bonferroni 校正。')

start(4,'熱力圖','補充分析','增加一級，有時反而降低準確率','整體給分從五級改成六級，平均準確率從 94.83% 降到 94.39%。改變級數也會改變分數切點。')
x0=159;dx=79
text(X,149,'配對準確率（%）',11.5,ink,True)
levels=[4,5,6,7,8,9,10,15]
for i,k in enumerate(levels):
    text(x0+dx*(i+.5),149,f'{k} 級',11.6,ink,True,'c')
palette=['#F8F6EE','#D6EBDE','#AAD3BA','#64A48A','#267358','#144334']
for j,(m,name) in enumerate(zip(['H','B','A'],['整體一欄','分項兩欄','分項四欄'])):
    yy=174+j*54;text(X,yy+17,name,12.5,ink,True)
    for i,k in enumerate(levels):
        val=lv[m+str(k)][0]
        b=sum(round(val,2)>=a for a in [90,94,95,96,97]);xx=x0+i*dx
        rect(xx,yy,dx-3,51,palette[b])
        text(xx+(dx-3)/2,yy+16,f'{val:.2f}',13.3,wht if b>=4 else ink,True,'c')
for i,(co,txt) in enumerate(zip(palette,['低於 90','90 至 94','94 至 95','95 至 96','96 至 97','97 以上'])):
    xx=X+i*123
    rect(xx,359,18,12,co);text(xx+24,359,txt,10.5,mid)
text(X,387,'以顯示值分色，含下限、不含上限。選列 8 個級數，直接排序沒有每欄級數。',10.6,low)
end('先看趨勢，再用門檻判定','橫向比較級數，縱向比較欄數。此圖呈現各設定的平均表現。是否符合容許值，還要檢查各級的額外錯序上限。',srcL)


def depth(n,mode,lo,hi,ylim,unit,title,sub,toptext,bottom,src):
    ranking=mode=='R'
    start(n,('排序深度' if ranking else '評分級數')+'與錯序上限圖','評分級數與排序深度',title,sub)
    get=lambda z:0 if ranking and z==15 else lv[mode+str(z)][5]
    nums=range(lo,hi+1);best=min(i for i in nums if get(i)<=2)
    fx,fy=xys(lo,hi,0,ylim,right=748)
    ticks=list(range(0,ylim+1,2 if ylim==8 else 1))
    axes(fx,fy,nums,ticks,unit,'平均額外錯序的單側 95% 同時上限（對）',right=748)
    rect(99,fy(2),649,fy(0)-fy(2),light)
    dash(99,fy(2),748,fy(2),clay,1.5)
    text(750,fy(2)-17,'2 對',10.8,clay,True)
    linegraph([(fx(i),fy(get(i))) for i in nums],teal,3.9)
    for z in [best-1,best]:
        good=z==best
        xx=fx(z);yy=fy(get(z)); co=teal if good else clay
        dot(xx,yy,6.2,co,'o' if good else 'd')
        if not good:
            rule(xx,yy-7,xx+7,yy-27,co,.9);tag(xx+10,yy-36,format(get(z),'.3f'),co,sand)
        else:
            rule(xx+4,yy-6,xx+28,yy-40,co,.9);tag(xx+55,yy-48,format(get(z),'.3f'),co,light)
    text(754,125,'虛線表示可容許的 2 對上限',10.8,clay,True,'r')
    end(toptext,bottom,src)
depth(5,'H',5,15,4,'整體給分的級數（級）','容許平均多錯 2 對時，整體給分以九級最先達標','與未分級的平均分比較。若平均容許多錯 2 對，八級的上限為 2.129 對，九級降至 1.850 對。','九級是這組條件的選擇','圖中放大五至十五級。二至八級皆未達標，九至二十級皆達標。若要分項回饋，還要另外檢查兩欄或四欄的級數。','第 10 組 levels.csv。57 個給分方案與 14 種縮短名單共 71 個候選，採 Bonferroni 校正。')
depth(6,'R',5,15,8,'每位評審列出的名次數（名）','以完整排序為參考，最短可列前八名','只列前七名的上限是 2.962 對，列到第八名降至 1.874 對。每人仍須看完其他 15 件作品。','只縮短交回的名單，仍須看完 15 件作品','圖中放大前五至前十五名。一至七名皆未達標。按本計點規則，列前十四名後只剩一件，和全排得到相同點數。','第 10 組 levels.csv。71 個候選的單側同時上限。完整排序是參考，額外錯序定義為零。')
start(7,'敏感度分析圖','敏感度分析','排序額外誤差從 2 分增至 3 分，整體十級反超完整排序','固定評審寬嚴標準差為 4 分。正值代表完整排序較準，負值代表整體十級較準。')
fx,fy=xys(0,6,-4.5,2,right=744,top=158,bottom=356)
axes(fx,fy,range(7),[-4,-3,-2,-1,0,1,2],'排序額外誤差的標準差（分）','完整排序減整體十級的配對準確率差（百分點）',right=744,top=158,bottom=356,baseline=True)
pts=[]
for n in range(7):
    r=gg['4_'+str(n)]['tests'][0];a,lo,hi=r[3:6];assert r[:3]==[2,1,0]
    xx=fx(n);yy=fy(a)
    pts.append([xx,yy])
for u,v in zip(pts,pts[1:]):rule(*u,*v,mid,1.9)
for i,(xx,yy) in enumerate(pts):
    a,lo,hi=gg['4_'+str(i)]['tests'][0][3:6];col=teal if a>=0 else clay
    dot(xx,yy,4.1,col,'o' if a>0 else 'd')
    whisk(xx,fy(lo),fy(hi),ink,3.6)
    if i in [2,3]:
        tag(xx+9 if i==2 else xx-22,yy-25 if i==2 else yy+25,f'{a:+.3f}',col,light if i==2 else sand)
text(747,129,'短線為 95% 同時信賴區間',10.5,low,True,'r')
end('結論適用於測試的誤差設定','2 分時差值為 +0.309 個百分點，區間為 [0.260, 0.357]。3 分時差值為 -0.640，區間為 [-0.694, -0.586]。折線只連接實際測點，無法識別連續的精確轉折值。',srcgrid)
start(8,'準確度與穩定性散布圖','補充分析','排前八名的名次變動較小，四欄六級的平均準確率較高','橫軸越往右，兩兩比較越準。縱軸越往下，換評審後的平均名次變動越小。旁邊數字是同分率。')
fx,fy=xys(95.75,96.16,.63,.81,left=105,right=766)
axes(fx,fy,[95.8,95.9,96,96.1],[.64,.68,.72,.76,.8],'配對準確率（%）','平均絕對名次變動（名）',lambda v:f'{v:.1f}',lambda v:f'{v:.2f}',left=105,right=766)
for key,title,col,sh,dx,dy in [('H9','整體九級',blue,'o',13,-23),('B7','兩欄七級',teal,'s',17,-5),('A6','四欄六級',teal,'d',0,-29),('R8','前八名',clay,'d',13,-19)]:
    a,m,t=lv[key][:3]
    x=fx(a);y=fy(m)
    dot(x,y,5.5,col,sh)
    text(x+dx,y+dy,f'{title}    同分 {t:.2f}%',11.65,col,True,'l' if dx else 'c')
end('名次變動小，還要看能不能分出先後','各類選票取容許多錯 2 對時第一個達標的設定。前八名的同分率約 2.30%，四欄六級約 0.13%。此圖只描述平均值，未做四個候選之間的顯著性推論。',srcA)
c.save()
d=PdfReader(doc);assert len(d.pages)==8
assert all(str(i+1).zfill(2) in v.extract_text() and '10,000' in v.extract_text() for i,v in enumerate(d.pages))
print(doc.name,doc.stat().st_size)
