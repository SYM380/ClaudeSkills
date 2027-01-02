"""骨入れ・ウェイト・歩き。 blender -b <造形.blend> --factory-startup --python rig.py -- <設定.json> <出力先フォルダ>
造形.blend は実寸（m）、足もとが z=0、前が −y、左右の部品は _L / _R で終わる名前（靴は Shoe_L / Shoe_R）。
設定.json：height 実寸 / joints 関節の位置（全高=1）/ parts 部品名→種類（top pants skirt leg head hair hand shoe、suit＝胴と脚が 1 枚の服、sleeve＝胴に差し込んだ別の袖、tail、ear＝頭の上の耳、face＝頭に固定）/ walk 歩きの数字。
関節：肘・膝は、書いた数字の近くで断面を測って中心へ寄せる。肩・股も測るが、"eye":true なら絵を見て打った位置（joints_sheet.py）を使い、測った位置との差だけを知らせる。脇と股の切れ目も測る（measure で上書き、"auto":false で止める）
腕を上げた形：体の寸法から目標の形を作り、腕の角度に応じて混ぜる補正にする（correct.py、shape.py。"measure":{"form":false} で止める）
ウェイト：腕と胴、脚と腰は、切れ目から布の面に沿って測った道のりで分ける。関節には前後の中間を向く補助の骨を足す（assist.py）
歩き：足の接地点を一定の速さで後ろへ送り（滑らない）、股と膝の角度は 2 本の骨の逆算で決める（膝は必ず前に曲がる）"""
import bpy,json,math,os,sys,heapq,numpy as np; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from assist import assist,morph
from correct import build,limit4
from mathutils import Vector,Quaternion,Matrix
from mathutils.bvhtree import BVHTree
A=sys.argv[sys.argv.index('--')+1:]; C=json.load(open(A[0],encoding='utf8')); OUT=A[1]; S=C['height']; J={k:Vector(v)*S for k,v in C['joints'].items()}; G=C.get('walk') # 無ければ、骨とウェイトだけ入れて終わる
os.makedirs(OUT,exist_ok=True); tau=2*math.pi; X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)); sc=bpy.context.scene; sc.render.fps=24
M={o.name:o for o in bpy.data.objects if o.type=='MESH'}; KIND={**C.get('parts',{})}; mir=lambda v:Vector((-v.x,v.y,v.z))
# ── 測る：関節を断面の中心へ。脇と股の切れ目の高さ。手で書いた数字は、探し始める場所としてだけ使う
un=lambda v:np.array(v)/np.linalg.norm(v); ME=C.get('measure',{}); AUTO=ME.get('auto',True); kinds=lambda *k:[n for n in M if KIND.get(n) in k and not n.endswith('_R')]
def loops(name,c,d): # c を通り d に直角な面で切った輪：[(中心, 半径, 点)]
    me=M[name].data; P=np.array([v.co[:] for v in me.vertices]); t=(P-np.array(c))@np.array(d); X={}; adj={}; out=[]; seen=set()
    for p in me.polygons:
        v=list(p.vertices); h=[]
        for a,b in zip(v,v[1:]+v[:1]):
            if (t[a]>0)!=(t[b]>0): k=(min(a,b),max(a,b)); X[k]=P[a]+(P[b]-P[a])*t[a]/(t[a]-t[b]); h.append(k)
        if len(h)==2: adj.setdefault(h[0],[]).append(h[1]); adj.setdefault(h[1],[]).append(h[0])
    u=un(np.cross(d,[.3,.9,.1])); w=np.cross(d,u)
    for s in adj:
        L=[]; k=s
        while k is not None and k not in seen: seen.add(k); L.append(k); k=next((j for j in adj[k] if j not in seen),None)
        if len(L)<6: continue
        Q=np.array([X[j] for j in L]); o=Q.mean(0); x,y=(Q-o)@u,(Q-o)@w; x1,y1=np.roll(x,-1),np.roll(y,-1); cr=x*y1-x1*y; a=cr.sum()/2
        if abs(a)>1e-7*S*S: out.append((o+u*((x+x1)*cr).sum()/(6*a)+w*((y+y1)*cr).sum()/(6*a),math.sqrt(abs(a)/math.pi),Q))
    return out
def center(j,a,b,names): # 関節を、その部品の断面の中心へ寄せる。戻り値は半径（全高=1）
    best=None
    for n in names:
        q=J[j].copy(); r=None
        for _ in range(4):
            L=loops(n,q,un(un(q-J[a])+un(J[b]-q))); r=min(L,key=lambda l:np.linalg.norm(l[0]-np.array(q)),default=None)
            if r is None or np.linalg.norm(r[0]-np.array(J[j]))>.06*S: r=None; break
            q=Vector(r[0].tolist())
        if r is not None and (best is None or r[1]>best[1]): best=(q,r[1])
    if best is None: print(f'RESULT 測れない関節 {j}（書いた位置のまま使う）'); return None
    print(f'RESULT {j} を断面の中心へ {(best[0]-J[j]).length/S*100:.1f}%（全高比）動かした。太さの半径 {best[1]/S*100:.1f}%')
    if AUTO: J[j]=best[0]
    return best[1]/S
