# 電腦上沒有資料時用這支：從 GitHub 拿回公開版和資料庫 → 更新 → 推回 GitHub。電腦上原本的資料夾不會動到
# 用法：先 git clone --depth 1 https://github.com/oldbear-meme/taipei-house-finder.git 到一個暫時資料夾，
#       再在那裡執行 python -X utf8 工具/只更新GitHub.py ［只準備］   只準備＝拿回資料就停
import base64,gzip,json,os,shutil,subprocess,sys,zipfile
H=os.path.dirname(os.path.abspath(__file__));B=os.path.dirname(H);W=os.path.join(B,'網頁資料');P=os.path.join(W,'挑屋資料');DB=os.path.join(B,'大台北房價地價.sqlite')
REPO='oldbear-meme/taipei-house-finder'
def ready():
    if os.path.exists(P+'/列表.json') or not os.path.exists(B+'/index.html'):raise SystemExit('這裡是電腦上原本的資料夾，請改用 更新.py')
    z=B+'/db.zip';print('下載資料庫（約 400 MB）',flush=True)   # 用 gh 下載：它認得 Windows 的憑證，也會檢查有沒有下載完整
    if subprocess.run(['gh','release','download','-R',REPO,'-p','*.zip','-O',z]).returncode:raise SystemExit('資料庫下載不到')
    with zipfile.ZipFile(z) as Z,Z.open('大台北房價地價.sqlite') as r,open(DB,'wb') as f:shutil.copyfileobj(r,f,1<<20)
    os.remove(z);os.makedirs(P,exist_ok=True)
    shutil.copy(B+'/index.html',B+'/大台北找房.html')
    s=open(W+'/pick.js',encoding='utf8').read();d=json.loads(gzip.decompress(base64.b64decode(s[s.index(',"')+2:-2])))
    w=lambda n,x:json.dump(x,open(f'{P}/{n}','w',encoding='utf8'),ensure_ascii=False)
    w('估價_上次.json',{'items':d['items']});w('列表.json',{'items':[]})   # 清單是空的：下一步會重抓
    for n in('591.json','司法院.json','上下架.json'):
        if os.path.exists(f'{H}/資料/{n}'):shutil.copy(f'{H}/資料/{n}',P)
    print('資料拿回來了',flush=True)
def go(n):
    r=subprocess.run([sys.executable,'-u','-X','utf8',os.path.join(H,n)],cwd=H,stdout=subprocess.PIPE,text=True,encoding='utf8');print(r.stdout,flush=True);return r.returncode==0,r.stdout
if __name__=='__main__':
    ready()
    if '只準備' not in sys.argv:
        ok,t=go('更新.py')
        if not ok or t.strip().split('\n')[-1]!='完成':raise SystemExit('更新沒有完成，不公開。舊的網址還能用')
        if not go('公開.py')[0]:raise SystemExit('公開沒有成功。舊的網址還能用')
