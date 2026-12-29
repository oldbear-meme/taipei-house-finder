# 更多售屋網：台灣房屋、東森、21世紀、中信、好房網（有巢氏、台慶、永慶加盟店、在地仲介）、5168（住商、各家在地仲介）
# 先讀列表。列表沒寫類型或樓層的，再讀一次詳細頁，記在 資料/更多細節.json，下次不用再讀
# 不讀的：591 的仲介清單（網站不給程式看）、樂屋網（擋程式）、好房屋（寫明不要程式讀）
import json,os,re,sys,time,html,random,threading,urllib.request,urllib.parse,http.cookiejar
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__));P=os.path.join(H,'資料','更多細節.json')
from 抓售屋 import AREA,NT,cy,num,text
from 事故 import kinds
UA={'User-Agent':'Mozilla/5.0'};PAUSE=.5
def get(u,op=None,data=None,hd={}):
    u=urllib.parse.quote(u,safe=':/?=&%,-')
    for k in range(6):
        try:
            with (op.open if op else urllib.request.urlopen)(urllib.request.Request(u,data=data,headers={**UA,**hd}),timeout=40) as r:return r.read().decode('utf8','replace')
        except urllib.error.HTTPError as e:
            if e.code in(404,410):return 'GONE'
            if e.code in(403,429):print('網站說不要再讀',u,e.code);raise
        except Exception as e:err=e
        time.sleep(2*(k+1)+random.random())
    print('讀不到',u);return ''
T_=lambda s:next((t for k,t in(('透天','透天'),('別墅','透天'),('公寓','公寓'),('華廈','華廈'),('大樓','大樓'),('套房','套房')) if k in s),s)
def row(src,i,u,name,addr,z,ty,pr,p0,ar,age,fl,n,lay,park,used=None,land=None,lat=None,lng=None,comm=''):
    return dict(src=src,id=str(i),url=u,name=name.strip(),addr=addr,zone=z,types=[ty] if ty else [],price=pr,price0=p0 or pr,area=round(ar,2),land=land,used=used,age=age,floor=fl,floors=n,layout=lay,park=park,lat=lat,lng=lng,comm=comm)
