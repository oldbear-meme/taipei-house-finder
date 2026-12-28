# 記錄每間房子什麼時候新上架、降價、下架、成交。同一間房子換仲介或重登，不算新上架
# 用法：python -X utf8 上下架.py          和上次比，記下來（更新.py 會自動做）
#       python -X utf8 上下架.py 列出 [7]  列出最近幾天的
# 記錄在 網頁資料/挑屋資料/上下架.json；給人看的表是最外面的 新上架下架紀錄.csv（用 Excel 開）
import csv,datetime,json,os,re,sqlite3,sys,unicodedata
from collections import Counter,defaultdict
H=os.path.dirname(os.path.abspath(__file__));B=os.path.dirname(H);W=os.path.join(B,'網頁資料','挑屋資料');P=os.path.join(W,'上下架.json')
AU=('591法拍','金拍','銀拍','法院拍賣')
def road(s):
    s=unicodedata.normalize('NFKC',s or '');m=re.search(r'區(.*?(?:路|街|大道)(?:[一二三四五六七八九十]+段)?)',s);return m.group(1) if m else ''
cn=lambda s:(lambda t:sum((10*('一二三四五六七八九'.find(a)+1 or 1) if b else 0) for a,b in[(t.split('十')[0],1)]) + ('一二三四五六七八九'.find(t.split('十')[1])+1 if t.split('十')[1] else 0) if '十' in t else '一二三四五六七八九'.find(t)+1)(re.sub('層.*','',s or '')) if s else 0
def main(today=None,L=None):
    today=today or datetime.date.today().isoformat();E=json.load(open(os.path.join(W,'估價.json'),encoding='utf8'))['items'] if L is None else L
    f=os.path.join(W,'列表.json');K=json.load(open(f,encoding='utf8')).get('keep',[]) if L is None and os.path.exists(f) else []
    S=json.load(open(P,encoding='utf8')) if os.path.exists(P) else {'start':today,'last':'','srcs':[],'n':0,'houses':{},'log':[]}
    first=not S['houses'];HS=S['houses'];U={u:h for h,x in HS.items() for u in x['u']};G=defaultdict(list)
    for h,x in HS.items():G[x['z'],road(x['a']),x['F'],x['N']].append(h)
    now=set();srcs={s for r in E for s in[r['src']]+[o[0] for o in r['others']]};newsrc=srcs-set(S['srcs'])
    def log(t,h,**k):
        x=HS[h];S['log'].append(dict(d=today,t=t,h=h,n=x['n'],a=x['a'],T=x['T'],F=x['F'],N=x['N'],ar=x['ar'],p=x['p'],u=x['u'][0],s=x['s'],**k))
    for r in E:
        us=[r['url']]+[o[1] for o in r['others']];h=next((U[u] for u in us if u in U and U[u] not in now),None);au=r['src'] in AU
        if h is None and not au:   # 網址是新的，但房子一樣：換仲介或重登
            h=next((c for c in G.get((r['zone'],road(r['addr']),r['F'],r['N']),()) if c not in now and not HS[c]['au'] and abs(HS[c]['ar']-r['area'])<=.06 and .7<r['price']/HS[c]['p']<1.4 and (not HS[c].get('out') or HS[c]['out']>=(datetime.date.fromisoformat(today)-datetime.timedelta(90)).isoformat())),None)
        v=dict(u=us,n=r['name'],a=r['addr'],z=r['zone'],T=r['T'],F=r['F'],N=r['N'],ar=r['area'],s=r['src'],au=int(au),sale=r.get('sale',''),door=r.get('door',''))
        if h is None:
            if any(u in U and U[u] in now for u in us):continue   # 上次當成一間，這次拆成兩間：不算新
            S['n']+=1;h=str(S['n']);HS[h]=dict(v,p=r['price'],i=today)
            if not first and not {r['src']}|{o[0] for o in r['others']}<=newsrc:log('新上架',h)   # 第一次讀的網站，全部都會是新的，不算
        else:
            x=HS[h];p=x['p'];back=x.pop('out',None);v['u']=list(dict.fromkeys(us+x['u']))[:12];x.update(v,p=r['price'])
            if back:x.pop('sold',None);log('又上架',h)
            elif r['price']<p:log('降價',h,p0=p)
            elif r['price']>p:log('漲價',h,p0=p)
        now.add(h)
    seen={u for r in E for u in[r['url']]+[o[1] for o in r['others']]};KS={tuple(k) for k in K}
    for h,x in HS.items():
        if h in now or x.get('out') or seen&set(x['u']) or (x['s'],x['z']) in KS or x['s'] not in srcs and not x['au']:continue
        x['out']=today;log('開標日過了' if x['au'] and x['sale'] and x['sale']<today else '下架',h)
    # 下架的房子，去官方成交裡找是不是賣掉了
    db=os.path.join(B,'大台北房價地價.sqlite')
    if os.path.exists(db):
        q=sqlite3.connect(f'file:{db}?mode=ro',uri=True).execute
        for h,x in HS.items():
            if x.get('out') and not x.get('sold') and not x['au'] and x['F'] and road(x['a']) and x['out']>=(datetime.date.fromisoformat(today)-datetime.timedelta(240)).isoformat():
                c=[r for r in q("select 交易日期,總價元,樓層,地址 from 房屋成交 where 行政區=? and 地址 like ? and 交易日期>=? and 坪數 between ? and ? and 買賣或預售<>'預售'",(x['z'],'%'+road(x['a'])+'%',x['i'],x['ar']-.06,x['ar']+.06)).fetchall() if cn(r[2])==x['F'] and x['p']*.55<=r[1]/1e4<=x['p']*1.05]
                if len(c)==1:x['sold']=[c[0][0],round(c[0][1]/1e4)];log('已成交',h,sp=round(c[0][1]/1e4),sd=c[0][0])
    S['last']=today;S['srcs']=sorted(set(S['srcs'])|srcs);lim=(datetime.date.fromisoformat(today)-datetime.timedelta(400)).isoformat()
    for h in[h for h,x in HS.items() if x.get('out') and x['out']<lim]:del HS[h]
    if L is not None:return S
    with open(P+'.tmp','w',encoding='utf8') as f:json.dump(S,f,ensure_ascii=False)
    os.replace(P+'.tmp',P);table(S);print('第一次記錄，當作起點' if first else '這次的變動',len(HS),dict(Counter(x['t'] for x in S['log'] if x['d']==today)))
