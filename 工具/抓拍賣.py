# 抓台灣金服的公開拍賣：金拍（幫法院拍的法拍屋）和銀拍（公正第三人拍賣、銀行委託）。只收公告寫明會點交、而且賣全部權利的房子。存成 挑屋資料/拍賣.json
import uuid,json,re,os,sys,time,datetime,html,subprocess,unicodedata,urllib.request,urllib.parse,http.cookiejar
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__));B=os.path.join(H,'..');C=os.path.join(H,'資料','拍賣公告');os.makedirs(C,exist_ok=True)
S='https://www.tfasc.com.tw';P=3.305785;TODAY=datetime.date.today()
op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));op.addheaders=[('User-Agent','Mozilla/5.0'),('X-Requested-With','XMLHttpRequest')]
def rd(u,d=None):
    for k in range(3):
        try:return op.open(u,urllib.parse.urlencode(d).encode() if d else None,timeout=20).read()
        except Exception:
            if k==2:raise
            time.sleep(2)
def pages(u,**d):
    o=[];p=1
    while True:
        j=json.loads(rd(S+u,{'page':p,'pageSize':50,'sort':'','group':'','filter':'',**d}));o+=j['Data'];p+=1
        if len(o)>=j['Total'] or not j['Data']:return o
nf=lambda s:unicodedata.normalize('NFKC',s or '').replace('台北市','臺北市')
CN={c:i for i,c in enumerate('〇一二三四五六七八九')}
def cn(s):
    if s.isdigit():return int(s)
    v=d=0
    for c in s:
        if c=='十':v+=(d or 1)*10;d=0
        else:d=CN[c]
    return v+d
NT=('板橋區','永和區');CY=r'(?:臺北市|新北市)';cty=lambda z:'新北市' if z in NT else '台北市'   # 新北市只收這兩區
def full(r):
    r=nf(r).replace(' ','');m=re.search(r'(\d+)分之(\d+)',r) or re.search(r'(\d+)/(\d+)',r)
    return r.startswith('全') or bool(m and m[1]==m[2])
def text(b):
    '''公告檔有兩種：PDF，或舊的 Big5 表格字。回傳 (有空白, 沒空白)'''
    if b[:4]==b'%PDF':
        p=os.path.join(C,'_%s.pdf'%uuid.uuid4().hex);open(p,'wb').write(b)
        try:t=subprocess.run(['pdftotext','-layout','-enc','UTF-8',p,'-'],capture_output=True).stdout.decode('utf8','replace')
        finally:os.remove(p)
        t=nf(t)
    else:
        t='';row=[]
        def out():
            if not row:return ''
            n=max(map(len,row));s=[''.join(r[i].strip() for r in row if len(r)==n) for i in range(n)];return '\n'+' '.join(s)+' '
        for l in b.decode('big5hkscs','replace').splitlines():
            if re.match(r'\s*[├┌└]',l) or '┼' in l:t+=out();row=[]
            elif '│' in l:row.append(l.strip().strip('│').split('│'))
            else:t+=out()+l;row=[]
        t=re.sub(r'(?<!\d)(\d{4,5}) (?=[臺台]北市|新北市)',r'\1- ',nf(re.sub('<[^>]+>','',t+out())))
    t=re.sub(r'\s+',' ',t);return t,t.replace(' ','')
def hand(t,bn):
    '''能不能點交。回傳 (可以, 說明)'''
    no=re.search('不(予)?點交',t)
    if no:
        own=re.search(rf'0*{bn}建號建物(拍定後)?點交|0*{bn}建號建物拍定後點交',t);bad=re.findall(r'(\d+)建號建物拍定後不點交',t)
        if own and bad and str(bn) not in [x.lstrip('0') for x in bad] and len(re.findall('不(?:予)?點交',t))==len(bad):return True,'房子點交，但一起賣的地下室持分不點交'
        return False,'公告寫不點交，或有一部分不點交'
    if '點交否:點交' in t:return True,''
    if re.search('拍定後(依現況)?點交',t):return True,'依現況點交' if '依現況點交' in t else ''
    return False,'公告沒寫會點交'
