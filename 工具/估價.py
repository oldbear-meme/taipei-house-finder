# 把售屋清單逐間算價，存成 挑屋資料/估價.json。規則都寫在這裡，沒有用到網路。
import json,os,re,sys,math,sqlite3,statistics as stt,datetime,unicodedata,time,importlib
from collections import defaultdict,Counter
from multiprocessing import Pool
H=os.path.dirname(os.path.abspath(__file__));B=os.path.join(H,'..');sys.path.insert(0,H)
shp=importlib.import_module('讀分區圖')
P=3.305785;med=stt.median
bc=importlib.import_module('建商算法')   # 用建商重建的角度算未來價值
def en(lat,lng):
    a=6378137.0;f=1/298.257222101;e2=f*(2-f);ep=e2/(1-e2);k0=.9999;p=math.radians(lat);l=math.radians(lng-121)
    s,c,t=math.sin(p),math.cos(p),math.tan(p);N=a/math.sqrt(1-e2*s*s);T=t*t;C=ep*c*c;A=l*c
    M=a*((1-e2/4-3*e2**2/64-5*e2**3/256)*p-(3*e2/8+3*e2**2/32+45*e2**3/1024)*math.sin(2*p)+(15*e2**2/256+45*e2**3/1024)*math.sin(4*p)-35*e2**3/3072*math.sin(6*p))
    return 250000+k0*N*(A+(1-T+C)*A**3/6),k0*(M+N*t*(A*A/2+(5-T+9*C+4*C*C)*A**4/24))
CN={c:i for i,c in enumerate('〇一二三四五六七八九')}
def cnum(s):
    s=(s or '').replace('層','').replace('樓','').strip()
    if s.isdigit():return int(s)
    if not s or not all(c in CN or c in'十百' for c in s):return None
    v=0;d=0
    for c in s:
        if c=='百':v+=(d or 1)*100;d=0
        elif c=='十':v+=(d or 1)*10;d=0
        else:d=CN[c]
    return v+d
def key(a):
    a=unicodedata.normalize('NFKC',a or '').replace(' ','').replace('台北市','').replace('臺北市','').replace('新北市','');a=re.sub(r'^[^路街道]{1,3}區','',a)
    m=re.match(r'([^\d]*?(?:路|街|大道)(?:[一二三四五六七八九十]段)?)(\d+巷|[^\d路街]{1,4}巷)?(\d+弄)?',a)
    return ((m.group(1),m.group(2) or '',m.group(3) or '') if m else ('','',''))