def table(S):
    p=os.path.join(B,'新上架下架紀錄.csv')
    try:
        with open(p,'w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['日期','發生什麼','名稱','地址','種類','樓層','總樓層','坪數','總價（萬）','原本總價（萬）','官方成交價（萬）','官方成交日','哪一家','網址'])
            for x in reversed(S['log']):w.writerow([x['d'],x['t']]+[("'"+v if str(v)[:1] in '=+-@' and v else v) for v in(x['n'],x['a'])]+[x['T'],x['F'],x['N'],x['ar'],x['p'],x.get('p0',''),x.get('sp',''),x.get('sd',''),x['s'],x['u']])
    except PermissionError:print('紀錄表正被 Excel 打開，這次沒有重寫；內容都在 上下架.json，下次會補上')
def show(n):
    S=json.load(open(P,encoding='utf8'));t=(datetime.date.today()-datetime.timedelta(n)).isoformat();L=[x for x in S['log'] if x['d']>=t];print(f'從 {S["start"]} 開始記。最近 {n} 天：',dict(Counter(x['t'] for x in L)))
    for k in('新上架','又上架','降價','漲價','下架','已成交','開標日過了'):
        for x in L:
            if x['t']==k:print(k,x['d'],x['a'],f"{x['F'] or '?'}樓/{x['N'] or '?'}",x['T'],f"{x['ar']}坪",f"{x['p']:g}萬"+(f"（原本 {x['p0']:g}）" if 'p0' in x else '')+(f"（{x['sd']} 成交 {x['sp']} 萬）" if 'sp' in x else ''),x['n'],x['u'],sep='｜')
if __name__=='__main__':show(int(sys.argv[2]) if len(sys.argv)>2 else 7) if sys.argv[1:2]==['列出'] else main()
