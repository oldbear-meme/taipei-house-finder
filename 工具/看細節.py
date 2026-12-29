# 打開排名前面的房子的詳細頁，記下土地坪數、分區、車位、路寬、用途，存成 挑屋資料/細節.json
import json,os,re,time,sys,importlib
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__));O=os.path.join(H,'..','網頁資料','挑屋資料');sys.path.insert(0,H);z=importlib.import_module('抓售屋');from 事故 import kinds;roof=importlib.import_module('估價').roof
def one(u):
    h=z.get(u)
    if not h and z.ERR.get(u) not in(404,410):raise OSError('網站忙，下次再讀')   # 不是真的下架
    if not h:return dict(gone=1)
    t=re.sub(r'\|\s*','|',z.text(h));g=lambda p:(lambda m:m.group(1) if m else None)(re.search(p,t));n=lambda s:float(s.replace(',','')) if s else None;r={}
    if 'sinyi' in u:
        if '物件概況' not in t:return dict(gone=1)
        r=dict(price=n(g(r'\|([\d,]+)\|萬\|1\|/')),land=n(g(r'\|地坪\|([\d.]+)\|坪')),parea=n(g(r'防空避難室兼停車場\|([\d.]+)\|坪') or g(r'\|車位[^|]{0,6}\|([\d.]+)\|坪')),pprice=n(g(r'車位總價：([\d,]+)萬')),own=g(r'本物件屬\|([^|]+)'),use=g(r'謄本用途\|([^|]+)'),zone=g(r'使用分區\|([^|]+)'),face=g(r'建物朝向\|([^|]+)'));a,b='|物件特色|','|物件標籤|'
    elif 'yungching' in u:
        r=dict(price=n(g(r'\|([\d,]+)\|萬\|單價')),land=n(g(r'土地坪數\|([\d.]+)坪')),parea=n(g(r'含車位([\d.]+)坪')),pprice=n(g(r'含車位價([\d,]+)萬')),use=g(r'謄本用途\|([^|]+)'),zone=g(r'土地使用分區\|([^|]+)'));a,b='|特色說明|','|基本資訊|'
    else:
        r=dict(price=n(g(r'\|([\d,]+)\|萬\|(?:台北市|新北市)')),land=n(g(r'土地坪數\|([\d.]+)坪')),parea=n(g(r'內含車位([\d.]+)坪') or g(r'車位坪數\|([\d.]+)坪')),mrt=g(r'近捷運\|([^|]+)\|[\d,]+\|公尺'),mrtd=n(g(r'近捷運\|[^|]+\|([\d,]+)\|公尺')),park=g(r'近公園\|([^|]+)\|[\d,]+\|公尺'),parkd=n(g(r'近公園\|[^|]+\|([\d,]+)\|公尺')),use=g(r'法定用途\|([^|]+)'),road=n(g(r'面臨路寬\|約?([\d.]+)米')));a,b='(註)','|點選下列標籤'
    f=t[t.find(a):t.find(b)] if a in t and b in t else ''
    if not r.get('road'):r['road']=n((re.search(r'(?:巷寬|路寬|臨路)約?\s*([\d.]+)\s*(?:米|公尺|M)',f) or [0,None])[1])
    r['warn']=sorted(set(re.findall(r'地上權|使用權|租賃權|租地|承租土地|國有土地|國有地|持分出售|(?<!非)(?<!無)(?<!不是)凶宅|海砂|輻射屋(?!檢)|不可設籍|不能設籍|一般事務所|旅館用|無電梯|權利變換|違建',f)))
    # 坪數拆開看：主建物、附屬、公設、騎樓、地下室（地下室或車位混進主建物，每坪會假便宜）
    if 'sinyi' in u:
        k=t.find('|詳情|建坪');w={}
        for a_,b_ in re.findall(r'\|([^|\d]{2,20})\|([\d.]+)(?=\|坪)',t[k:k+900]):w.setdefault(a_,float(b_))
        lay=lambda p:sum(v for x,v in w.items() if re.search(p,x));oth=w.get('其他',0)
        r.update(main=w.get('主建物'),aux=round((w.get('陽台') or 0)+sum(v for x,v in w.items() if x in('平台','花台','露台','雨遮')),2),com=w.get('共有部份',0),ter=round(w.get('露台',0)+w.get('平台',0),2),arc=lay('騎樓'),base=round(lay('地下')+w.get('防空避難室',0),2),odd=w.get('見注意事項',0))
    elif 'yungching' in u:
        m_=g(r'・主建物\|([^|]+)') or '';q_=lambda p,x:sum(float(v) for v in re.findall(p+r'[^\d、,()]{0,6}([\d.]+)坪',x));ax=g(r'・附屬建物小計\|[^|]*\|(\([^|]*\))') or ''
        r.update(main=n(g(r'・主建物\|([\d.]+)坪')),aux=n(g(r'・附屬建物小計\|([\d.]+)坪')) or 0,com=n(g(r'・共同使用小計\|([\d.]+)坪')) or 0,arc=q_('騎樓',m_+ax),base=round(q_('(?:地下|防空)',m_+ax),2))
    else:r.update(main=n(g(r'\|主建物\|([\d.]+)坪')),aux=n(g(r'\|附屬建物\|([\d.]+)坪')) or 0,com=n(g(r'\|公共設施\|([\d.]+)坪')) or 0)
    if '內含車位' in t and r.get('com') and r.get('parea'):r['com']=round(max(0,r['com']-r['parea']),2)
    ti=(re.search(r'<title>([^<]*)',h) or [0,''])[1]
    r['btxt']=int(bool(re.search(r'(?:地下室|地下層|地下一層|地下1樓|B1|樓下加地下|送地下)(?!.{0,8}(?:停車|車位|機械|平面|儲藏|垃圾|管理|機車))',ti+'|'+f)))
    v_=roof(ti+'|'+f);r['roof']=-1 if v_ is None else v_   # 頂樓加蓋：1 有　0 說沒有　-1 沒寫
    r['acc']=kinds(f)   # 事故屋
    if '租賃權' in (r.get('own') or ''):r['warn']=sorted({*r['warn'],'租賃權'})
    r['elev']=int('有電梯' in t or '電梯' in f)
    return {k:v for k,v in r.items() if v not in(None,[],'--') and not(k in('arc','base','odd','btxt') and not v)}
