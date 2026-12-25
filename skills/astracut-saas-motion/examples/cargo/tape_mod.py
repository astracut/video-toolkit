"""Writes the mod studio.cargo.tape: python -X utf8 tape_mod.py WORK/mods
The picture under the block is the print on the tape; world.glsl draws floor, tape, roll and parcels with one light."""
import json, os, sys
from PIL import Image, ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__))
ID="studio.cargo.tape"; d=os.path.join(sys.argv[1] if len(sys.argv)>1 else os.environ["STARCUT_MODS_DIR"],ID); os.makedirs(d,exist_ok=True)
hexa=lambda h:[round(int(h[i:i+2],16)/255,4) for i in (1,3,5)]+[1.0]
def F(i,n,v,lo,hi,g,unit=None): 
    p=dict(id=i,name=n,type="float",default=float(v),min=float(lo),max=float(hi),group=g)
    if unit: p["unit"]=unit
    return p
C=lambda i,n,v:dict(id=i,name=n,type="color",default=hexa(v),alpha=True,group="Colours")
W=20000
P=[F("cam_x","Looks at X",0,-W,W,"Camera","pixels"),F("cam_y","Looks at Y",0,-W,W,"Camera","pixels"),F("zoom","Zoom",1,.02,50,"Camera"),F("yaw","Around",0,-720,720,"Camera","degrees"),
   F("pitch","Tilt from above",0,0,85,"Camera","degrees"),F("turn","Turn of the picture",0,-360,360,"Camera","degrees"),F("focal","Lens",2600,300,20000,"Camera","pixels"),
   F("head","Tape laid (path length)",9000,0,40000,"Tape","pixels"),F("corner","Rows turn at X",820,100,4000,"Tape","pixels"),F("peel","Late row peeled back to X",W,-W,W,"Tape","pixels"),
   F("flood","Late colour reaches",0,0,W,"Tape","pixels"),F("flood_x","Late colour starts at X",0,-W,W,"Tape","pixels"),
   F("fresh_from","New tape from X",0,-W,W,"Tape","pixels"),F("fresh_to","New tape to X",-W,-W,W,"Tape","pixels"),F("fresh_cut","New tape is cut off",0,0,1,"Tape"),
   F("print_set","Print loaded: opening 0, board 1, new tape 2",1,0,2,"Tape"),F("title_x","Opening line, middle X",-375,-W,W,"Tape","pixels"),F("late_x","Late notice, middle X",300,-W,W,"Tape","pixels"),F("line1_x","First line on the new tape",900,-W,W,"Tape","pixels"),F("line2_x","Second line on the new tape",1800,-W,W,"Tape","pixels"),F("line2_to","Second line shown up to X",W,-W,W,"Tape","pixels"),
   F("roll_x","X",0,-W,W,"Roll","pixels"),F("roll_y","Y",0,-W,W,"Roll","pixels"),F("roll_lift","Lift",0,-W,W,"Roll","pixels"),F("roll_heading","Heading",0,-3600,3600,"Roll","degrees"),
   F("roll_tip","Tip over",0,0,90,"Roll","degrees"),F("roll_spin","Spin",0,-36000,36000,"Roll","degrees"),F("roll_gap","Mouth",0,0,170,"Roll","degrees"),F("roll_r","Radius (0 = none)",100,0,2000,"Roll","pixels"),
   F("pill_x","X",0,-W,W,"Button","pixels"),F("pill_y","Y",0,-W,W,"Button","pixels"),F("pill_size","Size",0,0,4,"Button"),F("pill_press","Pressed",0,0,1,"Button"),
   F("word_x","X",0,-W,W,"Word on the floor","pixels"),F("word_y","Y",0,-W,W,"Word on the floor","pixels"),F("word_from","Shown right of X",-W,-W,W,"Word on the floor","pixels"),F("word_way","Change of X",0,-W,W,"Word on the floor"),F("word_on","Shown",0,0,1,"Word on the floor")]
for i in range(9):
    P+=[F(f"box{i}_x","X",0,-W,W,f"Parcel {i+1}","pixels"),F(f"box{i}_y","Y",0,-W,W,f"Parcel {i+1}","pixels"),F(f"box{i}_lift","Lift",0,-W,W,f"Parcel {i+1}","pixels"),F(f"box{i}_turn","Turn",0,-3600,3600,f"Parcel {i+1}","degrees"),F(f"box{i}_size","Size (0 = none)",0,0,8,f"Parcel {i+1}")]
