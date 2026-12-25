import bpy, bmesh, math, os, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT='/home/claude/hq'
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
T_skin=texture('skin_basecolor','B97A50',(noise(N,8)-.5)*.10+(noise(N,64)-.5)*.07+(noise(N,256)-.5)*.04)
T_cloth=texture('cloth_basecolor','EDE7DA',.018*(np.sin(xx*2*np.pi*200)+np.sin(yy*2*np.pi*200))+(noise(N,32)-.5)*.05)
T_wood=texture('wood_basecolor','8B5529',.14*np.sin(2*np.pi*(xx*14+noise(N,6)*2.5))+(noise(N,128)-.5)*.15)
T_leather=texture('leather_basecolor','704022',(noise(N,96)-.5)*.3+(noise(N,12)-.5)*.15)
def mat(name,hexcol=None,tex=None,rough=.6,metal=0.0):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree
    b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if tex:
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=tex; nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
    else:
        c=[((int(hexcol[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]
        b.inputs['Base Color'].default_value=(*c,1)
    return m
SKIN=mat('Skin',tex=T_skin,rough=.62); CLOTH=mat('Cloth',tex=T_cloth,rough=.92)
WOOD=mat('Wood',tex=T_wood,rough=.55); LEATHER=mat('Leather',tex=T_leather,rough=.65)
FRAME=mat('Frame','1A1614',rough=.25,metal=.3); MOUST=mat('Moustache','241712',rough=.7)
BROW=mat('Brows','ECE9E4',rough=.7); WHITE=mat('EyeWhite','F4F1EC',rough=.3)
IRIS=mat('Iris','4B2815',rough=.2); PUPIL=mat('Pupil','0C0807',rough=.15)
LIP=mat('Lips','9E4C3D',rough=.45); MOUTH=mat('MouthInside','3A1410',rough=.8)
GOLD=mat('Gold','D4A23A',rough=.3,metal=1.0); NAIL=mat('Nail','C99478',rough=.4)
GLASS=mat('Lens','DDE8F0',rough=.05); GLASS.blend_method='BLEND'
gb=next(n for n in GLASS.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); gb.inputs['Alpha'].default_value=.08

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

# ---------- continuous body: overlapping volumes fused by voxel remesh ----------
parts=[]
def blob(c,r): parts.append(ellipsoid('b',c,r))
def limb(pts,radii):
    parts.append(soft('b',pts,radii))
    blob(pts[0],(radii[0],)*3); blob(pts[-1],(radii[-1],)*3)
# head, ears, nose
blob(P(200,160),(71,68,76)); blob(P(200,196,-6),(58,58,55)); blob(P(200,232,-24),(33,33,26))
for s in (-1,1):
    blob(P(200+s*74,190,6),(15,10,31)); blob(P(200+s*25,187,-48),(25,20,20))
limb([P(200,165,-64),P(200,184,-74)],[6,10]); blob(P(200,185,-72),(15,11,11))
# neck, shoulders, torso
limb([P(200,218,6),P(200,285,4)],[31,37])
for s in (-1,1):
    limb([P(200+s*12,268,6),P(200+s*88,304,4)],[24,28])
    blob(P(200+s*38,340,-14),(46,34,38))
blob(P(200,345,2),(84,50,70)); blob(P(200,405,0),(70,48,60)); blob(P(200,430,-2),(68,50,52)); blob(P(200,455,-4),(68,52,52)); blob(P(200,482,0),(72,54,50))
blob(P(200,510,4),(78,57,52))
for s in (-1,1): blob(P(200+s*36,535,22),(42,40,45))
ARM={}
for s,side in ((1,'L'),(-1,'R')):
    X=lambda px:200+s*px
    ARM[side]=[P(X(90),308,4),P(X(174),425,8),P(X(242),527,0)]
    sh,el,wr=ARM[side]
    limb([sh,sh.lerp(el,.45),el],[30,26,20]); limb([el,el.lerp(wr,.3),wr],[20,23,14])
    blob(sh,(32,31,34))
    hip,knee,ank=P(X(40),545,2),P(X(58),672,-2),P(X(74),790,6)
    limb([hip,hip.lerp(knee,.5),knee],[38,32,22]); limb([knee,knee.lerp(ank,.32)+Vector((0,6/S,0)),ank],[22,25,13])
    blob(knee+Vector((0,-6/S,0)),(20,19,20))
    # feet and five toes
    limb([P(X(75),797,10),P(X(80),803,-38)],[17,19]); blob(P(X(74),800,14),(17,19,16))
    for i,(dx,len_,r) in enumerate(((-19,33,8.2),(-4,30,5.2),(8,27,4.9),(19,23,4.6),(29,19,4.3))):
        dx=dx*s
        limb([P(X(79)+dx*.45,806,-36),P(X(80)+dx*.8,808,-48),P(X(80)+dx,808,-44-len_)],[r+1,r,r])

# hands: joint chains (4 points = 3 finger bones)
FING={}
STICK_X, STICK_D = 463, -2
# left hand: grip around the vertical stick
limb([ARM['L'][2],P(449,541,6)],[14,17])
blob(P(449,556,8),(12,17,24))
for i,name in enumerate(('index','middle','ring','pinky')):
    y=540+i*13.6
    pts=[P(448,y,10),P(457,y+1,-17),P(476,y+2,-13),P(477,y+2,6)]
    FING[(name,'L')]=pts; limb(pts,[6.6,6,5.5,5])
    limb([ARM['L'][2],pts[0]],[11,7])
FING[('thumb','L')]=[P(444,533,6),P(454,529,17),P(466,528,16),P(476,532,8)]
limb(FING[('thumb','L')],[9,8,6.5,5.5])
# right hand: relaxed and open, thumb forward
w=ARM['R'][2]; u=(P(200-277,585)-P(200-242,527)).normalized(); out=Vector((-u.z,0,u.x))
if out.x>0: out=-out
def H(a,d,o=0): return w+u*(a/S)+Vector((0,d/S,0))+out*(o/S)
limb([w,H(20,0)],[14,17]); blob(H(24,0),(12,23,22))
for name,d,L in (('index',-19,50),('middle',-6,55),('ring',7,51),('pinky',20,41)):
    pts=[H(34,d),H(34+L*.42,d*1.12,1),H(34+L*.74,d*1.18,0),H(34+L,d*1.22,-4)]
    FING[(name,'R')]=pts; limb(pts,[6.4,5.8,5.3,4.8]); limb([w,pts[0]],[11,7])
FING[('thumb','R')]=[H(10,-13),H(27,-33,-3),H(41,-41,-5),H(54,-45,-7)]
limb(FING[('thumb','R')],[10,8,6.5,5.5])

bpy.ops.object.select_all(action='DESELECT')
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active=parts[0]; bpy.ops.object.join()
body=bpy.context.object; body.name='Body'; body.data.name='Body'
body.data.remesh_voxel_size=0.0042; bpy.ops.object.voxel_remesh()
md=body.modifiers.new('s','SMOOTH'); md.factor=.6; md.iterations=4; bpy.ops.object.modifier_apply(modifier='s')
vg=body.vertex_groups.new(name='torso_only')
vg.add([v.index for v in body.data.vertices if v.co.z*S>175 and abs(v.co.x*S)<100],1,'REPLACE')
md=body.modifiers.new('s2','SMOOTH'); md.factor=.6; md.iterations=12; md.vertex_group='torso_only'; bpy.ops.object.modifier_apply(modifier='s2')
body.vertex_groups.clear()
# keep the largest piece only
bm=bmesh.new(); bm.from_mesh(body.data); seen=set(); isl=[]
for v in bm.verts:
    if v in seen: continue
    st=[v]; seen.add(v); grp=[]
    while st:
        a=st.pop(); grp.append(a)
        for e in a.link_edges:
            b=e.other_vert(a)
            if b not in seen: seen.add(b); st.append(b)
    isl.append(grp)
isl.sort(key=len,reverse=True)
for g in isl[1:]: bmesh.ops.delete(bm,geom=g,context='VERTS')
bm.to_mesh(body.data); bm.free(); print('islands removed',len(isl)-1)
dense=len(body.data.polygons)
try:
    r=bpy.ops.object.quadriflow_remesh(target_faces=24000,seed=1); print('quadriflow',r)
except Exception as e: print('quadriflow failed',e)
if len(body.data.polygons)>60000 or len(body.data.polygons)<10000:
    md=body.modifiers.new('d','DECIMATE'); md.ratio=40000/max(dense,1); bpy.ops.object.modifier_apply(modifier='d')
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

# ---------- clothing, cut from the body surface so it follows the anatomy ----------
def dom(v):
    g=max(v.groups,key=lambda g:g.weight); return body.vertex_groups[g.group].name
def garment(name,keep,cuts,offset,thick):
    o=body.copy(); o.data=body.data.copy(); o.name=name; o.data.name=name; sc.collection.objects.link(o)
    bad={v.index for v in o.data.vertices if not keep(dom(body.data.vertices[v.index]),v.co)}
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.verts[i] for i in bad],context='VERTS')
    bm.normal_update()
    for v in bm.verts: v.co+=v.normal*offset(v.co)/S
    for _ in range(5):
        bmesh.ops.smooth_vert(bm,verts=[v for v in bm.verts if not v.is_boundary],factor=.5,use_axis_x=True,use_axis_y=True,use_axis_z=True)
    for co,no in cuts:
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=co,plane_no=no,clear_inner=True)
    bm.to_mesh(o.data); bm.free()
    o.data.materials.clear(); o.data.materials.append(CLOTH)
    act(o)
    m=o.modifiers.new('solid','SOLIDIFY'); m.thickness=thick/S; m.offset=1
    while o.modifiers[0].name!='solid': bpy.ops.object.modifier_move_up(modifier='solid')
    bpy.ops.object.modifier_apply(modifier='solid')
    return smooth(o)
UP=Vector((0,0,1))
TOP,HEM=492,668
def shorts_off(c):
    py=828-c.z*S; px=c.x*S; ang=math.atan2(c.y,c.x)
    loose=np.interp(py,[490,510,560,610,670],[5,8,11,9,10])
    fold=2.2*math.sin(px*.16+py*.035)*max(0,min(1,(py-510)/40))*max(0,min(1,(abs(px)-4)/15))
    return loose+fold
shorts=garment('Lower_Garment',
    lambda b,c: b.split('.')[0] in ('hips','spine','thigh','shin') and abs(c.x*S)<120 and 828-c.z*S>TOP-25 and 828-c.z*S<HEM+20,
    [(P(200,HEM),UP),(P(200,TOP),-UP)], shorts_off, 2.5)
# diagonal: from the right side of the neck down to the left flank
A,Bq=P(136,268),P(276,462); d=Bq-A; NQ=Vector((-d.z,0,d.x)).normalized()
if NQ.x<0: NQ=-NQ
def shawl_off(c):
    s=(c-A).dot(NQ)*S; t=(c-A).dot(d.normalized())*S
    return 6+2.6*math.sin(s*.19+math.sin(t*.03)*2)+1.0*math.sin(t*.11)
shawl=garment('Upper_Cloth',
    lambda b,c: b.split('.')[0] in ('chest','spine','neck','shoulder','upper_arm','hips') and abs(c.x*S)<115
                and 245<828-c.z*S<485 and (c-A).dot(NQ)*S>-30,
    [(A,NQ),(P(200,462),UP),(P(200,262),-UP),(P(286,300),Vector((-1,0,-.35)).normalized())], shawl_off, 2.5)
for o in (shorts,shawl): uv(o)

def bvh(o):
    bm=bmesh.new(); bm.from_mesh(o.data); t=BVHTree.FromBMesh(bm); bm.free(); return t
BS,BW,BB=bvh(shorts),bvh(shawl),bvh(body)
def ring(tree,py,off,n=72):
    out=[]
    for i in range(n):
        a=2*math.pi*i/n; dr=Vector((math.cos(a),math.sin(a),0)); c=P(200,py,4)
        hit=tree.ray_cast(c,dr)    # first surface from the centre
        r=(hit[0]-c).length if hit[0] else 70/S
        out.append(c+dr*(r+off/S))
    return out
band=ring(BS,TOP+5,6)
rad=[ (p-P(200,TOP+5,4)).length for p in band]
for _ in range(4): rad=[(rad[i-1]+2*rad[i]+rad[(i+1)%72])/4 for i in range(72)]
band=[P(200,TOP+5,4)+(p-P(200,TOP+5,4)).normalized()*rad[i] for i,p in enumerate(band)]
waist=tube('Waistband',band,[7.5]*72,CLOTH,14,closed=True); uv(waist); bind(waist,'hips')
def front(tree,px,py,off,dirn=1):
    hit=tree.ray_cast(P(px,py,-400*dirn),Vector((0,dirn,0)))
    return hit[0]+Vector((0,-off*dirn/S,0)) if hit[0] else None
# piping along the diagonal edge, front and back
edges=[]
for dirn in (1,-1):
    pts=[]
    for i in range(30):
        q=A.lerp(Bq,.04+.9*i/29)+NQ*(3/S)
        h=front(BW,q.x*S+200,828-q.z*S,2.5,dirn)
        if h: pts.append(h)
    e=tube('edge',pts,[4.5]*len(pts),CLOTH,10); edges.append(e)
piping=join('Cloth_Border',edges); uv(piping)
m=piping.modifiers.new('w','DATA_TRANSFER'); m.object=body; m.use_vert_data=True
m.data_types_verts={'VGROUP_WEIGHTS'}; m.vert_mapping='POLYINTERP_NEAREST'
act(piping); bpy.ops.object.datalayout_transfer(modifier='w'); bpy.ops.object.modifier_apply(modifier='w')
piping.parent=rig; piping.modifiers.new('Armature','ARMATURE').object=rig
# hanging pleats on the lower garment
pl=[]
for px0,px1 in ((158,172),(184,188),(216,212),(244,230)):
    pts=[p for p in (front(BS,px0+(px1-px0)*i/10,506+i*7.5,1.2) for i in range(11)) if p]
    if len(pts)>3: pl.append(tube('p',pts,lerp_list([1,4,3,.5],len(pts)),CLOTH,10))
pleats=join('Pleats',pl); uv(pleats); bind(pleats,'hips')

# ---------- face ----------
def face(px,py,off=0):
    h=front(BB,px,py,off); return h if h else P(px,py,-60)
head_parts=[]
for s in (-1,1):
    e=face(200+s*27,160,-9)
    head_parts+= [ellipsoid('eye',e,(17,12,12),WHITE), ellipsoid('iris',e+Vector((-s*1/S,-10.5/S,0)),(7.5,3,8),IRIS),
                  ellipsoid('pupil',e+Vector((-s*1/S,-13/S,0)),(3.8,1.6,4),PUPIL),
                  ellipsoid('glint',e+Vector((-3/S,-14.6/S,3/S)),(1.7,1,1.7),WHITE,3)]
    lid=[e+Vector((s*x/S,-y/S,z/S)) for x,y,z in ((-16,8,3),(-8,12,10),(2,13,11),(11,10,8),(17,6,1))]
    head_parts.append(soft('lid',lid,[2,3.5,3.5,3,2],SKIN,10))
    head_parts.append(soft('brow',[face(200+s*x,y,3) for x,y in ((9,140),(24,130),(42,131),(55,143))],[3,7,6,2],BROW,14))
    head_parts.append(soft('crease',[face(200+s*x,y,1) for x,y in ((31,190),(38,203),(37,216))],[1,2,1],SKIN,8))
for y,wd in ((103,24),(115,34),(127,27)):
    head_parts.append(soft('wrinkle',[face(200+x*wd/2,y+abs(x)*2,.4) for x in (-2,-1,0,1,2)],[.6,1.5,1.8,1.5,.6],SKIN,8))
for o in head_parts: bind(o,'head')
hp=join('Face_Details',head_parts)
mou=[]
for s in (-1,1):
    mou.append(soft('m',[face(200,194,8),face(200+s*17,197,11),face(200+s*35,204,9),face(200+s*51,200,8),face(200+s*59,188,6)],
                    [8,13,9.5,5,1.2],MOUST,18))
    for k in (-3,3):
        mou.append(soft('strand',[face(200+s*x,y+k,19 if x<30 else 13) for x,y in ((5,194),(18,197),(34,203),(47,200))],[.6,1.8,1.6,.4],MOUST,8))
for o in mou: bind(o,'head')
moustache=join('Moustache',mou)
# mouth: interior, teeth, tongue, lips; shape key "MouthOpen" for talking
def arc(py_mid,py_end,w,off,n=9):
    return [face(200+w*(i/(n-1)*2-1), py_end+(py_mid-py_end)*(1-(i/(n-1)*2-1)**2), off) for i in range(n)]
top,bot=arc(207,212,29,2.5),arc(229,212,29,2.5)
V=top+bot; F=[(i,i+1,9+i+1,9+i) for i in range(8)]
me=bpy.data.meshes.new('cav'); me.from_pydata(V,[],F); me.update(); cav=link('cav',me,MOUTH)
mouth=[cav, soft('teeth',arc(211.5,213,23,4),[2,4,4.5,4,2],WHITE,10),
       ellipsoid('tongue',face(200,222,1.5),(13,3,4.5),LIP),
       soft('lip_low',arc(230,212,30,4),[1.5,4.5,6,4.5,1.5],LIP,14), soft('lip_up',arc(207,212,30,3.5),[1,2.5,2,2.5,1],LIP,10)]
for o in mouth: bind(o,'head')
mouth=join('Mouth',mouth)
mouth.shape_key_add(name='Basis'); k=mouth.shape_key_add(name='MouthOpen')
for i,v in enumerate(mouth.data.vertices):
    py=828-v.co.z*S
    if py>214: k.data[i].co=v.co+Vector((0,0,-7/S*min(1,(py-214)/8)))

# ---------- spectacles ----------
gl=[]; fy=min(face(200,160,0).y, face(173,160,0).y)*S-17
for s in (-1,1):
    cx=200+s*31
    gl.append(tube('rim',[P(cx+27*math.cos(t*math.pi/32),159+27*math.sin(t*math.pi/32),fy) for t in range(64)],[3.8]*64,FRAME,12,closed=True))
    disc=[P(cx+25*math.cos(t*math.pi/32),159+25*math.sin(t*math.pi/32),fy) for t in range(64)]
    me=bpy.data.meshes.new('lens'); me.from_pydata(disc,[],[tuple(range(64))]); me.update(); gl.append(link('lens',me,GLASS))
    gl.append(soft('temple',[P(200+s*57,155,fy),P(200+s*75,156,fy+22),P(200+s*84,162,-6),P(200+s*88,172,14),P(200+s*86,196,26)],
                   [3,2.8,2.8,2.8,2.2],FRAME,10))
    gl.append(ellipsoid('pad',P(200+s*9,170,fy+7),(3,4,5),FRAME,3))
gl.append(soft('bridge',[P(195,154,fy),P(200,150,fy-2),P(205,154,fy)],[3,3,3],FRAME,10))
for o in gl: bind(o,'head')
glasses=join('Spectacles',gl)

# ---------- pocket watch ----------
hook=front(BS,226,TOP+5,0); hy=hook.y*S-10
wy=min(h.y for h in (front(BS,x,y,0) for x in (228,242,256) for y in (538,552,566)) if h)*S-9
C=P(243,553,wy)
chain=spline([P(225,TOP+4,hy),P(229,512,wy-3),P(237,524,wy-2),P(243,532,wy)],12)
w=[]
pos=chain[::2]
for i in range(len(pos)-1):       # alternating chain links
    a,b=pos[i],pos[i+1]; c=(a+b)/2; t=(b-a).normalized(); u=t.orthogonal().normalized()
    if i%2: u=t.cross(u)
    w.append(tube('link',[c+t*(math.cos(q*math.pi/8)*3.4/S)+u*(math.sin(q*math.pi/8)*2.3/S) for q in range(16)],[.8]*16,GOLD,6,closed=True))
def circle(c,r,dy): return [c+Vector((r*math.cos(t*math.pi/32)/S,dy/S,r*math.sin(t*math.pi/32)/S)) for t in range(64)]
w.append(tube('case',[C+Vector((0,y/S,0)) for y in (5,3,-3,-5)],[13,18,18,15],GOLD,48))
w.append(tube('bezel',circle(C,15,-5),[2]*64,GOLD,8,closed=True))
w.append(tube('dial',[C+Vector((0,-5/S,0)),C+Vector((0,-5.8/S,0))],[13.5,13.5],WHITE,48))
for h in range(12):
    a=h*math.pi/6; q=C+Vector((math.sin(a)*11/S,-6.2/S,math.cos(a)*11/S))
    w.append(ellipsoid('tick',q,(1,.5,1),PUPIL,2))
for a,L in ((-1.0,7),(1.05,10)):
    w.append(tube('hand',[C+Vector((0,-6.8/S,0)),C+Vector((math.sin(a)*L/S,-6.8/S,math.cos(a)*L/S))],[1,.6],PUPIL,8))
w.append(ellipsoid('crown',C+Vector((0,0,20/S)),(3.5,3.5,4),GOLD,3))
for o in w: bind(o,'hips')
watch=join('Pocket_Watch',w)

# ---------- sandals ----------
def sole(s):
    out=[]
    cx=200+s*80
    def outline(k):
        return [(cx+34*k*math.copysign(abs(math.cos(a))**.8,math.cos(a)), -26+58*k*math.copysign(abs(math.sin(a))**.8,math.sin(a)))
                for a in (2*math.pi*i/48 for i in range(48))]
    V=[];F=[]
    rings=((.94,828),(1,825),(1,819),(.95,816))
    for k,py in rings: V+=[P(x,py,d) for x,d in outline(k)]
    for r in range(3):
        for i in range(48): F.append((r*48+i,r*48+(i+1)%48,(r+1)*48+(i+1)%48,(r+1)*48+i))
    F+=[tuple(range(48))[::-1],tuple(range(144,192))]
    me=bpy.data.meshes.new('sole'); me.from_pydata(V,[],F); me.update(); o=smooth(link('sole',me,LEATHER))
    bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free()
    return o
for s,side in ((1,'L'),(-1,'R')):
    o=[sole(s)]
    def over(px,d,off=4.5):
        h=BB.ray_cast(P(px,766,d),Vector((0,0,-1)))
        return h[0]+Vector((0,0,off/S)) if h[0] else P(px,812,d)
    cx=200+s*79
    for edge in (-1,1):
        pts=[P(cx+edge*29,818,-6)]+[over(cx+edge*x,d) for x,d in ((21,-24),(11,-36),(1,-50))]+[P(200+s*70,812,-66)]
        o.append(soft('strap',pts,[4.5,4.8,4.8,4,3],LEATHER,10))
    for q in o: bind(q,'foot.'+side)
    sd=join('Sandal_'+side,o); uv(sd)

# ---------- walking stick with crook handle (separate, follows left hand) ----------
x=STICK_X; d=STICK_D
pts=[P(x,824,d),P(x,700,d),P(x,590,d),P(x,520,d),P(x+2,503,d),P(x+13,494,d),P(x+25,501,d),P(x+27,514,d)]
stick=soft('Walking_Stick',pts,[6.5,7.5,8.2,8.5,9,9.5,9,8],WOOD,24)
fer=tube('ferrule',[P(x,828,d),P(x,814,d)],[8,7.5],GOLD,24); uv(stick)
stick=join('Walking_Stick',[stick,fer]); bind(stick,'hand.L')

# nails
nails=[]
for (f,side),pts in FING.items():
    a,b=pts[2],pts[3]; t=(b-a).normalized()
    hitdir=Vector((1 if side=='L' else -1,0,.3)).normalized() if f!='thumb' else Vector((0,-1 if side=='R' else 1,.2)).normalized()
    mid=a.lerp(b,.72); h=BB.ray_cast(mid+hitdir*(20/S),-hitdir)
    if h[0] and (h[0]-mid).length<9/S:
        n=ellipsoid('nail',Vector(),(3.3,3.3,1.3),NAIL,3)
        n.data.transform(Vector((0,0,1)).rotation_difference(h[1]).to_matrix().to_4x4()); n.data.transform(__import__('mathutils').Matrix.Translation(h[0]-h[1]*(.4/S))); bind(n,f+'3.'+side); nails.append(n)
if nails: join('Nails',nails)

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
key=mouth.data.shape_keys
for f in range(1,50,4):
    key.key_blocks['MouthOpen'].value=(.9 if (f//4)%2 else 0) if f<49 else 0
    key.key_blocks['MouthOpen'].keyframe_insert('value',frame=f)
a=key.animation_data.action; key.animation_data.action=None
tr=key.animation_data.nla_tracks.new(); tr.name='Talk'; tr.strips.new('Talk',1,a); tr.mute=True
key.key_blocks['MouthOpen'].value=0
for pb in rig.pose.bones: pb.rotation_quaternion=(1,0,0,0)

# ---------- camera, lights ----------
def place(name,data,loc,target):
    o=bpy.data.objects.new(name,data); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
cam=bpy.data.cameras.new('cam'); cam.type='ORTHO'; cam.ortho_scale=1.98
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
bpy.ops.wm.save_as_mainfile(filepath=ROOT+'/elder_character.blend')
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
for o in rig.children_recursive: o.select_set(True)
for t in rig.animation_data.nla_tracks: t.mute=False
for t in key.animation_data.nla_tracks: t.mute=False
bpy.ops.export_scene.gltf(filepath=ROOT+'/elder_character.glb',export_format='GLB',use_selection=True,export_animation_mode='NLA_TRACKS')
for t in rig.animation_data.nla_tracks: t.mute=True
for t in key.animation_data.nla_tracks: t.mute=True
for pb in rig.pose.bones: pb.rotation_quaternion=(1,0,0,0)
key.key_blocks['MouthOpen'].value=0
print('objects',[o.name for o in rig.children_recursive])
for n,ang in (('front',0),('three_quarter',-40),('side',-90),('back',180)):
    rig.rotation_euler.z=math.radians(ang); sc.render.filepath=f'{ROOT}/renders/{n}.png'; bpy.ops.render.render(write_still=True)
