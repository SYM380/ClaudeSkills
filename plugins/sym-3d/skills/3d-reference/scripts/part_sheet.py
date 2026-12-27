"""三面図の一部だけを、縁をくっきり保ったまま拡大して 3 枚にする（単色ベタ塗りの絵用）。設定画の一部だけを作り直すときに使う。
python -X utf8 part_sheet.py <設定.json>   {"src":三面図,"out":出力フォルダ,"x":[正面,側面,背面の中心],"half":半幅,"y":[上,下],"scale":拡大率,"size":仕上がりの高さ,"colors":[[r,g,b]…（先頭は背景）],"drop":[消す色の番号],"drop_from":この行より下だけ消す,"cut":この行で水平に切る}"""
import sys,os,json,numpy as np; from PIL import Image; from scipy import ndimage as nd
C=json.load(open(sys.argv[1],encoding='utf8')); i=Image.open(C['src']).convert('RGB'); P=np.array(C['colors'],float); os.makedirs(C['out'],exist_ok=True); K=C['scale']; O=[]
for x in C['x']:
    a=np.asarray(i.crop((x-C['half'],C['y'][0],x+C['half'],C['y'][1]))).astype(float); k=((a[:,:,None]-P)**2).sum(3).argmin(2)
    for _ in range(3): # 縁のにじみ（1〜2px の細い帯）を、まわりで多い色に置き換える
        n=np.stack([nd.uniform_filter((k==c).astype(float),5,mode='nearest') for c in range(len(P))]); own=np.take_along_axis(n,k[None],0)[0]; k=np.where(own<.40,n.argmax(0),k)
    for c in C['drop']: m=k==c; m[:C['drop_from']]=False; k[m]=0
    if 'cut' in C: k[C['cut']:]=0 # ここで水平に切る（首など）
    if C['drop']: # 消した所の下に残る物も消す（上とつながる部分だけを残す）
        l,_=nd.label(k>0); k[l!=np.bincount(l[l>0]).argmax()]=0
    n=np.stack([nd.uniform_filter((k==c).astype(float),5,mode='nearest') for c in range(len(P))]); t2=n.argsort(0)[::-1][:2]; A,B=P[t2[0]],P[t2[1]]; f=np.clip(((a-B)*(A-B)).sum(2)/np.maximum(((A-B)**2).sum(2),1),0,1); f=np.where(np.take_along_axis(n,t2[1:2],0)[0]==0,1,f) # 縁の混ざり具合から、線の位置を 1px より細かく読む
    e=k!=nd.minimum_filter(k,3); e|=k!=nd.maximum_filter(k,3); M=np.zeros_like(n); np.put_along_axis(M,t2[:1],np.where(e,f,k==t2[0])[None],0); np.put_along_axis(M,t2[1:2],np.where(e,1-f,k==t2[1])[None],0); m3=(~e)&(M.sum(0)<.5); M[k[m3],m3.nonzero()[0],m3.nonzero()[1]]=1
    for c in C['drop']: M[0]+=M[c]*(np.arange(len(k))[:,None]>=C['drop_from']-3); M[c]=0
    if 'cut' in C: M[:,C['cut']:]=0; M[0,C['cut']:]=1
    p=np.stack([nd.gaussian_filter(nd.zoom(q.astype(np.float32),K,order=1),K*.8) for q in M]).argmax(0); m=Image.fromarray(P[p].astype('uint8')); O.append(m.resize((round(m.width*C['size']/m.height),C['size']),Image.LANCZOS))
for n,m in zip(('front','side','back'),O): m.save(f"{C['out']}/{n}.png")
s=Image.new('RGB',(sum(m.width for m in O),O[0].height)); t=0
for m in O: s.paste(m,(t,0)); t+=m.width
s.save(C['out']+'/sheet.png'); print('RESULT',[m.size for m in O])
