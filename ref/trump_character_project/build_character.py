import bpy, bmesh, math, os, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT='/home/claude/tr'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
S=450.0
def P(px,py,d=0): return Vector(((px-200)/S, d/S, (828-py)/S))
def act(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
def link(name,me,m=None):
    o=bpy.data.objects.new(name,me); sc.collection.objects.link(o)
    if m: me.materials.append(m)
    return o
def smooth(o):
    for f in o.data.polygons: f.use_smooth=True
    return o

# ---------- textures and materials ----------
rng=np.random.default_rng(3)
def noise(n,cells):
    g=rng.random((cells+1,cells+1)); g[-1]=g[0]; g[:,-1]=g[:,0]
    t=np.linspace(0,cells,n,endpoint=False); i=t.astype(int); f=t-i; f=f*f*(3-2*f)
    a=g[i][:,i]; b=g[i][:,i+1]; c=g[i+1][:,i]; d=g[i+1][:,i+1]
    return (a*(1-f)+b*f)*(1-f[:,None])+(c*(1-f)+d*f)*f[:,None]
def texture(name,hexcol,field):
    n=field.shape[0]; base=np.array([int(hexcol[i:i+2],16)/255 for i in (0,2,4)])
    rgba=np.ones((n,n,4),np.float32); rgba[...,:3]=np.clip(base*(1+field[...,None]),0,1)
    img=bpy.data.images.new(name,n,n,alpha=True); img.pixels=rgba.ravel()
    img.filepath_raw=f'{ROOT}/textures/{name}.png'; img.file_format='PNG'; img.save(); img.pack()
    return img

N=1024; yy,xx=np.mgrid[0:N,0:N]/N
weave=lambda f,a: a*(np.sin(xx*2*np.pi*f)*np.sin(yy*2*np.pi*f))+(noise(N,40)-.5)*.04
T_skin=texture('skin_basecolor','E5A983',(noise(N,8)-.5)*.07+(noise(N,64)-.5)*.05+(noise(N,256)-.5)*.03)
T_suit=texture('suit_basecolor','1B2745',weave(220,.10))
T_shirt=texture('shirt_basecolor','F2F3F5',weave(240,.012))
T_tie=texture('tie_basecolor','B5121B',.09*np.sin((xx+yy)*2*np.pi*120)+(noise(N,32)-.5)*.05)
T_leather=texture('leather_basecolor','17151A',(noise(N,96)-.5)*.25)
T_hair=texture('hair_basecolor','E5BE66',.16*(noise(N,200)-.5)+.14*(noise(N,12)-.5))
def mat(name,hexcol=None,tex=None,rough=.6,metal=0.0):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree
    b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if tex:
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=tex; nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
    else:
        c=[((int(hexcol[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]; b.inputs['Base Color'].default_value=(*c,1)
    return m
SKIN=mat('Skin',tex=T_skin,rough=.6); SUIT=mat('Suit',tex=T_suit,rough=.8); SHIRT=mat('Shirt',tex=T_shirt,rough=.75)
TIE=mat('Tie',tex=T_tie,rough=.5); LEATHER=mat('Leather',tex=T_leather,rough=.25); HAIR=mat('Hair',tex=T_hair,rough=.45)
BROW=mat('Brows','D9B572',rough=.7); WHITE=mat('EyeWhite','EFEAE6',rough=.3); IRIS=mat('Iris','5F89A8',rough=.2)
PUPIL=mat('Pupil','0D0A0A',rough=.15); LIP=mat('Lips','C9776A',rough=.45); MOUTH=mat('MouthLine','7A3B34',rough=.8)
GOLD=mat('Gold','D4A23A',rough=.3,metal=1.0); NAIL=mat('Nail','E3B0A0',rough=.35)
FR=mat('FlagRed','BF1F2F'); FW=mat('FlagWhite','FFFFFF'); FB=mat('FlagBlue','22316C')
BUTTON=mat('Button','10162A',rough=.3); SOLE=mat('Sole','0B0A0B',rough=.6)
# ---------- primitive helpers ----------
def mesh_from_bm(name,bm,m=None):
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return link(name,me,m)
def ellipsoid(name,c,r,m=None,sub=4):
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1)
    for v in bm.verts: v.co=Vector((v.co.x*r[0],v.co.y*r[1],v.co.z*r[2]))/S+c
    return smooth(mesh_from_bm(name,bm,m))
def tube(name,pts,radii,m=None,seg=20,caps=True,closed=False):
    """pts: world vectors, radii in pixels"""
    n=len(pts); V=[]; F=[]; prev=None
    for i,p in enumerate(pts):
        a=pts[(i-1)%n] if (closed or i>0) else p; b=pts[(i+1)%n] if (closed or i<n-1) else p
        t=(b-a).normalized()
        if prev is None:
            u=t.orthogonal().normalized()
        else:
            u=(prev-t*prev.dot(t)).normalized()
        prev=u; w=t.cross(u)
        for k in range(seg):
            an=2*math.pi*k/seg; V.append(p+(u*math.cos(an)+w*math.sin(an))*radii[i]/S)
    for i in range(n if closed else n-1):
        j=(i+1)%n
        for k in range(seg):
            F.append((i*seg+k,i*seg+(k+1)%seg,j*seg+(k+1)%seg,j*seg+k))
    if not closed and caps:
        F+= [tuple(range(seg))[::-1], tuple(range((n-1)*seg,n*seg))]
    me=bpy.data.meshes.new(name); me.from_pydata(V,[],F); me.update()
    o=link(name,me,m)
    return smooth(o)
def spline(pts,steps=8):
    out=[]; n=len(pts)
    for i in range(n-1):
        p0,p1,p2,p3=pts[max(i-1,0)],pts[i],pts[i+1],pts[min(i+2,n-1)]
        for s in range(steps):
            t=s/steps
            out.append(.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t**3))
    out.append(pts[-1]); return out
def lerp_list(vals,n):
    return list(np.interp(np.linspace(0,1,n),np.linspace(0,1,len(vals)),vals))
def soft(name,pts,radii,m=None,seg=20):
    s=spline(pts); return tube(name,s,lerp_list(radii,len(s)),m,seg)


parts=[]
def blob(c,r): parts.append(ellipsoid('b',c,r))
def limb(pts,radii):
    parts.append(soft('b',pts,radii)); blob(pts[0],(radii[0],)*3); blob(pts[-1],(radii[-1],)*3)
# head: broad face, heavy jaw and chin, soft fold under the chin
blob(P(200,153),(61,66,60)); blob(P(200,187,-10),(59,48,50))
blob(P(200,211,-18),(47,29,39)); blob(P(200,219,-41),(25,18,19)); blob(P(200,224,-8),(37,22,35))
for s in (-1,1):
    blob(P(200+s*31,184,-33),(21,19,20)); blob(P(200+s*36,204,-12),(17,19,26))
    blob(P(200+s*24,148,-52),(25,11,13))
    blob(P(200+s*63,171,9),(11,13,24)); blob(P(200+s*63,193,7),(7,9,9))
    blob(P(200+s*11,187,-62),(8,8,7))
limb([P(200,154,-58),P(200,170,-66),P(200,183,-74)],[6.5,7.5,8.5]); blob(P(200,184,-70),(10,11,9))
# neck and stocky torso
limb([P(200,215,6),P(200,285,6)],[39,45])
for s in (-1,1):
    limb([P(200+s*20,268,8),P(200+s*96,305,6)],[27,32]); blob(P(200+s*44,338,-14),(56,44,46))
blob(P(200,345,6),(97,63,80)); blob(P(200,400,0),(88,66,66)); blob(P(200,438,-8),(84,70,62))
blob(P(200,474,-6),(85,70,55)); blob(P(200,516,4),(86,66,48))
for s in (-1,1): blob(P(200+s*40,536,22),(48,48,46))
ARM={}; FING={}
for s,side in ((1,'L'),(-1,'R')):
    X=lambda px:200+s*px
    ARM[side]=[P(X(100),312,6),P(X(178),420,10),P(X(244),515,0)]
    sh,el,wr=ARM[side]
    limb([sh,sh.lerp(el,.45),el],[35,31,24]); limb([el,el.lerp(wr,.3),wr],[24,25,15]); blob(sh,(37,37,39))
    hip,knee,ank=P(X(42),548,4),P(X(52),675,0),P(X(60),788,8)
    limb([hip,hip.lerp(knee,.5),knee],[45,37,27]); limb([knee,knee.lerp(ank,.32),ank],[27,28,17])
    limb([P(X(61),797,10),P(X(65),806,-44)],[18,17])
    # open hand with five digits
    w=wr; u=(P(X(284),578)-P(X(244),515)).normalized(); out=Vector((-u.z,0,u.x))
    if out.x*s<0: out=-out
    H=lambda a,d,o=0: w+u*(a/S)+Vector((0,d/S,0))+out*(o/S)
    limb([w,H(20,0)],[15,18]); blob(H(25,0),(13,25,23))
    for name,d,L in (('index',-21,49),('middle',-7,54),('ring',7,50),('pinky',21,40)):
        pts=[H(36,d),H(36+L*.42,d*1.15,1),H(36+L*.74,d*1.22,0),H(36+L,d*1.27,-4)]
        FING[(name,side)]=pts; limb(pts,[7,6.4,5.8,5.2]); limb([w,pts[0]],[12,8])
    FING[('thumb',side)]=[H(12,-15),H(29,-37,-3),H(43,-46,-5),H(56,-50,-7)]
    limb(FING[('thumb',side)],[11,8.8,7,6])

bpy.ops.object.select_all(action='DESELECT')
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active=parts[0]; bpy.ops.object.join()
body=bpy.context.object; body.name='Body'; body.data.name='Body'
body.data.remesh_voxel_size=0.0038; bpy.ops.object.voxel_remesh()
md=body.modifiers.new('s','SMOOTH'); md.factor=.6; md.iterations=4; bpy.ops.object.modifier_apply(modifier='s')
vg=body.vertex_groups.new(name='torso_only')
vg.add([v.index for v in body.data.vertices if 250<v.co.z*S<560 and abs(v.co.x*S)<105],1,'REPLACE')
md=body.modifiers.new('s2','SMOOTH'); md.factor=.7; md.iterations=40; md.vertex_group='torso_only'; bpy.ops.object.modifier_apply(modifier='s2')
body.vertex_groups.clear()
vg=body.vertex_groups.new(name='cheeks')
vg.add([v.index for v in body.data.vertices if 165<828-v.co.z*S<255 and abs(v.co.x*S)<80 and not (abs(v.co.x*S)<15 and 828-v.co.z*S<195)],1,'REPLACE')
md=body.modifiers.new('s3','SMOOTH'); md.factor=.7; md.iterations=34; md.vertex_group='cheeks'; bpy.ops.object.modifier_apply(modifier='s3')
body.vertex_groups.clear()
bpy.ops.object.quadriflow_remesh(target_faces=32000,seed=1)
body.data.materials.clear(); body.data.materials.append(SKIN); smooth(body)
def uv(o):
    act(o); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15,island_margin=.005); bpy.ops.object.mode_set(mode='OBJECT')
uv(body)
# ---------- skeleton ----------
arm=bpy.data.armatures.new('Humanoid'); rig=link('Rig',arm); act(rig); bpy.ops.object.mode_set(mode='EDIT')
def bone(n,a,b,par=None,deform=True):
    e=arm.edit_bones.new(n); e.head=a; e.tail=b; e.use_deform=deform
    if par: e.parent=arm.edit_bones[par]
bone('root',P(200,828),P(200,828,50),deform=False)
bone('hips',P(200,540),P(200,485),'root'); bone('spine',P(200,485),P(200,400),'hips')
bone('chest',P(200,400),P(200,285),'spine'); bone('neck',P(200,285),P(200,235),'chest')
bone('head',P(200,235),P(200,90),'neck')
for s,side in ((1,'L'),(-1,'R')):
    sh,el,wr=ARM[side]
    bone('shoulder.'+side,P(200+s*20,290,4),sh,'chest')
    bone('upper_arm.'+side,sh,el,'shoulder.'+side); bone('forearm.'+side,el,wr,'upper_arm.'+side)
    bone('hand.'+side,wr,wr.lerp(FING[('middle',side)][0],.9),'forearm.'+side)
    for f in ('thumb','index','middle','ring','pinky'):
        pts=FING[(f,side)]; par='hand.'+side
        for j in range(3):
            n=f'{f}{j+1}.{side}'; bone(n,pts[j],pts[j+1],par); par=n
    X=lambda px:200+s*px
    bone('thigh.'+side,P(X(40),540,2),P(X(58),672,-4),'hips')
    bone('shin.'+side,P(X(58),672,-4),P(X(74),790,6),'thigh.'+side)
    bone('foot.'+side,P(X(74),790,6),P(X(79),806,-40),'shin.'+side)
    bone('toe.'+side,P(X(79),806,-40),P(X(80),808,-68),'foot.'+side)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); rig.select_set(True)
bpy.context.view_layer.objects.active=rig; bpy.ops.object.parent_set(type='ARMATURE_AUTO')
# fill any vertex that heat weighting missed with its nearest bone
def seg_d(p,b):
    a,c=b.head_local,b.tail_local; t=max(0,min(1,(p-a).dot(c-a)/(c-a).length_squared)); return (p-a.lerp(c,t)).length
deform=[b for b in arm.bones if b.use_deform]; missed=0
for v in body.data.vertices:
    if sum(g.weight for g in v.groups)<.01:
        b=min(deform,key=lambda b:seg_d(v.co,b)); missed+=1
        (body.vertex_groups.get(b.name) or body.vertex_groups.new(name=b.name)).add([v.index],1,'REPLACE')
print('body faces',len(body.data.polygons),'quads',sum(len(f.vertices)==4 for f in body.data.polygons),'unweighted fixed',missed)

def bind(o,boneName):
    o.vertex_groups.clear()
    o.vertex_groups.new(name=boneName).add(range(len(o.data.vertices)),1,'REPLACE')
    o.parent=rig; o.modifiers.new('Armature','ARMATURE').object=rig
    return o
def join(name,objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    if len(objs)>1: bpy.ops.object.join()
    o=bpy.context.object; o.name=name; o.data.name=name; return o


def dom(v):
    g=max(v.groups,key=lambda g:g.weight); return body.vertex_groups[g.group].name.split('.')[0]
def bvh(o):
    bm=bmesh.new(); bm.from_mesh(o.data); t=BVHTree.FromBMesh(bm); bm.free(); return t
def garment(name,m,keep,offset,cuts=(),vee=None,thick=2.0,neck=None):
    o=body.copy(); o.data=body.data.copy(); o.name=name; o.data.name=name; sc.collection.objects.link(o)
    bad={v.index for v in body.data.vertices if not keep(dom(v),v.co)}
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[i] for i in bad],context='VERTS'); bm.normal_update()
    for v in bm.verts: v.co+=v.normal*offset(v.co)/S
    for _ in range(16):
        bmesh.ops.smooth_vert(bm,verts=[v for v in bm.verts if not v.is_boundary],factor=.5,use_axis_x=True,use_axis_y=True,use_axis_z=True)
    for co,no in cuts:
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=co,plane_no=no,clear_inner=True)
    if neck:
        nx,ny=neck
        for co,no in ((P(200+nx,ny),Vector((1,0,0))),(P(200-nx,ny),Vector((1,0,0))),(P(200,ny),Vector((0,0,1))),(P(200,ny-20),Vector((0,0,1)))):
            bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=co,plane_no=no)
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if 828-f.calc_center_median().z*S<(ny if f.calc_center_median().y<0.01 else ny-20) and abs(f.calc_center_median().x*S)<nx],context='FACES')
    if vee:   # V opening: split along both edges, then remove the front faces inside
        top,bottom,half=vee
        for sx in (-1,1):
            a,b=P(200+sx*half,top),P(200,bottom); d=b-a
            bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=a,plane_no=Vector((-d.z,0,d.x)).normalized())
        def inside(f):
            c=f.calc_center_median(); py=828-c.z*S
            return c.y<0 and py<bottom and abs(c.x*S)<half*(bottom-py)/(bottom-top)
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if inside(f)],context='FACES')
    bm.to_mesh(o.data); bm.free(); o.data.materials.clear(); o.data.materials.append(m); act(o)
    md=o.modifiers.new('solid','SOLIDIFY'); md.thickness=thick/S; md.offset=1
    while o.modifiers[0].name!='solid': bpy.ops.object.modifier_move_up(modifier='solid')
    bpy.ops.object.modifier_apply(modifier='solid'); return smooth(o)
