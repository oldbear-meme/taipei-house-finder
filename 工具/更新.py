# 一鍵更新：下載新的官方成交、重抓售屋、重算、重做網頁資料。用法：python -X utf8 更新.py [只做成交]
import sqlite3,zipfile,io,os,sys,re,time,datetime,unicodedata,urllib.request,subprocess,shutil,json
H=os.path.dirname(os.path.abspath(__file__));B=os.path.join(H,'..');DB=os.path.join(B,'大台北房價地價.sqlite');P=3.305785
CO={'a':'臺北市','f':'新北市','c':'基隆市'}
nf=lambda s:unicodedata.normalize('NFKC',s or '').strip()
def fl(x):
    try:return float(x)
    except:return 0.0
def iso(d):
    d=(d or '').strip()
    if not d.isdigit() or not 6<=len(d)<=7:return None
    try:x=datetime.date(int(d[:-4])+1911,int(d[-4:-2]),int(d[-2:]))
    except ValueError:return None
    return x.isoformat() if datetime.date(1950,1,1)<=x<=datetime.date.today() else None
def ym(d):
    d=(d or '').strip()
    if not d.isdigit():return None
    if len(d)==5:y,m=int(d[:3]),int(d[3:])
    elif len(d) in(6,7):y,m=int(d[:-4]),int(d[-4:-2])
    else:return None
    return f'{y+1911}-{m:02d}' if 0<y<=datetime.date.today().year-1911 and 1<=m<=12 else None
RX=re.compile('親友|特殊關係|員工|親等|等親|親屬|債權債務|急買|急賣|瑕疵|向政府機關|政府機關承購|持分買賣|共有人間')
KIND={'公寓(5樓含以下無電梯)':'公寓','華廈(10層含以下有電梯)':'華廈','住宅大樓(11層含以上有電梯)':'大樓','透天厝':'透天','套房(1房1廳1衛)':'套房','店面(店鋪)':'店面','辦公商業大樓':'辦公','廠辦':'廠辦','工廠':'工廠','農舍':'農舍','倉庫':'倉庫'}
def full(a,c,n):
    a=nf(a).replace(' ','').replace('台北市','臺北市')
    for p in(c,n):
        if a.startswith(p):a=a[len(p):]
    return c+n+a
M=['town','target','addr','land_m2','zone_u','zone_n','zone_n2','date','cnt','floor','floors','btype','use','material','built','area_m2','room','hall','bath','partition','mgmt','price','unit','park_type','park_m2','park_price','note','serial']
CA=M+['main_m2','aux_m2','balc_m2','elevator','transfer_no'];CB=M+['project','unit_no','cancel']
def table(Z,N,name):
    n=N.get(name)
    if not n:return []
    L=[x for x in Z.read(n).decode('utf-8-sig','replace').replace('\r','').split('\n') if x.strip()];w=len(L[0].split(','));R=[];hold=None
    for x in L[1:]:
        if 'serial number' in x.lower() and x.isascii():continue
        r=x.split(',')
        if hold is not None:r=hold[:-1]+[hold[-1]+r[0]]+r[1:];hold=None
        if len(r)<w:hold=r;continue
        if len(r)>w:k=29 if name.endswith('_b.csv') else w-1;e=len(r)-w;r=r[:k]+['，'.join(r[k:k+e+1])]+r[k+e+1:]
        R.append([v.strip() for v in r])
    return R
def fetch(u):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=90) as r:b=r.read()
            return b if b[:2]==b'PK' else None
        except Exception as e:
            if k==2:print('下載不到',u,e);return None
            time.sleep(5)
