"""Casa's photo-matched palms. Run inside Blender; uses the existing packed bark map.

The paired planter palms have arcing grey trunks and short, upright crowns.
Ground palms have longer trunks and wider, more ragged crowns. Set out in the
previous landscape positions; no other scene objects are edited.
"""
import math
import random
from collections import defaultdict

import bpy
from mathutils import Vector

OLD_GROUPS = ('Curved royal palm trunks', 'Palm bark growth rings',
              'Green palm crown shaft', 'Palm frond midribs',
              'Individual narrow palm leaflets', 'Warm palm string bulbs')

# x, y, trunk length, base z, x/y lean at crown, planter form, lights.
PALMS = (
    (6.64,-8.02,2.29,1.05,-.92,.07,True,True),
    (6.98,-7.87,2.48,1.05,.16,.24,True,False),
    (12.84,-7.95,2.23,1.05,-.58,.13,True,True),
    (13.14,-7.91,2.55,1.05,.59,.22,True,False),
    (1.25,-4.35,3.19,1.03,-.28,.27,True,False),
    (4.30,-4.35,3.54,1.03,.34,.30,True,False),
    (15.10,-4.35,3.36,1.03,-.24,.18,True,False),
    (18.25,-4.35,3.04,1.03,.25,.32,True,False),
    (-1.7,-2.7,7.,0,.34,.22,False,False),
    (20.67296,-2.8,7.9,0,-.41,.37,False,False),
    (-6.7,-6.2,8.8,0,.67,-.18,False,False),
    (-18.,-2.,6.7,1.1,.47,.21,False,False),
    (-9.,-2.,6.7,1.1,-.23,.38,False,False),
    (-3.,-2.,6.7,1.1,.53,-.12,False,False),
)
UP = Vector((0,0,1))


def surface(name, rgb, roughness=.56, sheen=0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    rgba = tuple(((n/255+.055)/1.055)**2.4 for n in rgb)+(1,)
    mat.diffuse_color = rgba
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Sheen Weight'].default_value = sheen
    return mat


class PalmMesh:
    def __init__(self):
        self.parts = defaultdict(lambda: ([],[],[],[]))

    def extend(self, group, mat, vertices, faces, uv):
        vv,ff,uu,mm = self.parts[group]
        offset=len(vv)
        vv.extend(vertices)
        ff.extend(tuple(offset+i for i in p) for p in faces)
        uu.extend(uv)
        mm.extend([mat]*len(faces))

    def tube(self, group, mat, pts, radii, sides=8, vlength=1.):
        verts, uv = [], []
        for i,p in enumerate(pts):
            tangent=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            x=tangent.cross(UP)
            if x.length<.01:
                x=tangent.cross(Vector((0,1,0)))
            x.normalize()
            y=tangent.cross(x)
            for j in range(sides):
                a=math.tau*j/sides
                r=radii[i] if not isinstance(radii,(int,float)) else radii
                verts.append(p+r*(math.cos(a)*x+math.sin(a)*y))
                uv.append((j/sides,i/(len(pts)-1)*vlength))
        faces=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
               for j in range(sides) for i in range(len(pts)-1)]
        self.extend(group,mat,verts,faces,uv)

    def leaflet(self, a, b, bend, width, mat, twist):
        # A narrow pleated ribbon with a curved/twisted tip; three spans also
        # retain the silhouette in the real-time mesh at street distance.
        along=(b-a).normalized()
        axis=along.cross(UP).normalized()
        vv,uv=[],[]
        for i,t in enumerate((0.,.28,.65,1.)):
            p=a.lerp(b,t)+bend*math.sin(math.pi*t)
            across=(axis*math.cos(twist*(.55+.45*t))+UP*math.sin(twist*(.55+.45*t))).normalized()
            w=width*(.07,.95,.77,.012)[i]
            vv.extend((p-across*w,p+UP*(w*.23),p+across*w))
            uv.extend(((t,0),(t,.5),(t,1)))
        faces=[(i*3+j,(i+1)*3+j,(i+1)*3+j+1,i*3+j+1) for i in range(3) for j in range(2)]
        self.extend('Palm leaflets',mat,vv,faces,uv)

    def finish(self, collection):
        for name,(v,f,uv,materials) in self.parts.items():
            data=bpy.data.meshes.new(name)
            data.from_pydata(v,[],f)
            data.update()
            obj=bpy.data.objects.new(name,data)
            collection.objects.link(obj)
            ids={}
            for mat in materials:
                if mat.name not in ids:
                    ids[mat.name]=len(data.materials)
                    data.materials.append(mat)
            u=data.uv_layers.new(name='Surface UV')
            for poly,mat in zip(data.polygons,materials):
                poly.material_index=ids[mat.name]
                poly.use_smooth=True
                # Unwrap the angular seam without stretching the final trunk panel.
                indices=poly.loop_indices
                coords=[uv[data.loops[k].vertex_index] for k in indices]
                seam=name in ('Palm trunks and leaf scars','Palm crownshafts') and max(c[0] for c in coords)-min(c[0] for c in coords)>.7
                for k,(a,b) in zip(indices,coords):
                    u.data[k].uv=(a+1 if seam and a<.1 else a,b)