def warn(t):
    w=[]
    if re.search('未登記部分|增建',t) and not re.search('無增建',t):w.append('有沒登記的增建，可能要拆')
    for a,b in(('非自然死亡|自殺|凶宅','公告提到非自然死亡'),('海砂屋','公告提到海砂屋'),('輻射','公告提到輻射')):
        if any(re.search(a,s) and not re.search('[無未非]|惟|是否|瑕疵',re.sub('非自然','',s)) for s in re.split('[。;；]',t)):w.append(b+'，要看公告')
    if re.search('滲水|漏水|剝落|龜裂|傾斜',t):w.append('公告提到漏水或剝落')
    if re.search('牌位|神主',t):w.append('屋內有牌位')
    if re.search('優先承買',t) and not re.search('無優先承買',t):w.append('別人有優先買的權利')
    return w
def big(s):
    if s[0].isdigit():return int(s.replace(',',''))
    t=v=d=0
    for c in s:
        if c in'零壹貳參肆伍陸柒捌玖':d='零壹貳參肆伍陸柒捌玖'.index(c)
        elif c in'拾佰仟':v+=(d or 1)*{'拾':10,'佰':100,'仟':1000}[c];d=0
        elif c=='萬':t+=(v+d)*10000;v=d=0
        else:t=(t+v+d)*10**8;v=d=0
    return t+v+d
