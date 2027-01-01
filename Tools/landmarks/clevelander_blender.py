"""Build the Clevelander for Blender review, without touching Unreal.

Blender -b --factory-startup -P Tools/landmarks/clevelander_blender.py --
    --render day night street match [--draft]

All references stay in the disposable Desktop reference folder. Only licensed
CC0 scans and our original material maps are packed into clevelander.blend.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clevelander as C
from letters import glyph, tube_loops

ROOT = C.PROJECT
OUT = C.OUTPUT_DIR
TEX = C.TEXTURE_DIR
PH = ROOT / 'Tools/textures/polyhaven'
GROUND = ROOT / 'Tools/textures/ground'
random.seed(1020)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'METERS'
OUT.mkdir(parents=True, exist_ok=True)
COLLECTIONS = {}
BATCHES = {}
EMISSIONS = []
NIGHT_LIGHTS = []

def rgb(c):
    return tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in [x/255 for x in c])

def collection(name):
    if name not in COLLECTIONS:
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        COLLECTIONS[name] = c
    return COLLECTIONS[name]

def link_object(obj, coll):
    collection(coll).objects.link(obj)
    return obj

def image_node(nt, name, data=False, uv='MetricUV', scale=1.0):
    n = nt.nodes.new('ShaderNodeTexImage')
    n.image = bpy.data.images.load(str(name), check_existing=True)
    if data: n.image.colorspace_settings.name = 'Non-Color'
    u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = uv
    if scale != 1:
        s = nt.nodes.new('ShaderNodeVectorMath'); s.operation = 'SCALE'
        s.inputs['Scale'].default_value = scale
        nt.links.new(u.outputs['UV'], s.inputs[0]); nt.links.new(s.outputs[0], n.inputs['Vector'])
    else: nt.links.new(u.outputs['UV'], n.inputs['Vector'])
    return n

def material(name, color, rough=.6, metal=0, scan=None, maps=None,
             transmission=0, emission=0, wear=None, uvscale=1):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt=m.node_tree; p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb(color),1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Transmission Weight'].default_value = transmission
    p.inputs['IOR'].default_value=1.46
    m.diffuse_color=(*rgb(color),1)
    if scan:
        im=image_node(nt,PH/(scan+'_diff_2k.jpg'),scale=uvscale)
        # Scan supplies real surface variation; normalize it around the chosen paint.
        mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        nt.links.new(im.outputs['Color'],mix.inputs[1]);mix.inputs[2].default_value=(*[min(1.7,v*1.30) for v in rgb(color)],1)
        nt.links.new(mix.outputs[0],p.inputs['Base Color'])
        arm=image_node(nt,PH/(scan+'_arm_2k.jpg'),True,scale=uvscale)
        split=nt.nodes.new('ShaderNodeSeparateColor');nt.links.new(arm.outputs[0],split.inputs[0])
        nt.links.new(split.outputs[1],p.inputs['Roughness'])
        no=image_node(nt,PH/(scan+'_nor_dx_2k.jpg'),True,scale=uvscale)
        sep=nt.nodes.new('ShaderNodeSeparateColor');nt.links.new(no.outputs[0],sep.inputs[0])
        inv=nt.nodes.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;nt.links.new(sep.outputs[1],inv.inputs[1])
        comb=nt.nodes.new('ShaderNodeCombineColor')
        nt.links.new(sep.outputs[0],comb.inputs[0]);nt.links.new(inv.outputs[0],comb.inputs[1]);nt.links.new(sep.outputs[2],comb.inputs[2])
        nm=nt.nodes.new('ShaderNodeNormalMap');nm.uv_map='MetricUV';nm.inputs['Strength'].default_value=.32
        nt.links.new(comb.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],p.inputs['Normal'])
    if maps:
        if maps.get('color'):
            im=image_node(nt,TEX/maps['color'],uv=maps.get('uv','MetricUV'),scale=uvscale)
            mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
            nt.links.new(im.outputs[0],mix.inputs[1]);mix.inputs[2].default_value=(*rgb(color),1)
            nt.links.new(mix.outputs[0],p.inputs['Base Color'])
        if maps.get('rough'):
            im=image_node(nt,TEX/maps['rough'],True,uv=maps.get('uv','MetricUV'),scale=uvscale)
            nt.links.new(im.outputs[0],p.inputs['Roughness'])
        if maps.get('normal'):
            im=image_node(nt,TEX/maps['normal'],True,uv=maps.get('uv','MetricUV'),scale=uvscale)
            nm=nt.nodes.new('ShaderNodeNormalMap');nm.uv_map=maps.get('uv','MetricUV');nm.inputs['Strength'].default_value=.45
            nt.links.new(im.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],p.inputs['Normal'])
    if wear:
        existing=p.inputs['Base Color'].links[0].from_socket if p.inputs['Base Color'].is_linked else None
        im=image_node(nt,TEX/wear,True,uv='WeatherUV');im.extension='EXTEND'
        mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        if existing: nt.links.new(existing,mix.inputs[1])
        else: mix.inputs[1].default_value=(*rgb(color),1)
        nt.links.new(im.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],p.inputs['Base Color'])
    if emission:
        p.inputs['Emission Color'].default_value=(*rgb(color),1)
        p.inputs['Emission Strength'].default_value=0
        EMISSIONS.append((p.inputs['Emission Strength'],emission))
    return m

M={}
M['wall']=material('01 · white painted stucco | CC0 White Stucco', (242,242,233),scan='white_stucco',uvscale=.5)
M['front']=material('02 · front stucco / local rain and sill wear', (242,242,233),scan='white_stucco',wear='wear_front.png',uvscale=.5)
M['side']=material('03 · south stucco / local rain and sill wear',(242,242,233),scan='white_stucco',wear='wear_side.png',uvscale=.5)
M['trim']=material('04 · warm white painted concrete',(245,244,233),scan='white_stucco',uvscale=.5)
M['frame']=material('05 · enamel casements',(226,232,226),.29,.25,maps={'rough':'metal_roughness.png'})
M['chrome']=material('06 · brushed stainless hardware',(183,188,185),.27,.88,maps={'rough':'metal_roughness.png'})
M['brass']=material('07 · aged cafe brass',(176,142,77),.38,.72,maps={'rough':'metal_roughness.png'})
M['dark']=material('08 · dark painted steel',(30,35,35),.46,.4,maps={'rough':'metal_roughness.png'})
M['glass']=material('09 · clear blue-grey casement glazing',(91,119,128),.10,.05,transmission=.86,maps={'rough':'glass_roughness.png'})
M['frost']=material('10 · bathroom frosted glazing',(170,190,184),.39,.04,transmission=.38)
M['black']=material('11 · rubber and shadow gaps',(27,28,26),.82)
M['red']=material('12 · burgundy canvas / contemporary parasols',(155,30,63),.8,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=4)
M['cloth']=material('13 · woven ivory curtain',(227,221,200),.86,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=5)
M['stripe']=material('14 · black woven rooftop cushion',(32,34,33),.85,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=5)
M['yellow']=material('15 · ochre rooftop cushions',(219,165,41),.83,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=5)
M['rattan']=material('16 · woven bistro seats',(83,92,80),.72,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=8)
M['floor']=material('17 · patio terrazzo / CC0 Terrazzo Tiles',(211,189,166),scan='terrazzo_tiles',uvscale=.5)
M['floor2']=material('18 · patio rose terrazzo',(201,156,144),scan='terrazzo_tiles',uvscale=.5)
M['concrete']=material('19 · sidewalk concrete',(188,182,165),scan='rough_concrete',uvscale=.6)
M['stone']=material('20 · pool coping stone',(228,216,187),scan='rough_concrete',uvscale=1)
M['tile']=material('21 · cyan pool mosaic',(67,150,156),.29,.12)
M['water']=material('22 · pool water',(79,181,190),.07,.05,transmission=.85,maps={'normal':'water_normal.png'},uvscale=.8)
M['poolglass']=material('23 · glass block bar',(212,223,206),.24,.03,transmission=.45,emission=.35)
M['bark']=material('24 · original palm bark PBR',(255,255,255),maps={'color':'palm_bark_color.png','rough':'palm_bark_roughness.png','normal':'palm_bark_normal.png'})
M['leaf']=material('25 · original coconut leaflet PBR',(255,255,255),maps={'color':'palm_leaf_color.png','rough':'palm_leaf_roughness.png','normal':'palm_leaf_normal.png','uv':'LeafUV'})
M['leafgold']=material('26 · older yellow-green leaflets',(196,189,122),maps={'color':'palm_leaf_color.png','rough':'palm_leaf_roughness.png','normal':'palm_leaf_normal.png','uv':'LeafUV'})
M['soil']=material('27 · planter soil',(53,40,24),scan='rough_concrete',uvscale=4)
M['pink']=material('28 · exposed rose neon glass',(255,54,131),.2,emission=6)
M['violet']=material('29 · violet neon glass',(172,56,255),.2,emission=4)
M['blue']=material('30 · blue LEDs',(69,98,255),.25,emission=4)
M['green']=material('31 · green LEDs',(90,255,144),.25,emission=3)
M['warm']=material('32 · warm white lamps',(255,208,141),.23,emission=5)
M['whiteled']=material('33 · warm white rope lighting',(255,240,201),.2,emission=4)
M['channel']=material('34 · sign channel faces',(165,169,171),.34,.65,maps={'rough':'metal_roughness.png'})
M['gutter']=material('35 · muted rose canopy fascia',(210,155,151),.5,.2)
M['roof']=material('36 · weathered membrane roof',(160,164,156),scan='rough_concrete',uvscale=.5)
M['asphalt']=material('37 · local road asphalt',(100,101,96),.92)
M['asphalt'].node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.64
nt=M['asphalt'].node_tree;p=nt.nodes.get('Principled BSDF')
im=image_node(nt,GROUND/'T_AspStreet_C.png',scale=.15);nt.links.new(im.outputs[0],p.inputs['Base Color'])
im=image_node(nt,GROUND/'T_AspStreet_N.png',True,scale=.15);nm=nt.nodes.new('ShaderNodeNormalMap');nm.uv_map='MetricUV';nm.inputs['Strength'].default_value=.3;nt.links.new(im.outputs[0],nm.inputs['Color']);nt.links.new(nm.outputs[0],p.inputs['Normal'])
M['roadpaint']=material('38 · worn road marking',(208,180,74),.88)
for i,c in enumerate([(78,85,80),(112,112,96),(128,114,91),(82,100,105)]):
    M['room'+str(i)]=material('39 · approximate room backdrop '+str(i),c,.9,emission=1.6 if i in (1,2) else .025)
M['curtainshade']=material('40 · shaded room curtains',(86,99,100),.9,maps={'color':'fabric_color.png','rough':'fabric_roughness.png','normal':'fabric_normal.png'},uvscale=5)
M['groove']=material('41 · recessed fluting shadow',(219,222,213),scan='white_stucco',uvscale=.5)
M['burgundy']=material('42 · contemporary entry arch',(87,33,38),.54,maps={'rough':'metal_roughness.png'})
for key in ('blue','green','warm','whiteled'):
    M[key].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*rgb((210,213,201)),1)

class Batch:
    def __init__(self,coll,mat,bevel=0):
        self.coll=coll;self.mat=mat;self.bevel=bevel
        self.verts=[];self.faces=[];self.uv=[];self.uv2=[];self.leafuv=[];self.smooth=[]
    def add(self,vs,fs,smooth=False,leafuv=None):
        k=len(self.verts);self.verts.extend([tuple(v) for v in vs])
        for f in fs:
            self.faces.append(tuple(k+i for i in f));self.smooth.append(smooth)
            pts=np.array([vs[i] for i in f],float)
            normal=np.cross(pts[1]-pts[0],pts[2]-pts[0]);ax=int(np.argmax(abs(normal)))
            for j,i in enumerate(f):
                v=vs[i]
                if ax==2: uv=(v[0],v[1]);u2=(v[0]/C.W,v[1]/C.D)
                elif ax==0: uv=(v[1],v[2]);u2=(v[1]/C.D,v[2]/19)
                else: uv=(v[0],v[2]);u2=(v[0]/C.W,v[2]/19)
                self.uv.append(uv);self.uv2.append(u2)
                self.leafuv.append(leafuv[i] if leafuv is not None else uv)
    def box(self,lo,hi):
        a,b,c=lo;d,e,f=hi
        if d-a<=0 or e-b<=0 or f-c<=0:return
        self.add([(a,b,c),(d,b,c),(d,e,c),(a,e,c),(a,b,f),(d,b,f),(d,e,f),(a,e,f)],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    def tube(self,pts,r,sides=8,caps=True):
        pts=[Vector(p) for p in pts];verts=[]
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            u=t.cross(Vector((0,0,1)) if abs(t.z)<.85 else Vector((0,1,0))).normalized();v=t.cross(u)
            verts.extend([p+r*(math.cos(j*math.tau/sides)*u+math.sin(j*math.tau/sides)*v) for j in range(sides)])
        fs=[]
        for i in range(len(pts)-1):
            for j in range(sides):
                fs.append((i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j))
        if caps:fs.extend([tuple(range(sides-1,-1,-1)),tuple((len(pts)-1)*sides+j for j in range(sides))])
        self.add(verts,fs,True)
    def cylinder(self,a,b,r,sides=16):self.tube([a,b],r,sides)
    def finish(self):
        if not self.faces:return
        me=bpy.data.meshes.new(self.coll+' / '+self.mat);me.from_pydata(self.verts,[],self.faces);me.update()
        for name,uv in [('MetricUV',self.uv),('WeatherUV',self.uv2),('LeafUV',self.leafuv)]:
            layer=me.uv_layers.new(name=name);layer.data.foreach_set('uv',np.array(uv,dtype=np.float32).ravel())
        for p,s in zip(me.polygons,self.smooth):p.use_smooth=s
        obj=link_object(bpy.data.objects.new(self.mat+' · '+self.coll,me),self.coll)
        obj.data.materials.append(M[self.mat])
        obj['review_status']='Blender only; Unreal import requires user approval'
        if self.bevel:
            mod=obj.modifiers.new('Real edge radii','BEVEL');mod.width=self.bevel;mod.segments=3;mod.limit_method='ANGLE';mod.angle_limit=.7
        return obj

def B(coll,mat,bevel=.008):
    key=(coll,mat,bevel)
    if key not in BATCHES:BATCHES[key]=Batch(coll,mat,bevel)
    return BATCHES[key]

def box(coll,mat,lo,hi,bevel=.008):B(coll,mat,bevel).box(lo,hi)
def tube(coll,mat,pts,r=.015,sides=8):B(coll,mat,0).tube(pts,r,sides)
def cylinder(coll,mat,a,b,r=.02,sides=12):B(coll,mat,0).cylinder(a,b,r,sides)

def poly_prism(coll,mat,pts,z0,z1,bevel=.01):
    n=len(pts);vs=[(x,y,z0) for x,y in pts]+[(x,y,z1) for x,y in pts]
    # Rings here are convex or star-shaped; an explicit central fan is stable.
    cx=sum(x for x,y in pts)/n;cy=sum(y for x,y in pts)/n
    vs.extend([(cx,cy,z0),(cx,cy,z1)]);fs=[]
    for i in range(n):
        j=(i+1)%n;fs.extend([(2*n,j,i),(2*n+1,n+i,n+j),(i,j,n+j,n+i)])
    B(coll,mat,bevel).add(vs,fs)

def wall_grid(coll,mat,u0,u1,z0,z1,holes,place,thickness=.3):
    us=sorted({u0,u1,*[x for h in holes for x in (h[0],h[1])]})
    zs=sorted({z0,z1,*[x for h in holes for x in (h[2],h[3])]})
    cells={(i,j) for i in range(len(us)-1) for j in range(len(zs)-1)
           if not any(a<(us[i]+us[i+1])/2<b and c<(zs[j]+zs[j+1])/2<d for a,b,c,d in holes)}
    vs=[];fs=[];idx={}
    def v(i,j,k):
        key=(i,j,k)
        if key not in idx:idx[key]=len(vs);vs.append(place(us[i],zs[j],k*thickness))
        return idx[key]
    for i,j in cells:
        fs.extend([(v(i,j,0),v(i+1,j,0),v(i+1,j+1,0),v(i,j+1,0)),
                   (v(i,j+1,1),v(i+1,j+1,1),v(i+1,j,1),v(i,j,1))])
        for nb,a,b in [((i-1,j),(i,j+1),(i,j)),((i+1,j),(i+1,j),(i+1,j+1)),
                       ((i,j-1),(i,j),(i+1,j)),((i,j+1),(i+1,j+1),(i,j+1))]:
            if nb not in cells:fs.append((v(*a,0),v(*b,0),v(*b,1),v(*a,1)))
    B(coll,mat,.006).add(vs,fs)

def window(a,b,z0,z1,plane='front',face=0,cols=3,rows=3,room=True):
    coll='02 · Casements, reveals and rooms'
    def bb(mat,u0,u1,h0,h1,d0,d1,bevel=.005):
        if plane=='front':box(coll,mat,(u0,face+d0,h0),(u1,face+d1,h1),bevel)
        elif plane=='south':box(coll,mat,(face+d0,u0,h0),(face+d1,u1,h1),bevel)
        elif plane=='rear':box(coll,mat,(u0,face-d1,h0),(u1,face-d0,h1),bevel)
        else:box(coll,mat,(face-d1,u0,h0),(face-d0,u1,h1),bevel)
    for u0,u1 in [(a,a+.055),(b-.055,b)]:bb('frame',u0,u1,z0,z1,.075,.19)
    for h0,h1 in [(z0,z0+.055),(z1-.055,z1)]:bb('frame',a,b,h0,h1,.075,.19)
    # White sealant against the reveal; a genuine recess, not a pane on a solid wall.
    for aa,ab in [(a+.045,a+.060),(b-.060,b-.045)]:
        bb('black',aa,ab,z0+.045,z1-.045,.17,.195)
    for c in range(1,cols):
        u=a+(b-a)*c/cols;bb('frame',u-.021,u+.021,z0,z1,.065,.20)
    for r in range(1,rows):
        h=z0+(z1-z0)*r/rows;bb('frame',a,b,h-.020,h+.020,.065,.20)
    for c in range(cols):
        for r in range(rows):
            aa=a+(b-a)*c/cols+.04;ab=a+(b-a)*(c+1)/cols-.04
            za=z0+(z1-z0)*r/rows+.04;zb=z0+(z1-z0)*(r+1)/rows-.04
            bb('glass' if cols>1 else 'frost',aa,ab,za,zb,.145,.162,0)
    bb('trim',a-.07,b+.07,z0-.065,z0,-.025,.29,.012)
    # Latches and slim opening hinges.
    for u in (a+.09,b-.09):bb('chrome',u-.015,u+.015,(z0+z1)/2-.08,(z0+z1)/2+.08,.042,.075)
    if room:
        k=random.randrange(4);kind='room'+str(k);bb(kind,a-.02,b+.02,z0-.02,z1+.02,1.12,1.15,0)
        # Pleated curtain strips set back from the glass. The layouts are estimates.
        for c in range(14):
            u=a+(b-a)*c/14;du=(b-a)/14*.72
            if c in (5,6,7,8):continue
            bb('cloth' if k==2 else 'curtainshade',u,u+du,z0+.02,z1-.03,.36+(.04 if c%2 else 0),.40+(.04 if c%2 else 0),0)

def architecture():
    coll='01 · Historic five-storey hotel'
    front_holes=[(a,b,z0,z1) for a,b in C.FRONT_BAYS for z0,z1 in C.WINDOW_ROWS]
    front_holes += [(1.0,3.65,.23,3.05),(4.83,8.45,.12,3.16),(9.52,12.25,.23,3.05)]
    wall_grid(coll,'front',0,C.W,0,C.H_PARAPET,front_holes,lambda u,z,d:(u,d,z))
    side_holes=[]
    for a,b in C.SIDE_BAYS:
        for z0,z1 in C.WINDOW_ROWS:side_holes.append((a,b,z0+(.68 if b-a<1 else 0),z1))
    ground_bays=[(1.05,3.85),(5.3,8.4),(10.3,13.2),(15.1,18.0),(20.1,22.8),(24.6,27.8)]
    side_holes += [(a,b,.30,3.08) for a,b in ground_bays]
    wall_grid(coll,'side',0,C.D,0,C.H_PARAPET,side_holes,lambda u,z,d:(d,u,z))
    box(coll,'wall',(C.W-.30,0,0),(C.W,C.D,C.H_PARAPET),.012)
    box(coll,'wall',(.30,C.D-.30,0),(C.W-.30,C.D,C.H_PARAPET),.012)
    box(coll,'roof',(.3,.3,C.H_ROOF-.18),(C.W-.3,C.D-.3,C.H_ROOF),.01)
    for a,b in C.FRONT_BAYS:
        for z0,z1 in C.WINDOW_ROWS:window(a,b,z0,z1)
    for a,b in C.SIDE_BAYS:
        for z0,z1 in C.WINDOW_ROWS:
            window(a,b,z0+(.68 if b-a<1 else 0),z1,'south',cols=1 if b-a<1.3 else 3,rows=2 if b-a<1 else 3)
    for a,b in ground_bays:window(a,b,.30,3.08,'south',cols=2,rows=2)
    for a,b in [(1.0,3.65),(4.83,8.45),(9.52,12.25)]:window(a,b,.22,3.05,cols=2,rows=2)
    # Deep eyebrows. On the side they run continuously; the front has three stops.
    for z0,z1 in C.WINDOW_ROWS:
        z=z1+.06
        box(coll,'trim',(-.48,-.44,z),(0.04,C.D+.12,z+.14),.045)
        for i,(a,b) in enumerate(C.FRONT_BAYS):
            # The outside bays wrap around their corners; only the centre hood
            # stops on both sides. The straight-on and corner photos agree.
            aa=-.08 if i==0 else a-.16
            bb=C.W+.08 if i==2 else b+.16
            box(coll,'trim',(aa,-.46,z),(bb,.08,z+.14),.045)
        for a,b in [(3.8,4.05),(8.96,9.20)]:
            for j in range(6):box(coll,'wall',(a+j*.045,-.026,z0+.10),(a+j*.045+.022,.006,z0+.67),.004)
    box(coll,'trim',(-.10,-.32,3.34),(C.W+.10,.17,3.55),.035)
    box(coll,'trim',(-.23,0,3.34),(.15,C.D,3.55),.035)
    # Centre bay panels: raised shallow rectangles and a geometric chevron.
    for z0,z1 in C.WINDOW_ROWS[:3]:
        z=z1+.45
        for aa,bb in [(5.42,6.21),(7.08,7.88)]:
            for lo,hi in [((aa,-.048,z),(bb,-.012,z+.035)),((aa,-.048,z+.26),(bb,-.012,z+.295)),
                          ((aa,-.048,z),(aa+.035,-.012,z+.295)),((bb-.035,-.048,z),(bb,-.012,z+.295))]:box(coll,'trim',lo,hi,.005)
        tube(coll,'trim',[(6.30,-.04,z+.13),(6.65,-.04,z+.34),(7.0,-.04,z+.13)],.022)
        box(coll,'trim',(5.36,-.12,z-.20),(7.96,.01,z-.11),.025)
    # Raised stepped crown with vertical flutes, copied from the visible front.
    crown=[(3.90,17.15),(3.90,18.02),(4.40,18.1356),(5.36,17.98),
           (5.84,18.03),(6.16,18.1356),(6.73,18.1356),(7.02,18.02),
           (7.18,17.84),(7.52,17.84),(7.52,17.59),(8.0,17.59),(8.0,17.38),(9.0,17.15)]
    vs=[(x,y,z) for y in (-.08,.22) for x,z in crown];n=len(crown)
    fs=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    B(coll,'wall',.014).add(vs,fs)
    for a,b,zt in [(3.98,4.38,17.99),(4.77,5.30,17.94),(5.90,6.64,18.08),(7.19,7.48,17.78),(8.06,8.79,17.23)]:
        for j in range(int((b-a)/.065)):
            x=a+j*.065;box(coll,'trim',(x,-.096,16.48),(x+.022,-.073,zt),.004)
            box(coll,'groove',(x+.022,-.083,16.48),(x+.040,-.078,zt-.025),.002)
    for a in (2.7,10.55):
        for j in range(7):
            x=a+j*.06
            box(coll,'groove',(x,-.011,15.81),(x+.018,-.004,17.10),.002)
    # Roof guardrail, antenna, lift/stair enclosures; hidden equipment is estimated.
    for x in (.4,C.W-.4):
        for y in np.arange(1.0,C.D-1,1.7):cylinder('03 · Roof terrace','chrome',(x,y,C.H_PARAPET),(x,y,18.0),.022)
        for z in (17.55,17.98):tube('03 · Roof terrace','chrome',[(x,1,z),(x,C.D-1,z)],.024)
    box('03 · Roof terrace','wall',(C.W-2.0,3.5,16.7),(C.W,6.0,19.0),.035)
    box('03 · Roof terrace','trim',(C.W-2.12,3.38,18.98),(C.W+.12,6.12,19.12),.025)
    box('03 · Roof terrace','wall',(.4,28,16.7),(3.7,31.4,19.05),.035)
    cylinder('03 · Roof terrace','chrome',(2.6,29.2,19.05),(2.6,29.2,23.8),.022)
    for y in (32,35.5):
        box('03 · Roof terrace','chrome',(5.0,y,16.7),(6.4,y+1.2,17.6),.035)
        for yy in np.arange(y+.08,y+1.15,.13):box('03 · Roof terrace','dark',(5.02,yy,16.76),(6.38,yy+.025,17.54),.002)
    # North and rear windows are explicitly inferred, rather than claimed measured.
    for y in (9,15,21,27,33):
        for z0,z1 in C.WINDOW_ROWS:window(y,y+1.5,z0,z1,'north',face=C.W,cols=2,rows=3)
    # Lower west/south wing around the open patio.
    coll='04 · Lower rear wing and glazing'
    hs=[(a,a+2.3,z,z+1.8) for a in np.arange(-28.8,0,2.6) for z in (1.0,4.28,7.35)]
    wall_grid(coll,'wall',-30,0,0,C.REAR_HEIGHT,hs,lambda u,z,d:(u,C.REAR_FRONT+d,z))
    box(coll,'wall',(-30,C.REAR_FRONT,0),(-29.7,C.D,10.05),.012)
    box(coll,'wall',(-30,C.D-.3,0),(.3,C.D,10.05),.012)
    box(coll,'roof',(-29.7,C.REAR_FRONT+.3,9.77),(0,C.D-.3,9.91),.01)
    for a,b,z0,z1 in hs:window(a,b,z0,z1,face=C.REAR_FRONT,cols=2,rows=2)
    for z in (3.45,6.6,9.86):box(coll,'trim',(-30.3,C.REAR_FRONT-.47,z),(.15,C.REAR_FRONT+.15,z+.18),.035)
    for x in np.arange(-29,-.2,1.6):
        cylinder(coll,'chrome',(x,C.REAR_FRONT-.1,10),(x,C.REAR_FRONT-.1,10.92),.023)
    for z in (10.45,10.9):tube(coll,'chrome',[(-29.6,C.REAR_FRONT-.1,z),(0,C.REAR_FRONT-.1,z)],.022)

def text_obj(text,loc,size,mat='frame',rotation=(math.pi/2,0,0),name=None,extrude=.004):
    d=bpy.data.curves.new(name or text,'FONT');d.body=text;d.size=size;d.extrude=extrude;d.bevel_depth=.0015;d.bevel_resolution=2
    d.align_x='CENTER';d.align_y='CENTER'
    font=Path('/System/Library/Fonts/Supplemental/Arial Narrow.ttf')
    if font.exists():d.font=bpy.data.fonts.load(str(font),check_existing=True)
    o=link_object(bpy.data.objects.new(name or text,d),'08 · Signs and small fittings');o.location=loc;o.rotation_euler=rotation;d.materials.append(M[mat]);return o

def signage():
    coll='05 · Clevelander exposed neon and canopy'
    for x in np.arange(-29.5,.5,3.65):
        cylinder(coll,'gutter',(x,1.10,.14),(x+.22,1.10,C.CANOPY_Z),.055)
        cylinder(coll,'gutter',(x,7.0,.14),(x-.20,7.0,C.CANOPY_Z),.055)
        tube(coll,'dark',[(x,1.1,C.CANOPY_Z-.92),(x+.25,1.1,C.CANOPY_Z-.19),(x+.65,1.1,C.CANOPY_Z-.09)],.017)
        box(coll,'chrome',(x-.13,.97,.08),(x+.13,1.23,.13),.012)
    for y in (1.1,7):box(coll,'gutter',(-30,y-.12,C.CANOPY_Z-.18),(.7,y+.12,C.CANOPY_Z+.10),.025)
    for x in np.arange(-29.5,.6,1.82):
        box(coll,'frame',(x-.025,1.1,C.CANOPY_Z-.05),(x+.025,7.0,C.CANOPY_Z+.01),.005)
    # Part-retracted fabric shade leaves the pool visible, as in the reference.
    for x in np.arange(-29.5,-2,3.65):
        box(coll,'cloth',(x,5.15,C.CANOPY_Z+.01),(x+3.25,6.9,C.CANOPY_Z+.05),.005)
    tube(coll,'pink',[(-29.7,1.00,C.CANOPY_Z-.14),(.6,1.00,C.CANOPY_Z-.14)],.011)
    def paths(ch):
        if ch=='V':return .68,[([(.04,.97),(.34,.03),(.64,.97)],False)]
        return glyph(ch,.052,wide=.68)
    def letter(ch,x,z,h,wide=1):
        adv,strokes=paths(ch)
        for line,closed in strokes:
            # Flat extruded metal channel: the large C must not be a round balloon.
            pts=[Vector((x+u*h*wide,z+v*h)) for u,v in line]
            if closed:pts.append(pts[0].copy())
            vs=[]
            for i,p in enumerate(pts):
                direction=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
                normal=Vector((-direction.y,direction.x))*(.052*h/2)
                for y in (1.05,1.22):
                    vs.extend([(p.x+normal.x,y,p.y+normal.y),(p.x-normal.x,y,p.y-normal.y)])
            fs=[]
            for i in range(len(pts)-1):
                a=i*4;b=(i+1)*4
                fs.extend([(a,a+1,b+1,b),(a+2,b+2,b+3,a+3),(a,b,b+2,a+2),(a+1,a+3,b+3,b+1)])
            fs.extend([(0,2,3,1),tuple((len(pts)-1)*4+j for j in (0,1,3,2))])
            B(coll,'channel',.006).add(vs,fs)
            for loop in tube_loops(line,closed,.052,inset=.33):
                tube(coll,'pink',[(x+u*h*wide,1.025,z+v*h) for u,v in loop],.0085 if h<2 else .016,8)
        cylinder(coll,'chrome',(x+adv*h*wide/2,1.10,C.CANOPY_Z+.08),(x+adv*h*wide/2,1.10,z+.05),.016)
        return adv*h*wide
    letter('C',-17.70,C.SIGN_BASE,C.SIGN_C_HEIGHT,.83)
    x=-15.2
    for ch in 'LEVELANDER':x+=letter(ch,x,C.SIGN_BASE,.82)+.62
    # Small hotel doorway numbers and hardware.
    text_obj('1020',(6.63,-.345,3.06),.27,'chrome')
    for x in (6.13,6.9):
        cylinder('08 · Signs and small fittings','chrome',(x,-.05,1.10),(x,-.05,1.73),.018)
        for z in (1.12,1.71):cylinder('08 · Signs and small fittings','chrome',(x,.13,z),(x,-.05,z),.015)
    for x in (1.4,4.2,9.2,11.9):
        box('08 · Signs and small fittings','chrome',(x-.11,-.23,3.60),(x+.11,-.02,3.71),.02)
    for x in (-27,-17,-6):
        box('08 · Signs and small fittings','dark',(x-.33,1.0,C.CANOPY_Z-.51),(x+.33,1.28,C.CANOPY_Z-.09),.03)
        for r in (.13,.08):
            path=[(x+r*math.cos(a),.985,C.CANOPY_Z-.31+r*math.sin(a)) for a in np.linspace(0,math.tau,25)]
            tube('08 · Signs and small fittings','chrome',path,.012)
    # Burgundy curved entrance/signboard seen in the February 2026 street photo.
    # Event-specific copy and exact dimensions remain provisional.
    xc=-24.05;yy=-.80
    arch=[(xc-1.75,2.58),(xc+1.75,2.58)]
    arch += [(xc+1.75*math.cos(a),2.65+1.35*math.sin(a)) for a in np.linspace(0,math.pi,49)]
    n=len(arch);vs=[(x,y,z) for y in (yy,yy+.12) for x,z in arch]
    B('08 · Signs and small fittings','burgundy',.015).add(vs,[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    for r in (1, .94):
        tube('08 · Signs and small fittings','brass',[(xc+1.75*r*math.cos(a),yy-.018,2.65+1.35*r*math.sin(a)) for a in np.linspace(0,math.pi,49)],.018)
    for x in (xc-1.67,xc+1.67):
        box('08 · Signs and small fittings','brass',(x-.045,yy,.13),(x+.045,yy+.09,2.7),.01)
    text_obj('CLEVELANDER',(xc,yy-.025,3.53),.25,'brass')
    text_obj('SOUTH BEACH',(xc,yy-.025,3.26),.11,'frame')
    text_obj('HEADQUARTERS',(xc,yy-.025,2.87),.26,'frame')
    # A-frames and small menus, individually modelled rather than painted facade.
    for x,y in [(-28.3,-3.55),(-20.9,-3.6),(3.9,-3.65)]:
        box('08 · Signs and small fittings','frame',(x-.32,y-.04,.14),(x+.32,y+.04,1.12),.018)
        box('08 · Signs and small fittings','dark',(x-.27,y-.053,.31),(x+.27,y-.046,1.04),.006)
        for dx in (-.27,.27):tube('08 · Signs and small fittings','chrome',[(x+dx,y-.02,1.03),(x+dx,y+.35,.12)],.017)
        text_obj('POOL + PATIO',(x,y-.059,.88),.087,'frame')
        text_obj('LIVE MUSIC',(x,y-.059,.68),.085,'frame')
        text_obj('SOUTH BEACH',(x,y-.059,.46),.061,'frame')

def pool_outline(scale=1):
    cx,cy=C.POOL_CENTRE;rx,ry=C.POOL_RADII
    return [(cx+rx*scale*math.cos(a)*(1-.18*math.sin(a)),cy+ry*scale*math.sin(a)) for a in np.linspace(0,math.tau,97)[:-1]]

def pool_and_bar():
    coll='06 · Existing pool, water and saucer bar'
    inner=pool_outline();outer=pool_outline(1.10)
    # Real coping ring and pool lining, with the floor absent under the water.
    vs=[];fs=[]
    for pts,z in [(outer,.18),(inner,.18),(inner,-1.1)]:vs.extend([(x,y,z) for x,y in pts])
    n=len(inner)
    for i in range(n):j=(i+1)%n;fs.append((i,j,n+j,n+i))
    B(coll,'stone',.018).add(vs[:2*n],fs)
    fs=[(n+i,n+j,2*n+j,2*n+i) for i in range(n) for j in [(i+1)%n]]
    B(coll,'tile',.0).add(vs,fs)
    poly_prism(coll,'water',inner,.035,.055,0)
    poly_prism(coll,'tile',inner,-1.18,-1.12,0)
    # Tile grout joints and stainless pool access ladder.
    for z in (-.95,-.70,-.45,-.20,.05):
        tube(coll,'stone',[(x,y,z) for x,y in inner+[inner[0]]],.004,4)
    cx,cy=C.POOL_CENTRE
    for y in (cy-2.65,cy-1.95):
        tube(coll,'chrome',[(cx-4.05,y,.19),(cx-4.05,y,.82),(cx-3.85,y,.94),(cx-3.58,y,.77),(cx-3.58,y,-.75)],.032,12)
    for z in (-.6,-.32,-.04):cylinder(coll,'chrome',(cx-3.59,cy-2.65,z),(cx-3.59,cy-1.95,z),.034)
    # Saucer: flattened lenticular canopy with a thin edge and real V supports.
    sx,sy=C.SAUCER_CENTRE;r=C.SAUCER_RADIUS
    vs=[];rings=[(0,4.54),(.35,4.52),(.78,4.45),(1,4.31),(1,4.24),(.72,4.20),(0,4.17)]
    for rr,z in rings:
        vs.extend([(sx+r*rr*math.cos(a),sy+r*rr*math.sin(a),z) for a in np.linspace(0,math.tau,65)[:-1]])
    fs=[]
    for j in range(len(rings)-1):
        for i in range(64):k=(i+1)%64;fs.append((j*64+i,j*64+k,(j+1)*64+k,(j+1)*64+i))
    B(coll,'trim',.005).add(vs,fs,True)
    for dx,sign in [(-1.55,-1),(1.55,1)]:
        # Slanted flat supports are modelled as tapered prisms.
        pts=[(sx+dx-.22,sy-.33,1.05),(sx+dx+.22,sy-.33,1.05),
             (sx+dx+sign*.54+.24,sy-.33,4.24),(sx+dx+sign*.54-.24,sy-.33,4.24)]
        vv=pts+[(x,sy+.33,z) for x,y,z in pts]
        B(coll,'trim',.028).add(vv,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    # Glass-block counter is an ellipse around the bar, like the photographed one.
    for i,a in enumerate(np.linspace(0,math.tau,85)[:-1]):
        for row in range(4):
            angle=a+(row%2)*math.pi/84
            px=sx+3.42*math.cos(angle);py=sy+2.25*math.sin(angle)
            tangent=Vector((-3.42*math.sin(angle),2.25*math.cos(angle),0)).normalized()
            radial=Vector((math.cos(angle),math.sin(angle),0));p=Vector((px,py,.20+row*.205))
            vs=[p+tangent*u+radial*v+Vector((0,0,z)) for z in (0,.193) for v in (-.085,.085) for u in (-.13,.13)]
            B(coll,'poolglass',.008).add(vs,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)])
    counter=[(sx+3.75*math.cos(a),sy+2.54*math.sin(a)) for a in np.linspace(0,math.tau,73)[:-1]]
    poly_prism(coll,'stone',counter,1.03,1.15,.025)
    for a in np.linspace(0,math.tau,16,endpoint=False):
        stool(sx+4.05*math.cos(a),sy+2.95*math.sin(a),a+math.pi/2,.78)
    # Taps, bar back, worktop and downlights.
    box(coll,'chrome',(sx-1.3,sy-.36,1.12),(sx+1.3,sy+.36,1.2),.025)
    for x in (sx-.7,sx,sx+.7):
        tube(coll,'chrome',[(x,sy,1.2),(x,sy,1.65),(x,sy-.16,1.71),(x,sy-.25,1.54)],.025,12)
    for a in np.linspace(0,math.tau,7,endpoint=False):
        px=sx+2.9*math.cos(a);py=sy+2.9*math.sin(a)
        cylinder(coll,'warm',(px,py,4.18),(px,py,4.20),.055,16)
    area('Saucer warm counter', (sx,sy,3.9),(0,0,-1),4.4, (255,207,151),75,True)
    area('Saucer violet underside',(sx,sy,1.65),(0,0,1),3.4,(150,53,255),35,True)
    # Curved existing water features by the street edge (photographic estimates).
    for x0,x1,y in [(-29.6,-25.5,18.0),(-21.7,-3.2,.20)]:
        box(coll,'stone',(x0,y,.10),(x1,y+1.35,.35),.13)
        box(coll,'water',(x0+.16,y+.14,.35),(x1-.16,y+1.20,.37),.09)

def stool(x,y,angle=0,height=.70):
    coll='07 · Cafe furniture and parasols'
    for dx,dy in [(-.17,-.17),(.17,-.17),(-.17,.17),(.17,.17)]:
        cylinder(coll,'brass',(x+dx*1.2,y+dy*1.2,.12),(x+dx,y+dy,height-.04),.016)
    cylinder(coll,'rattan',(x,y,height-.04),(x,y,height+.035),.24,24)
    path=[(x+.24*math.cos(a),y+.24*math.sin(a),.30) for a in np.linspace(0,math.tau,25)]
    tube(coll,'brass',path,.013)

def chair(x,y,angle):
    coll='07 · Cafe furniture and parasols'
    def t(p):
        u,v,z=p;return (x+u*math.cos(angle)-v*math.sin(angle),y+u*math.sin(angle)+v*math.cos(angle),z)
    for u,v in [(-.20,-.20),(.20,-.20),(-.20,.20),(.20,.20)]:
        tube(coll,'brass',[t((u*1.15,v*1.15,.10)),t((u,v,.46))],.018)
    # Rounded seat and a curved woven back with brass surround.
    pts=[t((.255*math.cos(a),.235*math.sin(a),.47)) for a in np.linspace(0,math.tau,25)[:-1]]
    B(coll,'rattan',.01).add(pts,[tuple(range(len(pts)))])
    path=[t((-.23,.19,.43)),t((-.23,.21,.91)),t((-.17,.22,1.02)),t((.17,.22,1.02)),t((.23,.21,.91)),t((.23,.19,.43))]
    tube(coll,'brass',path,.020,10)
    B(coll,'rattan',.005).add([t((u,.214,z)) for u,z in [(-.20,.62),(.20,.62),(.20,.92),(-.20,.92)]],[(0,1,2,3)])
    for u in np.arange(-.18,.20,.045):tube(coll,'cloth',[t((u,.202,.64)),t((u,.202,.90))],.004,4)

def cafe_table(x,y,large=False):
    coll='07 · Cafe furniture and parasols';r=.58 if large else .42
    cylinder(coll,'dark',(x,y,.10),(x,y,.72),.045)
    cylinder(coll,'dark',(x,y,.09),(x,y,.13),.27,24)
    cylinder(coll,'stone',(x,y,.72),(x,y,.765),r,32)
    for dx,dy,ang in [(0,-.76,0),(0,.76,math.pi)]:chair(x+dx,y+dy,ang)
    if large:
        for dx,dy,ang in [(-.78,0,-math.pi/2),(.78,0,math.pi/2)]:chair(x+dx,y+dy,ang)
    # Condiment caddy, menu and a pair of glasses at plausible street scale.
    box(coll,'dark',(x-.08,y-.06,.765),(x+.08,y+.06,.85),.008)
    for dx in (-.17,.17):
        cylinder(coll,'glass',(x+dx,y+.07,.765),(x+dx,y+.07,.91),.032,12)

def parasol(x,y,opened=False):
    coll='07 · Cafe furniture and parasols'
    cylinder(coll,'chrome',(x,y,.12),(x,y,2.74),.025)
    box(coll,'stone',(x-.31,y-.31,.08),(x+.31,y+.31,.18),.045)
    if opened:
        n=8;vs=[(x,y,2.76)]+[(x+1.65*math.cos(a),y+1.65*math.sin(a),2.28) for a in np.linspace(0,math.tau,n+1)[:-1]]
        B(coll,'red',0).add(vs,[(0,i+1,(i+1)%n+1) for i in range(n)])
        for i in range(n):tube(coll,'frame',[vs[0],vs[i+1]],.012)
    else:
        n=12;vs=[]
        for z,r in [(1.05,.19),(1.35,.22),(1.75,.14),(2.20,.19),(2.63,.075),(2.75,.018)]:
            vs.extend([(x+r*(1.12 if i%2 else .88)*math.cos(i*math.tau/n),y+r*(1.12 if i%2 else .88)*math.sin(i*math.tau/n),z) for i in range(n)])
        fs=[]
        for k in range(5):
            for i in range(n):fs.append((k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i))
        B(coll,'red',0).add(vs,fs,True)
        tube(coll,'cloth',[(x+.15*math.cos(a),y+.15*math.sin(a),1.7) for a in np.linspace(0,math.tau,25)],.015)

def furniture():
    for x in (-27,-23,-19,-15,-11,-7,-3,1.8,6.2,10.6):
        cafe_table(x,-1.9)
        parasol(x-.9,-2.9,opened=x in (-23,-11))
    for x in (-26,-21,-16,-5):
        for y in (10.5,25.8):cafe_table(x,y,True)
    for x in (-11,-7,-3):
        box('07 · Cafe furniture and parasols','chrome',(x-.8,1.55,.1),(x+.8,1.63,1.08),.018)
        box('07 · Cafe furniture and parasols','stone',(x-.9,1.45,1.04),(x+.9,2.08,1.12),.025)
        for dx in (-.45,.45):stool(x+dx,2.65)
    # Picket fencing observed in both November 2021 and February 2026 photographs.
    for a,b in [(-31.2,-25.3),(-22.8,3.6),(7.5,13.4)]:
        for x in np.arange(a,b,.22):
            z=.99+(.015 if int(x*10)%2 else 0)
            pts=[(x-.045,-4.58,.12),(x+.045,-4.58,.12),(x+.045,-4.58,z-.07),(x,-4.58,z),(x-.045,-4.58,z-.07)]
            vs=pts+[(u,v+.045,w) for u,v,w in pts]
            B('09 · Fence and planters','frame',.005).add(vs,[(4,3,2,1,0),(5,6,7,8,9)]+[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)])
        for z in (.34,.77):box('09 · Fence and planters','frame',(a,-4.53,z),(b,-4.47,z+.065),.008)
    # Rooftop lounge furniture visible from elevated street views.
    for x,y in [(2.0,2.5),(6,2.5),(9.7,2.5),(2,8),(9.7,8)]:
        z=C.H_ROOF+.1
        for dx in (-.65,.65):
            box('03 · Roof terrace','chrome',(x+dx-.035,y-.42,z),(x+dx+.035,y+.45,z+.43),.012)
        box('03 · Roof terrace','stripe',(x-.65,y-.43,z+.33),(x+.65,y+.43,z+.52),.09)
        box('03 · Roof terrace','stripe',(x-.65,y+.28,z+.50),(x+.65,y+.43,z+1.08),.08)
        box('03 · Roof terrace','yellow',(x-.47,y+.18,z+.52),(x-.04,y+.30,z+.91),.075)

def palm(x,y,height,lean=(.4,.2),seed=1,wrap=True):
    rng=random.Random(seed);coll='10 · Original coconut palms'
    n=28;pts=[];radii=[]
    for j in range(n+1):
        t=j/n;pts.append(Vector((x+lean[0]*t*t,y+lean[1]*t*t,.12+height*t)))
        radii.append(.22*(1-.33*t)+.06*math.exp(-t*15))
    vs=[]
    for j,(p,r) in enumerate(zip(pts,radii)):
        vs.extend([p+Vector((r*(1+.025*math.sin(i*3.2+j))*math.cos(a),r*(1+.025*math.sin(i*3.2+j))*math.sin(a),0)) for i,a in enumerate(np.linspace(0,math.tau,17)[:-1])])
    fs=[]
    for j in range(n):
        for i in range(16):fs.append((j*16+i,j*16+(i+1)%16,(j+1)*16+(i+1)%16,(j+1)*16+i))
    B(coll,'bark',0).add(vs,fs,True)
    for j in range(1,n*2):
        t=j/(n*2);p=Vector((x+lean[0]*t*t,y+lean[1]*t*t,.12+height*t));r=.22*(1-.33*t)
        tube(coll,'bark',[p+Vector((r*math.cos(a),r*math.sin(a),0)) for a in np.linspace(0,math.tau,17)],.011,5)
    top=pts[-1]
    for k in range(17):
        angle=k*2.39996+rng.uniform(-.15,.15);length=rng.uniform(3.2,4.9)
        # Each arched frond has separate narrow leaflets, not a flat palm silhouette.
        lift=(2.25 if k<5 else (1.1 if k<11 else -.10))+rng.uniform(-.40,.25)
        along=Vector((math.cos(angle),math.sin(angle),0));cross=Vector((-math.sin(angle),math.cos(angle),0))
        def spine(t):return top+along*(length*t)+Vector((0,0,lift*math.sin(t*math.pi/1.65)-1.7*t*t))
        tube(coll,'leaf',[spine(t) for t in np.linspace(0,1,15)],.027,7)
        for j in range(2,47):
            t=j/48;mid=spine(t);width=(math.sin(math.pi*t)**.7)*rng.uniform(.57,.85)
            for s in (-1,1):
                tip=mid+cross*(s*width)+along*(.30+.15*t)+Vector((0,0,-.12-.45*t))
                root=mid-along*.026;edge=mid+along*.040
                center=(mid+tip)*.5+Vector((0,0,.028))
                blade=along*rng.uniform(.025,.045)
                verts=[root,center-blade,tip,center+blade,edge]
                B(coll,'leafgold' if k>14 else 'leaf',0).add(verts,[(0,1,2),(0,2,3,4)],True,[(.5,0),(0,.5),(.5,1),(1,.5),(1,0)])
    if wrap:
        for j in range(2,43):
            z=.12+j*.17
            if z>height-.7:break
            t=(z-.12)/height;px=x+lean[0]*t*t;py=y+lean[1]*t*t;r=.235*(1-.33*t)
            mat=['whiteled','pink','blue','green'][int(z/1.7+seed)%4]
            pp=[(px+r*math.cos(a),py+r*math.sin(a),z+.17*a/math.tau) for a in np.linspace(0,math.tau,17)]
            tube('11 · Palm light wraps',mat,pp,.008,6)
        # Discrete practical spill lights complement emissive geometry.
        area('Palm uplight '+str(seed),(x+.6,y-.4,.24),(-.1,.05,1),.35,
             (100,74,255) if seed%2 else (255,48,147),18,True)

def shrub(x,y,z=0,scale=1,seed=1):
    rng=random.Random(seed)
    for i in range(22):
        a=rng.uniform(0,math.tau);r=rng.uniform(.05,.3)*scale
        base=Vector((x+r*math.cos(a),y+r*math.sin(a),z))
        top=base+Vector((math.cos(a)*.28*scale,math.sin(a)*.28*scale,rng.uniform(.45,.95)*scale))
        tube('09 · Fence and planters','leaf',[base,top],.007,5)
        for j in range(4):
            p=base.lerp(top,(j+1)/5)
            q=p+Vector((math.cos(a+j)*.22*scale,math.sin(a+j)*.22*scale,.09*scale))
            v=(q-p).cross(Vector((0,0,1))).normalized()*.065*scale
            B('09 · Fence and planters','leaf',0).add([p,(p+q)/2+v,q,(p+q)/2-v],[(0,1,2),(0,2,3)],True,[(.5,0),(0,.5),(.5,1),(1,.5)])

def landscape():
    for i,x in enumerate((-29.4,-25.4,-21.0,-16.9,-12.8,-8.7,-4.6,-.5,3.6,8.0,12.5)):
        if i in (1,9):continue
        box('09 · Fence and planters','trim',(x-.36,-3.9,.12),(x+.36,-3.18,.70),.035)
        box('09 · Fence and planters','soil',(x-.31,-3.85,.69),(x+.31,-3.23,.72),.008)
        shrub(x,-3.54,.70,.9,100+i)
    for i,(x,y,h,lx,ly) in enumerate([(-29,-.4,10.8,.7,.5),(-24.3,-.4,12.3,1.0,.3),
        (-16.5,-.2,11.1,.5,.3),(-7.1,.1,12.4,.9,.1),(1.1,-.4,10.2,.3,.3),
        (10.9,-1.0,9.2,.25,.2),(-31.0,5.3,11.4,-.6,.3),(-30.8,13.4,12.8,-1.0,1.0),
        (-25.0,19.0,10.8,.6,-.2),(-12.6,26.7,10.4,.4,-.2),(-1.8,25.5,10.1,-.3,-.3)]):
        palm(x,y,h,(lx,ly),60+i)
    for i in range(16):shrub(-30.2,2+i*1.65,.18,1.1,200+i)

def grounds():
    coll='12 · Pavement and street context'
    # Patio grid skips the pool. Coping covers the stair-step edge of the subfloor.
    cx,cy=C.POOL_CENTRE;rx,ry=C.POOL_RADII
    step=.35
    for x in np.arange(-30,0,step):
        for y in np.arange(.0,C.REAR_FRONT,step):
            if ((x+step/2-cx)/(rx*1.04))**2+((y+step/2-cy)/(ry*1.04))**2 < 1.0:continue
            B(coll,'floor2' if (int((x+30)/2.8)+int(y/2.8))%4==0 else 'floor',0).add(
                [(x,y,.08),(min(x+step,0),y,.08),(min(x+step,0),min(y+step,C.REAR_FRONT),.08),(x,min(y+step,C.REAR_FRONT),.08)],[(0,1,2,3)])
    box(coll,'concrete',(-35,-5.0,-.17),(25,0,.05),.015)
    box(coll,'stone',(-30,0,-.25),(0,.12,.08),.008)
    box(coll,'stone',(-30,0,-.25),(-29.88,C.REAR_FRONT,.08),.008)
    for x in np.arange(-34,25,1.8):
        box(coll,'black',(x,-4.9,.052),(x+.009,-.1,.054),0)
    for y in (-3.2,-1.5):box(coll,'black',(-34,y,.052),(25,y+.009,.054),0)
    box(coll,'concrete',(-32,-5.20,-.18),(26,-4.90,.10),.06)
    box(coll,'asphalt',(-220,-42,-.32),(220,-5.2,-.21),.01)
    box(coll,'asphalt',(-45,-5.2,-.32),(-32.2,180,-.21),.01)
    box(coll,'concrete',(-220,-5.0,-.18),(220,0,-.04),.01)
    box(coll,'concrete',(-220,0,-.38),(220,220,-.25),.01)
    for x in np.arange(-58,50,7):box(coll,'roadpaint',(x,-13.65,-.205),(x+3.2,-13.53,-.200),0)
    for x in (-30.5,-29.1,-27.7,-26.3,-24.9,-23.5):box(coll,'concrete',(x,-22,-.202),(x+.75,-7,-.195),.005)
    # Drainage grate and manholes at pavement scale.
    for x in (-28,-4,17):
        box(coll,'dark',(x-.45,-5.48,-.19),(x+.45,-5.20,-.16),.018)
        for j in range(12):box(coll,'chrome',(x-.40+j*.07,-5.45,-.155),(x-.38+j*.07,-5.22,-.145),.003)
    cylinder(coll,'dark',(-14,-19,-.22),(-14,-19,-.195),.38,36)
    # Muted context: adjacent three-storey north block, not part of the landmark.
    box('13 · Approximate adjacent context','wall',(C.W+.28,.7,0),(C.W+13,35,10.7),.025)
    for z in (3.1,6.3,9.5):
        box('13 · Approximate adjacent context','trim',(C.W+.1,-.12,z),(C.W+13.3,1.5,z+.18),.025)
        for x in np.arange(C.W+.8,C.W+12,2.3):
            box('13 · Approximate adjacent context','glass',(x,.61,z+.42),(x+1.55,.70,z+2.28),.01)
            for xx in np.arange(x,x+1.6,.23):box('13 · Approximate adjacent context','frame',(xx,-.01,z+.2),(xx+.035,.06,z+1.08),.004)
            tube('13 · Approximate adjacent context','frame',[(x,-.02,z+1.1),(x+1.6,-.02,z+1.1)],.025)
    # The continuing street avoids a floating isolated model; these masses are
    # explicitly labelled context and excluded from future landmark packaging.
    for j,(x0,width,height) in enumerate([(27,14,13),(41,19,15),(60,16,11),(76,14,14),(90,22,12),(-64,18,16),(-83,19,14),(-104,21,17)]):
        box('13 · Approximate adjacent context','wall',(x0,1,0),(x0+width,29,height),.03)
        for z in np.arange(3.8,height-1.2,3.1):
            box('13 · Approximate adjacent context','trim',(x0-.1,.6,z+1.7),(x0+width+.1,1.3,z+1.84),.025)
            for x in np.arange(x0+1,x0+width-1,2.9):
                box('13 · Approximate adjacent context','glass',(x,.93,z),(x+1.5,.99,z+1.6),.008)
                for dx in (0,.75,1.5):box('13 · Approximate adjacent context','frame',(x+dx-.022,.87,z),(x+dx+.022,.94,z+1.6),.003)
        box('13 · Approximate adjacent context','gutter',(x0+.3,-.45,2.6),(x0+width-.3,1.0,2.85),.03)
    # Street practicals, with physically modelled lanterns and bases.
    for x in (-28.3,17.2,52.0):
        cylinder('12 · Pavement and street context','dark',(x,-4.35,.10),(x,-4.35,5.15),.055,12)
        cylinder('12 · Pavement and street context','dark',(x,-4.35,.1),(x,-4.35,.46),.17,12)
        box('12 · Pavement and street context','dark',(x-.23,-4.58,5.13),(x+.23,-4.12,5.23),.035)
        box('12 · Pavement and street context','warm',(x-.16,-4.51,5.23),(x+.16,-4.19,5.67),.03)
        box('12 · Pavement and street context','dark',(x-.25,-4.60,5.67),(x+.25,-4.10,5.79),.05)
        area('Warm Ocean Drive street light '+str(x),(x,-4.35,5.1),(0,-.3,-1),1.3,(255,214,165),230,True)

def area(name,at,aim,size,color,watts,night=False,size_y=None):
    d=bpy.data.lights.new(name,'AREA');d.shape='RECTANGLE';d.size=size;d.size_y=size_y or size
    d.color=rgb(color);d.energy=watts
    o=link_object(bpy.data.objects.new(name,d),'14 · Practical lighting');o.location=at
    o.rotation_euler=Vector(aim).to_track_quat('-Z','Y').to_euler()
    if night:NIGHT_LIGHTS.append((d,watts))
    return o

def lighting():
    # Broad wall wash follows the purple/pink appearance in the dated 2026 photo.
    for y in (3,10,17,24,32,38):
        area('South purple wash '+str(y),(-.70,y,3.9),(.13,0,1),3.0,(125,74,255),28,True,.35)
    for x in (1.8,6.6,11.2):
        area('Front rose wash '+str(x),(x,-.55,3.8),(0,.15,1),3.0,(255,53,145),22,True,.32)
    for x in (-26,-20,-14,-8,-2):
        area('Canopy warm practical '+str(x),(x,3.7,C.CANOPY_Z-.22),(0,0,-1),2.1,(255,210,158),22,True)
        if x>=-20:area('Sign spill '+str(x),(x,.65,3.95),(0,1,.4),2.8,(255,51,150),8,True,.45)
    area('Pool submerged blue',(C.POOL_CENTRE[0],C.POOL_CENTRE[1],-.65),(0,0,1),3,(58,154,255),32,True)
    area('Patio soft violet',(-17,16,7),(0,0,-1),12,(141,103,255),100,True)
    area('Opposite park street-light fill',(-13,-21,9.0),(0,0,-1),22,(205,214,237),800,True)
    area('Palm crowns warm venue wash',(-20,-2.5,4.8),(0,.1,1),19,(255,210,148),260,True,7)
    for y in (7,20,33):
        area('High facade violet wash '+str(y),(-6,y,10.2),(1,0,.10),9.5,(149,99,255),360,True,12.0)
    area('High front magenta wash',(6.6,-6,10.1),(0,1,.08),11.0,(244,105,217),250,True,12.0)
    area('Ocean sky fill',(-15,-18,19),(0,1,-.45),35,(192,211,255),900,False)
    d=bpy.data.lights.new('Morning sun','SUN');d.energy=2.1;d.angle=math.radians(1.2)
    o=link_object(bpy.data.objects.new('Morning sun',d),'14 · Practical lighting')
    o.rotation_euler=Vector((.65,.5,-.85)).to_track_quat('-Z','Y').to_euler()
    scene.world=bpy.data.worlds.new('Coastal daylight / night');scene.world.use_nodes=True
    nt=scene.world.node_tree;bg=nt.nodes.get('Background');sky=nt.nodes.new('ShaderNodeTexSky')
    try:sky.sky_type='NISHITA'
    except TypeError:pass
    if hasattr(sky,'sun_elevation'):sky.sun_elevation=.45;sky.sun_rotation=2.2
    if hasattr(sky,'air_density'):sky.air_density=.65
    if hasattr(sky,'dust_density'):sky.dust_density=.25
    nt.links.new(sky.outputs[0],bg.inputs[0]);bg.inputs['Strength'].default_value=.20
    # Camera sky has a coastal blue gradient; the physical sky still lights the
    # model and appears in reflections. No photographic backplate is embedded.
    cbg=nt.nodes.new('ShaderNodeBackground');cbg.name='Camera coastal sky';cbg.inputs['Strength'].default_value=.8
    coord=nt.nodes.new('ShaderNodeTexCoord');sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(coord.outputs['Normal'],sep.inputs[0])
    remap=nt.nodes.new('ShaderNodeMath');remap.operation='MULTIPLY_ADD';remap.inputs[1].default_value=-.5;remap.inputs[2].default_value=.5
    nt.links.new(sep.outputs['Z'],remap.inputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB');ramp.name='Coastal sky gradient'
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    for i,(pos,col) in enumerate([(.43,(180,203,214)),(.62,(54,120,181)),(1.0,(28,72,144))]):
        e=ramp.color_ramp.elements[0] if i==0 else ramp.color_ramp.elements.new(pos)
        e.position=pos;e.color=(*rgb(col),1)
    nt.links.new(remap.outputs[0],ramp.inputs[0]);nt.links.new(ramp.outputs[0],cbg.inputs[0])
    lp=nt.nodes.new('ShaderNodeLightPath');mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'],mix.inputs[0]);nt.links.new(bg.outputs[0],mix.inputs[1]);nt.links.new(cbg.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('World Output').inputs['Surface'])

def camera(name,eye,target,lens=34,shift_y=0):
    d=bpy.data.cameras.new(name);d.lens=lens;d.sensor_width=36;d.clip_end=800
    o=link_object(bpy.data.objects.new(name,d),'15 · Review cameras')
    o.location=eye;o.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler();d.shift_y=shift_y
    return o

def mode(night):
    for socket,value in EMISSIONS:socket.default_value=value if night else .0
    for d,watts in NIGHT_LIGHTS:d.energy=watts if night else 0
    bpy.data.lights['Morning sun'].energy=0 if night else 2.1
    bpy.data.lights['Ocean sky fill'].energy=1150 if night else 450
    bg=scene.world.node_tree.nodes.get('Background')
    cbg=scene.world.node_tree.nodes.get('Camera coastal sky')
    ramp=scene.world.node_tree.nodes.get('Coastal sky gradient')
    sky=next(n for n in scene.world.node_tree.nodes if n.type=='TEX_SKY')
    if night:
        for link in list(bg.inputs['Color'].links):scene.world.node_tree.links.remove(link)
        bg.inputs['Color'].default_value=(.025,.043,.095,1);bg.inputs['Strength'].default_value=.3
        for link in list(cbg.inputs['Color'].links):scene.world.node_tree.links.remove(link)
        cbg.inputs['Color'].default_value=(.008,.014,.032,1);cbg.inputs['Strength'].default_value=.8
    else:
        scene.world.node_tree.links.new(sky.outputs[0],bg.inputs['Color']);bg.inputs['Strength'].default_value=.13
        scene.world.node_tree.links.new(ramp.outputs[0],cbg.inputs['Color']);cbg.inputs['Strength'].default_value=.8
    scene.view_settings.exposure=1.0 if night else -.48

def set_render(draft):
    scene.render.engine='CYCLES';scene.cycles.samples=24 if draft else 112
    scene.cycles.use_denoising=True;scene.cycles.max_bounces=8
    scene.cycles.transparent_max_bounces=12;scene.cycles.transmission_bounces=6
    try:
        import addon_utils
        addon_utils.enable('cycles')
        cp=bpy.context.preferences.addons['cycles'].preferences;cp.compute_device_type='METAL';cp.get_devices()
        devices=[d for d in cp.devices if d.type=='METAL']
        if devices:
            for d in cp.devices:d.use=d.type=='METAL'
            scene.cycles.device='GPU'
    except Exception as exc:print('Cycles CPU fallback:',exc)
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    try:scene.view_settings.look='AgX - Medium High Contrast'
    except TypeError:pass
    # Subtle optical bloom keeps neon tubes legible and gives practicals a hot core.
    nt=bpy.data.node_groups.new('Clevelander · subtle photographic glow','CompositorNodeTree')
    scene.compositing_node_group=nt
    nt.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    r=nt.nodes.new('CompositorNodeRLayers');gl=nt.nodes.new('CompositorNodeGlare')
    gl.inputs['Type'].default_value='Fog Glow';gl.inputs['Quality'].default_value='High'
    if 'Threshold' in gl.inputs:gl.inputs['Threshold'].default_value=1.6
    if 'Strength' in gl.inputs:gl.inputs['Strength'].default_value=.23
    co=nt.nodes.new('NodeGroupOutput');nt.links.new(r.outputs['Image'],gl.inputs['Image']);nt.links.new(gl.outputs['Image'],co.inputs['Image'])

def night_review_scene(cams):
    """Two selectable lighting scenes, sharing geometry and packed textures."""
    scene.name='Clevelander · DAY'
    scene.use_fake_user=True
    mode(True)
    night=scene.copy();night.name='Clevelander · NIGHT';night.use_fake_user=True
    for child in list(night.collection.children):night.collection.children.unlink(child)
    for obj in list(night.collection.objects):night.collection.objects.unlink(obj)
    night.world=scene.world.copy()
    emission_trees={socket.id_data.name for socket,value in EMISSIONS}
    mats={m.name:m.copy() for m in M.values() if m.node_tree.name in emission_trees}
    night_colls={}
    for source in list(scene.objects):
        obj=source.copy()
        if obj.type=='LIGHT':obj.data=source.data.copy()
        name=source.users_collection[0].name+' · NIGHT'
        if name not in night_colls:
            coll=bpy.data.collections.new(name);night.collection.children.link(coll);night_colls[name]=coll
        night_colls[name].objects.link(obj)
        for slot in obj.material_slots:
            if slot.material and slot.material.name in mats:
                name=slot.material.name;slot.link='OBJECT';slot.material=mats[name]
        if source==cams['night']:night.camera=obj
    night.render.filepath=str(OUT/'night.png')
    mode(False)
    return night

def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    parser=argparse.ArgumentParser();parser.add_argument('--render',nargs='*',default=[]);parser.add_argument('--draft',action='store_true')
    opts=parser.parse_args(args)
    grounds();architecture();signage();pool_and_bar();furniture();landscape();lighting()
    for b in BATCHES.values():b.finish()
    # Recalculate to make wall-grid and custom convex face normals consistently outward.
    import bmesh
    for o in scene.objects:
        if o.type=='MESH':
            bm=bmesh.new();bm.from_mesh(o.data)
            bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.00001)
            bmesh.ops.dissolve_degenerate(bm,edges=bm.edges,dist=.000001)
            bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free()
    study=C.PHOTO_MATCH
    eye=study['eye'];yaw=study['yaw_rad'];target=(eye[0]+math.sin(yaw),eye[1]+math.cos(yaw),eye[2])
    cams={
        'day':camera('DAY · whole site',(-34,-47,2.1),(-4,12,2.1),38,.12),
        'night':camera('NIGHT · whole site',(-34,-47,2.1),(-4,12,2.1),38,.12),
        'street':camera('STREET · south corner',(-43,-12,2.0),(-1,10,8.6),31),
        'night_street':camera('NIGHT STREET · south corner',(-43,-12,2.0),(-1,10,8.6),31),
        'match':camera('MATCH · P Hughes 2021 estimated',eye,target,study['lens_mm'],study['shift_y']),
        'detail':camera('DETAIL · historic front',(3,-11,7.6),(6.65,0,10.9),31),
        'patio':camera('PATIO · saucer and neon',(-26,-6,2.0),(-11,13,5.5),27),
    }
    scene['asset']='Clevelander South Beach · 1020 Ocean Drive'
    scene['status']='BLENDER REVIEW ONLY · awaiting user approval before Unreal import'
    scene['references']='Disposable folder: '+str(C.REFERENCE_DIR)
    scene['latest_dated_photo']='3 February 2026; changes after this date not photographically verified'
    scene['estimated_dimensions']=json.dumps(C.dimensions())
    scene['excluded']='Proposed redevelopment tower; copied photo textures; unlicensed palm model'
    set_render(opts.draft)
    scene.camera=cams['day'];mode(False)
    scene.render.resolution_x=1800;scene.render.resolution_y=1200
    # Only model textures are loaded: no reference image is packed into the blend.
    bpy.ops.file.pack_all()
    (OUT/'dimensions.json').write_text(json.dumps(C.dimensions(),indent=2))
    for area_ui in bpy.context.screen.areas if bpy.context.screen else []:
        if area_ui.type=='VIEW_3D':area_ui.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'clevelander.blend'))
    for name in opts.render:
        if name not in cams:continue
        scene.camera=cams[name];mode(name in ('night','patio','night_street'))
        w,h=(1200,836) if name=='match' else (1200,800)
        if not opts.draft:w,h=(1800,1254) if name=='match' else (1800,1200)
        scene.render.resolution_x=w;scene.render.resolution_y=h
        scene.render.filepath=str(OUT/(name+('_draft' if opts.draft else '')+'.png'))
        bpy.ops.render.render(write_still=True)
        print('CLEVELANDER RENDERED',scene.render.filepath,flush=True)
    scene.camera=cams['day'];mode(False)
    scene.render.resolution_x=1800;scene.render.resolution_y=1200
    night_review_scene(cams)
    readme=bpy.data.texts.new('START HERE · Clevelander review')
    readme.write('CLEVELANDER SOUTH BEACH — BLENDER REVIEW\n\n'
                 'Choose the DAY or NIGHT scene in the top bar. Both share the\n'
                 'same geometry and packed textures; their lighting is separate.\n'
                 'Review cameras include whole site, street, photo-match, facade\n'
                 'detail and the patio. The match camera is an estimate.\n\n'
                 'No Unreal import has been performed. Awaiting user approval.\n'
                 'Reference photos are separate in the disposable Desktop folder.\n'
                 'No reference photograph is used as a model texture or packed here.\n\n'
                 +json.dumps(C.dimensions(),indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'clevelander.blend'))
    print('CLEVELANDER COMPLETE',len(scene.objects),'objects',sum(len(o.data.polygons) for o in scene.objects if o.type=='MESH'),'base polygons',flush=True)

if __name__=='__main__':main()