def replace_palms():
    for o in list(bpy.context.scene.objects):
        if o.name.startswith(OLD_GROUPS):
            bpy.data.objects.remove(o,do_unlink=True)
    coll=bpy.data.collections.get('Casa Casuarina • revised palms')
    if coll:
        for o in list(coll.objects):
            bpy.data.objects.remove(o,do_unlink=True)
    else:
        coll=bpy.data.collections.new('Casa Casuarina • revised palms')
        bpy.context.scene.collection.children.link(coll)
    m=PalmMesh()
    bark=bpy.data.materials['Royal palm ringed bark']
    bulbs=bpy.data.materials['Warm fairy bulbs']
    crown=surface('Casa palm • olive crownshaft',(101,124,62),.64)
    rachis=surface('Casa palm • rachis',(109,125,55),.61)
    leafy=[surface('Casa palm • '+name,rgb,.52,.16) for name,rgb in (
        ('deep forest',(51,71,28)),('mature olive',(72,93,34)),
        ('young green',(94,116,42)),('sunlit tips',(116,129,58)),
        ('old ochre',(132,108,49)))]
    for i,(x,y,h,z,dx,dy,potted,lit) in enumerate(PALMS):
        r=random.Random(1116+293*i)
        base=Vector((x,y,z-.025))
        def trunk(t):
            curve=(1-math.exp(-3*t))/(1-math.exp(-3)) if potted else t*t
            return base+Vector((dx*curve,dy*t,h*t+.025))
        def radius(t):
            return ((.15 if potted else .125)*(1-.30*t)
                    +(.077 if potted else .065)*math.exp(-12*t)
                    +(.018 if potted else .01)*math.exp(-((t-.84)/.18)**2))
        rings=round(h/(.087 if potted else .115))
        ts=[0.];rr=[radius(0)]
        for k in range(1,rings):
            t=(k+r.uniform(-.22,.22))/rings
            ts.extend((t,t+.003/min(h,5),t+.011/min(h,5)))
            rad=radius(t)*r.uniform(.983,1.019)
            rr.extend((rad*.965,rad*1.014,rad))
        ts.append(1);rr.append(radius(1))
        m.tube('Palm trunks and leaf scars',bark,[trunk(t) for t in ts],rr,11,h*.52)
        top=trunk(1)
        root=top+UP*(.25 if potted else .33)
        axis=(top-trunk(.85)).normalized()
        m.tube('Palm crownshafts',crown,[top-axis*.12,top,root,root+axis*.17],
               [radius(1)*.99,radius(1)*1.17,radius(1)*.83,.029],10)
        # Yaw, inclination and arch vary by tier. Staggered leaflet pairs and
        # independent twists avoid the old repeating umbrella/grid silhouette.
        count=11 if potted else 15
        phase=r.uniform(0,math.tau)
        for j in range(count):
            yaw=phase+j*2.39996+r.uniform(-.22,.22)
            radial=Vector((math.cos(yaw),math.sin(yaw),0))
            side=radial.cross(UP)
            age=j/(count-1)
            span=r.uniform(1.34,1.66) if potted else r.uniform(1.95,2.85)
            span *= .74+.26*math.sin(age*2.8+.65)
            rise=(.94-.65*age)*r.uniform(.84,1.17)
            fall=(.10+.71*age)*r.uniform(.8,1.2)
            if not potted:
                rise*=1.48;fall*=1.30
            swept=r.uniform(-.32,.32)
            def spine(t):
                return (root+radial*(.03+span*t**1.24)
                        +side*(swept*t*t)
                        +UP*(rise*math.sin(t*1.93)-fall*t**2.25-(.10+.16*age))
                        )
            ts2=[k/15 for k in range(16)]
            m.tube('Palm frond rachises',rachis,[spine(t) for t in ts2],
                   [.023*(1-t)**1.22+.0014 for t in ts2],5)
            pairs=(31 if potted else 42)+r.randrange(-4,5)
            frond_width=(.51 if potted else .67)*r.uniform(.84,1.19)
            for k in range(pairs):
                for sign in (-1,1):
                    t=.13+.855*(k+(0.30 if sign>0 else 0)+r.uniform(0,.28))/pairs
                    p=spine(t)
                    tangent=(spine(min(1,t+.012))-spine(t-.012)).normalized()
                    l=frond_width*math.sin(t*math.pi)**.71*r.uniform(.77,1.19)
                    tilt=r.uniform(-.39,.62)+.25*age
                    v=(sign*side*.69+tangent*(.45+.52*t)-UP*tilt).normalized()
                    width=(.046 if potted else .040)*r.uniform(.63,1.21)*(1-.55*t)
                    mat=leafy[r.choices([0,1,2,3,4],weights=[3,11,6,2,1 if age>.78 else 0])[0]]
                    m.leaflet(p,p+v*l,UP*(.016+.07*age)+tangent*.045,width,mat,r.uniform(-1.32,1.32))
        if lit:
            # Keep the same warm string-lights, following the revised curved bark.
            for k in range(98):
                t=k/100; a=t*math.tau*10.5
                p=trunk(t)+(radius(t)+.009)*Vector((math.cos(a),math.sin(a),0))
                pts=[p+UP*j*.011 for j in (-1,0,1)]
                m.tube('Palm string light bulbs',bulbs,pts,[.004,.015,.004],6)
    m.finish(coll)
    return len(PALMS)