RA=center('elbow','shoulder','wrist',kinds('top','sleeve','body')) or .035; RL=center('knee','hip','ankle',kinds('pants','leg','suit','body')) or .05
ME.setdefault('cuff',.014)
if ME['cuff'] and kinds('hand') and kinds('top','sleeve'): # 手が別の部品のとき、手首の関節を袖口より外へ出す（全高比）。袖口の中にあると、手を曲げたとき、手が袖を突き抜け、手首が折り重なる
    d_=un(J['wrist']-J['elbow']); q_=[(Vector(v.co)-J['wrist']) for n in kinds('top','sleeve') for v in M[n].data.vertices if v.co.x>0]; e_=max(float(np.dot(q,d_)) for q in q_ if np.linalg.norm(np.array(q)-np.dot(q,d_)*np.array(d_))<.05*S and abs(np.dot(q,d_))<.1*S); x_=max(0,e_+ME['cuff']*S); J['wrist']=J['wrist']+(J['hand']-J['wrist']).normalized()*x_; ME.setdefault('wrist',(-.014,.03)); print(f'RESULT 手首の関節を、袖口の外へ {x_/S*100:.1f}%（全高比）動かした')
J['knee'].y+=ME.get('knee_at',0)*RL*S # 膝の軸を、太さの半径の何倍だけ後ろへ（＋）ずらすか
GAP=[] # 高さごとの、枝と胴のすき間の真ん中の x
def branch(name,lo,hi,mid): # 枝（腕・脚）の輪が胴と分かれている、いちばん高い所。mid：真ん中に胴の輪がある（脇）か、ない（股）か
    r=None; GAP.clear()
    for z in np.arange(lo,hi,.004):
        L=loops(name,(0,0,z*S),(0,0,1)); arm_=[l for l in L if l[0][0]>.012*S]; body=[l for l in L if abs(l[0][0])<=.012*S and l[1]>.02*S]
        if arm_ and bool(body)==mid: a=max(arm_,key=lambda l:l[1]); r=(float(z),float((a[2][:,0].min()+(max(l[2][:,0].max() for l in body) if mid else 0))/2/S),a); GAP.append(r[:2])
    return r
n=(kinds('suit','top','body') or [None])[0] # 背骨は、胴の厚みの真ん中。背中へ寄せると、前へ曲げたとき腹が縮み、反ったとき腹が伸びる
if AUTO and n and ME.get('spine_at',True):
    for j in('hips','spine','chest'):
        L=[l for l in loops(n,(0,0,J[j].z),(0,0,1)) if abs(l[0][0])<=.012*S]
        if L: l=max(L,key=lambda l:l[1]); y=l[2][np.abs(l[2][:,0])<.5*l[1],1]; y=float((y.min()+y.max())/2); print(f'RESULT 背骨 {j} を胴の厚みの真ん中へ {(y-J[j].y)/S*100:+.1f}%（全高比。＋は後ろ）'); J[j].y=y
EYE=C.get('eye',False); CUT={}; n=(kinds('top','body') or [None])[0]; SH0=J['shoulder'].copy(); HP0=J['hip'].copy()
b=branch(n,min(v.co.z for v in M[n].data.vertices)/S+.004,J['shoulder'].z/S,True) if n else None
b_top=bool(b)
if b:
    az,ax,l=b; CUT['gap']=list(GAP); tz=max(q[2][:,2].max() for q in loops(n,(ax*S,0,0),(1,0,0)))/S; CUT['armpit']=(ax,az); CUT['top']=tz
    if AUTO:
        sa=ME.get('shoulder_at',[0,.5]); z_=(az+sa[1]*(tz-az))*S; e_=J['elbow']; m_=(e_-J['wrist']); k_=m_.x/max(m_.z,1e-6) if m_.z>.3*m_.length else (l[0][0]-e_.x)/(l[0][2]-e_.z) # 腕の太さの真ん中を通る線を、脇と肩の上の間まで延ばした所
        v_=Vector((max(.5*ax*S,min((ax+.6*RA)*S,e_.x+k_*(z_-e_.z)))-sa[0]*RA*S,float(l[0][1]),z_)); print(f'RESULT 肩の関節 測った位置 {[round(x/S,3) for x in v_]} 絵で打った位置 {[round(x/S,3) for x in SH0]} 差 {(v_-SH0).length/S*100:.1f}%'); J['shoulder']=SH0 if EYE else v_
    print(f'RESULT 脇 x {ax:.3f} 高さ {az:.3f} 肩の上 {tz:.3f} 肩の関節 '+str([round(v/S,3) for v in J['shoulder']]))
else: CUT['armpit']=(J['shoulder'].x/S,J['shoulder'].z/S-2*RA); CUT['top']=J['shoulder'].z/S+RA; n and print('RESULT 脇が見つからない（腕と胴が分かれていない）')
n=(kinds('pants','suit','body') or [None])[0]; b=branch(n,J['knee'].z/S,J['hip'].z/S+.06,False) if n else None
if b: # 股の関節：正面は、股の付け根から斜め上 45 度の線が、脚の中心線と交わる所。上着が別にかぶさるときは、裾より下に置く（裾の中で腿が太ると突き抜ける）
    CUT['crotch']=b[0]; l=b[2]; HEM=min((v.co.z for k in kinds('top') for v in M[k].data.vertices),default=9e9)
    if AUTO: J['hip']=HP0 if EYE else Vector((float(l[0][0]),float(l[0][1])-.35*RL*S,float(min(max(J['hip'].z,(b[0]*S)+float(l[0][0])),max(HEM-.25*RL*S,b[0]*S))))); G and G.update(front=G['front']+(HP0.y-J['hip'].y)/S/G['stride']) # 股を前へ出した分、足も前に着く
    print(f'RESULT 股の高さ {b[0]:.3f} 股の関節 '+str([round(v/S,3) for v in J['hip']]))
