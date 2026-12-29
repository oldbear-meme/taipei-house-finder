# 讀 挑屋資料/司法院.txt（從司法院法拍查詢頁複製貼上的結果表），整理成 挑屋資料/司法院.json。這支程式不連網
import re,os,json,unicodedata,datetime
from collections import defaultdict
H=os.path.dirname(os.path.abspath(__file__));B=os.path.join(H,'..');P=3.305785
URL='https://aomp109.judicial.gov.tw/judbp/wkw/WHD1A02.htm';N='〇一二三四五六七八九'
def cn(s):
    if s.isdigit():return int(s)
    v=d=0
    for c in s:
        if c=='十':v+=(d or 1)*10;d=0
        else:d=N.index(c)
    return v+d
def parse(t):
    t=unicodedata.normalize('NFKC',t).replace('\r','').replace('台北市','臺北市');G=defaultdict(list)
    for m in re.finditer(r'(\d{2,3})司執(\S*?)字第0*(\d+)號\s*\((.)股\)\s*(\d{3})/(\d\d)/(\d\d)\s*第(\d+)拍\s*(\S+?[市縣])\s*(\S+?區)\s*(\S[^\n]*?)\s*\n?\s*[\d,.]+坪\(([\d,.]+)平方公尺\) ?X ?([^\n]*?)\s*\n?\s*建物拍賣底價:新[臺台]幣 ?([\d,]+) ?元\s*([\d,]+)[ \t]*\n?\t?\s*(不點交|部分點交|點交)([^\n]*)',t):
        g=m.groups();c=g[16].split('\t');bid=next((x.strip() for x in c if re.fullmatch(r'\s*[甲乙丙丁戊己庚辛壬癸\d]{1,3}\s*',x)),'')
        G[f'{g[0]}司執{g[1]}字第{g[2]}號',bid].append(dict(sale=f'{int(g[4])+1911}-{g[5]}-{g[6]}',round=int(g[7]),city=g[8],zone=g[9],a=g[10].replace(' ',''),m2=float(g[11].replace(',','')),fr=sum(int(b)/int(a) for a,b in re.findall(r'(\d+)分之(\d+)',g[12])) or (1 if '全部' in g[12] else 0),price=int(g[14].replace(',',''))/1e4,ok=g[15],empty='空屋' in g[16]))
    out=[]
    for (case,bid),v in G.items():
        seen=[];[seen.append(x) for x in v if x not in seen];v=seen
        full=[x for x in v if x['fr']>.999];reg=[x for x in full if '未登記' not in x['a']]
        if not reg or any(x['ok']!='點交' for x in v) or not(reg[0]['city']=='臺北市' or reg[0]['zone'] in('板橋區','永和區') and reg[0]['city']=='新北市'):continue
        m=max(reg,key=lambda x:x['m2']);z=m['zone'];a=re.sub(r'^(臺北市|新北市)','',m['a']);a=re.sub('^'+z,'',a)
        a=re.sub(r'(\d+)段',lambda k:N[int(k[1])]+'段',a);a=re.sub(r'([一二三四五六七八九十]+)(?=樓|層)',lambda k:str(cn(k[1])),a)
        fs={(re.search(r'(\d+)樓',re.sub(r'([一二三四五六七八九十]+)(?=樓)',lambda k:str(cn(k[1])),x['a'])) or [0,''])[1] for x in reg}
        n=[];ug='地下' in a;ar=sum(x['m2'] for x in reg)/P
        if len(v)>len(full):n.append('一起賣的還有一小份別的建物（像車位或公設）')
        un=[x for x in v if '未登記' in x['a']]
        if un:n.append(f"有沒登記的增建約 {sum(x['m2'] for x in un)/P:.0f} 坪，可能要拆")
        if len(reg)>1:n.append(f'{len(reg)} 戶一起賣' if len(fs)==1 else '整棟或好幾戶一起賣')
        fl='B1' if ug else fs.pop() if len(fs)==1 else ''
        if not fl:n.append('沒寫樓層，可能是一樓或整棟')
        if any(x['empty'] for x in v):n.append('有空屋或空地')
        out.append(dict(src='法院拍賣',id=case+bid,url=URL+'#'+case+bid,name='法院拍賣 '+a,addr=m['city'].replace('臺','台')+z+a,zone=z,types=['大樓' if fl.isdigit() and int(fl)>10 else '華廈' if fl.isdigit() and int(fl)>5 else '公寓'],price=round(m['price'],1),price0=round(m['price'],1),area=round(ar,2),used=round(ar,2),land=None,main=round(ar,2),age=None,floor=fl,floors='',layout='',park=False,lat=None,lng=None,comm='',extra=f"{m['round']}拍",sale=m['sale'],round=m['round'],case=case+(f'（{bid}標）' if bid else ''),nocom=1,mainonly=1,notes=n))
    return out
if __name__=='__main__':
    t=open(os.path.join(B,'網頁資料','挑屋資料','司法院.txt'),encoding='utf8').read();o=parse(t);d=re.search(r'查詢日期[:：]\s*(\d+)/(\d+)/(\d+)',t)
    json.dump(dict(date='-'.join(d.groups()) if d else '',items=o),open(os.path.join(B,'網頁資料','挑屋資料','司法院.json'),'w',encoding='utf8'),ensure_ascii=False,indent=1)
    print('司法院法拍',len(o),'件，資料日期',d and '-'.join(d.groups()))
    for x in o:print(x['addr'],x['price'],x['area'],x['floor'],x['sale'],x['extra'],x['notes'])