def plane(px,py,nx,nz): return (P(px,py),Vector((nx,0,nz)).normalized())
UP=Vector((0,0,1))
TORSO=('hips','spine','chest','neck','shoulder','upper_arm','forearm','thigh')
wrist_cuts=[]
for side,s in (('L',1),('R',-1)):
    el,wr=ARM[side][1],ARM[side][2]; wrist_cuts.append((el.lerp(wr,.93),(el-wr).normalized()))
def fold(c,amp):
    py=828-c.z*S; px=c.x*S; f=0
    for y0,x0,r in ((420,178,32),(415,-178,32),(675,52,34),(675,-52,34),(775,60,30),(775,-60,30),(455,0,60)):
        q=max(0,1-math.hypot(px-x0,(py-y0))/r); f+=q*math.sin((py+px*.35)*.33)
    return amp*f
shirt=garment('Shirt',SHIRT,lambda b,c: b in TORSO and b not in ('forearm','thigh') and abs(c.x*S)<110 and 828-c.z*S<520,
    lambda c:4, cuts=[(P(200,505),UP),(P(200,283),-UP)], neck=(40,292))
trousers=garment('Trousers',SUIT,lambda b,c: b in ('hips','spine','thigh','shin','foot') and abs(c.x*S)<125 and 828-c.z*S>470,
    lambda c:float(np.interp(828-c.z*S,[490,540,620,700,800],[5,6,8,7,9]))+fold(c,1.2),
    cuts=[(P(200,492),-UP),(P(200,802),UP)])
