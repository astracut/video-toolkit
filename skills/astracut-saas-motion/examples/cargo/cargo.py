"""Cargo teaser. One roll of tape lays the day, takes a late row back, lays it anew and is the C of the name.
  python -X utf8 cargo.py NAME [x] [SAMPLES] --root WORK      x = export, SAMPLES = 6 (2 for a draft)
Frames below are film frames, places are world px (one row of tape is 150 high)."""
import math, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from film import *
OUT, HERO, TRUCK, PAN, SOFT = [.1, .9, .2, 1], [.5, 0, 0, 1], [.7, 0, .1, 1], [.3, 0, .05, 1], [.4, 0, .2, 1]   # what this film was timed with; a new film takes film.py's (gentler) and longer moves
MOD="studio.cargo.tape/world"
END=896
def width(t,fs,font="ExtraBold",sp=0.0): return text_w(t,fs,"Inter "+font,sp)
def put(c,t,x,band,cap,font="ExtraBold",sp=-.02,**k):
    """one line of the print: x in world px, band = row of tape, cap = height of a capital in world px"""
    fs=cap*2/.601; return c.text(t,x=x*2+width(t,fs,font,sp)/2,y=30+300*band+150-1080,size=fs,font="Inter "+font,spacing=sp,**k)
# ---- the path of the tape ----
H,P,XR,LEAD=75.0,196.0,820.0,2600.0; L0=LEAD+XR; STEP=2*XR+P; R=122.0
def along(s):
    """path length -> x, y, heading (degrees). The roll swings round a corner instead of snapping."""
    if s<L0: k,t=0,s-LEAD
    else:
        j=int((s-L0)//STEP); r=s-L0-j*STEP; d=1 if j%2==0 else -1
        if r<P:
            u=r/P; return d*XR, (j-3)*P+r, 90-d*90*math.cos(math.pi*u)*(1)
        k,t=j+1,-XR+(r-P)
    d=1 if k%2==0 else -1
    return d*t,(k-3)*P,0 if d>0 else 180
def sx(x,row=0):
    if row==0: return LEAD+x
    d=1 if row%2==0 else -1; return L0+(row-1)*STEP+P+XR+d*x
# ---- the film ----
GO,LAID=98,250                 # the second run of the roll: the whole board
LATE=278; PRESS=402; BACK=438; RUN=444
DRIFT=.5                         # px a frame: the board is live
OPEN,NEW=102,440                 # frames on which another print is loaded
HERO=-60+DRIFT*(LATE-166)        # where the late parcel stops (it lands on frame 166: FALL[0])
PILL=HERO+112+width("2 h late",66*2/.601,"ExtraBold",-.02)/2+34+118
S0,S1,S2=sx(-505),sx(292),sx(413,6)
head=Track((0,S0,[0.25,0.32,0.15,1]),(54,S1,LIN),(86,S1,[0.5,0,0.4,1]),(GO,S1-26,[0.42,0,0.3,1]),(LAID,S2))
TOUCH=HERO+182.0; FROM=TOUCH-8; CUTX=2505.0; X0=3560.0
rx=Track((RUN-76,1500,LIN),(PRESS+2,1240,[0.3,0,0.45,1]),(BACK,TOUCH,LIN),(RUN,TOUCH,[0.5,0,0.18,1]),(514,1500,LIN),(554,1500,[0.5,0,0.2,1]),(610,2400,LIN),(648,2400,[0.55,0,0.3,1]),(700,X0))
def roll(f):
    if f<RUN-76: return along(head.at(f))
    return rx.at(f),0.0,0.0
DOWN=708                         # the roll meets the floor with its whole side
_d=drop(DOWN,30,90,1.4)          # heavy: it comes back up a little, twice, and only then opens
tip=Track(*[(f,90-v*(1 if f<=DOWN else 3.2),c) for f,v,c in _d.k])
gap=Track((0,0,LIN),(724,0,[0.2,0.9,0.2,1]),(746,37))
fresh=lambda f: -20000.0 if f<RUN else min(rx.at(f),CUTX)
peel=lambda f: 20000.0 if f<PRESS+2 else max(TOUCH,min(rx.at(f),20000)) if f<BACK else TOUCH
flood=Track((0,0,LIN),(LATE,0,[0.3,0.1,0.2,1]),(LATE+34,1000,LIN),(BACK-8,1000,[0.4,0,0.6,1]),(BACK+14,0))
dark=Track((0,0,LIN),(LATE+4,0,SOFT),(LATE+44,1,LIN),(PRESS+54,1,LIN),(PRESS+55,0))
light=Track((0,0,LIN),(PRESS,60,LIN),(PRESS+2,190,[0.4,0.18,0.5,1]),(PRESS+48,2600))
word=Track((0,-800,LIN),(727,-800,[0.35,0,0.12,1]),(784,0))   # the rest of the name comes out from under the roll
pill=Track((0,0,LIN),(340,0,[0.2,0.7,0.3,1]),(353,1.05,SOFT),(362,1,LIN),(PRESS+10,1,[0.5,0,0.9,0.6]),(PRESS+19,0))
press=Track((0,0,LIN),(PRESS-4,0,SOFT),(PRESS,1,LIN),(PRESS+4,1,OUT),(PRESS+14,.2))
# ---- parcels: x, row, turn. The first one is the late one ----
BOX=[(-60,3,9),(-120,1,-6),(215,1,12),(-275,2,4),(140,2,-9),(-150,4,-5),(222,4,7),(-330,5,10),(40,5,-4)]
def when(x,row):
    s=sx(x,row); return next(f for f in range(GO,LAID+40) if head.at(f)>=s)
FALL=[max(when(x,k)+9,151+4*(i%3)) for i,(x,k,_) in enumerate(BOX)]     # not before the camera has left the first line: nothing falls across words that are being read
def box(i):
    x,k,t=BOX[i]; f0=FALL[i]; y=(k-3)*P; far=330.0
    m=.7+.25*(i%4); lift=drop(f0,18,1100,m)                                  # nine weights: a light one hops, a heavy one sits
    turn=Track((0,t+38,LIN),(f0-18,t+38,LIN),(f0,t+6/m,OUT),(f0+round(12+8*m),t))
    d=1 if k%2==0 else -1
    go=lambda f: x+DRIFT*max(0,min(f,LATE if i==0 else 550)-f0)*1.0
    if i: return go,lambda f:y,lift.at,turn.at
    x1=go(LATE); T2=t
    way=Track((LATE,x1,LIN),(BACK-3,x1,[0.1,0.8,0.3,1]),(BACK+4,x1-13,LIN),(RUN+2,x1-13,[0.5,0,0.2,1]),(530,545,LIN),(560,545,[0.45,0,0.16,1]),(622,2168))
    hop=Track((0,0,LIN),(RUN+2,0,[0.2,0.6,0.5,1]),(RUN+13,58,[0.5,0,0.8,0.6]),(RUN+24,0,LIN),(612,0,[0.2,0.6,0.5,1]),(624,56,[0.5,0,0.8,0.6]),(636,0))
    shake=lambda f: 5*math.sin((f-LATE)*.9)*math.exp(-(f-LATE)/9) if f>=LATE else 0
    tt=Track((0,t,LIN),(BACK-3,t,OUT),(BACK+6,t+7,LIN),(RUN+2,t+7,[0.4,0,0.3,1]),(478,-3,LIN),(560,-3,SOFT),(620,8))
    return (lambda f: go(f) if f<LATE else way.at(f)),(lambda f:y),(lambda f: lift.at(f) if f<LATE else hop.at(f)),(lambda f: turn.at(f) if f<LATE else tt.at(f)+shake(f))
# ---- camera: one journey. Places it rests: word, board, late row, new tape, delivery, name ----
def cam(*k): return Track(*k)
A,Bv,Cv,Dv,Ev,Fv=[0.35,0.1,0.1,1],[0.55,0,0.1,1],[0.62,0,0.14,1],[0.5,0,0.12,1],[0.45,0,0.2,1],[0.6,0,0.1,1]; Gv=[0.48,0,0.14,1]
NX=X0+346; NY=-96.0
cx=cam((0,-505,A),(62,-202,LIN),(94,-202,Bv),(240,58,LIN),(284,58,Cv),(348,(HERO+PILL)/2+27,LIN),(434,(HERO+PILL)/2+27,Dv),(514,1020,LIN),(554,1020,Ev),(618,2030,LIN),(650,2030,Fv),(716,X0+12),(728,X0+12,Gv),(794,NX))
cy=cam((0,-612,A),(62,-604,LIN),(94,-604,Bv),(240,96,LIN),(284,96,Cv),(348,0,LIN),(434,0,Dv),(514,-34,LIN),(554,-34,Ev),(618,-14,LIN),(650,-14,Fv),(716,-186),(728,-186,Gv),(794,NY))
cz=cam((0,math.log(2.75),A),(62,math.log(1.5),LIN),(94,math.log(1.5),Bv),(240,math.log(.85),LIN),(284,math.log(.85),Cv),(348,math.log(2.12),LIN),(434,math.log(2.12),Dv),(514,math.log(1.55),LIN),(554,math.log(1.55),Ev),(618,math.log(1.8),LIN),(650,math.log(1.8),Fv),(716,math.log(1.72),LIN),(728,math.log(1.72),Gv),(794,math.log(1.28)))
cw=cam((0,38,A),(64,21,LIN),(92,21,Bv),(232,-20,LIN),(280,-20,Cv),(340,0,LIN),(430,0,Dv),(508,22,LIN),(550,22,Ev),(614,-24,LIN),(648,-24,Fv),(710,0))
cp=cam((0,60,A),(64,46,LIN),(92,46,Bv),(232,44,LIN),(280,44,Cv),(340,15,LIN),(430,15,Dv),(508,50,LIN),(550,50,Ev),(614,52,LIN),(648,52,Fv),(710,0))
zoom=lambda f: math.exp(cz.at(f))
def world(D,samples):
    w=Comp("World",D,3840,2160); pr=Comp("Print on the tape",D,3840,2160); q0=680
    def big(t,x,y,cap,a,b,font="ExtraBold",sp=-.02):        # lines that come close to the lens: twice as large, their middle at x, y of the print
        pr.text(t,x=x-1920,y=y-1080,size=cap*4/.601,font="Inter "+font,spacing=sp,start=a,end=b)
    big("Every parcel,",1920,930,84,0,OPEN)
    put(pr,"Every parcel,",-770,0,84,start=OPEN,end=NEW)
    for i,(a,b) in enumerate([("Porto","13:05"),("Lisbon","14:20"),("Faro","15:10"),("Braga","15:45"),("Évora","16:30")]):
        put(pr,a,-740,i+1,58,font="SemiBold",start=OPEN,end=NEW)
        big(b,2970+830*(i%2)-width(b,58*3.6/.601,"SemiBold",-.02)/2,480+300*(i//2),58*.9,OPEN,q0,"SemiBold")
    put(pr,"one live board.",-770,6,84,start=OPEN,end=NEW)
    big("2 h late",3024,180,66,OPEN,q0); big("Reroute",3120,1980,38,OPEN,q0,"SemiBold",-.01)
    big("One click.",1110,630,84,NEW,q0); big("On time.",1110,1230,84,NEW,q0)
    # the name on the floor; it is read from the middle rows of the print
    cap=256.0; fs=cap*2/.601; tot=width("argo",fs,"ExtraBold",-.03)
    pr.text("argo",x=0,y=0,size=fs,font="Inter ExtraBold",spacing=-.03,start=718)
    g=w.group(pr)
    B=[box(i) for i in range(9)]
    base=dict(canvas=1080.0,samples=samples,focal=2600.0,roll_r=R,corner=XR,fresh_from=FROM,line1_x=1000.0,title_x=-770+width("Every parcel,",84*2/.601,"ExtraBold",-.02)/4,late_x=HERO+112+width("2 h late",66*2/.601,"ExtraBold",-.02)/4,line2_x=1842.0,flood_x=float(HERO),light_x=PILL,light_y=0.0,pill_x=PILL,pill_y=0.0,
              word_y=-203.0,word_from=X0,pane_x=-160.0,pane_y=-90.0,pane_soft=46.0)
    fn={"cam_x":cx.at,"cam_y":cy.at,"zoom":zoom,"yaw":cw.at,"pitch":cp.at,"head":head.at,"fresh_to":fresh,"roll_x":lambda f:roll(f)[0],"roll_y":lambda f:roll(f)[1],"box0_x":B[0][0]}
    keys=dict(fn); d=lambda q:(lambda f:q(f+.25)-q(max(0,f-.25)))
    for k in fn: keys["v_"+k]=d(fn[k])
    v=keys["v_fresh_to"]; keys["v_fresh_to"]=lambda f: 0 if abs(v(f))>400 else v(f)
    for k in ("v_roll_x","v_roll_y"): q=keys[k]; keys[k]=lambda f,q=q: 0 if abs(q(f))>300 else q(f)
    keys.update(roll_heading=lambda f:roll(f)[2],roll_spin=lambda f:math.degrees((head.at(f)/R)) if f<RUN-76 else math.degrees((rx.at(f)-X0)/R),roll_tip=tip,roll_gap=gap,peel=peel,flood=flood,dark=dark,light_r=light,pill_size=pill,pill_press=press,
        fresh_cut=lambda f: 1 if rx.at(f)>CUTX+60 else 0,word_x=lambda f:X0+GAP_C+tot/4+word.at(f),word_way=lambda f:.5*(word.at(f+.5)-word.at(f-.5)),word_on=lambda f:1 if f>=727 else 0,line2_to=B[0][0])
    keys["print_set"]=lambda f:0 if f<OPEN else 1 if f<NEW else 2
    for i,(a,b,c_,t) in enumerate(B):
        base[f"box{i}_y"]=float(b(0)); keys[f"box{i}_size"]=lambda f,i=i: 1.0 if f>=FALL[i]-18 else 0.0
        keys.update({f"box{i}_x":a,f"box{i}_lift":c_,f"box{i}_turn":t})
    w.mod(MOD,"Tape world",above=g,params=base,keys=keys); return w
CUT=next(f for f in range(630,720) if rx.at(f)>CUTX+60)
def layout():
    assert abs(box(0)[0](LATE)-HERO)<.5,(box(0)[0](LATE),HERO); print("late parcel at",round(HERO),"button at",round(PILL),"falls",FALL)
def screen(p,f):
    """world -> screen px from the middle"""
    a,b=math.radians(cw.at(f)),math.radians(cp.at(f)); z=zoom(f); x,y,h=p[0]-cx.at(f),p[1]-cy.at(f),p[2] if len(p)>2 else 0
    u=math.cos(a)*x+math.sin(a)*y; v=-math.sin(a)*math.cos(b)*x+math.cos(a)*math.cos(b)*y-math.sin(b)*h
    q=2600/z-(-(math.sin(a)*math.sin(b)*x-math.cos(a)*math.sin(b)*y-math.cos(b)*h))*-1
    return u*2600/q,v*2600/q
def film(samples=6):
    layout(); c=Comp("Cargo",END); c.group(world(END,samples),scale=.5)
    import ui
    cur=os.path.join(ROOT,"assets","cursor.png"); r=ui.render({"type":"cursor","size":100,"shadow":False,"outline_w":6,"fill":"#2C1847","outline":"#F5F0E8"},cur)
    X,Y=screen((PILL+34,16),PRESS); w0=r["display"][0]; x0,y0=X-r["tip"][0],Y-r["tip"][1]     # its point on the button. It comes and goes from below left, where nothing is written
    k=c.image("Pointer",cur,x=x0,y=y0,w=w0,start=PRESS-40,end=PRESS+30)
    c.keys(k,x=[(PRESS-40,x0-470,[0.2,0.5,0.15,1]),(PRESS-9,x0,LIN),(PRESS+8,x0,LEAVE),(PRESS+29,x0-480)],y=[(PRESS-40,y0+620,[0.2,0.7,0.15,1]),(PRESS-9,y0,LIN),(PRESS+8,y0,LEAVE),(PRESS+29,y0+760)],
           s=[(PRESS-4,1,SOFT),(PRESS,.93,SOFT),(PRESS+10,1)])
    # the last line is laid like the first, in reading order: a window as wide as the strip runs to the right, the strip inside runs back as fast, so the words stand still
    t="From late to on time."; fs=76; sp=-.012; tw=width(t,fs,"SemiBold",sp); W,Hh=math.ceil((tw+90+2*math.ceil(.3*fs)+4)/.9),124; left=screen((X0-R,0),END-1)[0]; y=screen((NX,NY+262),END-1)[1]
    s=Comp("Last line",END-LINE,W,Hh); strip=Comp("Strip",END-LINE,W,Hh)
    from PIL import Image, ImageDraw; f=os.path.join(ROOT,"assets","strip.png"); im=Image.new("RGBA",(W*2,Hh*2)); d=ImageDraw.Draw(im); e=round(tw+90)*2
    d.polygon([(0,8),(e,8)]+[(e-(14 if i%2 else 0),8+i*(Hh*2-16)/8) for i in range(9)]+[(e,Hh*2-8),(0,Hh*2-8)],fill="#2C1847"); im.save(f)
    strip.image("Tape",f,w=W); strip.text(t,x=45+tw/2-W/2,size=fs,font="Inter SemiBold",color="#F5F0E8",spacing=sp)
    q=s.group(strip); s.keys(q,x=[(0,W,RUN_OUT),(46,0)])
    g=c.group(s,x=left-W/2,y=y,start=LINE); c.keys(g,x=[(LINE,left-W/2,RUN_OUT),(LINE+46,left+W/2)]); LAST.update(x=left+45+tw/2,y=y,w=tw)
    lines(c); sounds(c); return c
LINE=764; RUN_OUT=[0.4,0,0.15,1]; GAP_C=112; LAST={}
def lines(c):
    """every line that must be read, whole and still from this frame on (motioncheck.py bar --reads measures how long)"""
    def at(t,x,y,cap,f,font="ExtraBold",kind="line"):
        w=width(t,cap*2/.601,font,-.02)/2; p=[screen((x+a*w/2,y+b*cap*.62),f) for a in (-1,1) for b in (-1,1)]; u=[q[0] for q in p]; v=[q[1] for q in p]
        c.read(t,f,(min(u)+max(u))/2,(min(v)+max(v))/2,max(u)-min(u),max(v)-min(v),kind)
    at("Every parcel,",-770+width("Every parcel,",84*2/.601,"ExtraBold",-.02)/4,-3*P,84,62); at("one live board.",-770+width("one live board.",84*2/.601,"ExtraBold",-.02)/4,3*P,84,LAID)
    at("2 h late",HERO+112+width("2 h late",66*2/.601,"ExtraBold",-.02)/4,0,66,350,kind="number"); at("One click.",1000,0,84,514); at("On time.",1842,0,84,618)
    c.read("From late to on time.",LINE+46,LAST["x"],LAST["y"],LAST["w"],70,"last")
def fastest(tr,a,b): return max(range(a,b),key=lambda f:abs(tr.at(f+.5)-tr.at(f-.5)))
def sounds(c):
    """name, film frame of its loudest moment, volume. One loud thing in a shot, the rest at least 6 dB lower."""
    F=sorted(FALL)
    L=[("draw",28,.42),("whoosh",fastest(head,GO,LAID),.34),("dull",F[1],.17),("dull",F[4],.15),("dull",F[8],.17),
       ("notify",LATE+3,.30),("pop",342,.13),("dull",PRESS-5,.20),("click",PRESS,.62),("whoosh_v",fastest(rx,PRESS+3,BACK),.26),("dull",BACK,.24),
       ("whoosh",fastest(rx,RUN,510),.32),("confirm",604,.18),("swipe",fastest(rx,555,615),.26),("shutter",CUT,.16),
       ("dull",DOWN,.52),("bloom",DOWN+6,.24),("pluck",726,.14),("airy",fastest(word,728,780),.22)]
    for n,f,v in L: c.sound(n,f,vol=round(v*1.7,3))
    print(len(L),"sounds",[(n,f) for n,f,_ in L])
if __name__=="__main__":
    a=sys.argv[1:]; name=a[0]; c=film(int(a[2]) if len(a)>2 else 6)
    p=os.path.join(ROOT,"out",name+".starcut.json"); save(c,p)
    if "x" in a: export(p,os.path.join(ROOT,"out",name+".mp4"))