def add(q,b,src):
    Z=zipfile.ZipFile(io.BytesIO(b));N={n.lower():n for n in Z.namelist()};T={}
    for c,n in q('select 縣市,名稱 from 行政區'):T.setdefault(c,[]).append(n)
    if not any(f'{c}_lvr_land_a.csv' in N for c in CO):raise SystemExit('官方檔案格式變了，先不更新')
    new=int(max(q('select coalesce(max(id),0) from 房屋成交').fetchone()[0],q('select coalesce(max(id),0) from 土地成交').fetchone()[0]));h=l=0
    for c,cn in CO.items():
        for t,cols in(('a',CA),('b',CB)):
            ids={}
            for r in table(Z,N,f'{c}_lvr_land_{t}.csv'):
                x=dict.fromkeys(CA+CB);x.update(zip(cols,r));n=x['town'];addr=x['addr']
                if not n:n=next((z for z in T[cn] if z in nf(addr)[:9]),'')
                if not n:print('沒有行政區，跳過',x['serial']);continue
                land=x['target']=='土地';a=full(addr,cn,n);tb,ad='土地成交','地號位置'
                if not land:tb,ad='房屋成交','地址'
                if land:hit=q(f'select 1 from 土地成交 where 縣市=? and 行政區=? and 交易日期 is ? and 官方編號=? and 地號位置=?',(cn,n,iso(x['date']),x['serial'],a)).fetchone()
                else:hit=q('select 1 from 房屋成交 where 官方編號=? and 交易日期原文=? and 地址=?',(x['serial'],x['date'],a)).fetchone()
                if hit:continue
                new+=1;ids[x['serial']]=new;d=iso(x['date']);u=fl(x['unit']);am=fl(x['area_m2']);lm=fl(x['land_m2']);pr=int(fl(x['price']));sp=int(bool(RX.search(x['note'])))
                if land:q(f"insert into 土地成交 values({','.join('?'*20)})",(new,x['serial'],cn,n,a,d,x['date'],pr,round(lm/P,2),round(u*P) if u else None,u or None,lm,x['zone_u'],x['zone_n'],x['zone_n2'],x['cnt'],sp,x['note'],src,'官方新增'));l+=1;continue
                bt=ym(x['built']);age=round(max(0,(int(d[:4])-int(bt[:4]))*12+int(d[5:7])-int(bt[5:7]))/12,1) if d and bt else None
                g=None;m=re.match(r'.*?\d(?:[-之]\d+)?號',a)
                if m:g=q('select 緯度,經度,位置準度 from 房屋成交 where 地址>=? and 地址<? and 緯度 is not null limit 1',(m[0],m[0]+'\uffff')).fetchone()
                g=g or(None,None,'不知道')
                q(f"insert into 房屋成交 values({','.join('?'*49)})",(new,x['serial'],'預售' if t=='b' else '買賣',cn,n,a,d,x['date'],'車位' if x['target']=='車位' else KIND.get(x['btype'],'其他'),pr,round(am/P,2),round(u*P) if u else None,u or None,am,lm,nf(x['floor']),nf(x['floors']),bt,age,int(fl(x['room'])),int(fl(x['hall'])),int(fl(x['bath'])),x['partition'],x['mgmt'],x['elevator'],x['target'],x['btype'],x['use'],x['material'],fl(x['main_m2']),fl(x['aux_m2']),fl(x['balc_m2']),x['park_type'],fl(x['park_m2']),int(fl(x['park_price'])),x['cnt'],x['zone_u'],x['zone_n'],x['zone_n2'],x['project'],x['unit_no'],x['cancel'],sp,x['note'],g[0],g[1],g[2],src,'官方新增'));h+=1
            for r in table(Z,N,f'{c}_lvr_land_{t}_land.csv'):
                r=(r+['']*8)[:8]   # 編號,位置,平方公尺,分區,分母,分子,移轉,地號
                if r[0] in ids:q('insert into 明細_土地 values(?,?,?,?,?,?,?,?)',(ids[r[0]],r[1],r[7],fl(r[2]),r[3],r[5],r[4],r[6]))
            for r in table(Z,N,f'{c}_lvr_land_{t}_build.csv'):
                r=(r+['']*9)[:9]
                if r[0] in ids:q('insert into 明細_建物 values(?,?,?,?,?,?,?,?,?)',(ids[r[0]],int(fl(r[1])) if r[1] else None,fl(r[2]),*r[3:9]))
            for r in table(Z,N,f'{c}_lvr_land_{t}_park.csv'):
                r=(r+['']*5)[:5]
                if r[0] in ids:q('insert into 明細_車位 values(?,?,?,?,?)',(ids[r[0]],r[1],int(fl(r[2])) if r[2] else None,fl(r[3]),r[4]))
    return h,l
def deals():
    D=sqlite3.connect(DB);D.isolation_level=None;q=D.execute;last=q('select max(官方期別) from 房屋成交 where length(官方期別)=8').fetchone()[0];d=datetime.date(int(last[:4]),int(last[4:6]),int(last[6:]));today=datetime.date.today();W=[]
    while (d:=d+datetime.timedelta(1))<=today:
        if d.day in(1,11,21):W.append(d.strftime('%Y%m%d'))
    print('目前到',last,'要補',W or '沒有')
    for s in W:
        b=fetch(f'https://plvr.land.moi.gov.tw/DownloadHistory?type=history&fileName={s}') or (fetch('https://plvr.land.moi.gov.tw/Download?type=zip&fileName=lvr_landcsv.zip') if s==W[-1] else None)
        if not b:print(s,'官方還沒放上來，下次再補');break
        q('begin')
        try:h,l=add(q,b,s);q('commit');print(s,'新增房屋',h,'土地',l)
        except BaseException:q('rollback');raise
    D.close()
def step(*a):
    print('>>',*a,flush=True);return subprocess.run([sys.executable,'-X','utf8',*a],cwd=H).returncode==0
if __name__=='__main__':
    deals()
    if '只做成交' not in sys.argv:
        L=os.path.join(B,'網頁資料','挑屋資料','列表.json');n=len(json.load(open(L,encoding='utf8'))['items']);shutil.copy(L,L+'.bak')
        ok=step('抓售屋.py');m=len(json.load(open(L,encoding='utf8'))['items'])
        if not ok or m<n*.6:shutil.copy(L+'.bak',L);print(f'這次只抓到 {m} 間（上次 {n}），太少，先用上次的。請檢查網站是不是改版')
        if not step('抓拍賣.py'):print('這次抓不到拍賣，先用上次的（過期的會自動拿掉）')
        step('讀司法院.py')
        if step('估價.py') and step('看細節.py'):step('看材料.py');step('估價.py') and step('上下架.py')
    print('完成' if step('做網頁資料.py') else '做網頁資料失敗')