jacket=garment('Jacket',SUIT,lambda b,c: b in TORSO and not (b=='thigh' and 828-c.z*S>590) and 828-c.z*S<600,
    lambda c:float(np.interp(828-c.z*S,[280,320,430,500,570],[9,12,12,13,14]))+fold(c,1.2),
    cuts=[(P(200,570),UP)]+wrist_cuts, neck=(44,291), vee=(268,432,45))
for o in (shirt,trousers,jacket): uv(o)
BJ,BSH,BB,BT=bvh(jacket),bvh(shirt),bvh(body),bvh(trousers)

def front(tree,px,py,off,dirn=1):
    hit=tree.ray_cast(P(px,py,-400*dirn),Vector((0,dirn,0)))
    return hit[0]+Vector((0,-off*dirn/S,0)) if hit[0] else None
def follow(o):
    md=o.modifiers.new('w','DATA_TRANSFER'); md.object=body; md.use_vert_data=True
    md.data_types_verts={'VGROUP_WEIGHTS'}; md.vert_mapping='POLYINTERP_NEAREST'
    act(o); bpy.ops.object.datalayout_transfer(modifier='w'); bpy.ops.object.modifier_apply(modifier='w')
    o.parent=rig; o.modifiers.new('Armature','ARMATURE').object=rig; return o
