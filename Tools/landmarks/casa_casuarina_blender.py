"""Photo-led Casa Casuarina review model. Blender only; no Unreal writes.

Run: Blender -b --factory-startup -P Tools/landmarks/casa_casuarina_blender.py
     -- --render day night street match
Sources, estimates and unresolved details: Saved/Landmarks/casa_casuarina/REVIEW.md.
Frame: x south -> north along Ocean Drive, y west into site, z above sidewalk, m.
"""
import argparse
import json
import math
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Saved/Landmarks/casa_casuarina'
TEX = OUT / 'textures'
OUT.mkdir(parents=True, exist_ok=True)
TEX.mkdir(exist_ok=True)
random.seed(1116)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.unit_settings.system = 'METRIC'
S.unit_settings.length_unit = 'METERS'
W = 65.2 * .3048  # survey-derived front span; alignment to OSM is approximate
D = 105.1 * .3048
LOT_W, LOT_D = 150 * .3048, 130 * .3048
CX = 9.86
MATERIALS = {}
BUFFERS = {}
NIGHT_LIGHTS = []
MESH_PREFIX = ''


def srgb(rgb):
    return tuple(((v / 255 + .055) / 1.055) ** 2.4 if v / 255 > .04045 else v / 3294.6 for v in rgb)


def authored_map(name, kind):
    """Original raster PBR maps, deterministic, not copied from reference photos."""
    n = 512
    rng = np.random.default_rng(1116 + len(name))
    y, x = np.mgrid[:n, :n] / n
    fine = rng.normal(0, 1, (n, n))
    if kind == 'wood':
        h = np.sin(x * 380 + np.sin(y * 9) * 2 + np.sin(y * 35) * .5) * .16 + fine * .04
        h += np.sin(x * 31 + np.sin(y * 7)) * .15
        col = np.array([.25, .105, .041])[None, None, :] * (1 + h[..., None])
        rough = .48 + h * .2
    elif kind == 'bark':
        h = np.sin(y * 190 + np.sin(x * 15) * .4) * .075 + fine * .035
        col = np.array([.30, .29, .26])[None, None, :] * (1 + h[..., None])
        rough = .85 + h * .08
    elif kind == 'leaf':
        h = np.sin(x * 110 + y * 45) * .07 + fine * .025
        col = np.array([.085, .19, .032])[None, None, :] * (1 + h[..., None])
        rough = .42 + h
    elif kind == 'metal':
        h = fine * .075 + np.sin(x * 12) * np.sin(y * 21) * .025
        col = np.array([.032, .044, .049])[None, None, :] * (1 + h[..., None])
        rough = .36 + h
    elif kind == 'canvas':
        h = .07 * np.sin(x * 800) + .07 * np.sin(y * 800) + fine * .02
        col = np.array([.79, .77, .69])[None, None, :] * (1 + h[..., None] * .18)
        rough = np.clip(.8 + h, 0, 1)
    else:
        h = fine * .05 + np.sin(x * 17) * np.sin(y * 23) * .06
        col = np.array([.48, .17, .062])[None, None, :] * (1 + h[..., None])
        rough = .72 + h
    # Blender image pixels are scene-linear. Saved files are ordinary image maps.
    for suffix, data, colorspace in [('C', col, 'sRGB'), ('R', np.repeat(rough[..., None], 3, axis=2), 'Non-Color')]:
        img = bpy.data.images.new(name + '_' + suffix, width=n, height=n)
        rgba = np.concatenate([np.clip(data, 0, 1), np.ones((n, n, 1))], axis=2).astype(np.float32)
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = str(TEX / (name + '_' + suffix + '.png'))
        img.file_format = 'PNG'
        img.save()
        img.colorspace_settings.name = colorspace
    # Normal map derived from authored height; image texture, portable to a game material.
    dy, dx = np.gradient(h)
    normals = np.stack([-dx * 4, -dy * 4, np.ones_like(h)], axis=2)
    normals /= np.linalg.norm(normals, axis=2)[..., None]
    img = bpy.data.images.new(name + '_N', width=n, height=n)
    img.colorspace_settings.name = 'Non-Color'
    rgba = np.concatenate([normals * .5 + .5, np.ones((n, n, 1))], axis=2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(TEX / (name + '_N.png'))
    img.file_format = 'PNG'
    img.save()


def material(name, rgb, rough=.7, metal=0, scan=None, generated=None, emission=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*srgb(rgb), 1)
    ns, lk = m.node_tree.nodes, m.node_tree.links
    p = ns.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*srgb(rgb), 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emission:
        p.inputs['Emission Color'].default_value = (*srgb(rgb), 1)
        p.inputs['Emission Strength'].default_value = emission
    if scan or generated:
        uv = ns.new('ShaderNodeTexCoord')
        if scan:
            base = ROOT / 'Tools/textures/ground' / ('T_' + scan + '_C.png')
            normal = ROOT / 'Tools/textures/ground' / ('T_' + scan + '_N.png')
        else:
            if not (TEX / (generated + '_C.png')).exists():
                authored_map(generated, generated)
            base, normal = TEX / (generated + '_C.png'), TEX / (generated + '_N.png')
        c = ns.new('ShaderNodeTexImage'); c.image = bpy.data.images.load(str(base), check_existing=True)
        lk.new(uv.outputs['UV'], c.inputs['Vector'])
        mix = ns.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1
        tint = tuple(v * 1.16 for v in srgb(rgb)) if scan else (1, 1, 1)
        mix.inputs[2].default_value = (*tint, 1)
        lk.new(c.outputs['Color'], mix.inputs[1]); lk.new(mix.outputs[0], p.inputs['Base Color'])
        if scan:
            lk.new(c.outputs['Alpha'], p.inputs['Roughness'])
        else:
            r = ns.new('ShaderNodeTexImage'); r.image = bpy.data.images.load(str(TEX / (generated + '_R.png')), check_existing=True)
            r.image.colorspace_settings.name = 'Non-Color'
            lk.new(uv.outputs['UV'], r.inputs['Vector']); lk.new(r.outputs['Color'], p.inputs['Roughness'])
        n = ns.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(str(normal), check_existing=True)
        n.image.colorspace_settings.name = 'Non-Color'; lk.new(uv.outputs['UV'], n.inputs['Vector'])
        nm = ns.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = .45 if scan else .35
        if scan:  # stored project normal maps use DirectX convention
            sep = ns.new('ShaderNodeSeparateColor'); comb = ns.new('ShaderNodeCombineColor'); inv = ns.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1
            lk.new(n.outputs['Color'], sep.inputs[0]); lk.new(sep.outputs[0], comb.inputs[0]); lk.new(sep.outputs[1], inv.inputs[1]); lk.new(inv.outputs[0], comb.inputs[1]); lk.new(sep.outputs[2], comb.inputs[2]); lk.new(comb.outputs[0], nm.inputs['Color'])
        else:
            lk.new(n.outputs['Color'], nm.inputs['Color'])
        lk.new(nm.outputs['Normal'], p.inputs['Normal'])
    MATERIALS[name] = m
    return name


STUCCO = material('Warm ivory lime stucco', (244, 239, 220), scan='Stucco')
TRIM = material('Painted warm white trim', (249, 246, 231), scan='Stucco')
STONE = [material('Carved oolitic limestone %02d' % i, (int(211 + i * 3), int(198 + i * 3), int(170 + i * 4)), scan='Keystone') for i in range(7)]
CORAL = material('Pitted coral rock stair treads', (221, 212, 192), scan='Coral')
DIRT = material('Rain-darkened ledge stone', (131, 125, 104), scan='Keystone')
IRON = material('Weathered graphite wrought iron', (33, 43, 48), .32, .78, generated='metal')
SCREEN = material('Grey blue lattice enamel', (48, 60, 65), .45, .4)
GOLD = material('Muted gilding', (206, 157, 57), .27, .83)
WOOD = material('Oiled aged hardwood door', (110, 57, 27), generated='wood')
ROOFS = [material('Handmade terracotta %02d' % i, (146 + i * 8, 64 + i * 5, 37 + i * 3), generated='terracotta') for i in range(7)]
for i,key in enumerate(ROOFS):
    mix=next(n for n in MATERIALS[key].node_tree.nodes if n.type=='MIX_RGB')
    mix.inputs[2].default_value=(.64+i*.06,.58+i*.055,.55+i*.045,1)
GLASS = material('Blue grey reflective glazing', (25, 36, 43), .19, .15)
OCCUPIED_GLASS = material('Occupied rooms behind blue grey glazing', (28, 37, 42), .22, .12)
SHADOW = material('Unlit room depth', (20, 21, 19), .95)
CURTAIN = material('Warm linen behind glazing', (158, 139, 99), .9)
LIT = material('Amber room light', (255, 184, 89), .8, emission=.6)
BARK = material('Royal palm ringed bark', (111, 109, 89), generated='bark')
LEAF = material('Palm leaf image PBR', (64, 108, 35), generated='leaf')
LEAF2 = material('Sunlit olive leaf', (83, 119, 40), .57)
HEDGE = material('Hedge dark glossy leaves', (32, 68, 27), .5)
POT = material('Orange ochre planter', (214, 133, 55), generated='terracotta')
next(n for n in MATERIALS[POT].node_tree.nodes if n.type=='MIX_RGB').inputs[2].default_value=(1,.72,.42,1)
next(n for n in MATERIALS[WOOD].node_tree.nodes if n.type=='MIX_RGB').inputs[2].default_value=(.47,.43,.38,1)
CANVAS = material('Ivory woven parasol', (244, 241, 220), generated='canvas')
PAVING = material('Red Ocean Drive concrete sidewalk', (157, 83, 66), scan='Walk')
ROAD = material('Ocean Drive asphalt', (120, 121, 116), scan='AspStreet')
SOIL = material('Planter soil', (45, 34, 22), .99)
WATER = material('Turquoise pool water', (31, 135, 152), .15, .15)
BULB = material('Warm fairy bulbs', (255, 210, 132), .4, emission=4)
WHITE = material('Porcelain', (242, 239, 222), .24)
YELLOW = material('Weathered yellow curb', (222, 166, 54), .85)


def buffer(group, mat):
    k = (group, mat)
    if k not in BUFFERS:
        BUFFERS[k] = [[], [], [], []]
    return BUFFERS[k]


def mesh(name, verts, faces, mat, smooth=False, uv=None):
    b = buffer(MESH_PREFIX+name, mat); offset = len(b[0]); b[0].extend(verts)
    for f in faces:
        b[1].append(tuple(i + offset for i in f)); b[2].append(smooth)
        if uv:
            b[3].append([uv[i] for i in f])
        else:
            p = [Vector(verts[i]) for i in f]; n = (p[1] - p[0]).cross(p[2] - p[0]); a = max(range(3), key=lambda k: abs(n[k]))
            axes = ((1, 2), (0, 2), (0, 1))[a]
            b[3].append([(v[axes[0]] / 2, v[axes[1]] / 2) for v in p])


def box(name, lo, hi, mat):
    x, y, z = lo; X, Y, Z = hi
    v = [(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)]
    mesh(name, v, [(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)], mat)


def tube(name, pts, r, mat, sides=8, closed=False, radii=None):
    pts = [Vector(p) for p in pts]; v = []; uvs = []
    for i,p in enumerate(pts):
        t = pts[(i+1)%len(pts)]-pts[i-1] if closed else pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]
        t.normalize(); u = t.cross(Vector((0,0,1)))
        if u.length < .01: u = t.cross(Vector((0,1,0)))
        u.normalize(); vv = t.cross(u)
        rad = radii[i] if radii else r
        for j in range(sides):
            a = j * math.tau / sides; v.append(tuple(p+rad*(math.cos(a)*u+math.sin(a)*vv))); uvs.append((j/sides,i/8))
    f=[]
    for i in range(len(pts) if closed else len(pts)-1):
        for j in range(sides):f.append((i*sides+j,i*sides+(j+1)%sides,((i+1)%len(pts))*sides+(j+1)%sides,((i+1)%len(pts))*sides+j))
    if not closed:f.extend([tuple(reversed(range(sides))),tuple((len(pts)-1)*sides+j for j in range(sides))])
    mesh(name,v,f,mat,True,uvs)


