import sys; from PIL import Image
O,out,K,*N=sys.argv[1:]; K=int(K); R=[[Image.open(f'{O}/{n}_{i}.png').convert('RGB') for i in range(K)] for n in N]; w,h=R[0][0].size; s=Image.new('RGB',(w*K,h*len(N)))
for r,L in enumerate(R): [s.paste(i,(c*w,r*h)) for c,i in enumerate(L)]
s.resize((round(w*K*.75),round(h*len(N)*.75))).save(f'{O}/{out}.png')