def panel(name,rows,tree,m,off,thick,nu=6,default=-75):
    """rows of (py, x_left, x_right): a flat piece draped onto a surface by raycast"""
    V=[]; F=[]
    ys=np.linspace(rows[0][0],rows[-1][0],28)
    xl=np.interp(ys,[r[0] for r in rows],[r[1] for r in rows]); xr=np.interp(ys,[r[0] for r in rows],[r[2] for r in rows])
    last=default
    for y,a,b in zip(ys,xl,xr):
        for k in range(nu):
            px=a+(b-a)*k/(nu-1); h=front(tree,px,y,off) or front(BB,px,y,off+8)
            d=h.y*S if h else last; last=d; V.append(P(px,y,d))
    for j in range(len(ys)-1):
        for k in range(nu-1): F.append((j*nu+k,(j+1)*nu+k,(j+1)*nu+k+1,j*nu+k+1))
    me=bpy.data.meshes.new(name); me.from_pydata(V,[],F); me.update(); o=link(name,me,m)
    act(o); md=o.modifiers.new('t','SOLIDIFY'); md.thickness=thick/S; md.offset=0; bpy.ops.object.modifier_apply(modifier='t')
    return smooth(o)
# tie
knot=panel('knot',[(276,187,213),(286,188,212),(299,193,207)],BSH,TIE,9,8)
blade=panel('blade',[(297,193,207),(330,190,210),(400,187,213),(470,184,216),(486,200,200)],BSH,TIE,4,3)
tie=join('Necktie',[knot,blade]); uv(tie); follow(tie)
# shirt collar
col=[]; V=[]; F=[]; n=56
def around(py,th,extra):   # a point just outside the neck surface at angle th
    c0=P(200,py,6); dr=Vector((math.sin(th),-math.cos(th),0)); hit=BB.ray_cast(c0,dr)
    r=min((hit[0]-c0).length,56/S) if hit[0] else 46/S
    return c0+dr*(r+extra/S)
for i in range(n):
    th=.10+(2*math.pi-.20)*i/(n-1); c=math.cos(th); q=max(0,c)**10
    top=around(264+10*max(0,c),th,4)
    bot=around(282+10*max(0,c),th,15)+Vector((0,0,-14*q/S))
    h=front(BSH,bot.x*S+200,828-bot.z*S,6); j=front(BJ,bot.x*S+200,828-bot.z*S,4)
    if c>0:
        for hh in (h,j):
            if hh and hh.y<bot.y: bot.y=hh.y
    V+=[top,top.lerp(bot,.4)+Vector((math.sin(th)*5/S,-c*5/S,3/S)),bot]