def lathe(name,x,y,profile,mat,n=32):
    v=[];uv=[]
    for i,(r,z) in enumerate(profile):
        for j in range(n):
            a=j*math.tau/n;v.append((x+r*math.cos(a),y+r*math.sin(a),z));uv.append((j/n,z))
    f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(profile)-1) for j in range(n)]
    mesh(name,v,f,mat,True,uv)


def sphere(name,c,r,mat,scale=(1,1,1),n=10):
    v=[]
    for i in range(n+1):
        a=math.pi*i/n
        for j in range(n*2):
            b=math.tau*j/(n*2);v.append((c[0]+r*math.sin(a)*math.cos(b)*scale[0],c[1]+r*math.sin(a)*math.sin(b)*scale[1],c[2]+r*math.cos(a)*scale[2]))
    mesh(name,v,[(i*2*n+j,i*2*n+(j+1)%(2*n),(i+1)*2*n+(j+1)%(2*n),(i+1)*2*n+j) for i in range(n) for j in range(2*n)],mat,True)


def extrude(name,poly,y0,y1,mat):
    from mathutils.geometry import tessellate_polygon
    v=[(x,y0,z) for x,z in poly]+[(x,y1,z) for x,z in poly]; n=len(poly)
    ring=[Vector((x,z,0)) for x,z in poly]; tris=tessellate_polygon([ring])
    lookup={tuple(p):i for i,p in enumerate(ring)}
    f=[]
    for t in tris:
        ids=tuple(p if isinstance(p,int) else lookup[tuple(p)] for p in t);f.extend([ids,tuple(i+n for i in reversed(ids))])
    f.extend([(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
    mesh(name,v,f,mat)


def arch(cx,w,bottom,top,rise=None,point=False,n=30):
    r=w/2;rise=r if rise is None else rise;spring=top-rise
    if point:
        curve=[(cx-r+2*r*i/n,spring+rise*(1-abs(2*i/n-1))**.68) for i in range(n+1)]
    else:
        curve=[(cx-r*math.cos(math.pi*i/n),spring+rise*math.sin(math.pi*i/n)) for i in range(n+1)]
    return [(cx-r,bottom)]+curve+[(cx+r,bottom)]


def outline(name,poly,y,r,mat,closed=True):
    tube(name,[(x,y,z) for x,z in poly],r,mat,closed=closed)


def wall_band(x0,x1,z0,z1,holes,y=0,thick=.38,mat=STUCCO,name='Facade walls'):
    left=x0
    for cx,w,b,t,rise,point in sorted(holes):
        a,bx=cx-w/2,cx+w/2
        box(name,(left,y,z0),(a,y+thick,z1),mat)
        box(name,(a,y,z0),(bx,y+thick,b),mat)
        poly=arch(cx,w,b,t,rise,point)
        curve=poly[1:-1]
        extrude(name,curve+[(bx,z1),(a,z1)],y,y+thick,mat)
        left=bx
    box(name,(left,y,z0),(x1,y+thick,z1),mat)


def window(cx,w,b,t,rise=0,y=0,grille=False,panes=3):
    poly=arch(cx,w,b,t,rise) if rise else [(cx-w/2,b),(cx-w/2,t),(cx+w/2,t),(cx+w/2,b)]
    extrude('Window room shadows',poly,y+.32,y+.52,SHADOW)
    occupied = b>7 and (cx<4.6 or cx>12)
    extrude('Individual reflective window panes',poly,y+.14,y+.16,OCCUPIED_GLASS if occupied else GLASS)
    outline('Modelled window frames',poly,y+.08,.043,TRIM)
    spring=t-rise
    box('Window sills',(cx-w/2-.1,y-.1,b-.07),(cx+w/2+.1,y+.18,b+.015),TRIM)
    # The panes have real mullions and a dark room behind them, not a wall decal.
    for xx in [cx]+([cx-w*.25,cx+w*.25] if w>1.0 else []):
        tube('Glazing bars',[(xx,y+.055,b+.035),(xx,y+.055,spring-.015)],.018,TRIM,sides=6)
    for i in range(1,panes):
        zz=b+(spring-b)*i/panes;tube('Glazing bars',[(cx-w/2,y+.055,zz),(cx+w/2,y+.055,zz)],.018,TRIM,sides=6)
    if rise:
        tube('Arched fanlight transom',[(cx-w/2,y+.04,spring),(cx+w/2,y+.04,spring)],.03,TRIM)
        tube('Fanlight centre',[(cx,y+.04,spring),(cx,y+.04,t)],.015,TRIM)
    # A few linen curtains and warm openings, deliberately behind the glass.
    for side in [-1,1]:
        xx=cx+side*w*.36
        box('Recessed linen curtains',(xx-w*.08,y+.23,b+.04),(xx+w*.08,y+.24,spring-.06),CURTAIN)
    if grille:
        for xx in np.arange(cx-w/2+.07,cx+w/2,.15):tube('Basement security iron',[(xx,y-.1,b),(xx,y-.1,t+.04)],.017,IRON)
        for zz in [b+.2,b+(t-b)*.55,t-.15]:tube('Basement security iron',[(cx-w/2,y-.1,zz),(cx+w/2,y-.1,zz)],.019,IRON)


def scroll(name,cx,y,cz,rx,rz,mat=GOLD):
    pts=[(cx+rx*math.sin(a)*(1+.24*math.cos(2*a)),y,cz+rz*math.cos(a)) for a in np.linspace(0,math.tau,40)]
    tube(name,pts,.014,mat,closed=True)


def railing(a,b,y,z,height=1.02,ornate=True):
    for h in [0,height*.13,height]:tube('Balcony rails',[(a,y,z+h),(b,y,z+h)],.024,IRON)
    for x in np.arange(a,b+.05,.22):
        tube('Balcony balusters',[(x,y,z),(x,y,z+height)],.013,IRON,sides=6)
        sphere('Rail gilded beads',(x,y,z+height*.45),.023,GOLD,n=5)
    if ornate:
        for x in np.arange(a+.34,b,.73):
            # Stacked quatrefoil curls, observed on both balcony photographs.
            for zz in [-.14,.14]:scroll('Gilded balcony quatrefoils',x,y-.012,z+height*.48+zz,.085,.125)
            for sign in [-1,1]:
                tube('Gilded balcony curls',[(x+sign*.09*math.cos(t),y-.014,z+height*.48+.07*math.sin(t)) for t in np.linspace(-math.pi/2,math.pi/2,18)],.012,GOLD)


def balcony(a,b,z,depth=.65):
    box('Projecting balcony slabs',(a,-depth,z-.18),(b,.12,z),TRIM)
    box('Balcony rim mouldings',(a-.035,-depth-.035,z-.07),(b+.035,.12,z+.025),TRIM)
    railing(a+.03,b-.03,-depth,z)
    for x in [a+.03,b-.03]:
        for zz in [z,z+1.02]:tube('Balcony return rails',[(x,-depth,zz),(x,0,zz)],.024,IRON)
        for yy in np.arange(-depth+.15,0,.2):tube('Balcony return balusters',[(x,yy,z),(x,yy,z+1.02)],.013,IRON)


def build_facade():
    lows=[(1.15,1.1,1.55,2.82,0,False),(5.63,1.15,1.55,2.82,0,False),(CX,2.65,1.13,5.45,1.48,True),(13.7,1.1,1.55,2.82,0,False),(18.0,1.0,1.55,2.82,0,False)]
    wall_band(0,W,0,3.4,[x for x in lows if x[0]!=CX])
    # Door void cut right through the first two bands, avoiding a solid wall behind it.
    # Replace the centre fill in those bands with a dedicated portal void via boolean.
    mid=[(.62,.58,4.32,5.95,.29,False),(1.65,.58,4.32,5.95,.29,False),(2.68,.58,4.32,5.95,.29,False),(5.82,1.42,3.85,5.9,0,False),(CX,2.65,3.4,5.45,1.48,True),(12.85,1.25,3.85,5.95,.625,False),(14.38,1.25,3.85,5.95,.625,False),(16.93,.95,4.37,5.88,0,False),(18.65,.95,4.37,5.88,0,False)]
    mid=[(c,w,b+.35,t+.35,r,p) if c!=CX else (c,w,b,t,r,p) for c,w,b,t,r,p in mid]
    wall_band(0,W,3.4,7.14,mid)
    high=[(1.7,1.25,7.65,9.8,.625,False),(4.15,1.25,7.65,9.8,.625,False),(6.62,1.25,7.65,9.8,.625,False)]
    wall_band(0,8.48,7.14,10.65,high)
    upper=[(9.6,1.14,7.35,9.44,0,False),(12.7,.9,7.9,9.35,0,False),(14.05,.9,7.9,9.35,0,False),(16.75,.9,7.9,9.35,0,False),(18.16,.9,7.9,9.35,0,False)]
    wall_band(8.48,W,7.14,9.9,upper)
    for row in [lows,mid,high,upper]:
        for cx,w,b,t,r,point in row:
            if cx==CX:continue
            window(cx,w,b,t,r,grille=(row is lows),panes=4 if t-b>1.9 else 3)
    # Front cornices / belt courses, with depth and fine shadow gaps.
    for x0,x1,z in [(0,8.48,10.52),(8.48,W,9.82),(8.48,W,7.13),(0,3.25,4.65)]:
        for dz,dep,h in [(0,.08,.065),(.08,.14,.07),(.16,.2,.12)]:box('Layered lime plaster cornices',(x0-.04,-dep,z+dz),(x1+.04,.25,z+dz+h),TRIM)
    balcony(.55,7.56,7.38,.66)
    balcony(5.04,6.65,4.04,.61)
    balcony(11.97,15.2,4.04,.68)
    balcony(8.93,10.29,7.08,.42)
    # Front shallow roof planes and exposed barrel tile ends.
    roof(0,8.48,-.1,5.2,10.85,11.65)
    roof(8.48,W,-.12,4.85,10.08,10.9)
    # The tall decorative chimney/gable is characteristic of the street silhouette.
    extrude('Sloping high wing gable',[(8.48,10.6),(8.48,11.65),(11.35,10.75),(11.35,10.55)],.2,.49,STUCCO)
    tube('Gable terracotta coping',[(8.5,.18,11.73),(11.45,.18,10.78)],.09,ROOFS[3])
    for a,b,zz,ZZ in [(8.03,8.8,10.9,12.2),(8.13,8.68,12.2,13.05),(8.22,8.59,13.05,13.4)]:box('Historic sculpted chimney',(a,.45,zz),(b,1.0,ZZ),TRIM)
    outline('Chimney circular relief',[(8.41+.16*math.cos(t),12.5+.19*math.sin(t)) for t in np.linspace(0,math.tau,45)],.431,.025,STUCCO)
    box('Chimney dark opening',(8.28,.435,13.12),(8.53,.445,13.3),SHADOW)
    for x in np.linspace(11.35,16.7,4):
        box('Rear rooftop parapet piers',(x,4.7,10.6),(x+.15,4.9,11.3),TRIM)
        box('Parapet pier caps',(x-.03,4.66,11.3),(x+.18,4.94,11.36),TRIM)
    box('Rear rooftop parapet',(11.3,4.75,10.6),(16.9,4.87,11.05),STUCCO)


def roof(a,b,y0,y1,eave,ridge):
    # Barrel tiles are individually modelled hollow curved shells, not a flat texture.
    mid=(y0+y1)/2
    mesh('Terracotta roof backing',[(a,y0,eave),(b,y0,eave),(b,mid,ridge),(a,mid,ridge),(a,y1,eave),(b,y1,eave)],[(0,1,2,3),(3,2,5,4)],ROOFS[2])
    for side in [-1,1]:
        for x in np.arange(a+.08,b,.205):
            length=(y1-y0)/2; rows=int(length/.38)+1
            for i in range(rows):
                t0=i/rows;t1=min(1,(i+1.16)/rows); yA=mid+side*length*t0;yB=mid+side*length*t1
                zA=ridge+(eave-ridge)*t0;zB=ridge+(eave-ridge)*t1
                rad=.107;v=[]
                for yy,zz in [(yA,zA),(yB,zB)]:
                    for k in range(9):
                        ang=math.pi*k/8;v.append((x+rad*math.cos(ang),yy,zz+.04+rad*math.sin(ang)))
                mesh('Individual overlapping barrel tiles',v,[(k,k+1,k+10,k+9) for k in range(8)],random.choice(ROOFS),True)
    tube('Roof ridge barrel caps',[(a,mid,ridge+.14),(b,mid,ridge+.14)],.13,ROOFS[3],sides=12)
    for x in np.arange(a,b,.4):box('Dark exposed rafter tails',(x,y0-.08,eave-.1),(x+.07,y0+.25,eave),WOOD)


def acanthus(cx,y,z,scale=1,mat=None):
    mat=mat or STONE[2]
    for j in range(7):
        a=j*math.tau/7
        pts=[]
        for t in np.linspace(0,1,10):pts.append((cx+math.sin(a)*.2*scale*t,y-.13*scale*math.sin(t*math.pi/2),z+.38*scale*t))
        tube('Sculpted acanthus leaf ribs',pts,.033*scale,mat)
        for k in range(1,6):
            t=k/7;p=Vector(pts[int(t*9)]);wing=Vector((math.cos(a),0,.15))*.07*scale*math.sin(t*math.pi)
            mesh('Carved acanthus lobes',[tuple(p),tuple(p+wing+Vector((0,-.025,.035))*scale),tuple(p+Vector((0,-.04,.11))*scale),tuple(p-wing+Vector((0,-.025,.035))*scale)],[(0,1,2,3)],mat,True)


def portal():
    # Full pointed stone arch with nested mouldings and separate ashlar voussoirs.
    centre=CX; w=2.65; b=1.13;top=5.45;rise=1.48;spring=top-rise
    door=arch(centre,w,b,top,rise,True,48)
    # The lower wicket is open in current hotel imagery, below the fixed upper leaf.
    door += [(centre+.68,b),(centre+.68,2.45),(centre-.68,2.45),(centre-.68,b)]
    extrude('Double hardwood door leaf',door,.13,.25,WOOD)
    box('Dark foyer beyond the open wicket',(centre-.67,.75,b),(centre+.67,.79,2.44),SHADOW)
    for side in [-1,1]:box('Wicket inset timber reveals',(centre+side*.68-.035,.1,b),(centre+side*.68+.035,.72,2.45),WOOD)
    for xx in np.arange(centre-w/2+.07,centre+w/2,.17):
        ht=spring+rise*(1-abs((xx-centre)/(w/2)))**.68
        tube('Door plank seams',[(xx,.112,2.45 if abs(xx-centre)<.68 else b),(xx,.112,ht-.06)],.005,SHADOW,sides=4)
    tube('Central door meeting stile',[(centre,.08,2.45),(centre,.08,top-.03)],.027,WOOD)
    for xx in [centre-.83,centre-.36,centre+.36,centre+.83]:
        for zz in [2.3,2.85,3.4,3.95]:
            if abs(xx-centre)<.68 and zz<2.45:continue
            sphere('Forged iron door studs',(xx,.07,zz),.033,IRON,scale=(1,.6,1),n=6)
    for xx in [centre-.18,centre+.18]:
        scroll('Bronze door ring pulls',xx,.025,2.57,.072,.1,IRON)
        sphere('Door handle escutcheons',(xx,.04,2.68),.06,IRON,scale=(1,.3,1),n=7)
    # Ashlar portal panel flanks the door; its front plane is proud of stucco.
    for side in [-1,1]:
        for row in range(12):
            z=1.11+row*.46
            width=.62 if row<6 else .82
            x=centre+side*(w/2+width/2+.03)
            box('Portal separate limestone blocks',(x-width/2,-.23,z),(x+width/2,-.005,z+.452),random.choice(STONE))
    for row in range(3):
        z=5.65+row*.43
        for x in np.arange(centre-1.6,centre+1.59,.51):box('Upper portal ashlar',(x,-.25,z),(x+.5,-.015,z+.422),random.choice(STONE))
    inner=arch(centre,w,b,top,rise,True,64)
    for off,r,yy in [(0,.055,-.26),(.12,.065,-.29),(.26,.055,-.32),(.38,.08,-.25)]:
        poly=arch(centre,w+2*off,b,top+off*1.0,rise+off,True,64)
        outline('Nested pointed arch stone mouldings',poly[:-1],yy,r,STONE[4],False)
    inner_curve=arch(centre,w+.16,b,top+.08,rise+.08,True,38)[1:-1]
    outer_curve=arch(centre,w+.72,b,top+.36,rise+.36,True,38)[1:-1]
    for i in range(len(inner_curve)-1):
        if i%2:continue
        j=min(i+2,len(inner_curve)-1)
        # Genuine separate voussoir faces and mortar seams following the arch.
        pp=[inner_curve[i],inner_curve[j],outer_curve[j],outer_curve[i]]
        mx=sum(p[0] for p in pp)/4;mz=sum(p[1] for p in pp)/4
        pp=[(mx+(x-mx)*.985,mz+(z-mz)*.985) for x,z in pp]
        extrude('Individually jointed arch voussoirs',pp,-.225,-.04,random.choice(STONE))
    for side in [-1,1]:
        x=centre+side*2.01
        for fl in [-.11,0,.11]:tube('Portal colonnettes',[(x+fl,-.39,1.25),(x+fl,-.39,3.83)],.063,STONE[3])
        for z in [1.26,3.72,3.88,6.1,6.8]:
            box('Carved portal capital abaci',(x-.25,-.53,z),(x+.25,-.01,z+.11),STONE[2])
        for z in [3.75,6.05]:acanthus(x,-.38,z,.95)
        box('Upper portal pilasters',(x-.13,-.33,4.08),(x+.13,-.03,6.79),STONE[4])
    for dz,dep,h in [(0,.29,.12),(.14,.45,.13),(.29,.57,.1)]:
        box('Heavy portal entablature',(centre-2.38,-dep,6.8+dz),(centre+2.38,.22,6.8+dz+h),DIRT if dz>.2 else STONE[1])
    for x in np.arange(centre-2.14,centre+2.2,.48):
        box('Portal corbel brackets',(x-.07,-.42,6.57),(x+.07,-.18,6.84),STONE[2])
        sphere('Portal corbel carved rosettes',(x,-.45,6.72),.071,STONE[3],scale=(1,.4,1),n=8)
    tube('Angled black flagstaff',[(centre,-.32,5.91),(centre-.18,-2.1,8.45)],.026,IRON)
    mesh('Small ivory hotel pennant',[(centre-.18,-2.1,8.45),(centre-.12,-1.53,7.87),(centre-.13,-1.72,7.12),(centre-.18,-2.08,7.65)],[(0,1,2,3)],CANVAS)


def greek_key(a,b,y,z,h=.24,mat=GOLD):
    step=h*1.5
    for x in np.arange(a,b-step*.8,step):
        pts=[(x,y,z),(x,y,z+h),(x+step*.8,y,z+h),(x+step*.8,y,z+h*.25),(x+step*.28,y,z+h*.25),(x+step*.28,y,z+h*.68),(x+step*.55,y,z+h*.68)]
        tube('Raised Greek key inlays',pts,.016,mat,sides=6)


def lattice_panel(a,b,y,bottom,top):
    for x in [a,b]:box('Screen framing posts',(x-.05,y-.065,bottom),(x+.05,y+.065,top+.08),SCREEN)
    for z in [bottom,top]:box('Screen horizontal framing',(a,y-.065,z-.05),(b,y+.065,z+.05),SCREEN)
    # Clip diagonal battens to the panel rectangle; actual holes remain transparent.
    for sign in [-1,1]:
        for intercept in np.arange(bottom-(b-a)-.2,top+(b-a)+.2,.145):
            candidates=[]
            for xx in [a+.07,b-.07]:
                zz=intercept+sign*(xx-a)
                if bottom+.07<=zz<=top-.07:candidates.append((xx,y+sign*.017,zz))
            for zz in [bottom+.07,top-.07]:
                xx=a+(zz-intercept)/sign
                if a+.07<=xx<=b-.07:candidates.append((xx,y+sign*.017,zz))
            if len(candidates)>=2:tube('Individual diagonal lattice battens',candidates[:2],.018,SCREEN,sides=4)


def text(body,loc,size,mat,name='Street readable lettering'):
    c=bpy.data.curves.new(name,'FONT');c.body=body;c.size=size;c.extrude=.003;c.bevel_depth=.001;c.align_x='CENTER'
    o=bpy.data.objects.new(name,c);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(math.pi/2,0,0);c.materials.append(MATERIALS[mat]);return o


def boundary():
    # Current front restaurant screens. These sit at the property edge, 22 ft 8 in
    # out from the facade (survey), with a wide opening aligned to the portal.
    y=-6.91
    for a,b in [(-.7,7.88),(11.82,W+.7)]:
        box('Front screen plinth',(a,y-.16,.7),(b,y+.16,1.2),CORAL)
        n=round((b-a)/1.55)
        for i in range(n):
            aa=a+(b-a)*i/n;bb=a+(b-a)*(i+1)/n
            lattice_panel(aa,bb,y,1.19,3.45)
            verts=[]
            for t in np.linspace(0,1,21):
                z=3.47-.25*math.sin(math.pi*t)
                verts.extend([(aa+(bb-aa)*t,y-.09,z),(aa+(bb-aa)*t,y-.105,z-.075)])
            mesh('Ivory linen swags along front screen',verts,[(j*2,j*2+1,j*2+3,j*2+2) for j in range(20)],CANVAS,True)
    for a,b in [(7.1,7.88),(11.82,12.6)]:
        box('Entrance screen piers',(a,y-.17,.67),(b,y+.17,1.4),TRIM)
        lattice_panel(a,b,y,1.4,3.6)
        greek_key(a+.07,b-.07,y-.1,3.27,.22)
        outline('Gilded address cartouches',[( (a+b)/2+.28*math.cos(t),3.11+.17*math.sin(t)) for t in np.linspace(0,math.tau,50)],y-.1,.014,GOLD)
        text('1116',((a+b)/2,y-.115,3.0),.21,GOLD)
    # Open wrought iron gates with curled relief panels, no gate across the stairs.
    for side,x in [(-1,7.95),(1,11.75)]:
        yy=y+1.04
        for xx in [x,x+side*.085]:tube('Open entrance gate stiles',[(xx,yy-1.1,1.1),(xx,yy-1.1,3.43)],.035,IRON)
        for j in range(9):
            zz=1.2+j*.24
            tube('Gate decorative scrollwork',[(x+side*.025*math.sin(t*2),yy-.6+.38*math.cos(t),zz+.12*math.sin(t)) for t in np.linspace(0,math.tau,28)],.017,IRON)
        for zz in [1.1,3.45]:tube('Open gate rails',[(x,yy-1.1,zz),(x,yy+.1,zz)],.035,IRON)
    # Coral entrance steps with rounded nosings and visible risers.
    for i in range(7):
        yy=-9.28+i*.35;zz=(i+1)*.164
        box('Seven coral entrance stair treads',(7.82,yy,0),(11.87,-6.8,zz),CORAL)
        tube('Worn rounded stair nosings',[(7.82,yy-.012,zz),(11.87,yy-.012,zz)],.018,CORAL)
    for x in [7.85,11.84]:
        tube('Entrance stair handrails',[(x,-9.21,1.0),(x,-6.7,2.14)],.025,IRON)
        for yy in [-9.13,-8.34,-7.54,-6.85]:
            zz=(yy+9.28)/2.48*1.13
            tube('Entrance rail uprights',[(x,yy,zz),(x,yy,zz+.95)],.018,IRON)
            scroll('Entrance rail heart scrolls',x,yy,zz+.63,.07,.16,IRON)
    for x in [7.62,8.83,10.87,12.02]:
        lathe('Black bollards',x,-9.48,[(.11,0),(.14,.04),(.13,.1),(.085,.15),(.085,.7),(.12,.76),(.09,.81),(.01,.89)],IRON,20)
        sphere('Gold bollard caps',(x,-9.48,.84),.087,GOLD,n=9)
    for a,b in [(7.62,8.83),(10.87,12.02)]:
        tube('Sagging entry chains',[(a+(b-a)*t,-9.48,.69-.16*math.sin(math.pi*t)) for t in np.linspace(0,1,25)],.014,IRON)
    for x in [1.0,5.45,13.7,17.6]:
        # Historic security window crests above screens.
        for xx in np.arange(x-.78,x+.8,.16):tube('Ornate basement window crests',[(xx,-.15,2.62),(xx,-.15,3.46+.35*(1-abs(xx-x)/.8))],.019,IRON)
        for xx in [x-.55,x,x+.55]:
            scroll('Window grille gilded scrolls',xx,-.21,3.49,.09,.13)
            sphere('Window grille rosettes',(xx,-.23,3.48),.065,GOLD,scale=(1,.35,1),n=8)


def planter(x,y,r=.57):
    lathe('Orange gold garland planters',x,y,[(r*.74,0),(r*.94,.08),(r,.18),(r*1.08,.85),(r*1.13,1.0),(r*1.14,1.08),(r*1.04,1.1),(r*1.02,1.0)],POT,48)
    for zz,rr in [(.1,r*.96),(1.02,r*1.15),(1.09,r*1.1)]:lathe('Planter gilded moulding',x,y,[(rr,zz),(rr+.015,zz+.035),(rr,zz+.06)],GOLD,48)
    lathe('Pot dark soil',x,y,[(0,1.04),(r,1.04)],SOIL,24)
    # Modelled lion masks and swag garlands around the pot, with individual buds.
    for a in [-math.pi/2,0,math.pi/2,math.pi]:
        p=Vector((x+math.cos(a)*r*1.035,y+math.sin(a)*r*1.035,.67))
        sphere('Planter gilded lion heads',p,.12,GOLD,scale=(1,.5,1.2),n=9)
        tangent=Vector((-math.sin(a),math.cos(a),0));normal=Vector((math.cos(a),math.sin(a),0))
        for k in range(14):
            ang=k*math.tau/14
            q=p+tangent*(.105*math.cos(ang))+Vector((0,0,.135*math.sin(ang)))+normal*.015
            sphere('Lion mask curled mane locks',q,.035,GOLD,scale=(1,1,1.4),n=6)
        for sign in [-1,1]:
            q=p+tangent*(sign*.041)+normal*.085+Vector((0,0,.029))
            sphere('Lion mask inset eyes',q,.012,IRON,n=5)
        sphere('Lion mask nose',p+normal*.107,.029,GOLD,n=7)
        for k in range(12):
            aa=a+(k/11)*math.pi/2;zz=.63-.17*math.sin(k/11*math.pi)
            sphere('Raised floral swag buds',(x+math.cos(aa)*r*1.04,y+math.sin(aa)*r*1.04,zz),.033,GOLD,n=5)


def leaf_blade(name,a,b,width,mat=LEAF):
    a,b=Vector(a),Vector(b);d=b-a;side=d.cross(Vector((0,0,1)))
    if side.length<.001:side=Vector((1,0,0))
    side.normalize();mid=a+d*.43+Vector((0,0,.035))
    if 'palm leaflet' in name:
        v=[];uv=[]
        for i in range(8):
            t=i/7;ctr=a+d*t+Vector((0,0,.055*math.sin(t*math.pi)-.09*t*t))
            ww=width*math.sin(math.pi*(t*.94+.025))**.7
            v.extend([tuple(ctr-side*ww),tuple(ctr+Vector((0,0,.012))),tuple(ctr+side*ww)])
            uv.extend([(t,0),(t,.5),(t,1)])
        mesh(name,v,[(i*3+j,(i+1)*3+j,(i+1)*3+j+1,i*3+j+1) for i in range(7) for j in range(2)],mat,True,uv)
        return
    v=[tuple(a),tuple(mid+side*width),tuple(b),tuple(mid-side*width),tuple(mid+Vector((0,0,.018)))]
    mesh(name,v,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],mat,True,[(0,.5),(.43,1),(1,.5),(.43,0),(.43,.5)])


def palm(x,y,height=4.1,base=1.02,lean=.32,lights=False):
    crown=Vector((x+lean,y,base+height))
    path=[(x+lean*(t**1.8),y+.04*math.sin(t*4),base+height*t) for t in np.linspace(0,1,21)]
    tube('Curved royal palm trunks',path,.17,BARK,16,radii=[.24-(i/20)*.095 for i in range(21)])
    for i in range(int(height/.1)):
        z=base+i*.1;t=(z-base)/height
        xx=x+lean*t**1.8
        lathe('Palm bark growth rings',xx,y,[(.241-t*.095,z),(.246-t*.095,z+.014)],BARK,16)
    lathe('Green palm crown shaft',crown.x,crown.y,[(.16,crown.z-.25),(.15,crown.z+.25),(.08,crown.z+.5)],LEAF2,20)
    for j in range(15):
        ang=j*math.tau/15+random.uniform(-.15,.15);direction=Vector((math.cos(ang),math.sin(ang),0));leng=random.uniform(1.7,2.4)
        pts=[]
        for t in np.linspace(0,1,31):pts.append(crown+direction*(leng*t)+Vector((0,0,.8*math.sin(t*math.pi)-.55*t*t+(.3 if j%4==0 else 0)*t)))
        tube('Palm frond midribs',[tuple(p) for p in pts],.014,LEAF2,sides=5)
        for k in range(2,30):
            t=k/30;p=pts[k];l=.88*math.sin(math.pi*t)**.55
            for sign in [-1,1]:
                side=Vector((-math.sin(ang),math.cos(ang),0))*sign
                end=p+side*l+direction*.25-Vector((0,0,.25+.28*t))
                leaf_blade('Individual narrow palm leaflets',p,end,.052,LEAF if (j+k)%3 else LEAF2)
    if lights:
        for k in range(125):
            t=k/124;aa=t*math.tau*13;r=.25-t*.095
            p=(x+lean*t**1.8+r*math.cos(aa),y+r*math.sin(aa),base+height*t)
            sphere('Warm palm string bulbs',p,.018,BULB,n=4)


def hedge(a,b,y,z=.68):
    # Small individual leaf surfaces instead of a green box.
    box('Hedge shaded dense interior',(a,y-.21,.08),(b,y+.21,z-.1),HEDGE)
    for i in range(int((b-a)*1200)):
        x=random.uniform(a,b); yy=y+random.uniform(-.24,.24); zz=random.uniform(.06,z)
        aa=random.uniform(0,math.tau);p=(x,yy,zz)
        leaf_blade('Dense clipped hedge leaves',p,(x+.16*math.cos(aa),yy+.16*math.sin(aa),zz+.05),.06,HEDGE if i%4 else LEAF2)


def umbrella(x,y,r,z=3.0):
    tube('Parasol poles',[(x,y,1.15),(x,y,z+.13)],.022,WOOD)
    for j in range(8):
        a=j*math.tau/8;b=(j+1)*math.tau/8
        v=[(x,y,z+.34),(x+math.cos(a)*r*.58,y+math.sin(a)*r*.58,z+.13),(x+math.cos(b)*r*.58,y+math.sin(b)*r*.58,z+.13),(x+math.cos(a)*r,y+math.sin(a)*r,z-.05),(x+math.cos(b)*r,y+math.sin(b)*r,z-.05)]
        mesh('Stitched ivory umbrella canopy',v,[(0,1,2),(1,3,4,2)],CANVAS)
        tube('Parasol stitched ribs',[(x,y,z+.34),v[1],v[3]],.008,CANVAS,sides=5)
    sphere('Parasol finials',(x,y,z+.37),.045,WOOD,n=6)


def furniture(x,y):
    lathe('Cafe table bases',x,y,[(.3,1.15),(.31,1.18),(.06,1.22),(.035,1.87)],IRON,20)
    lathe('White linen table tops',x,y,[(0,1.88),(.43,1.88),(.44,1.92),(0,1.92)],CANVAS,32)
    for ang in [0,math.pi]:
        xx=x+math.cos(ang)*.73;yy=y+math.sin(ang)*.73
        box('Cafe chair cushions',(xx-.2,yy-.2,1.57),(xx+.2,yy+.2,1.66),CANVAS)
        for dx in [-.18,.18]:
            for dy in [-.18,.18]:tube('Cafe chair metal legs',[(xx+dx,yy+dy,1.15),(xx+dx,yy+dy,1.6)],.018,IRON)
        box('Cafe chair woven backs',(xx-.2,yy+.17,1.65),(xx+.2,yy+.22,2.17),CANVAS)
    lathe('Table stem glass',x+.1,y,[(.045,1.93),(.01,1.95),(.008,2.02),(.045,2.05),(.045,2.13)],GLASS,12)
    lathe('Table plate',x-.13,y,[(0,1.94),(.11,1.94),(.12,1.95)],WHITE,20)


def landscaping():
    for x,yy,l,h in [(6.8,-8.0,-.28,2.45),(13.0,-8.0,.32,2.5)]:
        planter(x,yy,.6)
        palm(x-.12,yy,h,1.05,l,True)
        palm(x+.16,yy+.15,h-.48,1.05,-l*.5)
    for x in [1.25,4.3,15.1,18.25]:
        planter(x,-4.35,.43);palm(x,-4.35,3.3,1.03,random.uniform(-.3,.3),False)
    hedge(-1.4,6.5,-8.25,.67);hedge(13.5,W+1,-8.25,.67)
    for x,y,h in [(-1.7,-2.7,7),(W+.8,-2.8,7.9),(-6.7,-6.2,8.8)]:palm(x,y,h,0,.35)
    for x in [-.75,W+.1]:
        lathe('Cypress dense inner canopy',x,-2,[(.58,.2),(.62,1),(.57,3.3),(.44,5.5),(.28,6.8),(.035,7.8)],HEDGE,18)
        for i in range(6000):
            z=random.uniform(.2,7.5);r=.66*(1-z/9);aa=random.uniform(0,math.tau)
            p=(x+r*math.cos(aa),-2.0+r*math.sin(aa),z)
            leaf_blade('Tall clipped evergreen leaves',p,(p[0]+.19*math.cos(aa),p[1]+.19*math.sin(aa),z+.12),.044,HEDGE)
    for x,y,r in [(2.4,-3.4,1.13),(5.2,-3.65,1.05),(9.75,-4.1,1.28),(13.9,-3.5,1.15),(17.5,-3.45,1.08)]:
        umbrella(x,y,r,3.05)
        if abs(x-CX)>1.5:furniture(x,y)
    for x in [11.4,12.5]:
        tube('Brass restaurant menu stand',[(x,-9.0,.03),(x,-9.0,1.3)],.018,GOLD)
        lathe('Menu stand foot',x,-9.0,[(.21,.02),(.22,.04),(.04,.07)],GOLD,24)
        box('Menu frame',(x-.32,-9.12,1.23),(x+.32,-9.02,1.59),IRON)
        box('Menu paper',(x-.29,-9.129,1.26),(x+.29,-9.125,1.56),WHITE)
        for i in range(9):tube('Menu fine printed lines',[(x-.2,-9.134,1.29+i*.025),(x+.19,-9.134,1.29+i*.025)],.0015,SHADOW,sides=4)
    text("GIANNI'S",(12.5,-9.14,1.47),.056,IRON)


def site():
    # Ground context is a Blender review set, independent of game placement.
    box('Site foundation',(-24,-8.3,-.22),(W+1,D+.8,0),CORAL)
    box('Terrace raised coral paving',(-.7,-6.75,0),(W+.5,0,1.13),CORAL)
    box('Ocean Drive red sidewalk',(-30,-11.8,-.15),(W+12,-8.3,-.015),PAVING)
    box('Asphalt street context',(-50,-55,-.2),(W+40,-11.9,-.14),ROAD)
    box('Concrete kerb',(-40,-12.05,-.15),(W+25,-11.75,-.02),CORAL)
    box('Yellow curb paint',(-40,-12.08,-.14),(W+25,-12.045,-.025),YELLOW)
    for x in np.arange(-30,W+12,1.15):tube('Sidewalk expansion joints',[(x,-11.78,-.006),(x,-8.3,-.006)],.006,DIRT,sides=4)
    for yy in [-10.65,-9.55]:tube('Sidewalk expansion joints',[(-30,yy,-.006),(W+12,yy,-.006)],.006,DIRT,sides=4)
    # Side and rear wings are based on survey plan; window details estimated.
    box('North wing wall',(W-.4,.38,0),(W,D,10.65),STUCCO)
    box('West rear wing',(-.15,D-4.9,0),(W,D,10.65),STUCCO)
    # The pool-facing south elevation is built with real openings below.
    box('Front wing room backing',(0,.5,0),(W,4.6,10.1),SHADOW)
    # Open-air central court, actual opening preserved in plan.
    box('Courtyard stone paving',(.2,5.1,.95),(W-.5,D-5,1.13),CORAL)
    for x in [3.1,W-3.5]:
        for y in np.arange(7,D-5,3.7):
            tube('Courtyard arcade columns',[(x,y,1.15),(x,y,4.25)],.12,STONE[3],sides=16)
            acanthus(x,y,4.05,.8)
    lathe('Courtyard octagonal fountain',W/2,16,[(1.05,1.15),(1.1,1.35),(1.02,1.42),(.4,1.45),(.18,2.12),(.65,2.22),(.67,2.3),(.12,2.33),(.1,2.8)],STONE[3],8)
    for yy in [5.8,D-4.5]:
        roof(0,W,yy,yy+3.4,10.72,11.35)
    # West south wing and round tower (survey 8.63 ft radius), south garden.
    box('South annex along alley',(-22.5,D-9.5,0),(-.3,D,6.1),STUCCO)
    roof(-22.6,.1,D-10,D+.1,6.2,7.25)
    lathe('Southwest round stair tower',-20.0,D-9.4,[(2.63,0),(2.63,6.75)],STUCCO,64)
    for z in [2.4,3.6,5.7,6.6]:lathe('Round tower belt mouldings',-20,D-9.4,[(2.64,z),(2.7,z+.06),(2.67,z+.12)],STONE[4],64)
    lathe('Round tower tiled cap',-20,D-9.4,[(2.8,6.8),(2.3,7.14),(0,7.6)],ROOFS[3],64)
    # South courtyard pool and boundary walls. Mosaic artwork intentionally remains
    # a documented unresolved detail rather than copying a proprietary photo.
    box('South garden terrace',(-22,-5,0),(-.4,D-10,1.13),CORAL)
    box('South garden privacy wall',(-23.5,-6,0),(-23.1,D,2.7),STUCCO)
    box('South pool turquoise water',(-21.3,3.7,1.17),(-17.8,D-12.4,1.18),WATER)
    for x in [-21.6,-17.6]:box('Pool coral coping',(x,3.4,1.12),(x+.22,D-12.1,1.3),CORAL)
    lathe('Southeast round pavilion',-20.9,-3.1,[(1.75,1.14),(1.75,4.1)],STUCCO,48)
    lathe('Pavilion low dome',-20.9,-3.1,[(1.9,4.15),(1.8,4.4),(1.3,4.8),(.1,5.05)],STONE[3],48)
    # Four-arch privacy screen in front of southern garden, visible from Ocean Dr.
    holes=[(x,2.7,1.2,3.98,1.35,False) for x in [-17.2,-13.5,-9.8,-6.1]]
    wall_band(-19.1,-4.2,1.1,4.4,holes,y=-4.1,thick=.25,name='South garden four arch wall')
    for x in [-18,-9,-3]:palm(x,-2,6.7,1.1,.4)
    for x in [-14,-6]:umbrella(x,10,1.6,3.6);furniture(x,10)


def south_elevation():
    global MESH_PREFIX
    MESH_PREFIX='South pool elevation — '
    holes=[(yy,2.25,1.55,4.32,1.125,False) for yy in [7.1,10.8,14.5,18.2,21.9,25.6,29.1]]
    wall_band(.4,D,0,4.7,holes,name='Arcade walls')
    upper=[(yy,1.35,5.25,7.46,.675,False) for yy in [7.1,10.8,14.5,18.2,21.9,25.6,29.1]]
    wall_band(.4,D,4.7,7.85,upper,name='Upper pool elevation')
    high=[(yy,1.1,8.25,9.95,0,False) for yy in [2.1,5.3,9.0,12.7,16.4,20.1,23.8,27.5,30.2]]
    wall_band(.4,D,7.85,10.65,high,name='Third floor pool elevation')
    for rows in [holes,upper,high]:
        for c,w,b,t,r,p in rows:window(c,w,b,t,r)
    for z in [4.67,7.8,10.65]:
        box('Continuous side cornices',(.35,-.13,z),(D+.08,.38,z+.12),TRIM)
    for c in [7.1,10.8,14.5,18.2,21.9,25.6,29.1]:
        balcony(c-.85,c+.85,5.13,.46)
    for (name,mat),data in BUFFERS.items():
        if name.startswith(MESH_PREFIX):data[0][:]=[(d,u,z) for u,d,z in data[0]]
    MESH_PREFIX=''


def weathering():
    """Per-place original raster weathering; no procedural shader dependence."""
    w,h=2048,1024;rng=np.random.default_rng(342)
    zz,xx=np.mgrid[:h,:w].astype(float);xx=xx/(w-1)*W;zz=zz/(h-1)*11.5
    pat=np.zeros((h,w))
    for i in range(7):
        freq=2**i
        pat+=(np.sin(xx*freq*.69+i*2)*np.sin(zz*freq*.53+i))*.004/(1+i*.2)
    pat+=rng.normal(0,.006,(h,w))
    for z,a,b in [(10.52,0,8.5),(9.82,8.5,W),(7.14,8.5,W),(7.38,.55,7.56),(4.04,5.04,6.65),(4.04,11.97,15.2)]:
        m=(xx>a)&(xx<b)&(zz<z)&(zz>z-.6)
        streak=(.5+.5*np.sin(xx*49+np.sin(xx*3)))**6
        pat+=m*.12*np.exp(-(z-zz)/.16)*(.2+.8*streak)
    pat+=.055*np.exp(-zz/.38)*(.7+.3*np.sin(xx*15))
    col=np.stack([1-pat*.8,1-pat*.85,1-pat],axis=2)
    img=bpy.data.images.new('Casa facade rain streaks and surface variation',width=w,height=h)
    img.pixels.foreach_set(np.concatenate([np.clip(col,0,1),np.ones((h,w,1))],axis=2).astype(np.float32).ravel())
    img.filepath_raw=str(TEX/'facade_weathering_C.png');img.file_format='PNG';img.save()
    for key in [STUCCO,TRIM]:
        m=MATERIALS[key];ns=m.node_tree.nodes;lk=m.node_tree.links;p=ns.get('Principled BSDF');old=p.inputs['Base Color'].links[0].from_socket
        uv=ns.new('ShaderNodeTexCoord');scale=ns.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=(2/W,2/11.5,1);lk.new(uv.outputs['UV'],scale.inputs[0])
        im=ns.new('ShaderNodeTexImage');im.image=img;im.extension='EXTEND';lk.new(scale.outputs['Vector'],im.inputs['Vector'])
        mix=ns.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;lk.new(old,mix.inputs[1]);lk.new(im.outputs['Color'],mix.inputs[2]);lk.new(mix.outputs[0],p.inputs['Base Color'])
    # The real portal's cornice has accumulated much darker grime than the lime
    # plaster. Use an original per-place raster, keeping its carved geometry.
    grain=(.5+.5*np.sin(xx*51+np.sin(xx*7)))**5
    age=.018+rng.random((h,w))*.018
    for z in [7.06,6.79,6.15,3.9]:
        age+=((zz<z)&(zz>z-.7))*.32*np.exp(-(z-zz)/.25)*(.3+.7*grain)
    age+=.08*np.exp(-zz/.65)
    c=np.stack([1-age*.96,1-age*.95,1-age],axis=2)
    aged=bpy.data.images.new('Casa portal rain deposits',width=w,height=h)
    aged.pixels.foreach_set(np.concatenate([np.clip(c,0,1),np.ones((h,w,1))],axis=2).astype(np.float32).ravel())
    aged.filepath_raw=str(TEX/'portal_weathering_C.png');aged.file_format='PNG';aged.save()
    for key in STONE:
        m=MATERIALS[key];ns=m.node_tree.nodes;lk=m.node_tree.links;p=ns.get('Principled BSDF');old=p.inputs['Base Color'].links[0].from_socket
        uv=ns.new('ShaderNodeTexCoord');scale=ns.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=(2/W,2/11.5,1);lk.new(uv.outputs['UV'],scale.inputs[0])
        im=ns.new('ShaderNodeTexImage');im.image=aged;im.extension='EXTEND';lk.new(scale.outputs['Vector'],im.inputs['Vector'])
        mix=ns.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;lk.new(old,mix.inputs[1]);lk.new(im.outputs['Color'],mix.inputs[2]);lk.new(mix.outputs[0],p.inputs['Base Color'])


def finalize_meshes():
    for (group,mat),(v,f,smooth,uvs) in BUFFERS.items():
        me=bpy.data.meshes.new(group);me.from_pydata(v,[],f);me.update()
        obj=bpy.data.objects.new(group+' | '+mat,me);S.collection.objects.link(obj);me.materials.append(MATERIALS[mat])
        uv=me.uv_layers.new(name='Real scale UV')
        for poly,sm,coords in zip(me.polygons,smooth,uvs):
            poly.use_smooth=sm
            for loop,co in zip(poly.loop_indices,coords):uv.data[loop].uv=co
        # Fine architectural edges catch light. Clamp prevents inversion on small trim.
        if any(k in group.lower() for k in ['walls','ashlar','slab','moulding','stone blocks','pilaster','stair tread','planter']):
            mod=obj.modifiers.new('Fine worn architectural edge bevel','BEVEL');mod.width=.012;mod.segments=2;mod.limit_method='ANGLE';mod.angle_limit=.75;mod.use_clamp_overlap=True
        obj['source_basis']='Photo-derived exterior; dimensions/uncertainties in REVIEW.md'


def area(name,loc,target,power,color,size=3):
    d=bpy.data.lights.new(name,'AREA');d.energy=power;d.color=color;d.shape='DISK';d.size=size
    o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();NIGHT_LIGHTS.append(o)


def lighting():
    world=bpy.data.worlds.new('Miami atmosphere');world.use_nodes=True;S.world=world
    ns=world.node_tree.nodes;lk=world.node_tree.links
    bg=ns.get('Background');sky=ns.new('ShaderNodeTexSky')
    sky.sky_type='SINGLE_SCATTERING' if bpy.app.version >= (5,0,0) else 'NISHITA'
    sky.sun_elevation=.56;sky.sun_rotation=3.9;sky.altitude=.02;sky.air_density=1.1
    if hasattr(sky,'aerosol_density'):sky.aerosol_density=1.5
    else:sky.dust_density=1.5
    lk.new(sky.outputs[0],bg.inputs['Color']);bg.inputs['Strength'].default_value=.24
    S['sky_node']=sky.name
    for x in [1.4,5.4,13.7,18.0]:area('Pink facade wall wash',(x,-1.0,3.05),(x,.05,7.6),165,(1,.1,.47),2.6)
    for x in [2.0,6.0,13.5,17.6]:area('Upper facade pink wash',(x,-1.0,7.3),(x,.05,9.5),58,(1,.13,.52),2)
    for x in [CX-1.85,CX+1.85]:area('Warm portal uplight',(x,-.65,1.4),(x,0,5.7),13,(1,.67,.3),.28)
    for x in [2.4,5.2,9.75,13.9,17.5]:area('Cafe warm downlight',(x,-3.6,3),(x,-3.6,1.2),8,(1,.73,.42),.5)
    for x in [6.8,13]:area('Fairy light local spill',(x,-8,2.7),(x,-7.2,2.2),7,(1,.65,.24),.9)
    for x in [1.7,4.15,9.6,12.7,16.75]:area('Warm room beyond glazing',(x,.25,8.8),(x,-2,8.5),6,(1,.65,.27),.6)
    area('Subdued street ambient',(10,-18,6),(10,0,3),560,(.47,.61,1),9)


def set_night(night):
    ns=S.world.node_tree.nodes;sky=ns[S['sky_node']];bg=ns.get('Background')
    sky.sun_elevation=.56 if not night else -.2
    for link in list(bg.inputs['Color'].links):S.world.node_tree.links.remove(link)
    if night:
        bg.inputs['Color'].default_value=(.012,.026,.06,1);bg.inputs['Strength'].default_value=.16
    else:
        S.world.node_tree.links.new(sky.outputs[0],bg.inputs['Color']);bg.inputs['Strength'].default_value=.24
    for o in NIGHT_LIGHTS:o.hide_render=not night
    for m in [MATERIALS[BULB]]:
        m.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=10 if night else 0
    p=MATERIALS[OCCUPIED_GLASS].node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=(1,.57,.18,1);p.inputs['Emission Strength'].default_value=.7 if night else 0
    S.view_settings.exposure=-.25 if not night else 1.4


def camera(name,eye,target,lens=40,size=(1800,1200),shift_y=0):
    d=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=eye;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();d.lens=lens;d.sensor_width=36;d.clip_end=350;d.shift_y=shift_y
    S.camera=o;S.render.resolution_x,S.render.resolution_y=size;S.render.resolution_percentage=100
    return o


def render_setup():
    S.render.engine='CYCLES';S.cycles.samples=64;S.cycles.use_denoising=True;S.cycles.max_bounces=7;S.cycles.transparent_max_bounces=24
    try:
        import addon_utils
        addon_utils.enable('cycles');cp=bpy.context.preferences.addons['cycles'].preferences;cp.compute_device_type='METAL';cp.get_devices()
        for d in cp.devices:d.use=d.type=='METAL'
        S.cycles.device='GPU'
    except Exception: S.cycles.device='CPU'
    S.view_settings.view_transform='AgX'
    S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGB'
    S.render.film_transparent=False
    S.render.use_file_extension=True


def review_viewport():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_perspective='CAMERA'
                space.region_3d.view_camera_zoom=0
                space.overlay.show_overlays=False
                space.shading.type='MATERIAL'


def build():
    site();build_facade();south_elevation();portal();boundary();landscaping();finalize_meshes();weathering()
    # Cut the doorway through the lower front wall only, after batching.
    # Its timber leaf is behind the opening and remains fully visible.
    for o in list(S.objects):
        if o.type=='MESH' and o.name.startswith('Facade walls'):
            # The centre lower rectangle was filled by the bottom-band builder.
            verts=[(CX-1.325,-.5,-.2),(CX+1.325,-.5,-.2),(CX+1.325,.8,-.2),(CX-1.325,.8,-.2),(CX-1.325,-.5,3.401),(CX+1.325,-.5,3.401),(CX+1.325,.8,3.401),(CX-1.325,.8,3.401)]
            me=bpy.data.meshes.new('Doorway cutter');me.from_pydata(verts,[],[(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)])
            cutter=bpy.data.objects.new('Doorway cutter',me);S.collection.objects.link(cutter)
            mod=o.modifiers.new('Actual entrance opening','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cutter
            bpy.context.view_layer.objects.active=o
            try:bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:pass
            bpy.data.objects.remove(cutter,do_unlink=True)
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
    from casa_casuarina_palms import replace_palms
    replace_palms()
    lighting();render_setup()
    camera('DAY — Ocean Drive',(7.2,-31.5,4.0),(8.7,-.8,5.4),40)
    S['Review status']='Revised palms — Casa Casuarina Blender source'
    S['Dimension basis']='Survey lot 150 x 130 ft; main height 35 ft. Photo-derived facade details and hidden elevations are estimates.'
    S['Reference use']='Photos are reference-only. Not embedded as textures or packed into blend.'
    for text_name in ['SOURCE_NOTES.txt']:
        t=bpy.data.texts.new(text_name);t.write('Casa Casuarina, 1116 Ocean Drive. Read REVIEW.md beside the blend. Current website imagery accessed 2026-12-19; image capture dates unverified. Day geometry from 2019 photo and official photo; pink night wash from 2023 photograph. Fine carvings reconstructed approximately, not scanned. Original palm geometry revised against the exterior photos.\n')
    # Pack surface maps for a standalone file. Reference photos stay outside.
    bpy.ops.file.pack_all()
    set_night(False)
    review_viewport()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'casa_casuarina.blend'))
    counts={'objects':len(S.objects),'mesh_vertices':sum(len(o.data.vertices) for o in S.objects if o.type=='MESH'),'mesh_polygons':sum(len(o.data.polygons) for o in S.objects if o.type=='MESH'),'materials':len(MATERIALS)}
    (OUT/'model_stats.json').write_text(json.dumps(counts,indent=2));print('CASA MODEL SAVED',counts,flush=True)


if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    ap=argparse.ArgumentParser();ap.add_argument('--render',nargs='*',default=[]);ap.add_argument('--samples',type=int,default=64);ap.add_argument('--width',type=int,default=1800);a=ap.parse_args(args)
    build();S.cycles.samples=a.samples
    views={
        'day':((7.2,-31.5,4.0),(8.7,-.8,5.4),40,False),
        'night':((7.2,-31.5,4.0),(8.7,-.8,5.4),40,True),
        'street':((-22,-28,2.0),(3.9,0,5.0),42,False),
        'street_night':((-22,-28,2.0),(3.9,0,5.0),42,True),
        'match':((9.3,-34,3.0),(9.9,0,5.2),40,False),
        'detail':((9.86,-6.0,4.4),(9.86,0,4.3),24,False),
    }
    for name in a.render:
        eye,target,lens,night=views[name];set_night(night)
        if name=='match' and (OUT/'camera_match.json').exists():
            solve=json.loads((OUT/'camera_match.json').read_text())
            o=camera('PHOTO MATCH — 2025 article',solve['eye'],solve['target'],solve['lens_mm'],(a.width,round(a.width*1000/1333)))
            o.rotation_euler.rotate_axis('Z',solve['roll_radians'])
        else:camera(name.upper(),eye,target,lens,(a.width,round(a.width*2/3)))
        S.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True);print('CASA RENDERED',name,flush=True)
    set_night(False)
    if a.render:
        S.camera=bpy.data.objects.get('DAY — Ocean Drive')
        S.render.resolution_x=a.width;S.render.resolution_y=round(a.width*2/3)
        review_viewport()
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'casa_casuarina.blend'))
