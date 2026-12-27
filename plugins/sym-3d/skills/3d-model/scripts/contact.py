"""画像を番号付きで並べる。 python contact.py <出力.png> <列数> <画像…>（名前がそのまま札になる）"""
import sys,os; from PIL import Image,ImageDraw,ImageFont
out,n,*F=sys.argv[1:]; n=int(n); I=[Image.open(f).convert('RGB') for f in F]; w,h=I[0].size; f=ImageFont.load_default(26); s=Image.new('RGB',(w*n,h*-(-len(I)//n)),'white')
for k,(i,p) in enumerate(zip(I,F)): ImageDraw.Draw(i).text((6,4),os.path.splitext(os.path.basename(p))[0].split('_',1)[-1],font=f,fill=(200,0,0)); s.paste(i,(k%n*w,k//n*h))
s.save(out)