for i in range(n-1):
    for k in range(2): F.append((i*3+k,i*3+k+1,(i+1)*3+k+1,(i+1)*3+k))
me=bpy.data.meshes.new('col'); me.from_pydata(V,[],F); me.update(); o=link('col',me,SHIRT)
act(o); md=o.modifiers.new('t','SOLIDIFY'); md.thickness=3/S; md.offset=0; bpy.ops.object.modifier_apply(modifier='t'); col.append(smooth(o))
collar=join('Collar',col); uv(collar); follow(collar)
jc=tube('jc',[P(200+48*math.cos(a),290-19*math.sin(a),6+49*math.sin(a)) for a in np.linspace(-.12,math.pi+.12,40)],[7.5]*40,SUIT,12)
uv(jc); follow(jc); jc.name='Jacket_Collar'
# lapels, following the V edge
lap=[]
for s in (-1,1):
    rows=[(268,45,58),(292,41,71),(316,36,75),(320,35,62),(330,33,72),(360,26,62),(400,13,38),(432,0,8)]
    lap.append(panel('lapel',[(y,200+s*a,200+s*b) for y,a,b in rows],BJ,SUIT,3.5,3))
lapels=join('Lapels',lap); uv(lapels); follow(lapels)
det=[]
for py in (446,488):
    h=front(BJ,204,py,3); det.append(ellipsoid('btn',h,(6,3,6),BUTTON,3))
det.append(soft('seam',[front(BJ,200+x,y,.4) for x,y in ((1,434),(2,470),(5,505),(16,540),(27,565))],[1.3]*5,BUTTON,8))
for s in (-1,1):
    det.append(soft('pocket',[front(BJ,200+s*x,505+abs(x-55)*.05,1) for x in (38,52,66,78)],[2.2]*4,SUIT,8))
det.append(soft('breast',[front(BJ,x,350,1.2) for x in (250,262,274)],[2,2,2],SHIRT,8))
jd=join('Jacket_Details',det); uv(jd); follow(jd)
# flag pin on the character's left lapel
c=front(BJ,256,326,8)
def box(x0,x1,z0,z1,y,m):
    V=[c+Vector((x/S,y/S,z/S)) for x,z in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))]
    me=bpy.data.meshes.new('f'); me.from_pydata(V,[],[(0,1,2,3)]); me.update(); return link('f',me,m)
fl=[box(-10,10,-6.5,6.5,0.6,GOLD),box(-9,9,-5.5,5.5,0,FW)]
for i in range(4): fl.append(box(-9,9,5.5-i*3.14-1.57,5.5-i*3.14,-.3,FR))
fl.append(box(-9,-1,-.5,5.5,-.6,FB))
pin=join('Flag_Pin',fl); follow(pin)
# shirt cuffs and jacket sleeve buttons
cu=[]
for side in 'LR':
    el,wr=ARM[side][1],ARM[side][2]; t=(wr-el).normalized(); u=t.orthogonal().normalized(); v=t.cross(u)
    for frac,rad,mt,thk in ((.955,20.5,SHIRT,4),):
        c0=el.lerp(wr,frac)
        cu.append(tube('cuff',[c0-t*(9/S),c0+t*(5/S)],[rad,rad-1],mt,28,caps=False))
cuffs=join('Shirt_Cuffs',cu); uv(cuffs); follow(cuffs)
# waistband
def ringaround(tree,py,off,n=64):
    out=[]; c=P(200,py,2)
    for i in range(n):
        a=2*math.pi*i/n; dr=Vector((math.cos(a),math.sin(a),0)); hit=tree.ray_cast(c,dr)
        r=(hit[0]-c).length if hit[0] else 80/S; out.append(c+dr*(r+off/S))
    return out
belt=tube('Waistband',ringaround(BT,499,2),[5]*64,SOLE,10,closed=True); follow(belt)
# shoes: lofted uppers with separate soles
for s,side in ((1,'L'),(-1,'R')):
    def loft(name,secs,m,n=32,p=.8):
        V=[];F=[]
        for d,cx,hw,lo,hi in secs:
            for i in range(n):
                a=2*math.pi*i/n; co,si=math.cos(a),math.sin(a)
                V.append(P(200+s*cx+hw*math.copysign(abs(co)**p,co),(lo+hi)/2-(lo-hi)/2*math.copysign(abs(si)**p,si),d))
        for j in range(len(secs)-1):
            for i in range(n): F.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
        F+=[tuple(range(n)),tuple(range((len(secs)-1)*n,len(secs)*n))]
        me=bpy.data.meshes.new(name); me.from_pydata(V,[],F); me.update()
        bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
        return smooth(link(name,me,m))
    up=loft('upper',[(36,60,14,818,792),(28,60,23,820,775),(4,61,26,820,768),(-16,63,28,820,783),(-42,65,30,820,793),(-62,66,27,820,798),(-76,66,17,819,804)],LEATHER)
    so=loft('sole',[(39,60,17,828,816),(28,60,26,828,815),(-16,63,31,828,816),(-44,65,33,828,816),(-66,66,29,828,816),(-81,66,17,828,818)],SOLE,p=.6)
    laces=[tube('lace',[P(200+s*(63+k),780+i*5,-14-i*9) for k in (-10,0,10)],[1.6]*3,SOLE,8) for i in range(3)]
    sh=join('Shoe_'+side,[up,so]+laces); uv(sh); bind(sh,'foot.'+side)

# ---------- face ----------
def face(px,py,off=0):
    h=front(BB,px,py,off); return h if h else P(px,py,-55)