# 官方分區圖 ------------------------------------------------
F,A_,G_=shp.read(os.path.join(H,'資料','臺北市細部計畫分區圖.zip'),'細計-面')
PO=[];grid=defaultdict(list);CS=100
for a,g in zip(A_,G_):
    co,na=shp.dec(a['分區代碼']),shp.dec(a['使用分區'])
    if not g or not na:continue
    xs=[x for r in g for x in r[0::2]];ys=[y for r in g for y in r[1::2]];i=len(PO)
    ar=abs(sum(r[k]*r[(k+3)%len(r)]-r[(k+2)%len(r)]*r[k+1] for r in g for k in range(0,len(r)-2,2)))/2
    PO.append((co,na,shp.dec(a['原屬分區']),g,ar,0))
    for u in range(int(min(xs)//CS),int(max(xs)//CS)+1):
        for v in range(int(min(ys)//CS),int(max(ys)//CS)+1):grid[u,v].append(i)
# 新北市（板橋、永和附近）的官方分區圖。圖上只有分區名字，沒有代碼。RN 住宅區、BN 商業區；第幾種、再發展區的容積率各計畫不同，不猜
import gzip
NTZ=('板橋區','永和區');cty=lambda z:'新北市' if z in NTZ+('中和區','土城區') else '臺北市'
for na,g in json.loads(gzip.open(os.path.join(H,'資料','新北市分區.json.gz')).read()):
    co='RN' if na=='住宅區' else 'BN' if na=='商業區' else 'RZ' if '住宅區' in na else 'BZ' if '商業區' in na else 'I' if '工業' in na else 'K' if na.endswith('專用區') else 'O'
    xs=[x for r in g for x in r[0::2]];ys=[y for r in g for y in r[1::2]];i=len(PO)
    PO.append((co,na,'',g,abs(sum(r[k]*r[(k+3)%len(r)]-r[(k+2)%len(r)]*r[k+1] for r in g for k in range(0,len(r)-2,2)))/2,1))
    for u in range(int(min(xs)//CS),int(max(xs)//CS)+1):
        for v in range(int(min(ys)//CS),int(max(ys)//CS)+1):grid[u,v].append(i)
def inside(g,x,y):
    o=False
    for r in g:
        for k in range(0,len(r)-2,2):
            y1,y2=r[k+1],r[k+3]
            if (y1>y)!=(y2>y) and x<(r[k+2]-r[k])*(y-y1)/(y2-y1)+r[k]:o=not o
    return o
def cover(x,y):
    for i in grid.get((int(x//CS),int(y//CS)),()):
        if inside(PO[i][3],x,y):return i
    return None
PARK=[i for i,p in enumerate(PO) if re.search('公園',p[1]) and p[4]>=1000];pgrid=defaultdict(set)
for i in PARK:
    for r in PO[i][3]:
        for k in range(0,len(r)-2,2):
            d=max(1,int(math.hypot(r[k+2]-r[k],r[k+3]-r[k+1])//100))
            for q in range(d+1):pgrid[int((r[k]+(r[k+2]-r[k])*q/d)//200),int((r[k+1]+(r[k+3]-r[k+1])*q/d)//200)].add((i,id(r),k))
PARKS=set(PARK);RID={id(r):r for i in PARK for r in PO[i][3]}
def seg(x,y,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1;l=dx*dx+dy*dy;t=0 if not l else max(0,min(1,((x-x1)*dx+(y-y1)*dy)/l));return math.hypot(x-x1-t*dx,y-y1-t*dy)
def park(x,y,nt=0):   # 只找河同一邊的公園
    i=cover(x,y)
    if i in PARKS:return 0,round(PO[i][4])
    b=(9e9,0);u,v=int(x//200),int(y//200)
    for a in range(-5,6):
        for c in range(-5,6):
            for i,r,k in pgrid.get((u+a,v+c),()):
                if PO[i][5]!=nt:continue
                r=RID[r];d=seg(x,y,r[k],r[k+1],r[k+2],r[k+3])
                if d<b[0]:b=(d,round(PO[i][4]))
    return (round(b[0]),b[1]) if b[0]<=1000 else (None,None)
def road(x,y):
    '''離這點最近的計畫道路寬度：道路在分區圖上是兩塊地中間的空白'''
    q=None
    if cover(x,y) is None:q=(x,y)
    else:
        for d in range(2,90,2):
            for k in range(24):
                w=k*math.pi/12;a,b=x+d*math.cos(w),y+d*math.sin(w)
                if cover(a,b) is None:q=(a,b);break
            if q:break
    if not q:return None
    best=999
    for k in range(18):
        w=k*math.pi/18;t=0
        for s in(1,-1):
            d=0
            while d<best and d<100:
                d+=1
                if cover(q[0]+s*d*math.cos(w),q[1]+s*d*math.sin(w)) is not None:break
            t+=d-.5
        best=min(best,t)
    return round(best) if best<95 else None
FAR={'R1':60,'R2':120,'R21':160,'R22':225,'R3':225,'R31':300,'R32':400,'R4':300,'R41':400,'B1':360,'B2':630,'B3':560,'B4':800};BASE={'R21':120,'R22':120,'R31':225,'R32':225,'R41':300}
NAME={'住1':'R1','住2':'R2','住3':'R3','住3-1':'R31','住3-2':'R32','住4':'R4','住4-1':'R41','商1':'B1','商2':'B2','商3':'B3','商4':'B4'}
def far(co,na,orig,w,z=''):
    if co in('RN','BN'):   # 板橋、永和細部計畫土管要點（112年9月、108年3月）
        hi,lo=(300,200) if co=='RN' else (460 if z=='板橋區' else 440,320)
        if w is None or w<8:return lo,('路寬不明，' if w is None else f'路寬約{w:g}公尺，不到8公尺，')+f'只能用{lo}%。'+('路有6公尺以上，走都更可到240%。' if co=='RN' and w and w>=6 else '')
        return hi,f'細部計畫上限（路寬約{w:g}公尺，有8公尺以上）。'
    if co in('RZ','BZ'):return None,'這種分區的容積率每個計畫不同，要問新北市城鄉局。'
    return far_tp(co,na,orig,w)
def far_tp(co,na,orig,w):
    '''容積率：自治條例第10條、第25條。回傳 (容積率%, 說明)'''
    sp='';c=co
    if '(特)' in na:
        sp='「特」要看細部計畫，常要捐錢或捐地才能用到上限。';c=re.sub('[AB]$','',c)
        if orig in NAME and co.startswith('B'):sp+=f'原本是{orig}。'
    if c not in FAR:return None,'這種分區沒有固定的容積率，要問都發局。'
    if c in BASE and (w is None or w<=16):return BASE[c],sp+('路寬不明，' if w is None else f'路寬約{w}公尺，沒超過16公尺，')+'用低的容積率。'
    if c[0]=='B':
        r=min(FAR[c],max(300,(w or 0)*50));return r,sp+(f'商業區看路寬：{w}公尺×50%，最少300%。' if w else '路寬不明，用300%。')
    return FAR[c],sp+'法規上限。'
def geo(p):
    x,y=p;i=cover(x,y);w=road(x,y)
    if i is None or not re.match('[RBI]|D|C$|K',PO[i][0]):   # 點落在路上，找旁邊最近的房屋用地
        for d in range(4,44,4):
            f=[j for k in range(16) if (j:=cover(x+d*math.cos(k*math.pi/8),y+d*math.sin(k*math.pi/8))) is not None and re.match('[RB]',PO[j][0])]
            if f:i=Counter(f).most_common(1)[0][0];break
    z=PO[i] if i is not None else ('','不明','',None,0,0)
    return p,(z[0],z[1],z[2],w,*far(z[0],z[1],z[2],w),*park(x,y,z[5]))
MRT=json.load(open(os.path.join(H,'資料','捷運站.json'),encoding='utf8'))
T1={'東門':900,'古亭':800,'台電大樓':700,'公館':900,'大安森林公園':900,'大安':800,'信義安和':800,'忠孝新生':500,'忠孝復興':500,'國父紀念館':700,'台北101/世貿':800,'中正紀念堂':600,'科技大樓':600,'象山':700}
T2={'萬隆':1000,'石牌':1000,'明德':500}
NTM={'板橋區':['亞東醫院','府中','板橋','新埔','江子翠','海山','新埔民生','板新','中原','橋和'],'永和區':['頂溪','永安市場','景安','南勢角','秀朗橋','景平','中和']};TPM=[n for n,v in MRT.items() if len(v)<3]   # 不算河對岸的站
CIR=(305560,2770190) # 仁愛圓環
def tier(x,y):
    d=lambda n:math.hypot(x-MRT[n][0],y-MRT[n][1])
    a=[(d(n)/r,n) for n,r in T1.items() if d(n)<=r]
    if math.hypot(x-CIR[0],y-CIR[1])<=700:a.append((.9,'仁愛圓環'))
    if a:return 1,min(a)[1]
    a=[(d(n)/r,n) for n,r in T2.items() if d(n)<=r]
    return (2,min(a)[1]) if a else (3,'')
BAD=[('地上權','地上權'),('持分','只賣持分'),('權狀0','')]
def mat(s):   # 房子的材料：1 鋼筋混凝土或鋼骨，2 加強磚造（和磚、木、石造），0 不知道
    s=s or '';return 2 if re.search('加強|磚|木造|石造|(?<!凝)土造|竹',s) else 1 if re.search('鋼|混凝土|[RＲ][^A-Za-z]?[CＣ]',s) else 0
def flags(x,z):
    n=x['name']+(x.get('layout') or '')+' '.join(map(str,x['types']));f=[]
    al=n+' '+x.get('names','')   # 同一間的每則廣告標題都要看
    if re.search('地上權|使用權|租地',al):f.append('地上權（沒有土地）')
    if re.search('持分|共有',n):f.append('可能只賣一部分')
    if re.search('店|辦公|辦$|純辦|住辦|美辦|商辦|旺辦|金辦|事務所|工作室|診所|廠|倉庫',n):f.append('店面或辦公')
    if re.search('^B|地下|B\\d',str(x['floor'])) or re.search('地下室|半地下',n):f.append('有地下室')
    if re.search('車位',' '.join(map(str,x['types']))) or re.search('^.{0,8}車位(出售|$)|獨立車位|停車位$',n) and x['area']<16:f.append('只賣車位')
    if re.search('凶宅|海砂|輻射|傾斜',al):f.append('屋況有大問題')
    if re.search('預售|權變|換約',n):f.append('還沒蓋好')
    if re.search('旅館|溫泉會館|會館',n+(x.get('comm') or '')):f.append('可能是旅館用途')
    if z[0][:1]=='I':f.append('工業區')
    if re.search('保護|風景|農業|行政區|機關|學校|公園|保存',z[1]):f.append('分區特別：'+z[1])
    if x['F'] is None and x['T']!='透天' and not x.get('extra'):f.append('沒寫樓層')
    if (x['area']<9 or re.search('車位',n) and x['area']<16 and not x.get('layout')) and '只賣車位' not in f:f.append('太小或車位')
    return f
RANK={'信義房屋':0,'好房網':2,'5168':3}   # 同價時先連到自家網站，再來才是轉貼的網站
AUC=lambda x:x['src'] in('591法拍','金拍','銀拍','法院拍賣')   # 拍賣的底價不是成交價，不和一般售屋混在一起
MAIN={'5168','中信房屋','台灣房屋','好房網','591屋主','591法拍'}   # 這幾家的「室內坪數」只有主建物，要和成交的主建物比；信義、永慶是主建物加陽台
ROOF=re.compile(r'頂加|頂樓加蓋|頂樓增建|頂增|含頂|送頂|([2-6])樓?\s*[+＋]\s*([3-7])樓');NOROOF=re.compile(r'(?:無|没有|沒有|不含|非)(?:違建)?(?:頂加|頂樓加蓋|頂樓增建)')
def roof(t):   # 廣告有沒有說頂樓加蓋：1 有　0 說沒有　None 沒寫
    if NOROOF.search(t):return 0
    return 1 if any(not m[1] or int(m[2])==int(m[1])+1 for m in ROOF.finditer(t)) else None
def main():
    t0=time.time();L=json.load(open(os.path.join(B,'網頁資料','挑屋資料','列表.json'),encoding='utf8'));items=L['items'];f5=os.path.join(B,'網頁資料','挑屋資料','591.json')
    d5=None
    if os.path.exists(f5):j=json.load(open(f5,encoding='utf8'));items=items+j['items'];d5=j['date']
    fa=os.path.join(B,'網頁資料','挑屋資料','拍賣.json');AU={}   # 金拍、銀拍：只有可點交、還沒開標的
    if os.path.exists(fa):
        AU=json.load(open(fa,encoding='utf8'));now=datetime.date.today().isoformat();items=items+[x for x in AU['items'] if x['sale']>=now]
    fj=os.path.join(B,'網頁資料','挑屋資料','司法院.json');JU={}   # 法院自己拍的：由使用者從司法院網頁複製貼上
    if os.path.exists(fj):
        JU=json.load(open(fj,encoding='utf8'));ju=[x for x in JU['items'] if x['sale']>=datetime.date.today().isoformat()]
        items=[x for x in items if not(x['src']=='591法拍' and any(j_['zone']==x['zone'] and abs(j_['price']-x['price'])<1 for j_ in ju))]+ju   # 591 上同一間就不重複列
    D=sqlite3.connect(os.path.join(B,'大台北房價地價.sqlite'));q=D.execute
    Z5=['中正區','大安區','信義區','文山區','北投區','中山區','士林區','松山區','南港區','板橋區','永和區','中和區','土城區'];Z5+=sorted({x['zone'] for x in AU.get('items',[])+JU.get('items',[])}-set(Z5))
    last=q('select max(交易日期) from 房屋成交').fetchone()[0];y,m,d=map(int,last.split('-'));since=f'{y-2}-{m:02d}-{min(d,28):02d}';nowm=y*12+m
    sec={}
    for i,z,s in q("select id,行政區,地段 from 地段 where (縣市='臺北市' or 縣市='新北市' and 行政區 in('板橋區','永和區','中和區','土城區'))"):sec[z,s]=i
    lot=lambda n:(n[:4].lstrip('0') or '0')+('-'+n[4:].lstrip('0') if n[4:]!='0000' else '')
    pv={}
    for s,n,v in q("select 地段id,地號,公告現值元每平方公尺 from 公告地價 where 地段id in (select id from 地段 where (縣市='臺北市' or 縣市='新北市' and 行政區 in('板橋區','永和區','中和區','土城區')))"):
        if v:pv[s,n]=v
    R=q(f"select id,行政區,地址,交易日期,種類,總價元,坪數,單價元每坪,樓層,總樓層,完工年月,土地平方公尺,車位平方公尺,車位總價元,特殊交易,緯度,經度,位置準度,買賣或預售,建案,主要用途,主建物平方公尺,附屬建物平方公尺,陽台平方公尺,建物型態,主要建材,備註 like '%地上權%' or 備註 like '%租賃權%',case when 備註 like '%頂樓加蓋%' or 備註 like '%頂樓增建%' then 1 when 備註 like '%增建%' then null else 0 end from 房屋成交 where (縣市='臺北市' or 縣市='新北市' and 行政區 in('板橋區','永和區','中和區','土城區')) and 行政區 in ({','.join('?'*len(Z5))}) and 種類 in ('公寓','華廈','大樓','套房','透天')",Z5).fetchall()
    print('成交',len(R),since,flush=True)
    ids={r[0] for r in R if r[3] and r[3]>='2021'};lots=defaultdict(list)
    for i,s,n,a,num,den in q("select l.成交id,l.土地位置,l.地號,l.平方公尺,l.持分分子,l.持分分母 from 明細_土地 l join 房屋成交 h on h.id=l.成交id where (h.縣市='臺北市' or h.縣市='新北市' and h.行政區 in('板橋區','永和區','中和區','土城區')) and h.交易日期>='2021'"):
        if i in ids:lots[i].append((s,n,a))
    # 官方明細的「分層」：這戶自己的坪數有沒有含地下室、停車場
    low=defaultdict(set);house=defaultdict(list);hk=lambda a:re.sub(r'號.*','號',unicodedata.normalize('NFKC',a or '').replace(' ','').replace('台北市','臺北市'))
    for i,la,us_,mv in q("select b.成交id,b.分層,b.用途,b.移轉情形 from 明細_建物 b join 房屋成交 h on h.id=b.成交id where (h.縣市='臺北市' or h.縣市='新北市' and h.行政區 in('板橋區','永和區','中和區','土城區')) and (b.分層 like '%地下%' or b.分層 like '%停車%')"):
        if mv=='持分移轉' or (us_ or '').startswith('共有'):continue
        up=re.search('(^| )[一二三四五六七八九十]+層',la);car=re.search('停車|防空',us_ or '')
        if '地下' in la and (up or not car and re.search('住|商|辦公|事務所|店',us_ or '')):low[i].add('地下室')
        if '停車' in la and up or car and not up:low[i].add('車位')
    Dl=[];road_m=defaultdict(list);road_=defaultdict(list);past=defaultdict(list);g3=defaultdict(list);pk=defaultdict(list)
    for r in R:
        (i,z,ad,dt,k,pr,ar,u,fl,fls,bt,lm,pm,pp,sp,lat,lng,qu,ps,pj,use,mm,xm,bm,bt_,mt_,sf_,rf_)=r
        K=key(ad);f=cnum(fl);n=cnum(fls);xy=en(lat,lng) if lat else None;by=int(bt[:4])*12+int(bt[5:7]) if bt else None
        o=dict(id=i,z=z,c=cty(z),a=ad,d=dt,k=k,p=pr,ar=ar,u=u,f=f,n=n,b=by,l=lm/P,xy=xy,q=qu,ps=ps=='預售',sp=sp,K=K,v=None,use=use,mn=(mm or 0)/P,mx=((mm or 0)+(xm or 0)+(bm or 0))/P,pp=pp or 0,pk=bool(pm and pm>0),m=mat(mt_),sf=bool(sf_),rf=rf_)
        if i in lots:
            w=[(pv[sec[z,s],lot(n_)],a) for s,n_,a in lots[i] if (z,s) in sec and len(n_)==8 and (sec[z,s],lot(n_)) in pv]
            if w:o['v']=sum(a*b for a,b in w)/sum(b for _,b in w) if sum(b for _,b in w) else w[0][0]
        if xy and qu in('準確','最近的門牌'):road_[z,K].append(xy);road_[z,(K[0],K[1],'')].append(xy) if K[2] else 0;road_[z,(K[0],'','')].append(xy) if K[1] else 0
        if f and ps!='預售':past[z,K[0],f].append(o)
        if ps!='預售' and '號' in ad:house[hk(ad)].append(o)
        if ps!='預售' and o['m']:road_m[z,K[0],K[1],n].append(o)
        if dt and dt>=since and not sp:
            if pp and pm and pp>300000 and pm>5:pk[z].append((pp/1e4,pm/P))
            if u and ar and ar>5 and '地下室' not in low.get(i,()) and not ('車位' in low.get(i,()) and not pm):   # 混了地下室或車位的成交，不拿來比
                Dl.append(o)
                if xy:g3[int(xy[0]//250),int(xy[1]//250)].append(o)
    PK={z:(med(a for a,_ in v),med(b for _,b in v)) for z,v in pk.items()};print('車位中間價(萬,坪)',{k:(round(a),round(b,1)) for k,(a,b) in PK.items()},'兩年成交',len(Dl),flush=True)
    def near(x,y,r,c):   # 只找同一個縣市，不然會抓到河對岸
        o=[];n=int(r//250)+1;u,v=int(x//250),int(y//250)
        for a in range(-n,n+1):
            for b in range(-n,n+1):
                for e in g3.get((u+a,v+b),()):
                    dd=math.hypot(e['xy'][0]-x,e['xy'][1]-y)
                    if dd<=r and e['c']==c:o.append((dd,e))
        return o
    # 同一間房子，不同仲介 ------------------------------
    out=[];gr=defaultdict(list)
    for x in items:
        x['addr']=re.sub(r'(?<=[路街道])([1-9１-９])段',lambda m:'一二三四五六七八九'[int(m.group(1))-1]+'段',re.sub(r'路路|(?<=大道)路(?=[1-9一二三四五六七八九]段)',lambda m:'路' if m.group()=='路路' else '',x['addr']))   # 4段＝四段；有的網站多寫一個「路」
        ty=x['types'][0] if x['types'] else '';ty={'電梯大樓':'大樓','住宅大樓':'大樓','別墅':'透天','透天厝':'透天','別墅/透天':'透天','套房':'套房'}.get(ty,ty)
        if ty not in('公寓','華廈','大樓','套房','透天') or not x['area'] or not x['price']:continue
        m=re.search('(..區)',x['addr'][3:7] if x['addr'].startswith(('台北市','臺北市','新北市')) else x['addr']);z=m.group(1) if m else x['zone']
        f=re.match(r'\s*(-?\d+)',str(x['floor']));n=re.match(r'\s*(\d+)',str(x['floors']))
        o=dict(x);o.update(T=ty,zone=z,F=int(f.group(1)) if f and not str(x['floor']).startswith('B') else None,N=int(n.group(1)) if n else None,K=key(x['addr']));o['multi']=bool(re.search(r'[~～,、\-]\s*\d',str(x['floor'])))
        gr[z,o['K'][0],o['F'],x['src'] if AUC(x) else ''].append(o)
    done=[];OWN=('信義房屋','永慶房屋')   # 同一家公司不會把同一間房子寫成兩種差很多的價錢，所以那是兩間
    def split(s):
        for c in OWN:
            v=sorted({b['price'] for b in s if b['src']==c});an=[p for i,p in enumerate(v) if i==0 or p>v[i-1]*1.05]
            if len(an)>1:
                w=defaultdict(list)
                for b in s:w[min(an,key=lambda p:abs(b['price']-p))].append(b)
                return list(w.values())
        return [s]
    for g in gr.values():
        while g:
            a=g.pop(0);s=[a]
            for b in g[:]:
                if abs(b['area']-a['area'])<=.06 and (b['age'] is None or a['age'] is None or abs(b['age']-a['age'])<=1.5) and a['price']*.75<=b['price']<=a['price']*1.33:s.append(b);g.remove(b)
            s,*more=split(s);g[:0]=[b for q in more for b in q]
            best=min(s,key=lambda t:(t['price'],RANK.get(t['src'],1)));o=dict(best)
            for b in s:
                if not o.get('land') and b.get('land'):o['land']=b['land']
                if not o.get('lat') and b.get('lat'):o['lat'],o['lng']=b['lat'],b['lng']
                if b['age'] and not o.get('age'):o['age']=b['age']
                if b['K'][1] and not o['K'][1]:o['K']=b['K']
                if b.get('comm') and not o.get('comm'):o['comm']=b['comm']
                o['park']=o['park'] or b['park']
            o.pop('mat',None);o.pop('own',None);tb=[b for b in s if not b.get('tg')]
            if tb:o['T']=tb[0]['T'];o.pop('tg',None)
            for b in s:
                if not o.get('used') and b.get('used'):o['used']=b['used'];o['usrc']=b.get('usrc') or b['src']
                if b.get('mat') and not o.get('mat0'):o['mat0']=b['mat']
                if b.get('own'):o['sf0']=1
            o['names']=' '.join(b['name'] for b in s);o['sp']=[(b['src'],b['price']) for b in s if b['src'] in OWN]
            o['others']=[[b['src'],b['url'],b['price']] for b in s if b is not best];done.append(o)
    # 第二次找重複：路名漏寫，或坪數一家有加車位、一家沒加，但樓層、室內坪數（或土地）、價錢都一樣
    g2=defaultdict(list)
    for o in done:
        if o['F'] and o['N'] and not AUC(o):g2[o['zone'],o['F'],o['N'],o['multi']].append(o)
    def same(a,b):
        pr=abs(a['price']/b['price']-1);ka,kb=a['K'][0],b['K'][0];ag=a.get('age') is None or b.get('age') is None or abs(a['age']-b['age'])<=1.6;ua,ub=a.get('used') or 0,b.get('used') or 0;la,lb=a.get('land') or 0,b.get('land') or 0
        if any(p==q and abs(x/y-1)>.05 for p,x in a['sp'] for q,y in b['sp']):return False
        da=abs(a['area']-b['area']);lane=not(a['K'][1] and b['K'][1] and a['K'][1]!=b['K'][1])
        if ka and ka==kb and lane and (da<=.06 and pr<=.04 or da<=.1 and pr<=.012):return True   # 各家寫的屋齡常常不一樣，所以不看屋齡
        if a.get('comm') and a.get('comm')==b.get('comm') and da<=.06 and pr<=.04:return True
        if ka and ka==kb and lane and da<=.005 and pr<=.25 and (a.get('age') is None or b.get('age') is None or abs(a['age']-b['age'])<=4):return True   # 坪數一模一樣，只是開價和屋齡寫得不同
        if not ag:return False
        if (not ka or not kb) and abs(a['area']-b['area'])<=.02 and pr<=.05:return True
        if ka!=kb or not ka:return False
        if a['K'][1] and b['K'][1] and a['K'][1]!=b['K'][1]:return False
        if ua>8 and ub>8:return abs(ua-ub)<=.03 and pr<=.15 and (not la or not lb or abs(la-lb)<=.05)
        return la>1 and lb>1 and abs(la-lb)<=.006 and pr<=.08 and .5<a['area']/b['area']<2
    gone=set();d2=0
    for g in g2.values():
        for i,a in enumerate(g):
            if id(a) in gone:continue
            for b in g[i+1:]:
                if id(b) in gone or not same(a,b):continue
                gone.add(id(b));d2+=1;a['others']+=[[b['src'],b['url'],b['price']]]+b['others'];a['names']+=' '+b['names'];a['sp']+=b['sp'];a['park']=a['park'] or b['park']
                if a.get('tg') and not b.get('tg'):a['T']=b['T'];a.pop('tg')
                for k in('land','lat','lng','age','comm','used','mat0','sf0'):
                    if not a.get(k) and b.get(k):
                        a[k]=b[k]
                        if k=='used':a['usrc']=b.get('usrc') or b['src']
                if not a['K'][0] or b['K'][1] and not a['K'][1]:a['K']=b['K'];a['addr']=b['addr']
                if b['area']>a['area'] and a['park']:a['area']=b['area']
    done=[o for o in done if id(o) not in gone];print('第二次又找到重複',d2,flush=True)
    print('整理後',len(done),'原本',sum(1+len(o['others']) for o in done),flush=True)
    # 種類是猜的：同一條路、一樣高的房子，官方舊成交幾乎都是同一種，就用官方的
    rk=defaultdict(Counter);w0=[o for o in done if o.get('tg')]
    if w0:
        for h,v in house.items():
            for e in v:
                m=re.search(r'(..區.*?(?:路|街|大道)(?:[一二三四五六七八九十]+段)?)',h[3:])
                if m and e['n'] and e['k'] in('公寓','華廈','大樓','套房'):rk[m.group(1),e['n']][e['k']]+=1
        for o in w0:
            c=rk.get((o['zone']+o['K'][0],o['N']))
            if c and sum(c.values())>=5 and c.most_common(1)[0][1]>=.9*sum(c.values()) and not(o['T']=='套房'):o['T']=c.most_common(1)[0][0];o.pop('tg')
        print('種類用猜的',len(w0),'官方幫忙確認後剩',sum(1 for o in w0 if o.get('tg')),flush=True)
    pts={}
    for o in done:
        z,K=o['zone'],o['K'];o['how']='';o['past']=[]
        hs=house.get(hk(o['addr']),()) if '號' in o['addr'] else ()
        if hs:   # 有完整門牌：同一個門牌的舊成交告訴我們位置、屋齡、種類
            b_=[e['b'] for e in hs if e['b']];k_=Counter(e['k'] for e in hs if e['k'] in('公寓','華廈','大樓'))
            if o.get('age') is None and b_:o['age']=round((nowm-med(b_))/12,1);o['ageby']='同門牌舊成交'
            if o['F'] is None and o.get('mainonly') and str(o['floor'])!='B1':   # 公告沒寫樓層：同門牌、同樣大小的舊成交是幾樓
                fs={e['f'] for e in hs if e['f'] and re.fullmatch(r'.*號',unicodedata.normalize('NFKC',e['a'])) and abs(e['mn']-o['used'])<=max(.4,o['used']*.03)}
                if len(fs)==1:o['F']=fs.pop();o['notes']=[n_ for n_ in o['notes'] if '沒寫樓層' not in n_]+[f"公告沒寫樓層，舊成交登記是 {o['F']} 樓"]
            nn=Counter(e['n'] for e in hs if e['n'])
            if o['N'] is None and nn:o['N']=nn.most_common(1)[0][0]
            if k_ and o['T'] in('公寓','華廈','大樓'):o['T']=k_.most_common(1)[0][0]
            e=[e for e in hs if e['xy'] and e['q'] in('準確','最近的門牌')]
            if e:o['xy']=e[-1]['xy'];o['how']='同門牌'
        elif '號' in o['addr'] and K[1]:   # 同一條巷子最近的門牌
            no_=lambda a:int((re.search(r'(\d+)(?:之\d+)?號',a) or [0,0])[1]);w=no_(hk(o['addr']));v=[(abs(no_(h)-w)+(no_(h)-w)%2*.5,h) for h in house if h.startswith(cty(z)+z+''.join(K)) and re.fullmatch(r'\d+(之\d+)?號',h[len(cty(z)+z+''.join(K)):])]
            for d_,h in sorted(v):
                e=[e for e in house[h] if e['xy'] and e['q'] in('準確','最近的門牌')]
                if d_<=20 and e:o['xy']=e[-1]['xy'];o['how']='旁邊的門牌';break
        c=[e for e in past.get((z,K[0],o['F']),()) if e['n']==o['N'] and abs(e['ar']-o['area'])<=.06 and (not K[1] or e['K'][1]==K[1])] if K[0] and o['F'] else []
        if c and o.get('age') is not None:c=[e for e in c if e['b'] is None or abs((nowm-e['b'])/12-o['age'])<=2]
        doors={re.sub('號.*','號',e['a']) for e in c}
        if o.get('lat'):
            xy=en(o['lat'],o['lng'])
            c=[e for e in c if not e['xy'] or math.hypot(e['xy'][0]-xy[0],e['xy'][1]-xy[1])<200];doors={re.sub('號.*','號',e['a']) for e in c};o['xy']=xy;o['how']='仲介地圖'
        # 材料和地上權：同一間、同門牌、同一條巷子同年同高的舊成交
        for v,w_ in((c,'同一間的舊成交'),(hs,'同門牌的舊成交')):
            ms={e['m'] for e in v if e['m']}
            if len(ms)==1 and not o.get('mat'):o['mat'],o['matby']=ms.pop(),w_
        if not o.get('mat') and K[0] and o.get('age') is not None and o['N']:
            ms=[e['m'] for e in road_m.get((z,K[0],K[1],o['N']),()) if e['m'] and e['b'] and abs((nowm-e['b'])/12-o['age'])<=.6]
            if len(ms)>=2 and len(set(ms))==1:o['mat'],o['matby']=ms[0],'同一條路、同年蓋、一樣高的舊成交'
        o['sf']=int(any(e['sf'] for e in hs) or bool(c) and all(e['sf'] for e in c))
        if len(doors)==1:
            c.sort(key=lambda e:e['d'] or '');o['door']=c[-1]['a'];o['past']=[[e['d'],round(e['p']/1e4),e['sp']] for e in c]
            w=[e['v'] for e in c if e['v']]
            if w:o['v0']=w[-1]
            o['low']=sorted({t for e in c for t in low.get(e['id'],())})
            if c[-1]['l']>0:o['land0']=round(med([e['l'] for e in c if e['l']>0]),2)
            e=[e for e in c if e['xy'] and e['q'] in('準確','最近的門牌')]
            if e:o['xy']=e[-1]['xy'];o['how']='對到舊成交門牌'
        if not o.get('xy') and K[0]:
            for kk in(K,(K[0],K[1],''),(K[0],'','')):
                v=road_.get((z,kk))
                if v and (kk==(K[0],'','') and not (K[1] and kk!=K) or kk[1]):
                    a,b=med(p[0] for p in v),med(p[1] for p in v);w=sorted(v,key=lambda p:math.hypot(p[0]-a,p[1]-b));sp=math.hypot(w[int(len(w)*.8)][0]-a,w[int(len(w)*.8)][1]-b)
                    if sp<=350:o['xy']=w[0];o['how']='只到巷弄' if kk[1] else '只到路名'
                    else:o['rough']=w[0]
                    break
        if o.get('xy'):o['xy']=(round(o['xy'][0]),round(o['xy'][1]));pts[o['xy']]=1
    fd=os.path.join(B,'網頁資料','挑屋資料','細節.json');DT=json.load(open(fd,encoding='utf8')) if os.path.exists(fd) else {}
    fm=os.path.join(H,'資料','材料.json');MT=json.load(open(fm,encoding='utf8')) if os.path.exists(fm) else {}
    mchk=Counter()
    for o in done:
        v=[MT[u] for u in [o['url']]+[b[1] for b in o['others']] if u in MT]
        if o.get('mat0'):v.append([o['mat0'],''])
        if o.get('sf0'):o['sf']=1
        for m_,own in v:
            if mat(m_) and o.get('mat'):mchk[o['T'],o['matby'][:4],'對' if mat(m_)==o['mat'] else '不同 賣方說'+str(mat(m_))]+=1
            if mat(m_)==1 and o.get('mat')==2 and o['matby'][:2]=='同一' and '條路' not in o['matby'] or '官方寫加強' in o.get('matby',''):o['matby']='官方寫加強磚造，賣方寫'+m_[:12]+'，要看謄本'   # 說法不同，信官方
            elif mat(m_):o['mat'],o['matby']=mat(m_),'賣方寫的：'+m_[:12]
            if re.search('地上權|使用權|租賃權',own):o['sf']=1
        if not o.get('mat') and o['T'] in('華廈','大樓'):o['mat'],o['matby']=1,'有電梯的樓幾乎都是，沒有查到登記'
        if re.search('地上權|使用權|租賃權',o['names']+' '.join(DT.get(o['url'],{}).get('warn',[]))):o['sf']=1
    print('材料：官方舊成交和賣方寫的相比',dict(mchk))
    # 事故屋：官方成交備註寫過非自然身故、火災等的房子。1 寫明是這間　2 很可能是這間　3 可能是同一棟的別間
    from 事故 import kinds,official
    AC=defaultdict(list)
    for i,z,a,dt,fl,n,ar,bt,no in sqlite3.connect(f'file:{os.path.join(B,"大台北房價地價.sqlite")}?mode=ro',uri=True).execute("select id,行政區,地址,交易日期,樓層,總樓層,坪數,完工年月,備註 from 房屋成交 where (備註 like '%宅%' or 備註 like '%自然%' or 備註 like '%火%' or 備註 like '%殺%' or 備註 like '%風俗%' or 備註 like '%事故%' or 備註 like '%燒%' or 備註 like '%樓身%' or 備註 like '%輕生%' or 備註 like '%命案%') and (縣市='臺北市' or 縣市='新北市' and 行政區 in('永和區','板橋區'))"):
        k=official(no)
        if k:AC[z,key(a)[0]].append(dict(k=k,a=a,d=dt,f=cnum(fl),n=cnum(n),ar=ar,b=int(bt[:4])*12+int(bt[5:7]) if bt else None,K=key(a)))
    def acc(o,dd):
        w={}
        def add(lv,ks,src):
            for k in ks:
                if k not in w or lv<w[k][0]:w[k]=[lv,k,src]
        add(1,kinds(o['names']),'賣方寫的')
        for d in dd:add(1,d.get('acc',()),'賣方說明寫的')
        add(1,o.get('acc') or (),'賣方說明寫的');add(1,kinds(' '.join(o.get('notes',()))+' '+(o.get('txt') or '')),'拍賣公告寫的')
        door='號' in o['addr']
        for e in AC.get((o['zone'],o['K'][0]),()):
            s_=f"官方成交備註，{e['d'][:7]} 成交";lane=not(o['K'][1] and e['K'][1] and o['K'][1]!=e['K'][1])
            if not e['K'][0] or not lane:continue
            if door:
                if hk(o['addr'])==hk(e['a']):add(1 if o['F'] and o['F']==e['f'] and abs(o['area']-(e['ar'] or 0))<=.5 else 3,e['k'],s_)
                continue
            if o['F'] and o['F']==e['f'] and abs(o['area']-(e['ar'] or 0))<=.06:add(2,e['k'],s_)
            elif o['N'] and o['N']==e['n'] and e['b'] and o.get('age') is not None and abs((nowm-e['b'])/12-o['age'])<=.6 and (o['N']>5 or o['K'][1] and o['K'][1]==e['K'][1]):add(3,[k for k in e['k'] if k!='民情風俗因素'],s_)   # 老公寓同一條路同年蓋的很多棟，巷子也要一樣才算；原因不明的也不牽連別間
        return sorted(w.values())
    sfc={(o['zone'],o['comm']) for o in done if o.get('sf') and len(o.get('comm') or '')>1}   # 同一個社區有一間是地上權，整個社區都是
    kept=[]
    for o in done:
        if (o['zone'],o.get('comm')) in sfc:o['sf']=1
        dd=[DT[u] for u in [o['url']]+[b[1] for b in o['others']] if u in DT and not DT[u].get('gone')]
        if DT.get(o['url'],{}).get('gone'):   # 這則廣告沒了；別家還在賣就改用別家的
            live=[b for b in o['others'] if not DT.get(b[1],{}).get('gone')]
            if not live:continue
            b=min(live,key=lambda b:b[2]);o['others']=[c for c in live if c is not b];o['src'],o['url'],o['price']=b
        w_=[d['roof'] for d in dd if d.get('roof') in(0,1)];o['roof']=roof(o['names']) if not w_ else max(w_) if roof(o['names'])!=1 else 1
        o['det']={k:v for d in dd[::-1] for k,v in d.items()} if dd else {};o['warn']=sorted({w for d in dd for w in d.get('warn',[])})
        if o['src'] in('金拍','銀拍','法院拍賣'):o['det']={k:o[k] for k in('main','aux','com','land') if o.get(k)}
        if o['det'].get('land'):o['land']=o['det']['land']
        kept.append(o)
    print('下架拿掉',len(done)-len(kept));done=kept
    print('有位置',sum('xy' in o for o in done),'門牌對到',sum('door' in o for o in done),'點',len(pts),time.time()-t0,flush=True)
    # 分區準不準：和官方成交明細比
    smp=[(e,lots[e['id']]) for e in Dl if e['c']=='臺北市' and e['q']=='準確' and e['id'] in lots][::97][:400];sn_=[(e,0) for e in Dl if e['z'] in NTZ and e['q']=='準確' and e['id'] in lots][::29][:400]
    zs={}
    ld=defaultdict(str)
    for i,zz in q("select l.成交id,l.分區或編定 from 明細_土地 l where l.成交id in (%s)"%','.join(str(e['id']) for e,_ in smp+sn_)):ld[i]+=zz or ''
    zc=os.path.join(H,'資料','分區快取.json')
    if os.path.exists(zc):zs={tuple(k):v for k,v in json.load(open(zc,encoding='utf8'))}
    with Pool(6) as Q:
        for p,g in Q.imap_unordered(geo,[p for p in pts if p not in zs],chunksize=40):zs[p]=g
        json.dump([[k,v] for k,v in zs.items()],open(zc,'w',encoding='utf8'),ensure_ascii=False)
        chk=Counter()
        for (e,_),(p,g) in zip(smp,Q.map(geo,[e['xy'] for e,_ in smp],chunksize=20)):
            m=re.findall(r'(第[一二三四參貳壹]+(?:之[一二]+)?種(?:住宅|商業)區)',ld[e['id']])
            if m:
                norm=lambda s:s.replace('參','三').replace('貳','二').replace('壹','一');chk['對' if norm(re.sub(r'\(.*','',g[1])) in map(norm,m) else '不同']+=1
        c2=Counter()
        for (e,_),(p,g) in zip(sn_,Q.map(geo,[e['xy'] for e,_ in sn_],chunksize=20)):
            w=ld[e['id']]
            if ('住' in w)!=('商' in w):c2['對' if ('住' if '住' in w else '商') in g[1] else '不同']+=1
        print('新北市分區相比',dict(c2),flush=True)
    print('分區和官方成交明細相比',dict(chk),time.time()-t0,flush=True)
    res=[]
    for o in done:
        z=o['zone'];g=zs.get(o.get('xy'))
        r=dict(src=o['src'],url=o['url'],name=re.sub(r'\s+',' ',o['name'])[:60],addr=o['addr'],zone=z,T=o['T'],price=o['price'],price0=o['price0'],area=o['area'],age=o['age'],floor=str(o['floor']),F=o['F'],N=o['N'],layout=o['layout'],park=int(bool(o['park'])),comm=o.get('comm') or '',others=o['others'],how=o['how'],door=o.get('door',''),past=o['past'][-6:],extra=o.get('extra') or '')
        if AUC(o):r['auc']=1
        for k in('tg','mat','matby','sf','sale','time','round','case','pdf','notes','txt','ageby'):
            if o.get(k):r[k]=o[k]
        a_=acc(o,[DT[u] for u in [o['url']]+[b[1] for b in o['others']] if u in DT])
        if a_:r['acc']=a_
        r['walk']=int(o['T']=='公寓' and (o['F'] or 2)>1 or o['T']=='透天');r['flags']=flags(o,g or ('','',''))
        dt=o['det'];r['seen']=int(bool(dt));r['use']=dt.get('use','')
        if r['use'] and not re.search('住|公寓|寓|宅',r['use']):r['flags'].append('登記用途：'+r['use'][:12])
        if re.search('使用權|租賃權|地上權',dt.get('own') or ''):r['flags'].append('賣方寫「'+dt['own']+'」，不是完整所有權')
        for w in o['warn']:
            if w in('租賃權','租地','承租土地'):r['flags'].append('土地可能是租的，不是買的')
            elif w!='違建':r['flags'].append('說明提到「'+w+'」')
        if o.get('sf') and not re.search('地上權|租的',' '.join(r['flags'])):r['flags'].append('地上權（同一棟的成交或廣告寫的）')
        r['flags']=sorted(set(r['flags']))
        if o['multi']:r['flags'].append('不只一層')
        r['flags']+=[w for w in o.get('notes',()) if re.search('增建|整棟|優先|非自然|海砂|輻射|牌位',w)]
        # 扣車位後單價
        p,a=o['price'],o['area']
        if dt.get('parea',0)>0:o['park']=True;r['park']=1
        if o['park'] and z in PK and (o['T']!='公寓' or dt.get('parea')):
            pp,pa=PK[z];pa=dt.get('parea') or pa;pp=dt.get('pprice') or pp*max(1,round(pa/PK[z][1]));r['pkn']=max(1,round(pa/PK[z][1]))
            if a-pa>=9 and p-pp>0:p-=pp;a-=pa;r['adj']=[round(pp),round(pa,1)]
        # 地下室、騎樓、車位混進主建物的陷阱
        mn_,ax_=dt.get('main') or 0,dt.get('aux') or 0;ba=dt.get('base') or 0;arc=dt.get('arc') or 0;tr=[]
        used=(mn_+ax_ if mn_ else o['used'] or 0)-arc
        if ba and a-ba>=5:a-=ba;used-=ba;r['note']=[f'坪數有地下室 {ba:g} 坪，比價時先扣掉']
        elif o['F']==1 and (dt.get('btxt') or '地下室' in o.get('low',())):tr.append('有地下室，可能算進坪數')
        ter=dt.get('ter') or 0
        if ter>=3:r['ter']=ter;r['note']=r.get('note',[])+[f'坪數有露台或平台 {ter:g} 坪，不是室內']
        if mn_ and ax_-ter>max(6,mn_*.45):tr.append(f'附屬建物有 {ax_:g} 坪，可能是地下室或院子')
        if mn_ and o['area']-mn_-ax_-(dt.get('com') or 0)-ba-(dt.get('parea') or 0)>2 and not o['park']:tr.append(f"有 {o['area']-mn_-ax_-(dt.get('com') or 0)-ba:.1f} 坪沒說是什麼")
        if (dt.get('odd') or 0)>2:tr.append(f"有 {dt['odd']:g} 坪要看注意事項")
        if o['park'] and r.get('adj') and not dt.get('parea'):
            if mn_ and o['area']-mn_-ax_<r['adj'][1]*.8:used-=r['adj'][1];tr.append('車位可能算進主建物')
            else:r['note']=r.get('note',[])+[f"賣方沒寫車位幾坪，用附近一般的 {r['adj'][1]:g} 坪先扣"]
        elif not o['park'] and '車位' in o.get('low',()):tr.append('官方舊成交有停車場，可能算進坪數')
        if arc:r['note']=r.get('note',[])+[f'主建物有騎樓 {arc:g} 坪，不能當室內用']
        if o['F']==1 and o['T'] in('公寓','華廈') and 'xy' in o and mn_ and not ba:
            v=[e['mn'] for f_ in range(2,(o['N'] or 1)+1) for e in past.get((z,o['K'][0],f_),()) if e['xy'] and e['n']==o['N'] and e['mn']>5 and math.hypot(e['xy'][0]-o['xy'][0],e['xy'][1]-o['xy'][1])<40]
            if len(v)>=2:
                r['upm']=round(med(v),1)
                if mn_>1.5*r['upm'] and mn_-r['upm']>8:tr.append(f"主建物 {mn_:g} 坪，樓上約 {r['upm']:g} 坪，可能含地下室")
        r['trap']=tr;r['flags']+=tr;o['used']=used if used>4 else None
        if mn_:r['parts']=[mn_,ax_,dt.get('com') or 0,dt.get('parea') or 0,ba,arc]
        r['cmpa']=round(a,2)
        r['unit']=round(p/a,1)
        el=o['T'] in('華廈','大樓','套房');old=o['age']
        # 同類比同類：公寓比公寓、華廈比華廈、大樓比大樓。一樓只比一樓；華廈、大樓的 2-3 樓只比 2-3 樓；公寓頂樓只比頂樓，有頂加只比有頂加
        FT=max([int(v) for v in re.findall(r'\d+',str(o['floor']))]+[0]) if o['multi'] else o['F'];top=bool(o['T']=='公寓' and o['F']!=1 and FT and o['N'] and FT>=o['N']);rf=o.get('roof') if top else None
        if top and rf is None and any(e['rf']==1 for e in house.get(hk(o.get('door') or ''),()) if e['f']==o['F']):rf=1   # 同一間以前成交時，官方備註寫有頂樓加蓋
        HT=('大樓' if o['N']>10 else '華廈') if el and o['N'] else o['T']
        if top:r['top']=1
        if rf is not None:r['roof']=rf
        def peer(e,lv):
            if o['T']=='透天':return e['k']=='透天'
            if el:
                if e['k']!=HT and (HT!='套房' or e['k'] not in('華廈','大樓')):return False
            elif e['k']!='公寓':return False
            if (e['f']==1)!=(o['F']==1):return False
            if lv==2 or not o['F'] or o['F']==1:return True
            if el:return (e['f']<=3)==(o['F']<=3)
            if not o['N']:return True
            return bool(e['n']) and (e['f']>=e['n'])==top and (lv==1 or rf is None or e['rf']==rf)
        def ok(e,rx,ra,lv=0):
            if e['ps'] or not e['f']:return False
            if not peer(e,lv):return False
            if old is not None and (e['b'] is None or abs((nowm-e['b'])/12-old)>ra):return False
            g=1.35 if o.get('nocom') else 1;return (o['area']-ba)*g*(1-rx)<=e['ar']<=(o['area']-ba)*g*(1+rx*1.4)
        C=[];how='';rad_=999;lv=0
        LV=[0]+([1] if rf is not None else [])+([2] if o['T']!='透天' and o['F'] and o['F']!=1 else [])   # 同樓層的成交不夠，才放寬
        if 'xy' in o:
            x,yy=o['xy']
            for lv,(rad,rx,ra,mn) in((v,g_) for v in LV for g_ in((40,.4,2.5,3),(300,.4,8,6),(500,.45,10,6),(800,.5,12,6),(800,.6,18,4),(1200,.6,20,4))):
                C=[(dd,e) for dd,e in near(x,yy,rad,cty(z)) if ok(e,rx,ra,lv) and (rad<900 or e['z']==z)]
                if len(C)>=mn:rad_=rad;how='同一棟或隔壁' if rad==40 else f'{rad}公尺內';break
            else:C=[]
        elif o['K'][0]:
            for lv in LV:
                C=[(0,e) for e in Dl if e['z']==z and e['K'][0]==o['K'][0] and ok(e,.5,12,lv)];how='同一條路'
                if len(C)>=5:break
            else:C=[]
        if C:
            nm='公寓' if o['T']=='公寓' else HT
            r['mkas']='透天' if o['T']=='透天' else nm+('一樓' if o['F']==1 else '（這間沒寫樓層，一樓不算）' if not o['F'] else '二樓以上（同樓層的太少，放寬了）' if lv==2 else (' 2-3 樓' if o['F']<=3 else ' 4 樓以上') if el else '' if not o['N'] else '中間樓層' if not top else '頂樓、有頂加' if rf==1 and lv==0 else '頂樓、沒頂加' if rf==0 and lv==0 else '頂樓（有沒有頂加不分）')
            if lv:r['lax']=lv
            us=sorted(e['u']/1e4 for _,e in C);r['mk']=round(med(us),1);r['mkn']=len(us);r['mklo']=round(us[len(us)//4],1);r['mkhi']=round(us[-1-len(us)//4],1);r['mkhow']=how;r['off']=round(1-r['unit']/r['mk'],3)
            if o.get('mainonly') and (str(o['floor'])=='B1' or any('一起賣' in n_ and '戶' in n_ for n_ in o['notes'])):o['used']=None   # 地下室、好幾戶一起賣：不能和樓上單戶比
            only=o.get('mainonly') or not (o['det'].get('main')) and (o.get('usrc') or o['src']) in MAIN;fld='mn' if only else 'mx';w=sorted((e['p']-e['pp'])/1e4/e[fld] for _,e in C if e[fld]>4 and not (e['pp']==0 and e['pk']))
            if o['used'] and o['used']>4 and len(w)>=3:
                r['in']=round(p/o['used'],1);r['inmk']=round(med(w),1);o2=round(1-r['in']/r['inmk'],3)
                if o.get('nocom'):r['off']=o2;r['inonly']=1   # 沒有公設坪數，只能比室內
                elif o2<r['off']:r['off1']=r['off'];r['off']=o2
            if o['how']=='只到路名' and rad_>40:rad_=max(rad_,600)
            if o.get('nocom') and 'inonly' not in r:r.pop('off')
            r['conf']=2 if len(us)>=6 and rad_<=500 or rad_==40 else 1 if len(us)>=6 else 0
            if lv==2 or top and rf is None or not o['F'] and o['T']!='透天':r['conf']=min(r['conf'],1)   # 沒辦法完全同類比
            if 'off1' in r and 'parts' not in r and r['off1']-r['off']>.25:r['conf']=0;r['odd']=1   # 兩種算法差很多，又沒讀到坪數細項：先別信
            C.sort(key=lambda t:(t[0]//100,-int((t[1]['d'] or '0').replace('-',''))));r['cmp']=[e['id'] for _,e in C[:8]]
        # 土地坪數
        ol=o.get('land') if (o.get('land') or 0)>.3 else None;land=ol or o.get('land0');src_='仲介' if ol else '舊成交' if land else ''
        if not land and C:
            v=[e['l']/e['ar'] for _,e in C if e['l']>0 and e['n'] and o['N'] and abs(e['n']-o['N'])<=2]
            if len(v)>=4:land=round(med(v)*o['area'],2);src_='估'
        r['land'],r['landsrc']=land,src_
        # 公告現值
        if 'xy' in o:
            for rad in(80,150,300,500):
                v=[(dd,e['v']) for dd,e in near(*o['xy'],rad,cty(z)) if e['v']]
                if len(v)>=3:break
            if v:r['pv']=round(med(t[1] for t in v)*P/1e4,1);r['pvr']=rad;r['pvn']=len(v)
            if o.get('v0'):r['pv']=round(o['v0']*P/1e4,1);r['pvr']=0
            if g:
                g=list(g);nz=re.sub(r'[;；|].*','',dt.get('zone','')).replace('參','三').replace('貳','二').replace('臺北市','').strip();rw=dt.get('road') or (None if o['how']=='只到路名' else g[3])
                m_=re.fullmatch(r'第([一二三四])(?:之([一二]))?種(住宅|商業)區(\(特\))?',nz);co=g[0]
                if m_ and z not in NTZ and re.sub(r'\(遷\)','',g[1])!=nz:co=('R' if m_[3]=='住宅' else 'B')+str(CN[m_[1]])+(str(CN[m_[2]]) if m_[2] else '')+('A' if m_[4] else '');g[1]=nz;g[2]='';r['zby']='仲介'
                if dt.get('road'):r['rwby']='仲介'
                g[0]=co;g[3]=rw;g[4],g[5]=far(co,g[1],g[2],rw,z)
                r.update(zc=g[0],zn=g[1],rw=g[3],far=g[4],farwhy=g[5],pkd=g[6],pka=g[7])
            for rad in(800,1200,2000):
                v=[e['u']/1e4 for _,e in near(*o['xy'],rad,cty(z)) if e['k'] in('大樓','華廈') and (e['ps'] or e['b'] and (nowm-e['b'])/12<=5)]
                if len(v)>=10:r['new'],r['newn'],r['newr']=round(med(v),1),len(v),rad;break
            s=min(NTM.get(z,TPM),key=lambda n:math.hypot(o['xy'][0]-MRT[n][0],o['xy'][1]-MRT[n][1]));r['mrt']=s;r['mrtd']=round(math.hypot(o['xy'][0]-MRT[s][0],o['xy'][1]-MRT[s][1]))
            if o['how'][:2]=='只到':
                if dt.get('mrtd') and dt['mrt'] in NTM.get(z,[dt['mrt']]):r['mrt'],r['mrtd']=dt['mrt'],round(dt['mrtd'])
                if dt.get('parkd'):r['pkd']=round(dt['parkd'])
            r['xy']=list(o['xy']);r['tier'],r['spot']=(3,'') if z in NTZ else tier(*o['xy'])
        else:
            t=tier(*o['rough']) if 'rough' in o and z not in NTZ else (3,'');r['tier'],r['spot']=t;r['how']=r['how'] or '位置不明'
        # 使用者的兩個公式
        if land and r.get('pv'):
            r['lv']=round(land*r['pv']);r['hv']=round(o['price']-r['lv']);r['hvL']=round(r['hv']/land,1);r['hvA']=round(r['hv']/o['area'],1)
        if land and r.get('far') and r.get('new'):
            car=PK[z][0] if z in PK else 300
            for k,b in(('1',1),('2',1.3),('3',1.5)):
                t=bc.rebuild(land,240 if k=='3' and r['zc']=='RN' and r['far']==200 and (r['rw'] or 0)>=6 else r['far'],b,r['new'],car,r['zc']);g_=t['back']-o['price']
                r['g'+k]=round(g_);r['g'+k+'A']=round(g_/o['area'],1);r['g'+k+'L']=round(g_/land,1);r['b'+k]=[round(t['total']),round(t['cost']),round(t['back']),round(t['share'],3),t['floors'],round(t['unit'],1),round(t['sale'],1),round(t['back']/r['new'],1)]
            # 建商想不想蓋：老、矮、路夠寬、分回坪數夠，才容易成
            q_=r['b3'][7]/o['area'];pt=0;why=[];ag=o['age'] or 0;nf_=o['N'] or 99;w=r.get('rw') or 0
            if ag>=40:pt+=2
            elif ag>=30:pt+=1
            else:pt-=3;why.append('房子還新，不會拆')
            if nf_<=5:pt+=2
            elif nf_<=7:pt+=1
            else:why.append('樓太高、住戶多，難整合')
            if w>=8:pt+=1
            elif w:why.append(f'路只有約{w:g}公尺，不好蓋高')
            else:why.append('路寬不明')
            if q_>=1:pt+=2
            elif q_>=.7:pt+=1
            else:why.append(f'每坪只能換回約{q_:.1f}坪，鄰居不容易點頭')
            r['rb']=2 if pt>=6 and ag>=30 else 1 if pt>=4 and ag>=30 else 0;r['rbwhy']=why;r['swap']=round(q_,2)
        s=0
        if (old is None or o['F'] is None and o.get('mainonly')) and 'conf' in r:r['conf']=0
        if 'off' in r:
            s+=max(0,min(50,r['off']/.3*50))*(1,.85,.65)[2-r['conf']]
            if r['off']>.4:r['flags'].append('便宜太多，先查原因');s-=15
        if 'mrtd' in r:s+=max(0,20*(1-max(0,r['mrtd']-150)/850))
        if r.get('pkd') is not None:s+=max(0,10*(1-r['pkd']/500))
        if o['T']=='公寓' and o['F']==1 or el:s+=8
        if el and o['F'] and o['N'] and o['F']/o['N']>=.6:s+=2
        if r.get('rb') and r['g2']>0:s+=min(10,r['g2']/o['price']*15)*(.5,1)[r['rb']-1]
        r['score']=round(s);res.append(r)
    res.sort(key=lambda r:-r['score'])
    json.dump({'dateJ':JU.get('date'),'dateA':AU.get('date'),'aucno':[x for x in AU.get('no',[]) if x['sale']>=datetime.date.today().isoformat()],'date':L['date'],'date591':d5,'deals':last,'since':since,'park':{k:[round(a),round(b,1)] for k,(a,b) in PK.items()},'chk':dict(chk),'raw':len(items),'items':res},open(os.path.join(B,'網頁資料','挑屋資料','估價.json'),'w',encoding='utf8'),ensure_ascii=False)
    print('算好',len(res),'有行情',sum('off' in r for r in res),'有土地價',sum('hv' in r for r in res),'有改建',sum('g1' in r for r in res),'重建機會',Counter(r.get('rb') for r in res),'坪數陷阱',Counter(re.sub(r'[\d.]+','#',t) for r in res for t in r['trap']),Counter(r['landsrc'] for r in res),Counter(r['tier'] for r in res),round(time.time()-t0))
if __name__=='__main__':main()