else: CUT['crotch']=J['hip'].z/S-.8*RL
CUT['armpit']=tuple(ME.get('armpit',CUT['armpit'])); CUT['crotch']=ME.get('crotch',CUT['crotch']); CUT['groin']=ME.get('groin',.9)
w=lambda k,a:[v*(RA if k in('shoulder','elbow') else RL) for v in ME.get(k+'_w',a)]; WD=dict(shoulder=w('shoulder',[.6,1.2]),elbow=w('elbow',[1.5]),hip=[min(v,.38*(J['hip']-J['knee']).length/S) for v in w('hip',[.7,.9])],knee=[min(v,.44*(J['hip']-J['knee']).length/S) for v in w('knee',[.9])]) # 渡す幅は太さの半径の何倍か。短い脚では、ももの長さの .38 倍まで
CLR=Vector((.015*S,J['neck'].y,min(J['neck'].z-.02*S,J['shoulder'].z+.065*S))) # 鎖骨の根元は首元
PIT=Vector((CUT['armpit'][0]*S,J['shoulder'].y,CUT['armpit'][1]*S)); PITON=b_top and ME.get('pit',True) # 脇の補助の骨：腕を上げると、胴の脇の線と腕の下の線が交わる所まで、布を滑らせる
# ── 骨
BONES=[('root',Vector((0,0,0)),Vector((0,0,.08*S)),None),('hips',J['hips'],J['spine'],'root'),('spine',J['spine'],J['chest'],'hips'),('chest',J['chest'],J['neck'],'spine'),('neck',J['neck'],J['head'],'chest'),('head',J['head'],J['top'],'neck')]
for s,f in (('L',lambda v:v),('R',mir)):
    BONES+=[(f'thigh.{s}',f(J['hip']),f(J['knee']),'hips'),(f'shin.{s}',f(J['knee']),f(J['ankle']),f'thigh.{s}'),(f'foot.{s}',f(J['ankle']),f(J['ball']),f'shin.{s}'),(f'toe.{s}',f(J['ball']),f(J['toe']),f'foot.{s}'),
            (f'hip_h.{s}',f(J['hip']),f(J['hip']+(J['knee']-J['hip'])*.2),'hips'),(f'knee_h.{s}',f(J['knee']),f(J['knee']+(J['ankle']-J['knee'])*.2),f'thigh.{s}'),
            (f'clavicle.{s}',f(CLR),f(J['shoulder']),'chest'),(f'upper_arm.{s}',f(J['shoulder']),f(J['elbow']),f'clavicle.{s}'),(f'shoulder_h.{s}',f(J['shoulder']),f(J['shoulder']+(J['elbow']-J['shoulder'])*.2),f'clavicle.{s}'),(f'elbow_h.{s}',f(J['elbow']),f(J['elbow']+(J['wrist']-J['elbow'])*.2),f'upper_arm.{s}'),(f'forearm.{s}',f(J['elbow']),f(J['wrist']),f'upper_arm.{s}'),(f'hand.{s}',f(J['wrist']),f(J['hand']),f'forearm.{s}')]
from assist import NF; TW=ME.get('twist',True) # ひねりの骨：前腕に 3 本。手首へ向かって少しずつ回り、ひねりを 1 か所に集めない
if TW:
    for s,f in (('L',lambda v:v),('R',mir)):
        for n,a,b,u,p in ((f'fore_t{i}','elbow','wrist',.9*i/NF,'forearm') for i in range(1,NF+1)): d=J[b]-J[a]; BONES.append((f'{n}.{s}',f(J[a]+d*u),f(J[a]+d*(u+.1)),f'{p}.{s}'))
if PITON: BONES+=[(f'pit_h.{s}',f(PIT),f(PIT+Vector((0,0,.2*(J['shoulder']-PIT).length))),'chest') for s,f in (('L',lambda v:v),('R',mir))]
TL=[Vector(v)*S for v in C.get('tail',[])] # しっぽ：根元から先への点の列
BONES+=[(f'tail{i+1}',a,b,f'tail{i}' if i else 'hips') for i,(a,b) in enumerate(zip(TL,TL[1:]))]
if 'ear' in C: BONES+=[(f'ear.{s}',f(Vector(C['ear'][0])*S),f(Vector(C['ear'][1])*S),'head') for s,f in (('L',lambda v:v),('R',mir))]
SK=C.get('skirt') # スカート：前後左右の 4 本。脚が裾に当たる分だけ外へ押す（太ももの回転に引かせると裾がめくれ上がる）
if SK:
    for s,x in (('L',1.04*J['hip'].x/S),('R',-1.04*J['hip'].x/S)):
        for t,y in (('f',SK['front']),('b',SK['back'])): h=Vector((x,y*.8,SK['top']))*S; BONES.append((f'skirt_{t}.{s}',h,Vector((x,y,SK['hem']))*S,'hips'))
ad=bpy.data.armatures.new('rig'); arm=bpy.data.objects.new('rig',ad); sc.collection.objects.link(arm); bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='EDIT')
for n,h,t,p in BONES: b=ad.edit_bones.new(n); b.head=h; b.tail=t; b.parent=ad.edit_bones[p] if p else None; b.use_deform=n!='root'
bpy.ops.object.mode_set(mode='OBJECT'); HEAD={n:h.copy() for n,h,_,_ in BONES}; TAIL={n:t.copy() for n,_,t,_ in BONES}
# ── ウェイト：骨の列に沿った位置で決め、関節の前後でなめらかに渡す。最後に面のつながりでならす
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def chain(P,names,widths): # 関節 i の前後 width でとなりの骨へ渡す
    W={}; left=np.ones(len(P))
    for i,n in enumerate(names):
        if i+1<len(names):
            a=HEAD[names[i+1]]; d=((TAIL[n]-HEAD[n]).normalized()+(TAIL[names[i+1]]-a).normalized()).normalized(); k=ss((P-np.array(a))@np.array(d),-widths[i]*S,widths[i]*S); W[n]=left*(1-k); left=left*k
        else: W[n]=left
    return W