eyes=[]; lids=[]
for s in (-1,1):
    e=face(200+s*24,159,-8.5)
    eyes+=[ellipsoid('eye',e,(12.5,9.5,7),WHITE), ellipsoid('iris',e+Vector((0,-8.6/S,0)),(4.8,1.8,4.8),IRIS),
           ellipsoid('pupil',e+Vector((0,-10.2/S,0)),(2.2,1,2.2),PUPIL), ellipsoid('glint',e+Vector((-1.5/S,-11.2/S,2/S)),(1.1,.7,1.1),WHITE,2)]
    arcl=lambda z,f,r,m=SKIN: soft('lid',[e+Vector((s*x/S,-(y+f)/S,(zz+z)/S)) for x,y,zz in ((-13,5,-1),(-6,10,1),(1,11,1.6),(8,9,1),(13,5,0))],r,m,10)
    lids.append(arcl(4.6,0,[2,3.4,3.8,3.4,2]))
    lids.append(arcl(-8.6,-1,[1.4,2.4,2.6,2.4,1.4]))
    eyes.append(soft('bag',[face(200+s*x,y,.2) for x,y in ((13,171),(25,175),(37,171))],[.8,2,.8],SKIN,8))
    eyes.append(soft('fold',[face(200+s*x,y,.2) for x,y in ((17,184),(27,197),(29,212))],[.6,1.7,.5],SKIN,8))
    eyes.append(ellipsoid('nostril',face(200+s*6.5,190,-1.2),(3.4,2.5,1.8),MOUTH,2))
    eyes.append(soft('earfold',[P(200+s*71,y,d) for y,d in ((156,6),(166,1),(180,3),(188,8))],[2,3,3,2],SKIN,8))
brows=[soft('brow',[face(200+s*x,y,2.5) for x,y in ((8,147),(18,142),(32,141),(45,147))],[3,5.5,4.8,1.8],BROW,12) for s in (-1,1)]
for y,w in ((118,26),(129,30)):
    eyes.append(soft('line',[face(200+x*w/2,y+abs(x),.1) for x in (-2,-1,0,1,2)],[.3,.9,1,.9,.3],SKIN,8))
for o in eyes: bind(o,'head')
join('Eyes_and_Details',eyes)
def keyed(name,objs,shapes):
    for o in objs: bind(o,'head')
    o=join(name,objs); o.shape_key_add(name='Basis')
    for kn,fn in shapes.items():
        k=o.shape_key_add(name=kn)
        for i,v in enumerate(o.data.vertices): k.data[i].co=v.co+fn(828-v.co.z*S,v.co.x*S)/S
    return o
lid_obj=keyed('Eyelids',lids,{'Blink':lambda py,px: Vector((0,-1,-9.5 if py<159 else 1.5))})
brow_obj=keyed('Eyebrows',brows,{'BrowRaise':lambda py,px: Vector((0,0,5))})
up=soft('up',[face(200+x,y,o) for x,y,o in ((-21,204,1),(-12,200.5,2.5),(0,202,3),(12,200.5,2.5),(21,204,1))],[.8,2.3,2.2,2.3,.8],LIP,12)
low=soft('low',[face(200+x,y,o) for x,y,o in ((-20,205,.8),(-10,210,2.2),(0,210,2.4),(10,210,2.2),(20,205,.8))],[.8,2.8,3.4,2.8,.8],LIP,12)
line=soft('gap',[face(200+x,y,3.6) for x,y in ((-24,202.5),(-12,205),(0,205.5),(12,205),(24,202.5))],[.7,1.4,1.6,1.4,.7],MOUTH,10)
corner=lambda px: min(1,abs(px)/22)
mouth=keyed('Mouth',[up,low,line],{'MouthOpen':lambda py,px: Vector((0,0,-9*(1-corner(px)**2) if py>205.3 else 0)),
                                   'Smile':lambda py,px: Vector((px*.12*corner(px),2*corner(px),5*corner(px)**2))})

# ---------- hair: sculpted volume plus layered strands swept from a side part ----------
hp=[]
for c,r in ((P(200,119,2),(66,35,64)),(P(188,106,-27),(52,27,44)),(P(183,113,-45),(37,17,23)),
            (P(200,132,27),(68,45,47)),(P(200,166,35),(61,36,36)),(P(215,110,-15),(46,25,44)),(P(188,103,7),(50,25,50))):
    hp.append(ellipsoid('h',c,r,HAIR))
for s in (-1,1): hp.append(ellipsoid('h',P(200+s*55,143,9),(14,34,29),HAIR)); hp.append(ellipsoid('h',P(200+s*56,160,-7),(8,21,12),HAIR))
hair=join('Hair_Volume',hp); hair.data.remesh_voxel_size=.005; act(hair); bpy.ops.object.voxel_remesh()
bm=bmesh.new(); bm.from_mesh(hair.data)
def covered(c):   # keep the face, ears and hairline clear
    py=828-c.z*S; px=c.x*S; d=c.y*S
    return (d<-28 and py>124+max(0,abs(px)-30)*.35) or (d<2 and abs(px)<52 and py>128) or (d<20 and py>174) or py>202
bmesh.ops.delete(bm,geom=[v for v in bm.verts if covered(v.co)],context='VERTS')
for _ in range(14):
    edge=[v for v in bm.verts if v.is_boundary]
    new={v:sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary),Vector())/max(1,sum(e.is_boundary for e in v.link_edges)) for v in edge}
    for v,c in new.items(): v.co=v.co.lerp(c,.5)
