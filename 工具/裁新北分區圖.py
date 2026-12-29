# 從新北市官方「新北市使用分區.zip」（data.ntpc.gov.tw，城鄉發展局）裁出板橋、永和附近，存成 資料/新北市分區.json.gz。圖有更新時才要重跑
# 用法：python -X utf8 裁新北分區圖.py 新北市使用分區.zip
import gzip,json,math,os,re,struct,sys,zipfile
H=os.path.dirname(os.path.abspath(__file__));X0,Y0,X1,Y1=290800,2762400,304600,2771200
def thin(r,t=.4):   # 少留一些點，誤差在 0.4 公尺內
    P=list(zip(r[0::2],r[1::2]));K={0,len(P)-1};S=[(0,len(P)-1)]
    if len(P)>3 and P[0]==P[-1]:m=max(range(len(P)),key=lambda i:math.dist(P[i],P[0]));K.add(m);S=[(0,m),(m,len(P)-1)]
    while S:
        a,b=S.pop();(ax,ay),(bx,by)=P[a],P[b];dx,dy=bx-ax,by-ay;l=math.hypot(dx,dy) or 1e-9;w=0;k=None
        for i in range(a+1,b):
            d=abs((P[i][0]-ax)*dy-(P[i][1]-ay)*dx)/l
            if d>w:w,k=d,i
        if w>t:K.add(k);S+=[(a,k),(k,b)]
    return [round(v,1) for i in sorted(K) for v in P[i]]
def main(p):
    Z=zipfile.ZipFile(p);N={i.filename[-4:]:i for i in Z.infolist()};d=Z.read(N['.dbf']);n,h,r=struct.unpack_from('<IHH',d,4);b=Z.read(N['.shp']);q=100;k=0;O=[];ln=[]
    while q<len(b):
        L=struct.unpack_from('>I',b,q+4)[0]*2;c=q+8;t=struct.unpack_from('<i',b,c)[0]
        if t in(5,15,25):
            x0,y0,x1,y1=struct.unpack_from('<4d',b,c+4);na=d[h+k*r+1:h+k*r+r].decode('cp950','replace').strip(' \0')
            if x1>X0 and x0<X1 and y1>Y0 and y0<Y1 and not re.match('道路|人行步道|高速公路|快速|園道|綠園道',na):   # 馬路留空白，量路寬要用
                a,m=struct.unpack_from('<2i',b,c+36);s=list(struct.unpack_from(f'<{a}i',b,c+44))+[m];o=c+44+4*a;xy=struct.unpack_from(f'<{2*m}d',b,o)
                O.append([na,[thin(xy[2*s[i]:2*s[i+1]]) for i in range(a)]])
        q+=8+L;k+=1
    f=os.path.join(H,'資料','新北市分區.json.gz')
    with open(f,'wb') as w:w.write(gzip.compress(json.dumps(O,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0))
    print('留下',len(O),'塊，共',k,'塊',os.path.getsize(f)//1000,'KB')
if __name__=='__main__':main(sys.argv[1])