def signed(name,P,inside): # 切れ目の線から、布の面に沿って測った道のり。枝（腕・脚）の側が＋。まっすぐの近さは使わないので、向かい合う布へ漏れない
    ad=[set() for _ in P]; g=np.full(len(P),9e9); h=[]
    for p in M[name].data.polygons:
        for i in p.vertices: ad[i].update(j for j in p.vertices if j!=i)
    for i in range(len(P)):
        for j in ad[i]:
            if inside[i]!=inside[j]: g[i]=min(g[i],float(np.linalg.norm(P[i]-P[j]))/2)
        if g[i]<9e8: h.append((g[i],i))
    heapq.heapify(h)
    while h:
        v,i=heapq.heappop(h)
        if v>g[i]: continue
        for j in ad[i]:
            u=v+float(np.linalg.norm(P[i]-P[j]))
            if u<g[j]: g[j]=u; heapq.heappush(h,(u,j))
    return np.where(inside,g,-g)/S
def pit(name,P,s): # 脇の骨の受け持ち。脇の底から、布の面に沿って測った近さ
    a=np.array(HEAD[f'pit_h.{s}']); r=ME.get('pit_r',.75)*(J['shoulder']-PIT).length; ad=[{} for _ in P]
    for p in M[name].data.polygons:
        v=p.vertices[:]
        for i,j in zip(v,v[1:]+v[:1]): d=float(np.linalg.norm(P[i]-P[j])); ad[i][j]=d; ad[j][i]=d
    d0=np.linalg.norm(P-a,axis=1); g=np.full(len(P),9e9); h=[(float(d0[i]),int(i)) for i in np.argsort(d0)[:6]]
    for d,i in h: g[i]=d
    heapq.heapify(h)
    while h:
        d,i=heapq.heappop(h)
        if d>g[i]: continue
        for j,l in ad[i].items():
            if d+l<g[j] and d+l<r: g[j]=d+l; heapq.heappush(h,(d+l,j))
    return ME.get('pit_k',.5)*(1-ss(g,ME.get('pit_0',.1)*r,r))
def limb(P,a,h,b,w): # 前の骨・補助の骨・後ろの骨
    bi=un(un(TAIL[a]-HEAD[a])+un(TAIL[b]-HEAD[b])); u=(P-np.array(HEAD[b]))@bi/S; lo,hi=1-ss(u,-w,0),ss(u,0,w); return {a:lo,h:1-lo-hi,b:hi}
def arms(P,s): return limb(P,f'upper_arm.{s}',f'elbow_h.{s}',f'forearm.{s}',WD['elbow'][0])
def legs(P,s,foot): # もも・膝・すね（と足）
    W=limb(P,f'thigh.{s}',f'knee_h.{s}',f'shin.{s}',WD['knee'][0])
    if foot: a=HEAD[f'foot.{s}']; d=un(un(TAIL[f'shin.{s}']-HEAD[f'shin.{s}'])+un(TAIL[f'foot.{s}']-a)); aw=C.get('ankle_w',.012)*S; k=ss((P-np.array(a))@d,-aw,aw); W={n:w*(1-k) for n,w in W.items()}; W[f'foot.{s}']=k
    return W
def collar(P): # 首にぴったり沿う襟は、肩ではなく首に付いていく。1＝首のすぐ外
    T=[BVHTree.FromPolygons([v.co[:] for v in M[n].data.vertices],[p.vertices[:] for p in M[n].data.polygons]) for n in M if KIND.get(n)=='head']
    return np.zeros(len(P)) if not T else 1-ss(np.array([min(t.find_nearest(p.tolist())[3] for t in T) for p in P])/S,.008,.02)
def clav(P): # 肩の上の布。脇の下と裾には付けない
    az,tz=CUT['armpit'][1],CUT['top']; x,z=P[:,0]/S,P[:,2]/S; sx=J['shoulder'].x/S; x0=max(.1*sx,min(.8*NECK,.5*sx)); r0=min(max(1.1*NECK,.3*sx),.45*sx); k=ss(z,az,az+.5*(tz-az))*(1-collar(P))*(1-ss(z,J['neck'].z/S-.015,J['neck'].z/S+.005)*(1-ss(np.hypot(x,P[:,1]/S-J['neck'].y/S),r0,r0+.02))); k=k*(1-ss(z,J['neck'].z/S,J['neck'].z/S+.5*(J['head'].z-J['neck'].z)/S)) if kinds('body') else k; return {s:ss(q*x,x0,x0+.1*sx)*k for s,q in (('L',1),('R',-1))}
def torso(W,P,tot): # 胴の残りを、鎖骨と分ける
    c=clav(P); r=1-c['L']-c['R']; return {**{n:w*(1-tot)*(r if n in('spine','chest','neck') else 1) for n,w in W.items()},**{f'clavicle.{s}':(W['spine']+W['chest']+W['neck'])*c[s]*(1-tot) for s in 'LR'}}