bm.to_mesh(hair.data); bm.free()
md=hair.modifiers.new('s','SMOOTH'); md.factor=.6; md.iterations=8; bpy.ops.object.modifier_apply(modifier='s')
md=hair.modifiers.new('d','DECIMATE'); md.ratio=.25; bpy.ops.object.modifier_apply(modifier='d')
hair.data.materials.clear(); hair.data.materials.append(HAIR); smooth(hair); uv(hair)
HT=bvh(hair); srng=np.random.default_rng(11)
def strand(ctrl,r,lift):
    pts=spline([P(*c) for c in ctrl],10); out=[]
    for p in pts:
        loc,no,_,_=HT.find_nearest(p); out.append(loc+no*(lift/S))
    for _ in range(3): out=[out[0]]+[(out[i-1]+2*out[i]+out[i+1])/4 for i in range(1,len(out)-1)]+[out[-1]]
    rad=[r*(.25+.75*math.sin(math.pi*(.12+.86*i/(len(out)-1)))) for i in range(len(out))]
    return tube('strand',out,rad,HAIR,8)
st=[]
def family(a,b,n,r=4.2,lift=1.2):
    """interpolate strands between two guide curves given as (px,py,depth) lists"""
    for i in range(n):
        t=i/(n-1); j=srng.uniform(-2.5,2.5)
        st.append(strand([tuple(np.array(p)*(1-t)+np.array(q)*t+(j,j*.5,-j)) for p,q in zip(a,b)],r*srng.uniform(.75,1.2),lift+srng.uniform(-.6,1.6)))
# front wave: from the part on his left, forward and across the forehead, then back on his right
family([(236,112,-48),(208,112,-72),(170,108,-66),(143,120,-28),(140,140,30)],
       [(236,98,-16),(208,82,-42),(170,82,-34),(143,96,-2),(150,135,60)],20,4.6,1.5)
# crown: from the part straight over and down the right side
family([(236,96,-12),(208,82,-10),(170,86,0),(140,112,16),(143,158,42)],
       [(230,100,42),(204,86,48),(174,94,56),(150,126,62),(162,176,62)],14)
# short side of the part
family([(240,108,-46),(257,120,-24),(263,138,4),(256,158,34),(232,178,62)],
       [(240,96,6),(256,106,28),(258,128,48),(244,150,62),(214,170,72)],10,3.8)
# temples swept back, and the back of the head
for s in (-1,1):
    family([(200+s*56,126,-24),(200+s*68,136,0),(200+s*66,150,30),(200+s*40,172,64)],
           [(200+s*58,176,-12),(200+s*62,166,6),(200+s*58,176,30),(200+s*28,192,60)],8,3.4,.8)
family([(150,120,44),(152,148,66),(166,176,68),(186,197,50)],[(250,120,44),(248,148,66),(234,176,68),(214,197,50)],16,4,1)
for o in st: uv(o)
strands=join('Hair_Strands',st)
for o in (hair,strands): bind(o,'head')

# nails
nails=[]
for (f,side),pts in FING.items():
    a,b=pts[2],pts[3]
    hd=Vector((1 if side=='L' else -1,0,.6)).normalized() if f!='thumb' else Vector((0,-1,.2)).normalized()
    mid=a.lerp(b,.7); h=BB.ray_cast(mid+hd*(20/S),-hd)
    if h[0] and (h[0]-mid).length<10/S:
        n=ellipsoid('nail',Vector(),(3.4,3.4,1.2),NAIL,3)
        n.data.transform(Vector((0,0,1)).rotation_difference(h[1]).to_matrix().to_4x4())
        n.data.transform(__import__('mathutils').Matrix.Translation(h[0]-h[1]*(.4/S))); bind(n,f+'3.'+side); nails.append(n)
join('Nails',nails)
# skin hidden under clothing is removed so it can never poke through (a full copy stays in the .blend)
full=body.copy(); full.data=body.data.copy(); full.name='Anatomy_Reference'; sc.collection.objects.link(full)
full.parent=None; full.modifiers.clear(); full.hide_render=True; full.hide_viewport=True
def hidden(v):
    b=dom(v).rstrip('123'); py=828-v.co.z*S; px=abs(v.co.x*S)
    if b in ('head','hand','thumb','index','middle','ring','pinky'): return False
    if py<292 and px<52: return False
    if b=='forearm':
        el,wr=ARM['L' if v.co.x>0 else 'R'][1:]; return (v.co-el).dot(wr-el)/(wr-el).length_squared<.85
    return True
gone=[v.index for v in body.data.vertices if hidden(v)]
bm=bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[bm.verts[i] for i in gone],context='VERTS'); bm.to_mesh(body.data); bm.free()
# ---------- animations ----------
from mathutils import Matrix
sc.render.fps=24; rig.animation_data_create()
for pb in rig.pose.bones: pb.rotation_mode='QUATERNION'
def rot(name,axis,deg):
    """rotation about a world axis, expressed in the bone's rest frame"""
    R=rig.data.bones[name].matrix_local.to_3x3()
    return (R.inverted()@Matrix.Rotation(math.radians(deg),3,axis)@R).to_quaternion()
def action(name,frames,poses):
    a=bpy.data.actions.new(name); rig.animation_data.action=a
    for f in frames:
        for pb in rig.pose.bones: pb.rotation_quaternion=(1,0,0,0); pb.location=(0,0,0)
        for b,ax,fn in poses:
            pb=rig.pose.bones[b]; pb.rotation_quaternion=rot(b,ax,fn(f))@pb.rotation_quaternion
        for b in {p[0] for p in poses}: rig.pose.bones[b].keyframe_insert('rotation_quaternion',frame=f)
    rig.animation_data.action=None
    tr=rig.animation_data.nla_tracks.new(); tr.name=name; tr.strips.new(name,int(frames[0]),a); tr.mute=True