def main(n=650):
    P=os.path.join(O,'細節.json');C=json.load(open(P,encoding='utf8')) if os.path.exists(P) else {}
    today=time.strftime('%Y-%m-%d');I=json.load(open(os.path.join(O,'估價.json'),encoding='utf8'))['items']
    hard=re.compile('地上權|一部分|店面|地下室|車位|還沒蓋|旅館|工業|分區特別|不只一層|沒寫樓層')
    pick=[r for r in I if r['tier']<3 and 'off' in r and max(r['off'],r.get('off1',-1))>-.12 and not r.get('auc') and not r['src'].startswith('591') and not any(hard.search(f) for f in r['flags'])]
    far_=[r for r in I if r['tier']==3 and r.get('off',-1)>=.05 and not r.get('auc') and not r['src'].startswith('591') and not any(hard.search(f) for f in r['flags'])]   # 別區但看起來便宜的，也要查陷阱
    odd=[r for r in I if r['tier']<3 and r.get('off1',-1)-r.get('off',0)>.15 and 'parts' not in r and not r.get('auc') and not any(hard.search(f) for f in r['flags'])]   # 兩種比價差很多：多半是室內坪數怪怪的，一定要讀細項
    pick.sort(key=lambda r:(r['walk'],r['price']>6000,-r['score']));U=list(dict.fromkeys(u for r in pick[:n]+far_+odd for u in [r['url']]+[o[1] for o in r['others'][:4]]))   # 同一間的其他廣告也看，常有一家沒說的事
    U=[u for u in U if C.get(u,{}).get('v')!=4 or 'sinyi' in u and C[u].get('aux',0)>6 and 'ter' not in C[u] or C[u].get('day','')<time.strftime('%Y-%m-%d',time.localtime(time.time()-9*86400))]
    U+=[u for r in I if r.get('top') and not r.get('auc') and not any(hard.search(f) for f in r['flags']) for u in [r['url']]+[o[1] for o in r['others'][:4]] if u not in U and 'roof' not in C.get(u,{})]   # 公寓頂樓：要知道有沒有頂加，讀過一次就好
    U=list(dict.fromkeys(U));T9=time.time()+1500   # 最多讀 25 分鐘，剩的下次再讀
    def run(k):
        for u in [u for u in U if k in u]:
            if time.time()>T9:return
            try:C[u]=dict(one(u),day=today,v=4)
            except Exception as e:print(u,repr(e))
            time.sleep(.5)
    with ThreadPoolExecutor(3) as p:list(p.map(run,['sinyi','yungching','hbhousing']))
    json.dump(C,open(P,'w',encoding='utf8'),ensure_ascii=False);print('讀了',len(U),'下架',sum('gone' in C[u] for u in U if u in C))
if __name__=='__main__':main()