def crotch(P,foot=False): # 股の切れ目は、股の内側から腰骨へ上がる線
    x,z=P[:,0]/S,P[:,2]/S; o_=(CUT['crotch']+J['hip'].z/S)/2 if not ME.get('cut') else CUT['crotch']+(J['hip'].z/S-CUT['crotch'])*ME['cut'][0]; k_=CUT['groin'] if not ME.get('cut') else (o_-CUT['crotch']+ME['cut'][1]*J['hip'].x/S)/(J['hip'].x/S); g=o_+(np.abs(x)-J['hip'].x/S)*k_-z; w0,w1=WD['hip']; al,th=ss(g,-w0,w1*.5),ss(g,0,w1); W={}
    for s,q in (('L',1),('R',-1)): sd=ss(q*x,-C.get('split',.004),C.get('split',.004)); W[f'hip_h.{s}']=(al-th)*sd; W.update({n:w*th*sd for n,w in legs(P,s,foot).items()})
    return W,al
def arm_cut(name,P,x,z): # 腕の受け持ちと、胴から取り分ける割合
    tot=np.zeros(len(P)); add={}; (ax,az),(w0,w1)=CUT['armpit'],WD['shoulder']; sx,sz=J['shoulder'].x/S,J['shoulder'].z/S
    for s,q in (('L',1),('R',-1)):
        gz,gx=zip(*CUT.get('gap',[(az,ax)])); g=signed(name,P,q*x>np.where(z>az,ax+(z-az)*(sx-ax)/(sz-az),np.interp(z,gz,gx))); al,ar=ss(g,-w0,w1*.5),ss(g,0,w1); tot+=al; add[f'shoulder_h.{s}']=al-ar; add.update({n:w*ar for n,w in arms(P,s).items()})
    return add,tot
_h=[l for n in M if KIND.get(n)=='head' for l in loops(n,CLR,(0,0,1))]; NECK=max((float(abs(l[2][:,0]).max()) for l in _h),default=0)/S; TOPW={}
for n in kinds('body'): NECK=min([max(float(abs(l[2][:,0]).max()) for l in L_) for z_ in np.linspace(J['neck'].z,J['head'].z+.02*S,12) if (L_:=[l for l in loops(n,(0,0,z_),(0,0,1)) if abs(l[0][0])<.02*S])],default=.05*S)/S; print(f'RESULT 首の太さの半径 {NECK*100:.1f}%')
def weights(name,P):
    z=P[:,2]/S; x=P[:,0]/S; kd=KIND.get(name)
    if kd in('head','face'):
        k=ss(z,*C['neck_z']) if kd=='head' else np.ones(len(P)); return {'neck':1-k,'head':k}
    if kd=='hair': # 肩に乗る髪は、下の服と一緒に動かす
        k=ss(z,*C['hair_z'])
        if not TOPW: return {'chest':1-k,'head':k}
        Q,W0=TOPW['v']; i=((P[:,None]-Q[None])**2).sum(2).argmin(1); c={s:sum(W0.get(f'{b}.{s}',np.zeros(len(Q))) for b in ('clavicle','shoulder_h','upper_arm'))[i] for s in 'LR'}; return {'head':k,'chest':(1-k)*(1-c['L']-c['R']),**{f'clavicle.{s}':(1-k)*c[s] for s in 'LR'}}
    if kd in('hand','shoe'):
        s=name[-1]
        if kd=='hand': h=HEAD[f'hand.{s}']; k=ss((P-np.array(h))@np.array((TAIL[f'hand.{s}']-h).normalized()),*(x*S for x in ME.get('wrist',(-.004,.016)))); return {f'forearm.{s}':1-k,f'hand.{s}':k}
        k=ss(-P[:,1],-J['ball'].y-.016*S,-J['ball'].y+.016*S); u=ss(z,*C['stub_z']); u=u*ss(P[:,1],J['ball'].y-.004*S,J['ankle'].y-.016*S) if C.get('stub_back') else u; return {f'shin.{s}':u,f'foot.{s}':(1-k)*(1-u),f'toe.{s}':k*(1-u)}
    if kd=='tail': n=[f'tail{i+1}' for i in range(len(TL)-1)]; return chain(P,n,[C['tail_w']]*len(n))
    if kd=='ear': s=name[-1]; h=np.array(HEAD[f'ear.{s}']); k=ss((P-h)@np.array((TAIL[f'ear.{s}']-HEAD[f'ear.{s}']).normalized()),0,C['ear_w']*S); return {'head':1-k,f'ear.{s}':k}
    if kd=='sleeve': # 根元は胴の中。肩より上は胸に付ける
        s=name[-1]; h,e=np.array(HEAD[f'upper_arm.{s}']),np.array(HEAD[f'forearm.{s}']); u=(P-h)@un(e-h)/S; w0,w1=C['shoulder_w']; al,ar=ss(u,-w0,w1*.5),ss(u,0,w1)
        R={f'clavicle.{s}':np.ones(len(P))}
        if TOPW: Q,W0=TOPW['v']; i=((P[:,None]-Q[None])**2).sum(2).argmin(1); R={n:v[i] for n,v in W0.items() if v[i].max()>.01} # 胴に差し込んだ端は、すぐ外の胴の布と同じ動きをさせる。鎖骨だけに付けると、腕を上げたとき胴から抜け出る
        W={n:v*(1-al) for n,v in R.items()}
        for n,v in {f'shoulder_h.{s}':al-ar,**{n:w*ar for n,w in arms(P,s).items()}}.items(): W[n]=W.get(n,0)+v
        return W
    if kd=='body': # 全身が 1 枚の面。頭・手・足先まで、骨の列に沿って渡す
        W=chain(P,['hips','spine','chest'],C['spine_w']); nk=ss(z,*C['collar_z'])*(np.abs(x)<.9*J['shoulder'].x/S); hd=ss(z,*C['neck_z'])*(np.abs(x)<.9*J['shoulder'].x/S); W['neck']=W['chest']*nk; W['chest']=W['chest']*(1-nk); A,tot=arm_cut(name,P,x,z); L,lg=crotch(P,True); W=torso(W,P,lg); W.update(L); W={n:w*(1-tot) for n,w in W.items()}; W['head']=W['neck']*hd; W['neck']=W['neck']*(1-hd)
        for s in 'LR':
            h=HEAD[f'hand.{s}']; k=ss((P-np.array(h))@np.array((TAIL[f'hand.{s}']-h).normalized()),-.35*RA*S,.6*RA*S); f=A[f'forearm.{s}']; A[f'forearm.{s}']=f*(1-k); A[f'hand.{s}']=f*k; f=W[f'foot.{s}']; k=ss(-P[:,1],-J['ball'].y-.016*S,-J['ball'].y+.016*S); W[f'foot.{s}']=f*(1-k); W[f'toe.{s}']=f*k
        W.update(A)
        if PITON:
            for s in 'LR': k=pit(name,P,s); W={n:w*(1-k) for n,w in W.items()}; W[f'pit_h.{s}']=k
        return W
    if kd=='suit': # 胴（腰・背・胸・首）と、股で左右に分かれる脚（もも・すね・足）
        W=chain(P,['hips','spine','chest'],C['spine_w']); nk=ss(z,*C['collar_z']); W['neck']=W['chest']*nk; W['chest']=W['chest']*(1-nk); L,al=crotch(P,True); W=torso(W,P,al); return {**W,**L}
    if kd=='leg': s=name[-1]; return legs(P,s,True)
    if kd=='skirt': # 上は腰、裾へ向かって専用の骨に少しずつ渡す
        y=P[:,1]/S-(SK['front']+SK['back'])/2; k=np.clip((SK['top']-z)/(SK['top']-SK['hem']),0,1); r=1.3*J['hip'].x/S; l=ss(x,-r,r); f,b_=k*ss(-y,0,r),k*ss(y,0,r); return {'hips':1-f-b_,'skirt_f.L':f*l,'skirt_f.R':f*(1-l),'skirt_b.L':b_*l,'skirt_b.R':b_*(1-l)}
    if kd=='pants': W,al=crotch(P); W['hips']=1-al; return W
    if kd=='top': # 腕と胴の切れ目は、脇から肩の関節へ上がる面
        W=chain(P,['hips','spine','chest'],C.get('spine_w',[.05,.05])); nk=ss(z,*C['collar_z'])*(np.abs(x)<.667*J['shoulder'].x/S); c=W['chest']; W['chest']=c*(1-nk); W['neck']=c*nk; add,tot=arm_cut(name,P,x,z)
        W={**torso(W,P,tot),**add}
        if PITON:
            for s in 'LR': k=pit(name,P,s); W={n:w*(1-k) for n,w in W.items()}; W[f'pit_h.{s}']=k
        return W
    raise SystemExit(f'部品 {name} の種類が分からない。設定の parts に書く')
