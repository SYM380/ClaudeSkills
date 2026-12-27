"""共通ビューアを組み立てる。

python make.py <出力フォルダ> [--title 題名] [--fps 24] 名前=軽量.glb[,元の面数.glb] ...

- 参考動画を並べるとき（何本でも）：--ref "比べるモデルの名前=動画.mp4,動きの名前,始めのコマ,1周のコマ数,3Dの始まりと同じ瞬間のコマ,向き"。3D の 1 周と時刻を合わせて再生される。
  向きは、動画と同じ側から見る角度（題材が画面の左を向く動画は -90、右を向く動画は 90）。末尾に ,off を足すと最初は隠しておく
- 動きの名前と並べ方は GLB から自動で決まる。書き足す設定はない
- 元の面数の GLB は任意。ワイヤーフレームを開いたときだけ読み込まれ、面数もそちらで表示する
- 軽量版は scripts/web_glb.py で作る（5 万面ほど）
"""
import argparse, html, json, re, shutil
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("models", nargs="+"); ap.add_argument("--title", default="3Dビューア"); ap.add_argument("--fps", type=float, default=24); ap.add_argument("--ref", action="append", default=[])
a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); rows = []
def put(src, name):
    src, dst = Path(src), out / name
    if src.read_bytes()[:4] != b"glTF": raise SystemExit(f"GLB ではありません: {src}")
    if src.resolve() != dst.resolve(): shutil.copyfile(src, dst)
    return name, dst.stat().st_size
for i, spec in enumerate(a.models):
    name, files = spec.split("=", 1); light, _, full = files.partition(",")
    key = re.sub(r"[^a-z0-9_]+", "-", Path(light).stem.lower()).strip("-") or f"model{i + 1}"
    if any(r["file"] == key + ".glb" for r in rows): key += str(i + 1)
    row = {"name": name}; row["file"], row["bytes"] = put(light, key + ".glb")
    if full: row["full"], row["fullBytes"] = put(full, key + "_full.glb")
    rows.append(row)
def sheet(spec, of, many=len(a.ref) > 1): # 動画の 1 周を切り出し、背景を抜いて 1 枚に並べる（コマ送りを 3D とぴったり合わせるため）
    import av, numpy as np
    from PIL import Image
    f, clip, start, n, zero, yaw, *off = spec.split(","); start, n, zero = int(start), int(n), int(zero); c = av.open(f); fps = float(c.streams.video[0].average_rate)
    F = [x.to_ndarray(format="rgb24") for x in c.decode(video=0)]; F = [F[start + (zero - start + i) % n] for i in range(n)]
    bg = np.median(np.concatenate([x[:12].reshape(-1, 3) for x in F]), 0); A = [np.clip((np.abs(x.astype(float) - bg).max(2) - 10) / 24, 0, 1) for x in F]
    r = np.array([(a > .5).sum(1) > 3 for a in A]).any(0).nonzero()[0]; k = min(1, 640 / F[0].shape[0]); w, h = round(F[0].shape[1] * k), round(F[0].shape[0] * k); pad, cols = 4, 9
    x = np.array([(a > .5).sum(0) > 3 for a in A]).any(0).nonzero()[0]; x0, x1 = max(0, x[0] - 4), min(F[0].shape[1], x[-1] + 5); F = [q[:, x0:x1] for q in F]; A = [q[:, x0:x1] for q in A]; w = round((x1 - x0) * k) # 左右の余白は落とす
    s = Image.new("RGBA", (cols * (w + pad * 2), -(-n // cols) * (h + pad * 2)), (*map(int, bg), 0))
    for i, (x, a) in enumerate(zip(F, A)): s.paste(Image.fromarray(np.dstack([x, (a * 255).astype(np.uint8)])).resize((w, h), Image.LANCZOS), (i % cols * (w + pad * 2) + pad, i // cols * (h + pad * 2) + pad))
    name = "ref-" + Path(f).stem.lower() + ".webp"; s.save(out / name, quality=88, exact=True)
    return {"name": "参考動画" + (f"（{of}）" if many else ""), "of": of, "sheet": name, "bytes": (out / name).stat().st_size, "clip": clip.lower(), "n": n, "cols": cols, "w": w, "h": h, "pad": pad, "head": round(r[0] * k, 1), "foot": round((r[-1] + 1) * k, 1), "secs": round(n / fps, 4), "yaw": float(yaw), **({"off": True} if off else {})}
for spec in a.ref: of, _, rest = spec.partition("="); rows.insert([r["name"] for r in rows].index(of), sheet(rest, of))
(out / "models.json").write_text(json.dumps({"fps": a.fps, "models": rows}, ensure_ascii=False, indent=1, default=lambda v: v.item()), encoding="utf8")
page = (Path(__file__).parent / "index.html").read_text(encoding="utf8")
(out / "index.html").write_text(re.sub(r"<title>.*?</title>", lambda _: f"<title>{html.escape(a.title)}</title>", page, count=1), encoding="utf8", newline="\n")
print(out, [r["name"] for r in rows])
