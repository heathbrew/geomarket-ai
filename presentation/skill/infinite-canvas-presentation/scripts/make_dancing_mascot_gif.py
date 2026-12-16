import math, random
from PIL import Image, ImageDraw
W=H=360; N=16; S=2
cols=[(255,0,128),(0,200,255),(255,220,0),(120,255,80),(170,80,255)]
frames=[]
for f in range(N):
    t=f/N*2*math.pi
    im=Image.new("RGB",(W*S,H*S),(18,10,40)); d=ImageDraw.Draw(im)
    s=lambda v:int(v*S)
    # floor tiles
    for i in range(6):
        for j in range(3):
            c=cols[(i+j+f//2)%5]
            d.rectangle([s(i*60),s(270+j*30),s(i*60+58),s(270+j*30+28)],fill=tuple(int(x*.55) for x in c))
    # beams
    for k in range(5):
        a=t+k*1.3; x=180+math.sin(a)*170
        d.polygon([(s(180),s(0)),(s(x-18),s(280)),(s(x+18),s(280))],fill=tuple(int(v*.35) for v in cols[k]))
    # disco ball
    d.line([s(180),0,s(180),s(30)],fill=(200,200,200),width=S*2)
    d.ellipse([s(150),s(30),s(210),s(90)],fill=(190,200,220))
    for i in range(12):
        a=t*2+i; x=180+math.cos(a)*22; y=60+math.sin(a*1.3)*20
        d.rectangle([s(x-4),s(y-4),s(x+4),s(y+4)],fill=cols[(i+f)%5])
    # hamster
    bob=math.sin(t*2)*10; sway=math.sin(t)*14; cx=180+sway; by=215+abs(bob)*-1
    fur=(235,170,90); belly=(255,225,180)
    d.ellipse([s(cx-62),s(by-50),s(cx+62),s(by+55)],fill=fur)
    d.ellipse([s(cx-38),s(by-18),s(cx+38),s(by+52)],fill=belly)
    # legs
    for sgn in(-1,1):
        d.ellipse([s(cx+sgn*30-14),s(by+45),s(cx+sgn*30+14),s(by+65+math.sin(t*2+sgn)*6)],fill=(250,190,200))
    # arms up alternating
    for sgn in(-1,1):
        up=math.sin(t*2+(0 if sgn>0 else math.pi))*25
        d.line([s(cx+sgn*50),s(by),s(cx+sgn*85),s(by-35-up)],fill=fur,width=S*14)
        d.ellipse([s(cx+sgn*85-9),s(by-44-up),s(cx+sgn*85+9),s(by-26-up)],fill=(250,190,200))
    # head
    hy=by-62
    d.ellipse([s(cx-48),s(hy-38),s(cx+48),s(hy+38)],fill=fur)
    for sgn in(-1,1):
        d.ellipse([s(cx+sgn*40-14),s(hy-50),s(cx+sgn*40+14),s(hy-24)],fill=fur)
        d.ellipse([s(cx+sgn*40-8),s(hy-44),s(cx+sgn*40+8),s(hy-28)],fill=(250,190,200))
    d.ellipse([s(cx-30),s(hy-2),s(cx+30),s(hy+30)],fill=belly)
    # sunglasses
    d.rectangle([s(cx-38),s(hy-14),s(cx-6),s(hy+4)],fill=(10,10,10))
    d.rectangle([s(cx+6),s(hy-14),s(cx+38),s(hy+4)],fill=(10,10,10))
    d.line([s(cx-6),s(hy-8),s(cx+6),s(hy-8)],fill=(10,10,10),width=S*3)
    d.ellipse([s(cx-6),s(hy+4),s(cx+6),s(hy+13)],fill=(230,100,120))
    d.arc([s(cx-14),s(hy+8),s(cx+14),s(hy+26)],20,160,fill=(90,40,40),width=S*2)
    # sparkles
    random.seed(f)
    for i in range(10):
        x=random.randint(0,W);y=random.randint(0,H//2)
        d.ellipse([s(x),s(y),s(x+4),s(y+4)],fill=cols[(i+f)%5])
    frames.append(im.resize((W,H),Image.LANCZOS).convert("P",palette=Image.ADAPTIVE,colors=128))
frames[0].save("hamster_disco.gif",save_all=True,append_images=frames[1:],duration=70,loop=0,disposal=2)
frames[0].convert("RGB").save("hamster_poster.png")
print("ok")
