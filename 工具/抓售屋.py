# 讀取信義、永慶、住商、591 的公開列表頁，存成 挑屋資料/列表.json
import re,json,html,time,sys,os,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
HERE=os.path.dirname(os.path.abspath(__file__));OUT=os.path.join(HERE,'..','網頁資料','挑屋資料');os.makedirs(OUT,exist_ok=True)
AREA={'100':'中正區','106':'大安區','110':'信義區','116':'文山區','112':'北投區','234':'永和區','220':'板橋區'};NT={'234','220'};cy=lambda z:'新北市' if z in NT else '台北市';PAUSE=0.6
ERR={}   # 讀不到的原因
def get(u):
    u=urllib.parse.quote(u,safe=':/?=&%')
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as r:return r.read().decode('utf8','replace')
        except Exception as e:
            if k==2:print('讀不到',u,e);ERR[u]=getattr(e,'code',0);return ''
            time.sleep(3)
num=lambda s:float(re.sub(r'[^\d.]','',s) or 0)
def text(h):
    h=re.sub(r'<(script|style).*?</\1>','',h,flags=re.S);h=html.unescape(re.sub(r'<[^>]+>','|',h));return re.sub(r'(\| ?)+','|',re.sub(r'[\s\u200b]+',' ',h))
def sinyi(z):
    R=[];n=1;tot=1
    while n<=tot:
        h=get(f'https://www.sinyi.com.tw/buy/list/{'NewTaipei' if z in NT else 'Taipei'}-city/{z}-zip/default-desc/{n}');m=re.search(r'__NEXT_DATA__"[^>]*>(.*?)</script>',h,re.S)
        if not m:break
        b=json.loads(m.group(1))['props']['initialReduxState']['buyReducer'];L=b['list'] or []
        if n==1:tot=min(120,-(-b['totalCnt']//max(1,len(L))))
        T={'A':'公寓','L':'大樓','M':'華廈','C':'套房','B':'透天','E':'店面','F':'辦公'}
        for x in L:
            if not x.get('houseNo'):continue
            R.append(dict(src='信義房屋',id=x['houseNo'],url='https://www.sinyi.com.tw/buy/house/'+x['houseNo'],name=x['name'],addr=x['address'],zone=AREA[z],types=[T.get(t,'其他') for t in x['houselandtype'] or []],price=x['totalPrice'],price0=x['priceFirst'],area=x['areaBuilding'],land=x['areaLand'],used=x['pingUsed'],age=num(x['age'] or ''),floor=x['floor'],floors=x['totalfloor'],layout=x['totalLayout'] or x['layout'],park=bool(x['isParking']),lat=x['latitude'],lng=x['longitude'],comm=x['commName']))
        n+=1;time.sleep(PAUSE)
    return R
def yung(z):
    R=[];n=1;tot=1
    while n<=tot:
        h=get(f'https://buy.yungching.com.tw/list/{cy(z)}-{AREA[z]}_c?pg={n}')
        if n==1:
            m=re.search(r'\|全部\|\(([\d,]+)\)',text(h));tot=min(60,-(-int(num(m.group(1)))//30)) if m else 1
        for c in re.split(r'(?=<li[^>]*class="search-result-list-item")',h)[1:]:
            i=re.search(r'house/(\d+)',c)
            if not i:continue
            g=lambda k:(lambda m:html.unescape(re.sub(r'<[^>]+>','',m.group(1))).strip() if m else '')(re.search(rf'class="{k}"[^>]*>(.*?)</(?:span|div)>',c,re.S))
            t=text(c);f=re.search(r'\|\s*([^|]*?)/(\d+)樓',t);a=re.search(r'\|([\d.]+)年\|',t);o=g('origin-price')
            R.append(dict(src='永慶房屋',id=i.group(1),url='https://buy.yungching.com.tw/house/'+i.group(1),name=g('caseName'),addr=g('address'),zone=AREA[z],types=[g('caseType').replace('住宅大樓','大樓')],price=num(g('price')),price0=num(o) or num(g('price')),area=num(g('regArea')),land=None,used=num(g('mainArea')),age=num(a.group(1)) if a else None,floor=f.group(1).strip() if f else '',floors=f.group(2) if f else '',layout=g('room'),park='車位' in t.split('坪')[-1] or '車位' in t,lat=None,lng=None,comm=''))
        n+=1;time.sleep(PAUSE)
    K={}   # 每頁都有一張編號固定、內容一直換的假卡片，連結會開到別間，整個不要
    for r in R:K.setdefault(r['id'],set()).add((r['addr'],r['price'],r['area']))
    return [r for r in R if len(K[r['id']])==1]
def hb(z):
    R=[];n=1;tot=1
    while n<=tot:
        h=get(f'https://www.hbhousing.com.tw/buyhouse/{cy(z)}/{z}'+(f'/{n}-page' if n>1 else ''));t=text(h)
        S=re.split(r'(?=<section class="@container")',h)[1:]
        if n==1:
            m=re.search(r'共找到 ?\|([\d,]+)',t);tot=min(160,-(-int(num(m.group(1)))//max(1,len(S)))) if m else 1
        for c in S:
            q=text(c);i=re.search(r'物件編號 (\w+)',q)
            if not i:continue
            ad=re.search(r'\|((?:台北市|新北市)[^|]+?)\s*\|看地圖',q);f=re.search(r'\|([^|]*?)樓/(\d+)樓',q);a=re.search(r'\|([\d.]+)年',q);b=re.search(r'建坪 ?\|([\d.]+)坪',q);pr=re.findall(r'\|([\d,]+)(?:\|萬|萬)',q);ty=re.search(r'看地圖 ?\|([^|]+?) ?\|([^|]+?) ?\|',q);nm=re.search(r'\|([^|]+)\|物件編號 '+i.group(1),q)
            if not pr:continue
            R.append(dict(src='住商不動產',id=i.group(1),url='https://www.hbhousing.com.tw/detail?sn='+i.group(1),name=nm.group(1) if nm else '',addr=ad.group(1) if ad else '',zone=AREA[z],types=[ty.group(1)] if ty else [],price=num(pr[-1]),price0=num(pr[0]),area=num(b.group(1)) if b else 0,land=None,used=None,age=num(a.group(1)) if a else None,floor=f.group(1) if f else '',floors=f.group(2) if f else '',layout=ty.group(2) if ty else '',park='車位' in (ty.group(2) if ty else ''),lat=None,lng=None,comm=''))
        n+=1;time.sleep(PAUSE)
    return R
if __name__=='__main__':
    def all_(f):
        o=[]
        for z in AREA:
            try:r=f(z)
            except Exception as e:print(f.__name__,z,'出錯',repr(e));r=[]
            print(f.__name__,AREA[z],len(r),flush=True);o+=r
        return o
    with ThreadPoolExecutor(3) as P:X=[x for r in P.map(all_,[sinyi,yung,hb]) for x in r]
    X=list({(x['src'],x['id']):x for x in X}.values())
    from 抓更多 import lists,fill   # 其他售屋網
    X2,F=lists();X+=fill(X2,X)
    # 這次某家某區讀不到、或突然少很多，就先留上次的，不要誤認成下架
    f=os.path.join(OUT,'列表.json');old=json.load(open(f,encoding='utf8'))['items'] if os.path.exists(f) else [];n0={};n1={}
    for n,L in((n0,old),(n1,X)):
        for x in L:n[x['src'],x['zone']]=n.get((x['src'],x['zone']),0)+1
    keep={k for k,v in n0.items() if v>=8 and n1.get(k,0)<v*.7};has={(x['src'],x['id']) for x in X}
    if keep:print('這次讀不完整，先留上次的：',sorted(keep));X+=[x for x in old if (x['src'],x['zone']) in keep and (x['src'],x['id']) not in has]
    X=[dict(x,name=re.sub(r'(?<!\d)0\d{1,3}[-\s]?\d{3,4}[-\s]?\d{3,4}(?!\d)|[\w.]+@[\w.]+\.[a-zA-Z]+','',x['name'])) for x in X]   # 標題裡的電話、信箱不留
    json.dump({'date':time.strftime('%Y-%m-%d'),'keep':sorted(keep),'items':X},open(os.path.join(OUT,'列表.json'),'w',encoding='utf8'),ensure_ascii=False)
    print('共',len(X))
