# 讀信義房屋詳細頁的「建物結構」和「本物件屬」（是不是地上權），存成 資料/材料.json。房子的材料不會變，讀過就不再讀
# 只讀材料不好猜的公寓、套房、透天，和沒寫土地坪數的大樓（可能是地上權）
import json,os,re,sys,time
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,H);import importlib;z=importlib.import_module('抓售屋')
P=os.path.join(H,'資料','材料.json')
def main():
    C=json.load(open(P,encoding='utf8')) if os.path.exists(P) else {}
    I=json.load(open(os.path.join(H,'..','網頁資料','挑屋資料','估價.json'),encoding='utf8'))['items'];U=[]
    for r in I:
        u=[x for x in [r['url']]+[o[1] for o in r['others']] if 'sinyi' in x]
        if u and not any(x in C for x in u) and not r.get('auc') and (r['T'] not in('大樓','華廈') or r.get('landsrc')!='仲介'):U.append(u[0])
    print('要讀',len(U),'頁',flush=True);t0=time.time()
    def one(u):
        if time.time()-t0>1500:return   # 最多 25 分鐘，剩的下次再讀
        t=re.sub(r'\|\s*','|',z.text(z.get(u)));time.sleep(.5)
        if '物件概況' not in t:return
        g=lambda p:(re.search(p,t) or [0,''])[1].strip()
        C[u]=[g(r'\|建物結構\|([^|]+)'),g(r'本物件屬\|([^|]+)')]
    def many():
        with ThreadPoolExecutor(3) as p:
            for i,_ in enumerate(p.map(one,U)):
                if i%200==199:save();print(i+1,flush=True)
    def save():
        with open(P+'.tmp','w',encoding='utf8') as f:json.dump(dict(C),f,ensure_ascii=False)
        os.replace(P+'.tmp',P)
    many();save();print('有材料資料',len(C),flush=True)
if __name__=='__main__':main()