def prune(w): w=np.maximum(w-np.sort(w,1)[:,-5:-4],0) if w.shape[1]>4 and ME.get('prune',True) else w; np.put_along_axis(w,np.argsort(-w,1)[:,4:],0,1); w[w<(.002 if ME.get('prune',True) else .01)]=0; return w/w.sum(1,keepdims=True) # GLB は 1 点につき骨 4 本まで
def spread(K,w,P): # 前腕の受け持ちを、骨に沿った位置で、ひねりの骨へ分ける
    K=list(K); w=w.T.tolist(); w=[np.array(v) for v in w]
    for s in 'LR':
        for a,N in ((f'forearm.{s}',((f'forearm.{s}',.1),*((f'fore_t{i}.{s}',.1+.8*i/NF) for i in range(1,NF+1)))),):
            if a not in K: continue
            v=w[K.index(a)]; L=TAIL[a]-HEAD[a]; u=(P-np.array(HEAD[a]))@np.array(L)/L.length_squared; x=[q for _,q in N]
            for i,(n,_) in enumerate(N):
                h=np.interp(u,x,np.eye(len(N))[i]); j=K.index(n) if n in K else None
                if j is None: K.append(n); w.append(v*h)
                else: w[j]=v*h
    return K,np.array(w).T
for n,o in sorted(M.items(),key=lambda t:KIND.get(t[0]) not in('top','suit')):
    me=o.data; P=np.array([v.co[:] for v in me.vertices]); W=weights(n,P); K=list(W); w=np.array([W[k] for k in K]).T; e=np.array([x.vertices[:] for x in me.edges]); deg=np.maximum(np.bincount(e.ravel(),minlength=len(P)),1)[:,None]
    for _ in range(C['relax'].get(n,0)): a=np.zeros_like(w); np.add.at(a,e[:,0],w[e[:,1]]); np.add.at(a,e[:,1],w[e[:,0]]); w=(w+a/deg)/2
    if KIND.get(n) in('top','suit','body'): # 襟は、ならした後でも肩に引かれないように戻す
        f=1-collar(P)*ss(P[:,2],CLR.z-.01*S,CLR.z+.01*S); a=[j for j,k in enumerate(K) if k[:-2] in('clavicle','shoulder_h','upper_arm')]; rm=(w[:,a]*(1-f)[:,None]).sum(1); w[:,a]*=f[:,None]; c,d=K.index('chest'),K.index('neck'); r=w[:,d]/np.maximum(w[:,c]+w[:,d],1e-9); w[:,c]+=rm*(1-r); w[:,d]+=rm*r
    w=prune(w)
    if KIND.get(n) in('top','suit','body'): TOPW['v']=(P,dict(zip(K,w.T)))
    if TW: K,w=spread(K,w,P); w=prune(w)
    for j,k in enumerate(K):
        g=o.vertex_groups.new(name=k)
        for i in np.flatnonzero(w[:,j]>0): g.add([int(i)],float(w[i,j]),'REPLACE')
    o.parent=arm; m=o.modifiers.new('Armature','ARMATURE'); m.object=arm # 細分化 → 骨 の順（書き出した GLB と同じ変形になる）
