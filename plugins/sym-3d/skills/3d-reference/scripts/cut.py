"""設定画を図ごとに切り分け、寸法のそろいを測る。横一列でも 2 段でもよい（かたまりで見分ける）。
python -X utf8 cut.py <設定画> <出力フォルダ> [名前,名前,...（省略時は front,side,back）]
名前は、上の段から、段の中は左から順に書く。全図を同じ縮尺・同じ足元の高さで <名前>.png に切り、確かめる絵 _check.png（切った図と、正面・背面の重ね図）を作る。
_check.png を必ず見る：白い所の欠け、隣の図の写り込み、床の影、手足の隙間が閉じていないか。課金の前の最後の関門。"""
import sys,os,numpy as np; from PIL import Image; from scipy import ndimage as nd
TH=12 # 背景との差。生成画像の背景のゆれは 11 ほど。大きくすると、白い口元や白目を背景と取り違える
def figures(a,count):
    """a=画像。図ごとの塗りつぶし（白い部分を含み、手足の隙間は含まない）を、上の段・左から順に返す"""
    bg=np.median(a[:8].reshape(-1,3),0); d=np.abs(a.astype(int)-bg).sum(2); m=nd.binary_opening(d>TH,iterations=2); m=nd.binary_propagation(m,mask=d>TH)&nd.binary_dilation(m,iterations=2)
    h,n=nd.label(~m) # 背景と同じ色の閉じた所：広ければ手足の隙間、小さければ欠け
    if n: s=np.bincount(h.ravel()); small=s<a.shape[0]*a.shape[1]*3e-4; small[0]=False; m|=small[h]
    L,n=nd.label(nd.binary_dilation(m,iterations=3)); size=nd.sum(m,L,range(1,n+1)); big=int((size>size.max()*.1).sum()); assert big==count,f'大きなかたまりが {big} 個ある（指定は {count} 個）。名前の数と、図どうしの接触・床の影を見る'; keep=[i+1 for i in np.argsort(size)[::-1][:count]];
    V=[]
    for i in keep: k=m&(L==i); y,x=np.flatnonzero(k.sum(1)>=3),np.flatnonzero(k.sum(0)>=3); V.append(dict(y0=y[0],y1=y[-1]+1,x0=x[0],x1=x[-1]+1,m=k))
    V.sort(key=lambda v:v['y0']+v['y1']); rows=[]
    for v in V:
        if rows and (v['y0']+v['y1'])/2<rows[-1][0]['y1']: rows[-1].append(v)
        else: rows.append([v])
    return [v for r in rows for v in sorted(r,key=lambda v:v['x0'])]
def overlap(A,B): # 2 つの輪郭を足元でそろえ、横にずらして最もよく重なる所の一致率
    T=max(A.shape[0],B.shape[0]); W=max(A.shape[1],B.shape[1])+80; put=lambda c,x:np.pad(c,((T-c.shape[0],0),(x,W-x-c.shape[1]))); p=put(A,40); best=(0,p)
    for x in range(0,W-B.shape[1]+1): q=put(B,x); s=(p&q).sum()/(p|q).sum(); best=max(best,(s,q),key=lambda t:t[0])
    q=best[1]; i=np.full(p.shape+(3,),255,np.uint8); i[p&q]=205; i[p&~q]=(220,60,50); i[q&~p]=(50,90,220); return best[0],i
if __name__=='__main__':
    src,out=sys.argv[1:3]; names=(sys.argv[3] if len(sys.argv)>3 else 'front,side,back').split(','); os.makedirs(out,exist_ok=True); a=np.asarray(Image.open(src).convert('RGB')); D=dict(zip(names,figures(a,len(names)))); F=D.get('front') or D[names[0]]; H=F['y1']-F['y0']; print(os.path.basename(src)); P=24; C=[]; warn=[]
    for k,v in D.items():
        h,w=v['y1']-v['y0'],v['x1']-v['x0']; t=f'  {k:6} 幅 {w/H:.3f} 高さ {h/H:.3f}'
        if v['y0']<F['y1'] and v is not F: t+=f" 頭頂のずれ {(v['y0']-F['y0'])/H*100:+.1f}% 足元のずれ {(v['y1']-F['y1'])/H*100:+.1f}%"
        low=v['m'][v['y1']-max(3,int(h*.03)):v['y1']]; c=a[v['y1']-low.shape[0]:v['y1']][low].astype(int); g=((np.ptp(c,1)<14)&(c.min(1)>150)&(np.abs(c-np.median(a[:8].reshape(-1,3),0)).sum(1)<150)).mean() if len(c) else 0
        if g>.25: warn.append(f'{k}：足元に薄い灰色が {g*100:.0f}%。床の影が残っているかもしれない')
        print(t); same=v['y0']<F['y1'] and v['y1']>F['y0']; y0,y1=(min(x['y0'] for x in D.values() if x['y0']<F['y1']),max(x['y1'] for x in D.values() if x['y0']<F['y1'])) if same else (v['y0'],v['y1'])
        q=np.pad(nd.binary_dilation(v['m'],iterations=1)&(np.abs(a.astype(int)-np.median(a[:8].reshape(-1,3),0)).sum(2)>4)|v['m'],P)[y0:y1+2*P,v['x0']:v['x1']+2*P]; r=np.pad(a,((P,P),(P,P),(0,0)),mode='edge')[y0:y1+2*P,v['x0']:v['x1']+2*P]; o=np.full(r.shape,246,np.uint8); o[q]=r[q]; Image.fromarray(o).save(f'{out}/{k}.png'); z=np.full(r.shape,(70,110,90),np.uint8); z[q]=r[q]; C.append(z)
    if 'back' in D and 'front' in D:
        crop=lambda v:v['m'][v['y0']:v['y1'],v['x0']:v['x1']]; s,i=overlap(crop(F),crop(D['back'])[:,::-1]); print(f'  正面と背面（左右反転）の輪郭の一致 {s*100:.1f}%'); C.append(i)
    T=max(c.shape[0] for c in C); Image.fromarray(np.concatenate([np.pad(c,((0,T-c.shape[0]),(0,12),(0,0)),constant_values=255) for c in C],1)).save(f'{out}/_check.png'); [print('  注意',w) for w in warn]
