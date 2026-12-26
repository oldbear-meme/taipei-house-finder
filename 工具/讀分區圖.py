import zipfile,struct
def read(z,stem_end):
    Z=zipfile.ZipFile(z);N={}
    for i in Z.infolist():
        try:n=i.filename.encode('cp437').decode('cp950')
        except Exception:n=i.filename
        N[n]=i
    s=[n for n in N if n.endswith(stem_end+'.shp')][0][:-4]
    d=Z.read(N[s+'.dbf']);n,h,r=struct.unpack_from('<IHH',d,4);F=[];p=32
    while d[p]!=13:
        F.append((d[p:p+11].split(b'\0')[0].decode('cp950','replace'),chr(d[p+11]),d[p+16]));p+=32
    A=[]
    for k in range(n):
        q=h+k*r+1;o={}
        for nm,t,l in F:o[nm]=d[q:q+l];q+=l
        A.append(o)
    b=Z.read(N[s+'.shp']);p=100;G=[]
    while p<len(b):
        ln=struct.unpack_from('>I',b,p+4)[0]*2;c=p+8;t=struct.unpack_from('<i',b,c)[0]
        if t in(5,15,25):
            np_,nt=struct.unpack_from('<2i',b,c+36);parts=list(struct.unpack_from(f'<{np_}i',b,c+44))+[nt];o=c+44+4*np_
            xy=struct.unpack_from(f'<{2*nt}d',b,o);G.append([xy[2*parts[i]:2*parts[i+1]] for i in range(np_)])
        else:G.append(None)
        p+=8+ln
    return F,A,G
def dec(b):
    for e in('utf8','cp950'):
        try:return b.decode(e).strip(' \0')
        except Exception:pass
    return b.decode('cp950','replace').strip(' \0')