if ME.get('correct',12) and PITON:
    for n,o in M.items():
        if KIND.get(n) in('top','suit','body'): build(o,arm,ME.get('correct',12),ME.get('round',(1,-6)),ME.get('form',{}) if KIND[n]!='suit' and not kinds('sleeve') else None) # 袖が胴と別の部品（suit と sleeve）なら、胴と腕をつなぐ形は作らず、布をならすだけ
# ── 姿勢：世界の向きで決めた回転を、骨の持つ値に直す
def q(ax,deg): return Quaternion(ax,math.radians(deg))
def pose(R,hips,LOC={},frame=None): # R：骨ごとの、元の姿勢からの回転（世界の向き）。書いていない骨は親と同じ
    F={}; ex,sc_,lc=assist({k:np.array(v.to_matrix()) for k,v in R.items()},DIR0,HEAD); R={**R,**{k:Matrix(v.tolist()).to_quaternion() for k,v in ex.items()}}
    for n,v in sc_.items(): arm.pose.bones[n].scale=(v,1,v)
    for n,_,_,p in BONES:
        F[n]=R[n] if n in R else (F[p] if p else Quaternion()); r=arm.pose.bones[n]; B=r.bone.matrix_local.to_quaternion(); d=(F[p].inverted() if p else Quaternion())@F[n]; r.rotation_mode='QUATERNION'; k=B.inverted()@d@B
        if k.dot(r.rotation_quaternion)<0: k.negate()
        r.rotation_quaternion=k; r.location=B.inverted()@hips if n=='hips' else B.inverted()@(F[p].inverted()@LOC[n]) if n in LOC else B.inverted()@Vector(lc[n]) if n in lc else Vector()
    morph(arm,{n:np.array(v.to_matrix()) for n,v in F.items()},frame)
DIR0={n:un(TAIL[n]-HEAD[n]) for n in TAIL}
def turn(a,b): return a.rotation_difference(b)
if not G:
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/rig.blend'); print('RESULT 歩きの設定が無いので、骨とウェイトだけ入れた'); sys.exit(0)
L1,L2=(J['knee']-J['hip']).length,(J['ankle']-J['knee']).length; _s=[v.co.y for v in M['Shoe_L'].data.vertices if v.co.z<.010*S]; HEEL=Vector((J['ankle'].x,max(_s),0)); BALL=Vector((J['ball'].x,J['ball'].y,0)); ANK=J['ankle']; REACH=[]
N,ST,STR=G['frames'],G['stance'],G['stride']*S
def her(p0,p1,v0,v1,t): return p0*(2*t**3-3*t*t+1)+v0*(t**3-2*t*t+t)+p1*(3*t*t-2*t**3)+v1*(t**3-t*t)
_x=np.arange(240)/240; _f=np.fft.rfft(np.interp(_x,*zip(*G['pitch']))); _y=np.fft.irfft(_f*np.exp(-(np.arange(len(_f))/9)**2),240); _y=np.r_[_y,_y[:1]] # 足の傾きの表を丸い曲線に
pitch=lambda p:float(np.interp((p%1)*240,np.arange(241),_y))
_v=np.array([v.co[:] for v in M['Shoe_L'].data.vertices if v.co.z<.05*S]); _t=_v[:,1]<BALL.y
def low(th,toe): # 靴底のいちばん低い点（足首から見た高さ）。床に沈まず浮かないように、足首の高さをこれで決める
    a,b=math.radians(-th),math.radians(-th-toe); d=_v-np.array(ANK); h=d[:,1]*math.sin(a)+d[:,2]*math.cos(a); e=_v-np.array(J['ball']); g=np.array(J['ball']-ANK); h[_t]=(g[1]*math.sin(a)+g[2]*math.cos(a)+e[:,1]*math.sin(b)+e[:,2]*math.cos(b))[_t]; return h.min()
def foot(p): # p=0 でかかとが着く。戻り値：足首の位置（横は元のまま）, 足の傾き（＋＝つま先上げ）, つま先の曲がり
    p%=1; th=pitch(p)
    def contact(pp,th):
        piv=HEEL if th>0 else BALL; r=q(X,-th)@(ANK-piv); return Vector((ANK.x,-G['front']*STR+STR*pp+piv.y-HEEL.y+r.y,-low(th,max(0,-th)*G['toe'])))
    if p<=ST: return contact(p,th),th,max(0,-th)*G['toe']
    u=(p-ST)/(1-ST); e=1e-3; a0,a1=contact(ST,pitch(ST)),contact(0,pitch(0)); v0=(a0-contact(ST-e,pitch(ST-e)))/e*(1-ST); v1=(contact(e,pitch(e))-a1)/e*(1-ST); a=her(a0,a1,v0,v1,u); a.z+=G['lift']*S*math.sin(math.pi*u)**2; toe=max(0,-th)*G['toe']*max(0,1-(p-ST)/.12)
    a.z=max(a.z,G['clear']*S*math.sin(math.pi*u)-low(th,toe)) # 振り出す足が床をこすらない
    return a,th,toe