def roc(s):y,m,d=map(int,s.split('/'));return f'{y+1911}-{m:02d}-{d:02d}'
def court(g):
    bs=[x for x in g if x['PropType']=='BuzBuild' and full(x['Rrange'])];reg=[x for x in bs if '未登記' not in x['sBuzSaleAdd']]
    if not reg:return None
    m=max(reg,key=lambda x:x['ping'] or 0);z=m['Ctmd'];raw=re.sub('^'+CY+'..區','',nf(m['sBuzSaleAdd']).replace(' ',''))
    o=dict(src='金拍',id=str(m['Id']),url=f"{S}/Product/BuzRealEstate/Detail?id={m['Id']}",pdf=m['FileRoot']+urllib.parse.quote(m['FilePath']),zone=z,price=sum(x['MinPrice'] for x in g)/1e4,sale=roc(m['sSaleDate']),time=m['sSaleTime'],round=int(m['SaleNo']),case=m['sCrmNo'])
    a=re.sub(r'([一二三四五六七八九十]+)(?=樓)',lambda k:str(cn(k[1])),raw);o['addr']=cty(z)+z+a
    p=os.path.join(C,re.sub(r'[^\w.()]','_',m['FilePath']))
    b=open(p,'rb').read() if os.path.exists(p) else rd(o['pdf'])
    if not os.path.exists(p):open(p,'wb').write(b)
    sp,t=text(b);o['no']='';HD=r'(?<!\d)0*(\d{3,5})- ?(?:[臺台]北|新北)'
    def block(x):
        '''用面積找到這一戶在公告的哪一格，回傳 (建號, 格子文字, 備考文字)'''
        for q in re.finditer(r'合 ?計: ?0*%s(?!\d)'%re.escape(('%.2f'%float(x['sqm']))),sp):
            hs=[h for h in re.finditer(HD,sp[:q.start()])]
            if hs and q.start()-hs[-1].start()<300:
                h=hs[-1];e=sp.find('備考',q.start());n2=re.search(HD+'|點交情形',sp[e:]);return int(h[1]),sp[h.start():e],sp[e:e+(n2.start() if n2 else 300)].replace(' ',''),e
        return None
    BL={x['Id']:block(x) for x in reg}
    if not BL[m['Id']]:o['no']='公告看不懂，要自己看';return o
    bn,bl0,_,pos=BL[m['Id']];q=sp[pos:];q=q[q.find('點交情形'):];tl=re.search(r'\d ?標 ?: ?115|編 ?土 ?地 ?坐',q);use=q[:tl.start() if tl else None].replace(' ','')
    ok,why=hand(use,bn)
    if not ok:o['no']=why;return o
    s_=re.search(r'合計新[臺台]幣:?([\d,]+|[零壹貳參肆伍陸柒捌玖拾佰仟萬億]+)元',use)
    if s_ and abs(big(s_[1])-o['price']*1e4)>1:o['no']='網頁和公告的底價不一樣，要自己看';print('底價不同',a,s_[1],o['price']);return o
    aux=com=0;nocom=False
    for x in reg:
        if not BL[x['Id']]:continue
        _,bl,nt,_=BL[x['Id']]
        v=[float(y) for y in re.findall(r'(?:陽[臺台]|露[臺台]|花[臺台]|平[臺台]|雨遮|雨庇|騎樓)[ :]*(\d+\.?\d*)',bl)] or [float(y) for y in re.findall(r'(?<!面)積:(\d+\.\d+)',bl.replace(' ',''))]
        aux+=sum(v)
        for y,d,n in re.findall(r'建號\(?([\d,.]+)平方公尺\)?\(權利範圍:?(\d+)分之(\d+)',nt):com+=float(y.replace(',',''))*int(n)/int(d)
        if re.search('共有部分|共同使用部分',nt) and not com:nocom=True
    mn=sum(x['ping'] for x in reg);f={int(k) for x in reg for k in re.findall(r'(\d+)樓',re.sub(r'([一二三四五六七八九十]+)(?=樓)',lambda k:str(cn(k[1])),nf(x['sBuzSaleAdd'])))[:1]}
    N=re.search(r'(?<![\d第])(\d+|[二三四五六七八九十]+) ?層 ?(?:樓|鋼|加強|磚|石)',bl0) or re.search(r'造[,、] ?(\d+) ',bl0);N=cn(N[1]) if N else None
    if f and N and N<max(f):N=None
    y=re.search(r'係(\d{2,3})年(?:間|\d+月)?(?:建造|建築|興建)?完[成工]|屋齡約?(\d+)年',use);age=(TODAY.year-1911-int(y[1]) if y[1] else int(y[2])) if y else None
    un=[x for x in bs if x not in reg];o['notes']=([why] if why else [])+warn(use)
    if un and not any('增建' in w for w in o['notes']):o['notes'].append('有沒登記的增建，可能要拆')
    pk=re.search(r'(?:地下)?停車位[,、]?[^。]{0,12}?編號[為:]?([\d、至]+)號?',use)
    if pk and '無' not in pk[0]:o['notes'].append('附車位（編號 '+pk[1]+'），坪數沒另外寫')
    if len(reg)>1 and (len(f)!=1 or any('樓' not in x['sBuzSaleAdd'] for x in reg)):o['notes'].append('整棟或好幾戶一起賣')
    elif len(reg)>1:o['notes'].append(f'{len(reg)} 戶一起賣')
    if nocom:o['notes'].append('公告沒寫公設坪數，只用室內坪數比價')
    land=sum((x['ping'] or 0)*(x['Numerator']/x['Denominator'] if x['Denominator'] else 1) for x in g if x['PropType']=='BuzLand')
    fl=str(min(f)) if len(f)==1 and not any('整棟' in w for w in o['notes']) else ''
    use2=re.sub(r'^點交情形.*?(?<!或)使用情形','',use.replace('如備註或使用情形欄所示',''));use2=re.split('二、',use2)[0].lstrip('一、')
    for nm in {k for x in g for k in re.split(r'[,、;；/\s()原名:]+',nf(x.get('Owner'))) if len(k)>1}:use2=use2.replace(nm,'')   # 不留人名
    use2=re.sub(r'(債務人|前妻|承租人|第三人)[\u4e00-\u9fff]{3}(?=在場|稱|及)',r'\1',use2)
    if not s_:o['notes'].append('總底價是我自己加的，要對公告')
    fin(o,mn,aux/P,com/P,land,fl,N,age,nocom,use2);return o
def fin(o,mn,aux,com,land,fl,N,age,nocom,use):
    o.update(price=round(o['price'],1),price0=round(o['price'],1),area=round(mn+aux+com,2),used=round(mn+aux,2),land=round(land,2) or None,main=round(mn,2),aux=round(aux,2),com=round(com,2),floor=fl,floors=str(N or ''),age=age,nocom=int(nocom),types=['公寓' if (N or 9)<=5 else '華廈' if (N or 9)<=10 else '大樓'],layout='',park=False,lat=None,lng=None,comm='',txt=use[:260])
    o['name']=f"{o['src']} "+o['addr'][6:];o['extra']=f"{o['round']}拍"
