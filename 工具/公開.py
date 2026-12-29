# 把網頁推到 GitHub 公開版（親友看的網址）。用法：python -X utf8 公開.py ［試做］  試做＝只準備和檢查，不推
# 只放清單裡的檔案；法院公告裡講住戶的內容（txt 欄）會拿掉；檢查到電話、信箱、本機路徑就停
import base64,glob,gzip,hashlib,json,os,re,shutil,sqlite3,subprocess,sys,tempfile,time,zipfile
H=os.path.dirname(os.path.abspath(__file__));B=os.path.dirname(H);WHO='oldbear-meme';REPO=WHO+'/taipei-house-finder'
PY=['估價','做網頁資料','建商算法','抓售屋','抓拍賣','更新','看細節','讀分區圖','讀司法院','run_update','公開','只更新GitHub','裁新北分區圖','看材料','抓更多','上下架','事故']
RES=['捷運站.json','地段位置.json','臺北市細部計畫分區圖.zip','分區快取.json','新北市分區.json.gz','材料.json','更多細節.json']
BAD=re.compile(r'(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)|[\w.]+@[\w.]+\.[a-z]+|[A-Z]:[\\/]Users[\\/]\w+')
def un(p):
    s=open(p,encoding='utf8').read();return json.loads(gzip.decompress(base64.b64decode(s[s.index(',"')+2:-2])))
def run(*a,env=None,cwd=None):
    r=subprocess.run(a,cwd=cwd,env=env,capture_output=True,text=True,encoding='utf8',errors='replace')
    if r.returncode:raise SystemExit(f'公開失敗：{a[0]} {a[1]}\n{(r.stderr or r.stdout)[-600:]}\n公開網址還是舊的，沒有壞。')
    return r.stdout.strip()
def build(R):
    os.makedirs(R+'/網頁資料');os.makedirs(R+'/工具/資料');J=glob.glob(B+'/網頁資料/*.js')
    if len(J)<100:raise SystemExit(f'網頁資料只有 {len(J)} 個檔，不對勁，不公開')
    for f in J:shutil.copy(f,R+'/網頁資料/')
    for n in PY:shutil.copy(f'{H}/{n}.py',R+'/工具/')
    for n in RES:shutil.copy(f'{H}/資料/{n}',R+'/工具/資料/')
    for n in('591.json','司法院.json','上下架.json'):   # 人工收集的清單，電腦沒資料時要靠它還原；講住戶的內容一樣拿掉
        f=f'{B}/網頁資料/挑屋資料/{n}'
        if os.path.exists(f):
            j=json.load(open(f,encoding='utf8'))
            for x in j.get('items',[]):x.pop('txt',None)
            json.dump(j,open(f'{R}/工具/資料/{n}','w',encoding='utf8'),ensure_ascii=False)
    shutil.copy(B+'/更新資料.bat',R);shutil.copy(H+'/公開說明.md',R+'/工具/');open(R+'/.nojekyll','w').close()
    p=R+'/網頁資料/pick.js';d=un(p)
    if len(d['items'])<2000:raise SystemExit(f"賣屋只有 {len(d['items'])} 間，太少，不公開")
    for r in d['items']:r.pop('txt',None)
    b=base64.b64encode(gzip.compress(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode(),7,mtime=0)).decode();open(p,'w',encoding='utf8').write(f'DATA("pick","{b}")')
    s=no3d(open(B+'/大台北找房.html',encoding='utf8').read());t='<title>大台北找房</title>';assert s.count(t)==1
    w='在地圖上圈一塊，就能看在賣的房子、法拍、真的成交價和公告地價。'
    open(R+'/index.html','w',encoding='utf8').write(s if 'og:title' in s else s.replace(t,t+f'<meta name="description" content="{w}"><meta property="og:title" content="大台北找房"><meta property="og:description" content="{w}"><meta property="og:type" content="website">'))
    m=un(R+'/網頁資料/meta.js');open(R+'/README.md','w',encoding='utf8').write(open(H+'/公開說明.md',encoding='utf8').read().replace('{成交}',m['last']).replace('{賣屋}',d['date']))
    for f in glob.glob(R+'/**/*.*',recursive=True):
        if f.endswith(('.zip','.gz')):continue
        x=json.dumps(un(f),ensure_ascii=False) if f.endswith('.js') else open(f,encoding='utf8').read()
        h=[v for v in BAD.findall(x)]
        if h:raise SystemExit(f'{os.path.relpath(f,R)} 裡有像電話、信箱或本機路徑的字（{len(h)} 處），先不公開')
    print('準備好了：賣屋',len(d['items']),'間，抓取日',d['date'],'，成交到',m['last'],flush=True)
