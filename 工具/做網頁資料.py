# 把資料庫和估價結果變成網頁讀得懂的檔案（網頁資料/*.js），這樣點兩下就能開，不用上網
import sqlite3,json,gzip,base64,os,sys,time
from collections import defaultdict
from multiprocessing import Pool
H=os.path.dirname(os.path.abspath(__file__));B=os.path.join(H,'..');O=os.path.join(B,'網頁資料');DB=os.path.join(B,'大台北房價地價.sqlite')
def put(n,o):
    b=base64.b64encode(gzip.compress(json.dumps(o,ensure_ascii=False,separators=(',',':')).encode(),7,mtime=0)).decode()
    p=os.path.join(O,n+'.js');s=f'DATA({json.dumps(n)},"{b}")'
    with open(p+'.tmp','w',encoding='utf8') as f:f.write(s)
    os.replace(p+'.tmp',p);return len(s)
def town(t):
    code,c,z=t;q=sqlite3.connect(f'file:{DB}?mode=ro',uri=True).execute
    S={};L=[]
    def s(x):
        x=x or ''
        if x not in S:S[x]=len(L);L.append(x)
        return S[x]
    C=[[] for _ in range(26)];cell=set()
    la0,ln0=q('select min(緯度),min(經度) from 房屋成交 where 縣市=? and 行政區=?',(c,z)).fetchone();la0=int(la0*1e5)-1;ln0=int(ln0*1e5)-1
    import datetime;e0=datetime.date(1970,1,1).toordinal()
    pre=len(c+z)
    for r in q("select id,交易日期,地址,種類,買賣或預售,總價元,坪數,單價元每坪,樓層,總樓層,完工年月,成交時屋齡,房||'房'||廳||'廳'||衛||'衛',土地平方公尺,主建物平方公尺,車位總價元,車位平方公尺,都市分區,建案,特殊交易,備註,比對結果,電梯,官方編號,緯度,經度,位置準度 from 房屋成交 where 縣市=? and 行政區=? order by 交易日期 desc,id",(c,z)):
        g=(round(r[24]*1e5)-la0,round(r[25]*1e5)-ln0) if r[24] else (0,0);ac={'準確':0,'最近的門牌':1,'只知道路名':2}.get(r[26],3) if r[24] else 3
        if ac<2:cell.add(f'{int(r[24]*100+1e-6)}_{int(r[25]*100+1e-6)}')
        v=(r[0],datetime.date.fromisoformat(r[1]).toordinal()-e0 if r[1] else None,s(r[2][pre:] if r[2].startswith(c+z) else r[2]),s(r[3]),int(r[4]=='預售'),round((r[5] or 0)/1e4),r[6],round((r[7] or 0)/1e4,1),s(r[8]),s(r[9]),s(r[10]),r[11],s(r[12]),round((r[13] or 0)/3.305785,2),round((r[14] or 0)/3.305785,2),round((r[15] or 0)/1e4),round((r[16] or 0)/3.305785,1),s(r[17]),s(r[18]),r[19],s(r[20]),s(r[21]),s(r[23]),*g,ac)
        for a,b in zip(C,v):a.append(b)
    n=put('t'+code,dict(s=L,c=C,o=[la0,ln0]))
    n+=put('d'+code,[[(a[pre:] if a.startswith(c+z) else a),datetime.date.fromisoformat(d).toordinal()-e0 if d else None,round((y or 0)/1e4,1),u,round((w or 0)/1e4,1),sp,k or '',m or ''] for a,d,y,u,w,sp,k,m in q('select 地號位置,交易日期,總價元,坪數,單價元每坪,特殊交易,都市分區,備註 from 土地成交 where 縣市=? and 行政區=? order by 交易日期 desc,id',(c,z))])
    P=[]
    for i,d in q('select id,地段 from 地段 where 縣市=? and 行政區=? order by 地段',(c,z)).fetchall():
        k=q('select 地號,公告地價元每平方公尺,公告現值元每平方公尺 from 公告地價 where 地段id=? order by rowid',(i,)).fetchall()
        if k:P.append([d,[x[0] for x in k],[x[1] for x in k],[x[2] for x in k]])
    n+=put('l'+code,P);return code,c,z,len(C[0]),n,sorted(cell)