class Bad(Exception):pass
def housefun(z):
    R=[];n=tot=1
    while n<=tot:
        h=get(f'https://buy.housefun.com.tw/region/{cy(z)}-{AREA[z]}_c/?pg={n}');S=h.split('<section class="m-list-obj">')[1:]
        if n>1 and not S:time.sleep(5);S=get(f'https://buy.housefun.com.tw/region/{cy(z)}-{AREA[z]}_c/?pg={n}').split('<section class="m-list-obj">')[1:]   # 偶爾會給空的頁，再試一次
        if n==1:
            m=re.search(r'全部 ?\|\(([\d,]+)',text(h))
            if not m:raise Bad(z)
            tot=min(80,-(-int(num(m.group(1)))//max(1,len(S))))
        elif not S:raise Bad(f'{z} 第{n}頁')
        for c in S:
            c=c.split('</section>')[0];i=re.search(r'/buy/house/(\d+)',c);ad=re.search(r'class="address">([^<]*)',c);pr=re.findall(r'class="number">([\d,]+)</em><em class="postfix">萬',c);a=re.search(r'class="ping-number">\s*<em class="number">([\d.,]+)',c)
            if not(i and ad and pr and a):continue
            f=re.search(r'class="floor">\s*([^<]*?)/(\d+)',c);g=lambda p:(lambda m:html.unescape(m.group(1)).strip() if m else '')(re.search(p,c,re.S));la=re.search(r'data-latitude="([\d.]+)" data-longitude="([\d.]+)',c)
            R.append(row('好房網',i.group(1),'https://buy.housefun.com.tw/buy/house/'+i.group(1),g(r'class="casename">\s*<a[^>]*>(.*?)</a>'),html.unescape(ad.group(1)).strip(),AREA[z],'',num(pr[-1]),num(pr[0]),num(a.group(1)),None,f.group(1).strip() if f else '',f.group(2) if f else '',g(r'class="pattern">([^<]*)'),'含車位' in c,lat=float(la.group(1)) if la else None,lng=float(la.group(2)) if la else None))
        n+=1;time.sleep(PAUSE)
    return R
def hp(z):
    R=[];n=tot=1
    while n<=tot:
        h=get(f'https://buy.houseprice.tw/list/{cy(z)}_city/{AREA[z]}_zip/'+(f'?p={n}' if n>1 else ''));S=re.split(r'(?=<a [^>]*href="https://buy\.houseprice\.tw/house/[^"]+"\s+class="h-full w-full")',h)[1:]
        if n==1:
            m=re.search(r'共有 ?\| ?([\d,]+)',text(h))
            if not m:raise Bad(z)
            tot=min(100,-(-int(num(m.group(1)))//20))
        elif not S:
            if n>=tot-1:break
            raise Bad(f'{z} 第{n}頁')
        for c in S:
            i=re.search(r'houseprice\.tw/house/([\d_]+)',c).group(1);nm=re.search(r'\btitle="([^"]*)"',c);t=text(c);a=re.search(r'建物 ([\d.]+)坪',t);pr=re.search(r'\|([\d,]+) ?\| ?萬',t);ad=re.search(r'\|((?:..|...)區[^|]*?) ?\|([^|]*?) ?\|',t[t.find('樓'):] if '樓' in t else t)
            if not(a and pr):continue
            o=re.search(r'\|([\d,]+) 萬\| ?降',t);f=re.search(r'\|([^|/]*)/(\d+)樓',t);y=re.search(r'\|([\d.]+)年',t);u=re.search(r'主建物 ([\d.]+)坪',t);l=re.search(r'\|([^|]*房\(室\)[^|]*)\|',t);cm=(ad.group(2).strip() if ad else '').replace('--','')
            R.append(row('5168',i,f'https://buy.houseprice.tw/house/{i}/',html.unescape(nm.group(1)) if nm else '',cy(z)+(ad.group(1).strip() if ad else AREA[z]),AREA[z],'',num(pr.group(1)),num(o.group(1)) if o else 0,num(a.group(1)),num(y.group(1)) if y else None,f.group(1).strip() if f else '',f.group(2) if f else '',l.group(1).strip() if l else '','含車位' in t,used=num(u.group(1)) if u else None,comm=cm))
        n+=1;time.sleep(PAUSE)
    return R
def c21(z):
    R=[];n=tot=1;ct='new-taipei-city' if z in NT else 'taipei-city'
    while n<=tot:
        h=get(f'https://www.century21.com.tw/buy/{ct}/{z}/residence'+(f'?page={n}' if n>1 else ''));S=re.split(r'<div class="item">\s*<div class="list_info">',h)[1:]
        if n==1:tot=min(40,max([int(x) for x in re.findall(r'\?page=(\d+)',h)] or [1]))
        if not S:raise Bad(f'{z} 第{n}頁')
        for c in S:
            t=text(c);i=re.search(r'/buypage/(\d+)',c);b=re.search(r'\|((?:台北市|新北市)[^|]*?) ?\|(.*)',t)
            if not i or not b or AREA[z] not in b.group(1):continue
            t2=b.group(2);nm=re.search(r'\btitle="([^"]*)"',c);a=re.search(r'\|([\d.]+)坪',t2);f=re.search(r'\|([^|/]*?) ?樓 ?/ ?(\d+) ?樓',t2);f1=re.search(r'\|([^|/]*?) ?樓\|',t2);y=re.search(r'\|([\d.]+) ?年',t2);pr=re.search(r'class="price">\s*([\d,]+)',c[c.find('price_con'):]);o=re.search(r'class="order-price">\s*([\d,]+)',c);l=re.search(r'\|([^|]*房\(室\)[^|]*|[^|]*\d衛)\|',t2)
            if not(a and pr):continue
            R.append(row('21世紀不動產',i.group(1),'https://www.century21.com.tw/buypage/'+i.group(1),html.unescape(nm.group(1)) if nm else '',b.group(1).strip(),AREA[z],T_(t2.split('|')[0].split('[')[0].strip()) if '[套房]' not in t2[:20] else '套房',num(pr.group(1)),num(o.group(1)) if o else 0,num(a.group(1)),num(y.group(1)) if y else None,(f or f1).group(1) if f or f1 else '',f.group(2) if f else '',l.group(1) if l else '','含車位' in t2))
        n+=1;time.sleep(PAUSE)
    return R
def etwarm():
    R=[];op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));B='https://www.etwarm.com.tw/'
    for ct in('台北市','新北市'):
        tk=re.search(r'csrf-token" content="([^"]+)',get(B+'houses?searchKind=buy',op)).group(1);n=tot=1;Z=[AREA[z] for z in AREA if cy(z)==ct]
        while n<=tot:
            j=json.loads(get(B+'houses/buy-list-json',op,json.dumps({'area':ct+'-'+Z[0],'sort':'DEFAULT','page':n}).encode(),{'Content-Type':'application/json','X-CSRF-TOKEN':tk,'X-Requested-With':'XMLHttpRequest'}));tot=min(400,j['last_page'])
            for x in j['data']:
                if x['縣市']!=ct or x['鄉鎮市區'] not in Z or x.get('isLand'):continue
                R.append(row('東森房屋',x['編號'],B+'houses/buy/'+x['編號'],x['案名'],x['地址'],x['鄉鎮市區'],T_(x['物件類別']),num(x['刊登售價_顯示']),num(x['價變前金額'] or ''),float(x['總坪數'] or 0),num(x['屋齡'] or '') or None,'','',''.join(x['格局'] or []),bool(x['車位']),land=float(x['土地坪數'] or 0) or None))
            n+=1;time.sleep(PAUSE)
    return R
def twhg():
    R=[];n=tot=1
    while n<=tot:   # 這個網站的分區選不動，整個臺北市讀完再挑區；新北市沒有找到可用的網址
        h=get(f'https://www.twhg.com.tw/buy/list/taipei-city/recomended-desc?page={n}')
        if n==1:tot=min(200,max([int(x) for x in re.findall(r'page=(\d+)',h)] or [1]))
        k=h.rfind('所有區域');S=re.split(r'(?=<a href="/buy/[A-Z0-9]+")',h[k:])[1:]
        if not S and n<tot:raise Bad(f'第{n}頁')
        for c in S:
            i=re.search(r'/buy/([A-Z0-9]+)"',c).group(1);t=text(c);ad=re.search(r'\|(台北市[^|]*)\|',t);a=re.search(r'建坪 ([\d.]+) 坪',t);pr=re.findall(r'\|([\d,]+)萬',t);y=re.search(r'\|([\d.]+)年',t);nm=re.search(r'<h2[^>]*>(.*?)</h2>',c,re.S);l=re.search(r'\|(\d+房[^|]*)\|',t)
            if not(ad and a and pr):continue
            z=re.search('市(..區)',ad.group(1))
            if z and z.group(1) in AREA.values():R.append(row('台灣房屋',i,'https://www.twhg.com.tw/buy/'+i,html.unescape(nm.group(1)) if nm else '',ad.group(1).strip(),z.group(1),'',num(pr[-1]),num(pr[0]),num(a.group(1)),num(y.group(1)) if y else None,'','',l.group(1).strip() if l else '',False))
        n+=1;time.sleep(PAUSE)
    return R
def ct(z):
    R=[];n=tot=1
    while n<=tot:
        t=get('https://buy.cthouse.com.tw/api/house_list.ashx',None,json.dumps({'arg':f'{cy(z)}-city/{AREA[z]}-town','page':n}).encode(),{'Content-Type':'application/json'})
        j=json.loads(t) if t.startswith('{') else {}
        if j.get('RS')!='OK':raise Bad(f'{z} 第{n}頁')
        tot=min(100,j['totalpage'])
        for x in j['houses']:
            if x['house_type_attr']==3 or x['house_type_class']==0:continue   # 土地、只賣車位
            nm=x['case_name'];f=x['position_from'] or '';t=x['position_to'] or '';N=x['storey_above_ground'] or '';n_=int(num(N));k=x['house_type_class'];lay=x.get('r_type') or ''
            shop=x['house_type_usage']==2 or k>4;ty='透天' if k==4 or '透天' in nm else '套房' if k==3 else '大樓' if n_>10 else '華廈' if n_>5 or k==2 else '公寓'   # k：1公寓 2華廈大樓 3套房 4透天 5以上店面辦公
            c=next((o[1] for o in x.get('object_tag') or [] if o[0]=='1'),'')
            o=row('中信房屋',x['id'],'https://buy.cthouse.com.tw'+x['url'],nm+('（店面或辦公）' if shop else ''),x['address'].replace('臺北市','台北市'),AREA[z],ty,num(x['sell_price']),num(x['origin_trust_fee'] or ''),num(str(x['house_area'] or 0)),num(str(x['age'] or '')) or None,f if f==t or not t else f+'-'+t,N,lay,bool(x['parking_lot_belong'] or x['parking_lot_multi']),used=num(str(x['main_build'] or '')) or None,land=num(str(x['land_area'] or '')) or None,lat=x['latitude'] or None,lng=x['longitude'] or None,comm=c)
            R.append(o)
        n+=1;time.sleep(PAUSE)
    return R
# 詳細頁 --------------------------------------------------
def det(x):
    h=get(x['url'])
    if h=='GONE':return {'gone':1}
    if not h:return None
    t=re.sub(r' ?\| ?','|',text(h));g=lambda p:(lambda m:m.group(1).strip() if m else '')(re.search(p,t));s=x['src']
    if s=='5168':
        if '|型態|' not in t:return None
        r=dict(T=g(r'\|型態\|([^|]+)'),land=num(g(r'\|土地\|([\d.]+) ?坪')),lay=g(r'\|格局\|([^|]+)'),car=g(r'\|車位\|類型\|([^|]+)'))
    elif s=='好房網':
        b=t.find('|基本資訊|')
        if b<0:return None
        q=t[b+5:b+400].split('|房屋格局|')[0];w=[k for k in q.split('|') if k in('公寓','華廈','電梯大樓','大樓','住宅大樓','套房','透天厝','透天','別墅','店面','辦公','辦公室','住辦','廠房','土地','車位','其他','倉庫','廠辦')];y=re.search(r'\|([\d.]+)年',q);r=dict(T=w[0] if w else '',comm='' if q.split('|')[1] in w else q.split('|')[1],age=num(y.group(1)) if y else 0,land=num(g(r'土地坪數：([\d.]+)')),used=num(g(r'主建物：([\d.]+)')),mat=g(r'\|([^|]*(?:造|RC\)|SRC|磚|鋼骨)[^|]{0,8})\|(?=朝向|房屋格局)'))
    elif s=='台灣房屋':
        if '|詳細資料|' not in t:return None
        r=dict(T=g(r'詳細資料\|類型\|([^|]+)'),fl=g(r'\|樓層\|([^|]+)/\d+樓'),n=g(r'\|樓層\|[^|]+/(\d+)樓'),land=num(g(r'土地坪數\|([\d.]+)')),used=num(g(r'\*主建物\|([\d.]+)')),mat=','.join(k for k in re.split('[,，、]',g(r'\|建材\|([^|]+)')) if re.search('造|混凝土|鋼|RC',k)),car='' if '無車位' in g(r'\|車位\|([^|]+)') else g(r'\|車位\|([^|]+)').strip('-'),comm=g(r'\|社區\|([^|]+)').strip('-'),use=g(r'\|用途\|([^|]+)'))
    else:
        if '|樓層|' not in t:return None
        r=dict(T=g(r'\|類型\|([^|/]+)'),fl=g(r'\|樓層\|([^|/]+?)F? ?/'),n=g(r'\|樓層\|[^|/]+/ ?(\d+)F'),use=g(r'\|類型\|[^|/]+/ ?([^|]+)'))
    r={k:v for k,v in r.items() if v}
    if re.search('店面|辦公|廠|土地|車位',t[:120]) and not re.search('公寓|大樓|華廈|套房|透天|別墅|住宅',r.get('T','')):r['T']=r.get('T') or '其他'
    if '地上權' in t[:9000]:r['sf']=1
    if kinds(t[:9000]):r['acc']=kinds(t[:9000])   # 事故屋
    return r
def key(s):   # 區＋路段
    s=s.replace('臺','台');m=re.search(r'區(.*?(?:路|街|大道)(?:[一二三四五六七八九十]+段)?)',s);return (m.group(1) if m else '')
def fill(X,known):
    C=json.load(open(P,encoding='utf8')) if os.path.exists(P) else {}
    G={}
    for k in known:
        if k['types'] and k['area']:G.setdefault((k['zone'],key(k['addr']),re.sub(r'\D.*','',str(k['floor'])),str(k['floors'])),[]).append(k)
    need=[]
    for x in X:
        if x['url'] in C or not x['area'] or not x['price']:continue
        if x['src'] in('台灣房屋','東森房屋'):need.append(x)   # 沒寫樓層，一定要讀
        elif not x['types']:   # 別家已經有同一間就用別家的，少讀一頁
            m=[k for k in G.get((x['zone'],key(x['addr']),re.sub(r'\D.*','',x['floor']),x['floors']),()) if abs(k['area']-x['area'])<=.06 and x['floor']]
            if m:x['types']=[m[0]['types'][0]];x['age']=x['age'] or m[0]['age'];x['same']=1
            elif not(x['src']=='5168' and not x['layout'] and x['area']<9):need.append(x)
    from collections import Counter
    print('要讀詳細頁',Counter(x['src'] for x in need),flush=True);lk=threading.Lock();t0=time.time();stop=set()
    def save():
        with lk:
            with open(P+'.tmp','w',encoding='utf8') as f:json.dump(dict(C),f,ensure_ascii=False)
            os.replace(P+'.tmp',P)
    def run(L):
        for i,x in enumerate(L):
            if x['src'] in stop or time.time()-t0>LIM:return
            try:d=det(x)
            except urllib.error.HTTPError:stop.add(x['src']);return
            except Exception as e:print('看不懂',x['url'],repr(e));d=None
            if d is not None:C[x['url']]=d
            if i%100==99:save();print(x['src'],i+1,len(L),flush=True)
            time.sleep(3 if x['src'] in SLOW else PAUSE)
    J=[]
    for s in dict.fromkeys(x['src'] for x in need):
        L=[x for x in need if x['src']==s];J+=[L[:100]] if s in SLOW else [L[0::2],L[1::2]]   # 每個網站最多同時讀 2 頁
    with ThreadPoolExecutor(8) as p:list(p.map(run,J))
    save();out=[];miss=0
    for x in X:
        d=C.get(x['url'])
        if d and d.get('gone'):continue
        if d:
            if d.get('T'):x['types']=[T_(d['T'])]
            if d.get('fl'):x['floor']=d['fl'];x['floors']=d.get('n','')
            for a,b in(('age','age'),('land','land'),('used','used'),('comm','comm'),('layout','lay')):
                if d.get(b) and not x.get(a):x[a]=d[b]
            x['park']=x['park'] or bool(d.get('car'));x['mat']=d.get('mat','');x['own']='地上權' if d.get('sf') else '';x['acc']=d.get('acc',[])
            if re.search('辦公|店面|商業',d.get('use','')) and '住' not in d.get('use',''):x['name']+='（店面或辦公）'
        if not x['types'] and x['src'] in SLOW:   # 沒讀到詳細頁：用樓層推測種類，網頁會寫明是猜的
            n=int(num(str(x['floors'])));nm=x['name'];f=str(x['floor'])
            if n and re.search('房',x['layout']) and not re.search('店面|店辦|辦公|商辦|住辦|廠|車位|土地|農地|倉',nm):
                x['types']=['透天' if re.search('透天|別墅',nm) or n<=5 and re.search(r'^1\s*[~～\-]\s*[2-5]$',f) else '套房' if re.search('套房',nm) and x['area']<20 and n>5 else '大樓' if n>10 else '華廈' if n>5 or re.search('電梯',nm) else '公寓']
                if n<=5 or re.match('1房',x['layout']) and x['area']<20:x['tg']=1   # 官方就是用樓層分：11 樓以上是大樓、6 到 10 樓是華廈。只有 5 樓以下（可能有電梯）和小套房才算猜
        if not x['types'] or x['src'] in('台灣房屋','東森房屋') and not x['floor'] and x['types'][0]!='透天':miss+=1;continue
        x.pop('same',None);out.append(x)
    print('補好',len(out),'資料不夠先不放',miss,flush=True);return out
SLOW=('好房網','5168')   # 這兩站讀太多會說不要再讀（403），所以每次最多 100 頁、慢慢讀；一說不要就停
LIM=float(os.environ.get('LIM','5400'))
def lists():
    F=[]
    def z_(f):
        o=[]
        for z in AREA:
            try:r=f(z)
            except Exception as e:print(f.__name__,z,'出錯',repr(e));F.append((f.__name__,AREA[z]));continue
            print(f.__name__,AREA[z],len(r),flush=True);o+=r
        return o
    def w_(f):
        try:r=f();print(f.__name__,len(r),flush=True);return r
        except Exception as e:print(f.__name__,'出錯',repr(e));F.append((f.__name__,''));return []
    with ThreadPoolExecutor(6) as p:
        J=[p.submit(z_,f) for f in(housefun,hp,c21,ct)]+[p.submit(w_,f) for f in(etwarm,twhg)];X=[x for j in J for x in j.result()]
    return list({(x['src'],x['id']):x for x in X}.values()),F
if __name__=='__main__':
    X,F=lists();json.dump([X,F],open(sys.argv[1],'w',encoding='utf8'),ensure_ascii=False);print(len(X),'沒讀到',F)