def no3d(s):   # 使用者 2026-12-26 決定：公開版不放立體地圖，完整版只留在電腦上
    if 'id="d3"' not in s:return s
    for a in(r'<button id="d3".*?</button>',r'<div id="v3" hidden>.*?</iframe></div>',r'// 立體地圖：.*?end3\(\);moved\(\)\}\}\);\n',r'if\(on3\)\{clearTimeout.*?,350\)\}',r'立體地圖有全台灣。',r'#v3\{[^\n]*\n'):
        s,n=re.subn(a,'',s,flags=re.S)
        if n!=1:raise SystemExit('拿掉立體地圖時對不上（'+a[:20]+'），先不公開')
    if re.search('立體地圖|v3|on3|d3',s):raise SystemExit('公開版還有立體地圖的東西，先不公開')
    return s
TB={'房屋成交','土地成交','公告地價','行政區','明細_土地','明細_建物','明細_車位','地段','比對差異','資料說明'}   # 資料庫只准有這些官方資料的表
def syncdb(e):   # 使用者 2026-12-29 要電腦和 GitHub 的資料一致：資料庫有變，就在 Releases 放新的一包（舊的留著）
    db=B+'/大台北房價地價.sqlite';h=hashlib.sha256()
    if any(os.path.exists(db+x) and os.path.getsize(db+x) for x in('-journal','-wal')):raise SystemExit('資料庫正在用，GitHub 上的資料庫還是舊的')
    t={r[0] for r in sqlite3.connect(f'file:{db}?mode=ro',uri=True).execute("select name from sqlite_master where type in('table','view') and name not like 'sqlite_%'")}
    if t-TB:raise SystemExit(f'資料庫裡有沒看過的表 {t-TB}，先不放上去')
    with open(db,'rb') as f:
        while b:=f.read(1<<22):h.update(b)
    k='資料庫指紋 '+h.hexdigest()
    if k in run('gh','api',f'repos/{REPO}/releases/latest','--jq','.body',env=e):print('資料庫一樣，不用換');return
    print('資料庫有變，放新的（約 400 MB）…',flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as T:
        z=T+'/taipei-house-db.zip'
        with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as Z:Z.write(db,'大台北房價地價.sqlite')
        g='data-'+time.strftime('%Y-%m-%d-%H%M');n='解壓縮後是「大台北房價地價.sqlite」（約 1.7 GB）。官方實價登錄成交和公告地價，不含賣屋網站資料。\n\n'+k
        run('gh','release','create',g,z,'-R',REPO,'--draft','--target','main','--title','完整資料庫 '+time.strftime('%Y-%m-%d'),'--notes',n,env=e)   # 先放草稿，傳完整了才換上去
        run('gh','release','edit',g,'-R',REPO,'--draft=false','--latest',env=e)
    print('資料庫也換新了',g)
def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as R:
        build(R)
        if '試做' in sys.argv:return
        # 只在這支程式裡用 oldbear-meme 的登入，不改電腦上預設的 GitHub 帳號
        e=dict(os.environ,GH_TOKEN=run('gh','auth','token','-u',WHO),GIT_TERMINAL_PROMPT='0');i=run('gh','api','user','--jq','.id',env=e)
        g=lambda *a:run('git','-c','core.autocrlf=false','-c','user.name='+WHO,'-c',f'user.email={i}+{WHO}@users.noreply.github.com','-c','credential.helper=','-c','credential.helper=!gh auth git-credential',*a,env=e,cwd=R)
        # 每次都只留最新一版（蓋掉舊的），不然一年會長到好幾 GB
        u=f'https://github.com/{REPO}.git';g('init','-q','-b','main');g('remote','add','origin',u);g('fetch','-q','--depth','1','--filter=blob:none','origin','main')   # 先看網路上有什麼，沒變的檔案就不用重傳
        g('add','-A');g('commit','-q','-m','更新資料 '+time.strftime('%Y-%m-%d'));sha=g('rev-parse','HEAD');g('push','-q','--force','origin','main')
        print('推上去了，等網頁換新…',flush=True)
        for _ in range(90):
            time.sleep(10);s=json.loads(run('gh','api',f'repos/{REPO}/pages/builds/latest',env=e))
            if s['commit']==sha and s['status']=='built':print('公開完成 https://oldbear-meme.github.io/taipei-house-finder/',flush=True);syncdb(e);return
            if s['commit']==sha and s['status']=='errored':raise SystemExit('GitHub 做網頁失敗：'+str(s.get('error')))
        raise SystemExit('推上去了，但等了 15 分鐘網頁還沒換新。晚點再看')
if __name__=='__main__':main()