def bank(x):
    u=f"{S}/Product/BuzRealEstate/Detail_OS?id={x['Id']}";h=rd(u).decode('utf8','replace');t=nf(html.unescape(re.sub(r'\s+','',re.sub('<[^>]+>','|',re.sub(r'(?s)<(script|style).*?</\1>','',h)))));t=re.sub(r'\|+','|',t).split('推薦案件')[0]
    a=nf(x['sBuzSaleAdd']);z=re.search(CY+'(..區)',a);z=z[1] if z else x['Ctmd'];a=re.sub(r'([一二三四五六七八九十]+)(?=樓)',lambda k:str(cn(k[1])),re.sub('^'+CY+'..區','',a))
    o=dict(src='銀拍',id=str(x['Id']),url=u,pdf='',zone=z,addr=cty(z)+z+a,price=x['MinPrice']/1e4,sale=roc(x['sSaleDate']),time=x['sSaleTime'],round=int(re.sub(r'\D','',str(x['SaleNo'] or '')) or 1) or 1,case=x['sCrmNo'],no='')
    s_=re.search(r'總底價:\|([\d.]+)(萬|億)',t)
    if s_:o['price']=float(s_[1])*(1e4 if s_[2]=='億' else 1)
    k=re.search(r'href="(/Download/DownloadBuzFile[^"]+)"',h);d=''
    if k:
        o['pdf']=S+html.unescape(k[1])
        try:d=text(rd(S+urllib.parse.quote(html.unescape(k[1]),safe='/?=&%')))[1]
        except Exception as e:print('公告讀不到',a,e)
    if not full(x['Rrange']):o['no']='只賣持分';return o
    if not re.search('點交',d) or re.search('不(予)?點交',d):o['no']='公告沒寫會點交。裡面的人不走，買家要自己去告' if d and '點交' not in d else '公告寫不點交' if d else '公告讀不到，要自己看';return o
    g=lambda n:float((re.search(n+r':\|([\d.]+)',t) or [0,0])[1]);fl=re.search(r'(\d+)樓',a);N=re.search(r'(?:地上|造)(\d+)層|(\d+)層鋼',d);ld=re.search(r'([\d,.]+)(\d+)/(\d+)',d)
    fin(o,g('主建物面積') or x['ping'] or 0,g('附屬建物面積'),g('公設面積'),0,fl[1] if fl else '',int(N[1] or N[2]) if N else None,g('屋齡') or None,False,'');o['notes']=warn(d);return o
def main():
    a,b=TODAY.isoformat(),(TODAY+datetime.timedelta(200)).isoformat()
    X=pages('/Product/BuzRealEstate/ReadData',qHsimun='臺北市',qDateBeginS=a,qDateEndS=b)+[x for x in pages('/Product/BuzRealEstate/ReadData',qHsimun='新北市',qDateBeginS=a,qDateEndS=b) if x['Ctmd'] in NT];G=defaultdict(list)
    for x in X:G[x['sCrmNo'],(x['BatchNo'] or '').strip(),x['SaleNo']].append(x)
    K=[]
    for w in('公拍字','銀售字'):K+=[x for x in pages('/Product/BuzRealEstate/ReadDataThreeWinHouse',qCrmId=w) if x['PropType']=='BuzBuild' and re.search('臺北市|新北市('+'|'.join(NT)+')',nf(x['sBuzSaleAdd'])) and x.get('sSaleDate') and roc(x['sSaleDate'])>=a]
    with ThreadPoolExecutor(3) as Q:R=[o for o in Q.map(court,G.values()) if o]+[o for o in Q.map(bank,K) if o]
    ok=[o for o in R if not o.pop('no_','') and not o['no']];no=[{k:o[k] for k in('src','addr','zone','price','sale','round','url','no')} for o in R if o['no']]
    for o in ok:o.pop('no')
    p=os.path.join(B,'網頁資料','挑屋資料','拍賣.json');json.dump(dict(date=a,items=ok,no=no,seen=[len(X),len(K)]),open(p+'.tmp','w',encoding='utf8'),ensure_ascii=False,indent=1);os.replace(p+'.tmp',p)
    print('金拍',len(X),'筆標的，組成',len(G),'案；銀拍',len(K),'；可點交',len(ok),'；沒收',len(no))
    for o in ok:print(o['src'],o['addr'],o['price'],'萬',o['area'],'坪(主',o['main'],'附',o['aux'],'公',o['com'],') 地',o['land'],o['floor'],'/',o['floors'],'齡',o['age'],o['sale'],o['extra'],o['notes'])
    for o in no:print('  沒收',o['src'],o['addr'],o['price'],o['no'])
if __name__=='__main__':main()