def main():
    t0=time.time();os.makedirs(O,exist_ok=True);D=sqlite3.connect(DB);q=D.execute
    T=q('select 代碼,縣市,名稱 from 行政區 order by 縣市 desc,代碼').fetchall()
    with Pool(6) as P:R=P.map(town,T,chunksize=1)
    # 趨勢：每季、每區、每種類的單價中間數（不含特殊交易、車位）
    G=defaultdict(list)
    for c,z,k,ps,d,u in q("select 縣市,行政區,種類,買賣或預售,substr(交易日期,1,4)||'Q'||((cast(substr(交易日期,6,2) as int)+2)/3),單價元每坪 from 房屋成交 where 種類 in ('公寓','華廈','大樓','套房') and 單價元每坪>0 and 特殊交易=0 and 交易日期>='2012-07'"):
        k='預售' if ps=='預售' else '電梯' if k in('華廈','大樓') else k
        G[z if c!='新北市' or True else z,c,k,d].append(u);G['全部',c,k,d].append(u)
    qs=sorted({k[3] for k in G});tr=defaultdict(lambda:[[None]*len(qs),[0]*len(qs)])
    for (z,c,k,d),v in G.items():
        v.sort();n=len(v);m=(v[n//2]+v[(n-1)//2])/2;x=tr[f'{c}|{z}|{k}'];i=qs.index(d);x[0][i]=round(m/1e4,1) if n>=5 else None;x[1][i]=n
    chk=dict(q('select 比對結果,count(*) from 房屋成交 group by 1').fetchall());chl=dict(q('select 比對結果,count(*) from 土地成交 group by 1').fetchall())
    df=[list(x) for x in q('select 欄位,說明,count(*) from 比對差異 group by 1,2')]
    info=q('select * from 資料說明').fetchall();mx=q('select max(官方期別) from 房屋成交 where length(官方期別)=8').fetchone()[0]
    put('meta',dict(towns=[[c,a,b,n] for c,a,b,n,*_ in R],cells={r[0]:r[5] for r in R},q=qs,tr=tr,chk=chk,chl=chl,df=df,info=info,last=q('select max(交易日期) from 房屋成交').fetchone()[0],issue=mx,made=time.strftime('%Y-%m-%d %H:%M')))
    print('網頁資料',sum(r[3] for r in R),'筆',round(sum(r[4] for r in R)/1e6),'MB',round(time.time()-t0),'秒');geo();geo2();sec();pick()
def ll(x,y):   # TWD97 → 經緯度（反覆逼近）
    from 估價 import en
    a,b=25.05,121.55
    for _ in range(6):
        u,v=en(a,b);a+=(y-v)/110800;b+=(x-u)/100900
    return [round(a,6),round(b,6)]
def geo(where="(縣市='臺北市' or 縣市='新北市' and 行政區 in('板橋區','永和區'))",name='geo'):   # 臺北市每個門牌在哪、幾層樓、哪年蓋的、什麼房子。網頁貼上法拍時用來找位置
    import re,unicodedata
    from collections import Counter
    G=defaultdict(lambda:defaultdict(list));q=sqlite3.connect(f'file:{DB}?mode=ro',uri=True).execute
    for c,z,a,la,ln,n,b,k in q("select 縣市,行政區,地址,緯度,經度,總樓層,完工年月,種類 from 房屋成交 where "+where+" and 緯度 is not null and 位置準度 in('準確','最近的門牌') and 買賣或預售<>'預售'"):
        a=unicodedata.normalize('NFKC',a).replace(' ','').replace(c+z,'');a=re.sub(r'^[^\d路街]{1,4}里(?:\d+鄰)?(?=.*(?:路|街|大道))','',a);a=re.sub(r'(?<=[路街道])([1-9])段',lambda k:'〇一二三四五六七八九'[int(k[1])]+'段',a);m=re.match('.*?號',a)
        if m:G[z if name=='geo' else c+z][m[0]].append((la,ln,n,b,k))
    if name!='geo':
        o={z:{d:[round(v[-1][0]*1e5),round(v[-1][1]*1e5)] for d,v in sorted(D.items())} for z,D in G.items()}
        print('門牌',name,sum(map(len,o.values())),round(put(name,o)/1e6,1),'MB');return
    from 估價 import cnum
    top=lambda v:Counter(v).most_common(1)[0][0] if v else 0
    o={z:{d:[round(v[-1][0]*1e5),round(v[-1][1]*1e5),top([cnum(x[2]) for x in v if x[2] and cnum(x[2])]),top([int(x[3][:4])*12+int(x[3][5:7]) for x in v if x[3]]),['公寓','華廈','大樓'].index(top([x[4] for x in v if x[4] in('公寓','華廈','大樓')]) or '公寓') if any(x[4] in('公寓','華廈','大樓') for x in v) else -1] for d,v in sorted(D.items())} for z,D in G.items()}
    print('門牌',sum(map(len,o.values())),round(put('geo',o)/1e6,1),'MB')
def geo2():geo("縣市<>'臺北市'",'geo2')
def sec():   # 每個地段在地圖上的哪裡（來自原本的「大台北房價地價」程式）
    d=json.load(open(os.path.join(H,'資料','地段位置.json'),encoding='utf8'));print('地段',round(put('sec',dict(S=[[x[2],x[3]] for x in d['S']],C=d['C'],P=d['P']))/1e6,1),'MB')
def pick():
    p=os.path.join(B,'網頁資料','挑屋資料','估價.json')
    if not os.path.exists(p):return
    d=json.load(open(p,encoding='utf8'))
    for r in d['items']:
        if r.get('xy'):r['ll']=ll(*r['xy'])
    f=os.path.join(B,'網頁資料','挑屋資料','上下架.json')
    if os.path.exists(f):   # 最近 7 天的新上架、下架、成交，放在說明頁最下面
        s=json.load(open(f,encoding='utf8'));t=(__import__('datetime').date.today()-__import__('datetime').timedelta(7)).isoformat();d['chg']={'since':s['start'],'log':[x for x in s['log'] if x['d']>=t]}
    d['mrt']={k:ll(*v[:2]) for k,v in json.load(open(os.path.join(H,'資料','捷運站.json'),encoding='utf8')).items()}
    print('挑屋',round(put('pick',d)/1e6,1),'MB')
if __name__=='__main__':geo() if 'geo' in sys.argv else pick() if 'pick' in sys.argv else main()