w_=lambda amp,L,ph=0: (lambda f: amp*math.sin(2*math.pi*(f-1)/L+ph))
action('Idle',range(1,50,6),[('chest','X',w_(1.5,48)),('head','Z',w_(4,48)),('upper_arm.R','Y',w_(1.5,48))])
walk=[]
for side,ph in (('L',0),('R',math.pi)):
    walk+=[('thigh.'+side,'X',w_(22,32,ph)),('shin.'+side,'X',(lambda p: lambda f: 30*max(0,math.cos(2*math.pi*(f-1)/32+p+math.pi)))(ph))]
walk+=[('upper_arm.R','X',w_(16,32,0)),('upper_arm.L','X',w_(7,32,math.pi)),('chest','Z',w_(3,32))]
action('Walk',range(1,34,4),walk)
env=lambda f: min(1,(f-1)/10,(49-f)/10)
action('Gesture_Wave',range(1,50,3),[('upper_arm.R','Y',lambda f:75*env(f)),('forearm.R','Y',lambda f:env(f)*(55+18*math.sin(f*.55)))])
action('Talk',range(1,50,6),[('head','X',w_(3,24)),('neck','Z',w_(3,48))])
action('Point',range(1,50,3),[('upper_arm.R','X',lambda f:-55*env(f)),('upper_arm.R','Y',lambda f:12*env(f)),('forearm.R','X',lambda f:-30*env(f))]
    +[(f'{n}{j}.R','Y',lambda f:55*env(f)) for n in ('middle','ring','pinky') for j in (1,2,3)])
def face_anim(obj,name,clip,fn):
    k=obj.data.shape_keys; kb=k.key_blocks[name]
    for f in range(1,50,3):
        kb.value=fn(f); kb.keyframe_insert('value',frame=f)
    act_=k.animation_data.action; k.animation_data.action=None
    tr=k.animation_data.nla_tracks.new(); tr.name=clip; tr.strips.new(clip,1,act_); tr.mute=True; kb.value=0
face_anim(mouth,'MouthOpen','Talk',lambda f: .9 if (f//3)%2 and f<46 else 0)
face_anim(lid_obj,'Blink','Idle',lambda f: 1 if f in (25,) else 0)
face_anim(mouth,'Smile','Gesture_Wave',env)
face_anim(brow_obj,'BrowRaise','Point',env)
KEYS=[o.data.shape_keys for o in (mouth,lid_obj,brow_obj)]
for pb in rig.pose.bones: pb.rotation_quaternion=(1,0,0,0)
# ---------- camera, lights ----------
def place(name,data,loc,target):
    o=bpy.data.objects.new(name,data); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
cam=bpy.data.cameras.new('cam'); cam.type='ORTHO'; cam.ortho_scale=2.0
sc.camera=place('Camera',cam,(0,-6,.83),(0,0,.83))
for n,e,loc,size in (('Key',55,(-2,-2.6,2.8),2),('Fill',18,(2.6,-1.8,1.4),2.5),('Rim',45,(1.2,2.6,2.6),1.5),('BackFill',20,(-2,2.5,1.2),2)):
    l=bpy.data.lights.new(n,'AREA'); l.energy=e; l.size=size; place(n,l,loc,(0,0,.9))
wd=bpy.data.worlds.new('w'); sc.world=wd; wd.use_nodes=True; nt=wd.node_tree; nt.nodes.clear()
out=nt.nodes.new('ShaderNodeOutputWorld'); amb=nt.nodes.new('ShaderNodeBackground'); bg=nt.nodes.new('ShaderNodeBackground')
amb.inputs[0].default_value=(.8,.83,.9,1); amb.inputs[1].default_value=.35; bg.inputs[0].default_value=(.63,.67,.74,1)
lp=nt.nodes.new('ShaderNodeLightPath'); mx=nt.nodes.new('ShaderNodeMixShader')
nt.links.new(lp.outputs['Is Camera Ray'],mx.inputs[0]); nt.links.new(amb.outputs[0],mx.inputs[1]); nt.links.new(bg.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
sc.view_settings.view_transform='Standard'
sc.render.engine='CYCLES'; sc.cycles.samples=40
sc.render.resolution_x,sc.render.resolution_y=600,900
sc.frame_start,sc.frame_end=1,49
bpy.ops.wm.save_as_mainfile(filepath=ROOT+'/trump_character.blend')
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
for o in rig.children_recursive: o.select_set(True)
for t in rig.animation_data.nla_tracks: t.mute=False
for k in KEYS:
    for t in k.animation_data.nla_tracks: t.mute=False
bpy.ops.export_scene.gltf(filepath=ROOT+'/trump_character.glb',export_format='GLB',use_selection=True,export_animation_mode='NLA_TRACKS')
for t in rig.animation_data.nla_tracks: t.mute=True
for k in KEYS:
    for t in k.animation_data.nla_tracks: t.mute=True
for pb in rig.pose.bones: pb.rotation_quaternion=(1,0,0,0)
[setattr(b,'value',0) for k in KEYS for b in k.key_blocks]
print('objects',[o.name for o in rig.children_recursive])
for n,ang in (('front',0),('three_quarter',-40),('side',-90),('back',180)):
    rig.rotation_euler.z=math.radians(ang); sc.render.filepath=f'{ROOT}/renders/{n}.png'; bpy.ops.render.render(write_still=True)