def walk(f,DROP=None):
    DROP=drop if DROP is None else DROP
    p=f/N; a=tau*p; R={}; LOC={}; c2=math.cos(2*a-tau*G['bob_phase']*2)
    hips=Vector((G['sway']*S*math.sin(a+tau*.02),G['lean_y']*S,-DROP*S-G['bob']*S*c2)); yaw=G['pelvis_yaw']*math.cos(a); roll=G['pelvis_roll']*math.sin(a)
    R['hips']=q(Z,-yaw)@q(Y,roll)@q(X,G['tilt']); R['spine']=q(Z,yaw*.2)@q(Y,-roll*.3)@q(X,G['tilt']*.8); R['chest']=q(Z,G['chest_yaw']*math.cos(a))@q(Y,-roll*.5)@q(X,G['tilt']*.6+.6*c2); R['neck']=q(Z,G['chest_yaw']*.4*math.cos(a))@q(X,1); R['head']=q(X,G.get('nod',.8)*math.cos(2*a-tau*G['bob_phase']*2-.6))@q(Y,G.get('head_roll',0)*math.sin(a-.5))
    for i in range(len(TL)-1): R[f'tail{i+1}']=R['hips']@q(Z,G['tail_yaw'][i]*math.cos(a-.9*(i+1)))@q(X,G['tail_bob'][i]*math.cos(2*a-.8*(i+1))) # しっぽ：先ほど遅れて大きく振れる
    if 'ear' in C:
        for s,sg in (('L',1),('R',-1)): R[f'ear.{s}']=R['head']@q(X,G['ear_bob']*math.cos(2*a-1.6))
    for s,sg,ph in (('L',1,0),('R',-1,.5)): # L：a=0 で左かかと着地
        an,th,toe=foot(p+ph); an.x*=sg; h=J['hips']+hips+R['hips']@((J['hip'] if sg>0 else mir(J['hip']))-J['hips']); d=an-h; D=d.length; REACH.append(D/(L1+L2)); D=min(D,(L1+L2)*.9995); d.normalize(); fw=(Vector((0,-1,0))+d*d.y).normalized(); ca=(L1*L1+D*D-L2*L2)/(2*L1*D); kn=h+d*(L1*ca)+fw*(L1*math.sqrt(max(0,1-ca*ca))); an=h+d*D
        if SK: # 裾の高さでの脚の前後の面と、スカートの前後の面を比べ、はみ出す分だけなめらかに押す
            hz=SK['hem']*S+hips.z; t=min(1,(h.z-hz)/(h.z-kn.z)); y=h.y+(kn.y-h.y)*t; g=SK['gap']*S; soft=lambda v:g*math.log(1+math.exp(v/g))
            LOC[f'skirt_f.{s}']=Vector((0,-soft((SK['front']*S+hips.y)-(y-SK['leg'][0]*S)+g),0)); LOC[f'skirt_b.{s}']=Vector((0,soft((y+SK['leg'][1]*S)-(SK['back']*S+hips.y)+g),0))
        R[f'thigh.{s}']=turn(TAIL[f'thigh.{s}']-HEAD[f'thigh.{s}'],kn-h); R[f'shin.{s}']=turn(TAIL[f'shin.{s}']-HEAD[f'shin.{s}'],an-kn); R[f'foot.{s}']=q(X,-th); R[f'toe.{s}']=q(X,-th-toe)
        c=lambda lag:math.cos(a+tau*(ph-G['arm_lag']-lag)); in_=q(Y,sg*G['arm_in']); sw=G['arm_swing']*c(0)+G['arm_back']; el=G['elbow']+G['elbow_swing']*(1-c(.04))/2 # 腕は同じ側の脚と反対に振る。＋＝後ろ
        R[f'upper_arm.{s}']=R['chest']@q(X,sw)@in_; R[f'forearm.{s}']=R['chest']@q(X,sw-el)@in_; R[f'hand.{s}']=R['chest']@q(X,sw-el-3+4*c(.12))@in_
    return R,hips,LOC
lo,hi=-.02,.12 # 腰の高さ：脚がいちばん伸びる瞬間に、長さの reach 倍になるところ（中腰にも、突っ張りにもならない）
for _ in range(18):
    drop=(lo+hi)/2; REACH.clear(); [walk(f) for f in range(N)]
    if max(REACH)>G['reach']: lo=drop
    else: hi=drop
arm.animation_data_create(); act=bpy.data.actions.new('Walk'); arm.animation_data.action=act
for f in range(N+1):
    pose(*walk(f%N),frame=f+1)
    for b in arm.pose.bones:
        b.keyframe_insert('rotation_quaternion',frame=f+1)
        if b.name[-4:-2]=='_h': b.keyframe_insert('scale',frame=f+1)
        if b.name=='hips' or b.name[:5] in('skirt','pit_h'): b.keyframe_insert('location',frame=f+1)
sc.frame_start,sc.frame_end=1,N
print(f"RESULT 脚の伸び 最大 {max(REACH)*100:.1f}% 最小 {min(REACH)*100:.1f}%（100%＝まっすぐ） 腰を下げた量 {drop*S*1000:.0f}mm 1歩 {STR/2:.2f}m 速さ {STR/N*24:.2f}m/s")
json.dump(dict(N=N,STR=STR,ST=ST),open(f'{OUT}/walk.json','w'))
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/rig.blend')
for o in M.values(): # 補正（モーフ）は修飾を適用する書き出しでは消えるので、先に細分化を済ませる
    bpy.context.view_layer.objects.active=o
    for m in list(o.modifiers):
        if m.type!='ARMATURE': bpy.ops.object.modifier_apply(modifier=m.name)
    limit4(o)
from glb_out import export; export(f'{OUT}/rig.glb') # 補正の動きと面の向きを、抜けなく書く