V=["cam_x","cam_y","zoom","yaw","pitch","turn","head","fresh_to","roll_x","roll_y","box0_x"]
P+=[F("v_"+v,"Change of "+v,0,-W,W,"Motion blur") for v in V]
P+=[F("sun","Window light",1,0,2,"Look"),F("dark","Room goes dark",0,0,1,"Look"),F("light_x","Light returns from X",0,-W,W,"Look","pixels"),F("light_y","Light returns from Y",0,-W,W,"Look","pixels"),F("light_r","Light reaches",0,0,W,"Look","pixels"),F("pane_x","Window X",0,-W,W,"Look","pixels"),F("pane_y","Window Y",0,-W,W,"Look","pixels"),F("pane_soft","Window softness",40,4,400,"Look","pixels"),dict(id="samples",name="Samples",type="int",default=16,min=1,max=64,keyframes=False,group="Look")]
P+=[C("floor","Floor","#EFADDF"),C("tape","Tape","#2C1847"),C("back","Back of the tape","#83519A"),C("hot","Late","#FF6800"),C("fresh","New tape","#2C1847"),C("ink","Ink","#2C1847"),C("paper","Print and labels","#F5F0E8"),C("kraft","Cardboard","#D9A56B")]
P+=[dict(id="canvas",name="Design height",type="float",default=1080.0,min=16.0,max=16384.0,unit="pixels",group="Setup")]
SIZE=[(62,46,64,1.0),(70,50,50,1.0),(48,44,74,.95),(58,48,42,1.05),(66,46,58,.97),(46,42,48,1.04),(72,52,40,1.0),(50,46,66,1.03),(60,44,52,.96)]
rad="* 0.0174532925"
R=f"""// One roll of tape, its floor and its parcels. Pixel values are for a picture of `canvas` lines.
fn frame(feature, ctx, p) {{
    let u = #{{ px: ctx.resolution[1].to_float() / p.canvas, sun: p.sun, samples: p.samples.to_float() }};
    u.cam_a = [p.cam_x, p.cam_y, p.zoom, p.focal];
    u.cam_b = [p.yaw {rad}, p.pitch {rad}, p.turn {rad}, 0.0];
    u.cam_va = [p.v_cam_x, p.v_cam_y, p.v_zoom, 0.0];
    u.cam_vb = [p.v_yaw {rad}, p.v_pitch {rad}, p.v_turn {rad}, 0.0];
    u.box_p = [{", ".join(f"[p.box{i}_x, p.box{i}_y, p.box{i}_lift, p.box{i}_turn {rad}]" for i in range(9))}];
    u.box_s = [{", ".join(f"[{float(a)} * p.box{i}_size, {float(b)} * p.box{i}_size, {float(c)} * p.box{i}_size, {float(s)}]" for i,(a,b,c,s) in enumerate(SIZE))}];
    u.box_v = p.v_box0_x;
    u.roll_p = [p.roll_x, p.roll_y, p.roll_lift, p.roll_heading {rad}];
    u.roll_k = [p.roll_tip {rad}, p.roll_spin {rad}, p.roll_gap {rad}, p.roll_r];
    u.roll_v = [p.v_roll_x, p.v_roll_y, p.v_head, p.v_fresh_to];
    u.tape = [p.head, p.fresh_to, p.peel, p.flood];
    u.tape2 = [p.flood_x, p.fresh_from, p.fresh_cut, p.corner];
    u.pill = [p.pill_x, p.pill_y, p.pill_size, p.pill_press];
    u.word_v = p.word_way;
    u.word = [p.word_x, p.word_y, p.word_from, p.word_on];
    u.pane = [p.pane_x, p.pane_y, p.pane_soft, 0.0];
    u.dim = [p.light_x, p.light_y, p.light_r, p.dark];
    u.says = [p.line1_x, p.line2_x, p.print_set, p.line2_to];
    u.title = [p.title_x, p.late_x, 0.0, 0.0];
    u.floor_c = p.floor; u.tape_c = p.tape; u.back_c = p.back; u.hot_c = p.hot; u.ink_c = p.ink; u.paper_c = p.paper; u.kraft_c = p.kraft; u.fresh_c = p.fresh;
    #{{ uniforms: u }}
}}
"""
gl="\n".join(l.rstrip() for l in open(os.path.join(HERE,"world.glsl"),encoding="utf-8").read().splitlines() if l.strip())+"\n"
man=dict(schema=1,runtime="rhai",id=ID,name="Cargo tape",version="1.0.0",api="^0.1",abi=1,license="MIT",
  description="A floor with one roll of packing tape: it lays rows, folds, carries parcels, takes a late row back and becomes a ring. The picture under it is the print on the tape.",
  features=[dict(id="world",kind="effect",name="Tape world",category="Cargo",default_duration=5.0,description="Everything can be keyed: camera, tape, roll, parcels, button.",params=P,
    render=dict(passes=[dict(id="main",type="shader",shader="world.glsl",inputs=[dict(name="source",source="source")])]))],shaders={"world.glsl":gl})
json.dump(man,open(os.path.join(d,"manifest.json"),"w",encoding="utf-8",newline="\n"),indent=1)
open(os.path.join(d,"main.rhai"),"w",encoding="utf-8",newline="\n").write(R)
im=Image.new("RGBA",(256,256),(239,173,223,255)); g=ImageDraw.Draw(im); g.ellipse((48,48,208,208),fill="#2C1847"); g.ellipse((92,92,164,164),fill="#EFADDF"); im.save(os.path.join(d,"icon.png"))
print(d,len(P),"parameters")
