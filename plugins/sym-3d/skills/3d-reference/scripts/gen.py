"""設定画を GPT の画像生成（Codex 経由）で作る。複数枚は同時に走る。
今いるフォルダの prompts/<プロンプト名>.txt を読み、candidates/ に保存する。
python -X utf8 gen.py <プロンプト名> <landscape|portrait|square> 出力名[,出力名...] 参照画像...
モデルは呼び出しごとに指定する（~/.codex/config.toml の既定に左右されないため）。"""
import sys,os,glob,json,subprocess,shutil,tempfile,time
from concurrent.futures import ThreadPoolExecutor,as_completed
LIMIT=150 # 秒。普段は1枚45秒ほど。固まったら自分が起動した分だけ止めて1回やり直す
MODEL=os.environ.get('CODEX_MODEL','gpt-6.1-sol')
CODEX=shutil.which('codex') or max(glob.glob(os.path.expandvars(r'%LOCALAPPDATA%\OpenAI\Codex\bin\*\codex.exe'))+glob.glob('/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex'),key=os.path.getmtime,default=None) or sys.exit('codex が見つからない。Codex アプリか CLI を入れてログインする')
RATIO=dict(landscape=1.5,portrait=1/1.5,square=1)
def fit(path,aspect,tmp,i):
    """無地の背景の設定画は、出力と同じ縦横比に余白で広げて渡す（比率が違うと、体が横に最大 6.5% 太った）。写真など背景が無地でない物はそのまま"""
    import numpy as np; from PIL import Image
    im=Image.open(path).convert('RGB'); a=np.asarray(im).astype(int); e=np.r_[a[:4].reshape(-1,3),a[-4:].reshape(-1,3),a[:,:4].reshape(-1,3),a[:,-4:].reshape(-1,3)]; bg=np.median(e,0); r=im.width/im.height; want=RATIO[aspect]
    if abs(r/want-1)<.02 or (np.abs(e-bg).sum(1)>30).mean()>.02: return os.path.abspath(path)
    W,H=(round(im.height*want),im.height) if r<want else (im.width,round(im.width/want)); o=Image.new('RGB',(W,H),tuple(int(v) for v in bg)); o.paste(im,((W-im.width)//2,(H-im.height)//2)); q=f'{tmp}/ref{i}.png'; o.save(q); return q
SIZE=dict(landscape='横長（1536x1024）',portrait='縦長（1024x1536）',square='正方形（1024x1024）')
def one(prompt,aspect,name,refs,retry=True):
    out=f'candidates/{name}.png'
    if os.path.exists(out): return f'{name}: 既にあるので作らない'
    text=open(f'prompts/{prompt}.txt',encoding='utf8').read()
    ask=f'スキルの説明書き（SKILL.md など）は読まずに、組み込みの画像生成ツールを今すぐ1回だけ呼んで画像を1枚生成してください。\nAPI キーやスクリプトは使わず、シェルコマンドも実行しないこと。生成後のファイル操作も不要です。\n画像の比率: {SIZE[aspect]}\n画像の内容: {text}\n生成が終わったら「完了」とだけ答えてください。'
    tmp=tempfile.mkdtemp(prefix='sheet-'); cmd=[CODEX,'exec','--skip-git-repo-check','--ephemeral','-s','read-only','-m',MODEL,'-c','model_reasoning_effort=low','-C',tmp,'--json']
    for i,r in enumerate(refs): cmd+=['-i',fit(r,aspect,tmp,i)]
    t=time.time()
    with open(tmp+'/in.txt','wb') as f: f.write(ask.encode())
    with open(tmp+'/in.txt','rb') as i,open(tmp+'/out.txt','wb') as o,open(tmp+'/err.txt','wb') as e:
        p=subprocess.Popen(cmd+['--','-'],stdin=i,stdout=o,stderr=e)
        try: p.wait(LIMIT)
        except subprocess.TimeoutExpired: subprocess.run(['taskkill','/T','/F','/PID',str(p.pid)],capture_output=True) if os.name=='nt' else p.kill(); p.wait(10)
    rd=lambda n:open(f'{tmp}/{n}.txt','rb').read().decode('utf8','replace'); ev=rd('out')
    tid=next((json.loads(l)['thread_id'] for l in ev.splitlines() if '"thread.started"' in l),None)
    imgs=sorted(glob.glob(os.path.expanduser(f'~/.codex/generated_images/{tid}/*.png')),key=os.path.getmtime) if tid else []
    if not imgs:
        if retry: print(f'{name}: {time.time()-t:.0f}秒で失敗、やり直す',flush=True); return one(prompt,aspect,name,refs,False)
        return f'{name}: 失敗 (exit {p.returncode})\n'+ev[-900:]+rd('err')[-400:]
    os.makedirs('candidates',exist_ok=True); shutil.copy(imgs[-1],out); return f'{name}: 完了 {time.time()-t:.0f}秒'
if __name__=='__main__':
    prompt,aspect,names=sys.argv[1:4]; names=names.split(',')
    with ThreadPoolExecutor(3) as ex:
        for f in as_completed([ex.submit(one,prompt,aspect,n,sys.argv[4:]) for n in names]): print(f.result(),flush=True)
