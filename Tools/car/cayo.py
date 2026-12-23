"""Build the Cayo GT. Blender metres, +X forward, +Y driver side, origin on pavement."""
import bpy
from math import sin, cos, pi, sqrt
from mathutils import Vector
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'Saved' / 'Car'
out.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.context.preferences.filepaths.save_version = 0


def finish(name, rgb, rough, metal=0, glow=0, coat=0):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF').inputs
    m.diffuse_color = (*rgb, 1)
    p['Base Color'].default_value = m.diffuse_color
    p['Roughness'].default_value = rough
    p['Metallic'].default_value = metal
    p['Coat Weight'].default_value = coat
    p['Coat Roughness'].default_value = .14
    if glow:
        p['Emission Color'].default_value = m.diffuse_color
        p['Emission Strength'].default_value = glow
    return m


paint = finish('Tangerine', (.86, .119, .009), .235, .54, coat=1)
glass = finish('SolarGlass', (.024, .048, .068), .105, .42, coat=.9)
glass.surface_render_method = 'BLENDED'
glass.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value = .58
leather = finish('Saddle', (.136, .053, .021), .51)
carmine = finish('Caliper', (.72, .024, .008), .29, .32, coat=.7)
lens = finish('Projector', (.025, .047, .078), .104, .64, coat=1)
ruby = finish('Ruby', (.255, .003, .005), .155, .42, coat=1)
mesh_metal = finish('Grille', (.072, .078, .087), .29, .71)
trim = finish('Graphite', (.016, .019, .026), .285, .54)
black = finish('Shadow', (.004, .006, .009), .55)
rubber = finish('Pilot', (.012, .013, .015), .7)
alloy = finish('DiamondCut', (.55, .59, .63), .22, .86)
disc = finish('Titanium', (.21, .226, .235), .41, .77)
led = finish('Daylight', (.71, .91, 1), .2, glow=6)
red = finish('Stop', (1, .006, .002), .24, glow=3)
amber = finish('Marker', (1, .21, .008), .28, glow=2)
plate = finish('Porcelain', (.84, .83, .73), .42)


def part(name, v, f, mat, bevel=0, smooth=False):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], f)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(mat)
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    if bevel:
        mod = obj.modifiers.new('Edge radius', 'BEVEL')
        mod.width, mod.segments, mod.harden_normals = bevel, 4, True
        obj.modifiers.new('Panels', 'WEIGHTED_NORMAL')
    return obj


def box(name, pos, size, mat, bevel=.01, rot=(0, 0, 0)):
    v = [(i * size[0]/2, j * size[1]/2, k * size[2]/2)
         for k in [-1, 1] for i, j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    obj = part(name, v, [(3,2,1,0),(4,5,6,7)] +
               [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)], mat, min(bevel,min(size)*.49))
    obj.location, obj.rotation_euler = pos, rot
    return obj


def skin(name, rows, mat, flip=False, closed=False, smooth=True):
    n = len(rows[0])
    faces = []
    for i in range(len(rows)-1):
        for j in range(n if closed else n-1):
            a, b = i*n+j, i*n+(j+1)%n
            q = (a, a+n, b+n, b)
            faces.append(q[::-1] if flip else q)
    return part(name, sum(rows, []), faces, mat, smooth=smooth)


def pipe(name, pts, radius, mat, n=10):
    pts = list(map(Vector, pts))
    rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1,len(pts)-1)] - pts[max(0,i-1)]).normalized()
        if not i:
            a = t.orthogonal()
        b = t.cross(a).normalized()
        a = b.cross(t).normalized()
        rows.append([p + radius*(cos(j*2*pi/n)*a+sin(j*2*pi/n)*b) for j in range(n)])
    skin(name, rows, mat, True, True)


def badge(text, x, z, size, mat):
    curve = bpy.data.curves.new(text, 'FONT')
    curve.body, curve.size, curve.align_x, curve.align_y = text, size, 'CENTER', 'CENTER'
    curve.extrude = .0018
    obj = bpy.data.objects.new(text, curve)
    scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = (x,0,z), (pi/2,0,-pi/2)
    curve.materials.append(mat)


def seq(a, b, n):
    return [a+(b-a)*i/n for i in range(n+1)]


# Cubic Hermite splines for the shoulder, deck, hood and greenhouse.
def profile(x, pts):
    def slope(i):
        a, b = pts[max(i-1, 0)], pts[min(i+1, len(pts)-1)]
        return (b[1]-a[1])/(b[0]-a[0])
    for i, ((x0,y0),(x1,y1)) in enumerate(zip(pts, pts[1:])):
        if x <= x1:
            t = (x-x0)/(x1-x0)
            return y0+(y1-y0)*t*t*(3-2*t)+(x1-x0)*t*(1-t)*((1-t)*slope(i)-t*slope(i+1))
    return pts[-1][1]


def width(x):
    return profile(x,[(-2.27,.873),(-2.12,.945),(-1.52,1.006),(-.47,.946),
                      (.48,.933),(1.39,.983),(1.96,.924),(2.28,.82)])


def shoulder(x):
    return profile(x,[(-2.27,.868),(-1.58,.963),(-.48,.919),(.66,.877),
                      (1.35,.889),(1.86,.796),(2.28,.611)])


def hood(x):
    return profile(x,[(-2.27,.923),(-1.96,.92),(-1.55,.961),(-.2,.982),
                      (.91,.885),(1.65,.78),(2.28,.646)])


def arch(x):
    d = abs(abs(x)-1.38)
    return .355+sqrt(max(0,.397**2-d*d)) if d <= .397 else .165


# The bumper sweeps back towards each wheel. Keep the edge and light
# housings on the same curved surface as the stamped wings.
def bow(y):
    return .105*y*y + .087*(y/.8)**6


def flank(x, y, z):
    fade = max(0, (abs(x)-1.82)/.46)
    return x - (1 if x>0 else -1)*fade**2*bow(y), y, z


def press(x, base, h):
    # Two hard lines on the shoulder and a shallow concavity above the sill.
    waist = max(0, 1-(abs(x)/1.05)**4)**2
    return [(1,h-.076),(.995,h-.089),(.99,h-.098),
            (.983-.008*waist,.78*(h-.1)+.22*base),
            (.98-.031*waist,.43*(h-.1)+.57*base),
            (.979-.034*waist,.29*(h-.1)+.71*base),
            (.978-.025*waist,.23*(h-.1)+.77*base),
            (.979,.14*(h-.1)+.86*base),(.987,base+.031),
            (.982,base+.008),(.976,base),(.90,base-.005)]


def shut(x,z,s):
    points = [(.962,shoulder(x)+.005),(.997,shoulder(x)-.046)] + press(x,.165,shoulder(x))
    for (a,u),(b,v) in zip(points,points[1:]):
        if u >= z >= v:
            return (x,s*(width(x)*(a+(b-a)*(u-z)/(u-v))+.001),z)
    return (x,s*width(x)*.962,z)


xs = sorted(set([round(x,6) for x in seq(-2.27,2.28,165)] + [-1.63,.958] +
                [c+.397*cos(i*pi/62) for c in [-1.38,1.38] for i in range(63)]))
for side in [-1,1]:
    rows = []
    for x in xs:
        w, h, f, base = width(x)*side, shoulder(x), hood(x), arch(x)
        stations = [(0,f),(.25,f-.003),(.42,f-.016),(.52,f-.017),
                    (.575,f-.006),(.61,f+.014),(.638,f+.016),(.694,.64*f+.36*h+.01),
                    (.778,h+.017),(.853,h+.024),(.916,h+.02),(.962,h+.005),(.99,h-.023),(.997,h-.046)]
        rows.append([flank(x,w*y,z) for y,z in stations + press(x,base,h)])
    skin('Sculpted flank',[r[9:] for r in rows],paint,side<0)
    for test in (lambda x:x<=-1.63,lambda x:x>=.958):
        skin('Coachwork',[r[:10] for x,r in zip(xs,rows) if test(x)],paint,side<0)
    skin('Interior shoulder',[[r[9],(r[9][0],side*.737,.833)] for x,r in zip(xs,rows)
                              if -1.63<=x<=.958],black,side>0)
    for x in [-2.27,2.28]:
        w = side*width(x)
        end = 1 if x>0 else -1
        # Fill the return where the pressed bumper turns under the fender.
        skin('Bumper return',[[flank(x,w*y,z),flank(x-.062*end,w*.881,z)] for y,z in
                              press(x,.165,shoulder(x))],paint,side>0)
    for cx in [-1.38,1.38]:
        def lip(t,r,offset):
            x = cx+r*cos(t)
            return (x,side*(width(x)*.978+offset),.355+r*sin(t))
        angles = seq(0,pi,68)
        skin('Pressed arch',[[lip(t,r,d) for r,d in [(.388,-.021),(.389,.003),(.393,.01),
             (.398,.012),(.414,.009),(.431,-.01)]] for t in angles],paint,side<0)
        skin('Arch liner',[[lip(t,.389,-.012), (cx+.39*cos(t),side*.62,.355+.39*sin(t))]
                           for t in angles],black,side>0)
        # Calipers remain attached to the upright as the rotor turns.
        box('Caliper',(cx+(.148 if cx<0 else -.148),side*.895,.358),(.086,.066,.228),carmine,.027)
        box('Bridge',(cx+(.157 if cx<0 else -.157),side*.929,.358),(.042,.01,.153),carmine,.005)
    skin('Aero sill', [[(x,side*(width(x)*y),z+(.055*x**6)) for y,z in
         [(.942,.178),(1,.135),(1.012,.124),(1.01,.11),(.99,.101),(.876,.106)]]
         for x in seq(-.969,.969,30)],trim,side<0)
    shutline = [(-.65,.924),(-.724,.864),(-.765,.819),(-.794,.764),(-.81,.65),(-.815,.48),
                (-.821,.321),(-.81,.28),(-.779,.257),(-.733,.246),(-.67,.244),(.69,.244),
                (.75,.251),(.792,.277),(.811,.328),(.819,.65),(.816,.76),(.794,.82),(.74,.877)]
    path = []
    for (a,b),(c,d) in zip(shutline,shutline[1:]):
        path.extend(shut(a+(c-a)*t,b+(d-b)*t,side) for t in seq(0,1,10)[:-1])
    pipe('Door shut',path,.0031,black,7)
    for a,b,col in [(1.887,2.086,amber),(-2.114,-1.907,ruby)]:
        pipe('Side marker',[flank(x,side*width(x)*.997,shoulder(x)-.08)
                           for x in seq(a,b,17)],.007,col)
    box('Handle recess',(-.551,side*.949,.778),(.202,.018,.039),black,.009,(0,0,-side*.05))
    box('Flush handle',(-.555,side*.959,.78),(.182,.009,.024),paint,.004,(0,0,-side*.05))
    pipe('Hood seam',[flank(x,side*width(x)*.576,hood(x)-.005) for x in seq(.96,2.255,44)],.003,trim)
    for z in [.659,.68,.701]:
        pipe('Wing vent',[shut(x,z+.055*(x-.88),side) for x in seq(.858,.972,10)],.006,trim)
    box('Wing',(.63,side*.926,.916),(.074,.211,.043),trim,.02,(0,.05,side*-.5))
    # Curved mirror shell with an inset silvered rear face.
    def mirror(t,x,sc):
        return (.565+x,side*(1.067+.115*sc*cos(t)),.974+.056*sc*sin(t)+.009*cos(t)*sc)
    skin('Mirror shell',[[mirror(t,x,sc) for t in seq(0,2*pi,44)[:-1]] for x,sc in
         [(-.062,.93),(-.056,1),(-.026,1.018),(.021,.93),(.056,.74),(.079,.48),(.089,.001)]],paint,side>0,True)
    skin('Mirror surround',[[mirror(t,x,sc) for t in seq(0,2*pi,44)[:-1]] for x,sc in
         [(-.056,.97),(-.069,.952),(-.072,.86),(-.067,.83)]],trim,side<0,True)
    skin('Mirror lens',[[mirror(t,x,sc) for t in seq(0,2*pi,44)[:-1]] for x,sc in
         [(-.066,.87),(-.07,.001)]],alloy,side<0,True)
    pipe('Indicator',[mirror(0,x,sc) for x,sc in [(-.053,1),(-.022,1.02),(.022,.94),(.056,.76)]],.004,amber)

box('Floor',(0,0,.265),(4.39,1.361,.225),black,.073)
box('Rear bulkhead',(-1.196,0,.632),(.938,1.566,.61),trim,.11)
box('Instrument panel',(.74,0,.665),(.569,1.54,.43),rubber,.068)
box('Instrument hood',(.526,.381,.872),(.25,.423,.129),trim,.062)
box('Centre tunnel',(.036,0,.45),(1.264,.225,.254),trim,.07)
for s in [-1,1]:
    box('Door card',(-.032,s*.759,.577),(1.756,.146,.628),rubber,.058)
    box('Seat cushion',(-.165,s*.386,.415),(.587,.53,.16),leather,.075)
    box('Backrest',(-.452,s*.386,.763),(.181,.478,.667),leather,.089,(0,-.217,0))
    for dy in [-.197,.197]:
        box('Seat bolster',(-.391,s*.386+dy,.745),(.204,.117,.562),leather,.055,(0,-.224,0))
        pipe('Stitch',[(-.338,s*.386+dy,.621),(-.435,s*.386+dy,1.028)],.002,paint)
    box('Headrest',(-.534,s*.386,1.109),(.155,.257,.216),leather,.067,(0,-.158,0))
pipe('Steering wheel',[(.267-.043*sin(t),.374+.175*cos(t),.777+.167*sin(t)) for t in seq(0,2*pi,54)],.017,trim)
box('Wheel boss',(.275,.374,.77),(.082,.151,.128),black,.031)
for s in [-1,1]:
    pipe('Spoke',[(.28,.374,.764),(.266,.374+.165*s,.794)],.014,trim)
box('Rearview mirror',(.335,0,1.204),(.048,.275,.077),trim,.023)
pipe('Rearview bracket',[(.355,0,1.21),(.308,0,1.277)],.012,trim)

# Panoramic canopy and the two arcing aluminium roof rails.
def canopy(x, t):
    crown = profile(x,[(-1.8,.935),(-1.27,1.138),(-.73,1.325),(-.27,1.369),
                       (.16,1.336),(.5,1.2),(1.085,.86)])
    edge = shoulder(x)+.007
    rise = max(0,crown-edge)
    return (x, t*(.899*width(x)-.45*rise),crown-.116*rise*t*t)


cx = seq(-1.8,1.085,82)
skin('Panoramic glass',[[canopy(x,t) for t in seq(-1,1,30)] for x in cx],glass)
skin('Roof', [[(a,b,c+.009) for a,b,c in (canopy(x,t) for t in seq(-1,1,26))]
              for x in seq(-.835,.232,32)],paint)
for side in [-1,1]:
    rows = []
    for x in cx:
        a,b,c = canopy(x,side)
        h, w = shoulder(x), side*.89*width(x)
        rows.append([(x,b,c),(x,.51*b+.49*w+side*.011,.5*(c+h)),(x,w,h+.009)])
    skin('Quarter light',[r for r in rows if r[0][0]<-1.16],paint,side<0)
    skin('Side window',[r for r in rows if r[0][0]>=-1.2],glass,side<0)
    pipe('Roof rail',[r[0] for r in rows],.025,paint,16)
    pipe('Drip moulding',[canopy(x,side*.948) for x in cx],.009,trim)
    pipe('Window reveal',[(r[0][0],r[0][1]+side*.012,r[0][2]-.022) for r in rows[18:-4]],.009,trim)
    pipe('Belt chrome',[(x,y,z+.008) for x,y,z in (r[2] for r in rows[18:-6])],.005,alloy)
    pipe('Window seal',[r[2] for r in rows],.014,trim)
    for name,index,radius,material in [('B pillar',36,.021,trim),('C pillar',18,.027,paint)]:
        (x,y,z),mid,foot = rows[index]
        pipe(name,[(x,y,z-.011),mid,foot],radius,material)
# Glass borders, wipers, heated rear glass and a roof aerial.
for x in [-1.59,-.843,.233,.95]:
    pipe('Glass reveal',[canopy(x,t) for t in seq(-1,1,44)],.012,trim)
for x in seq(-1.55,-.925,11):
    pipe('Heater trace',[(a,b,c+.001) for a,b,c in (canopy(x,t) for t in seq(-.89,.89,30))],.00042,trim,5)
for i in [-.46,.42]:
    pipe('Wiper', [canopy(.887-.045*t,i+.352*t) for t in seq(-1,1,26)],.009,trim)
    pipe('Wiper arm',[canopy(.933,i+.27),canopy(.912,i+.12),canopy(.887,i)],.008,trim)
box('Shark fin',(-.682,0,1.361),(.172,.051,.072),trim,.025,(0,.275,0))

# Curved valances. The lights, vents and splitter follow the bumper's
# compound curvature instead of sitting on a plane in front of the car.
def face(end,y,z,d=0):
    f = 2.28 if end>0 else 2.27
    return (end*(f - bow(y)*((f-1.82)/.46)**2 + d),y,z)


def fascia(end,name,points,m,depth=0):
    # Each cross-section gives signed lateral offset, lower and upper bounds.
    rows = [[face(end,y,z,depth) for z in (lo,hi)] for y,lo,hi in points]
    skin(name,rows,m,points[-1][0]*end<points[0][0]*end)


def strip(end,name,points,m,r):
    pipe(name,[face(end,*pt) for pt in points],r,m,9)


for end in [-1,1]:
    end_x = 2.28 if end>0 else -2.27
    w = width(end_x)
    h,f = shoulder(end_x),hood(end_x)
    edge = [(0,f),(.25,f-.003),(.42,f-.016),(.52,f-.017),(.575,f-.006),
            (.61,f+.014),(.638,f+.016),(.694,.64*f+.36*h+.01),(.778,h+.017),
            (.853,h+.024),(.916,h+.02),(.962,h+.005),(.99,h-.023),(.997,h-.046),(1,h-.076)]
    for s in [-1,1]:
        sections = [(a+(c-a)*t,b+(d-b)*t) for (a,b),(c,d) in zip(edge,edge[1:])
                    for t in seq(0,1,max(1,round((c-a)*54)))[:-1]]+[edge[-1]]
        rows = []
        for y,top in sections:
            top_z = top
            ledge = .43 if end>0 else .609
            rows.append([face(end,s*y*w*mul,z,depth*(1-y**8)) for z,mul,depth in [
                (.147,.941,-.05),(.165,.977,-.018),(.19,.981,.002),
                (.228,.982,.012),(.268,.982,.002),(.358,.986,.001),
                (ledge,.992,.002),(ledge+.018,.994,.012),(ledge+.037,.995,.012),
                (top_z-.024,.999,.002),(top_z,1,0)]])
        skin('Bumper skin',rows,paint,end*s<0)
    lip = .156 if end>0 else .15
    skin('Lower air dam',[[face(end,y,lip+z,d) for d,z in
         [(-.312,.009),(-.078,.017),(.031,.01),(.054,-.001),(.054,-.016),(.026,-.026),(-.312,-.026)]]
          for y in seq(-w,w,85)],trim,end>0)
    for s in [-1,1]:
        for y in [.352,.709]:
            strip(end,'Proximity sensor',[(s*y+.012*cos(t),(.47 if end<0 else .486)+.012*sin(t),.014)
                                          for t in seq(0,2*pi,20)],trim,.0016)

# A deep grille edged in satin black, with open expanded-metal cells.
fascia(1,'Radiator',[(y,.189+.025*(y/.5)**4,.425-.057*(y/.5)**6) for y in seq(-.507,.507,54)],black,.016)
for s in [-1,1]:
    strip(1,'Grille edge',[(s*y,.425-.057*(y/.5)**6,.027) for y in seq(0,.5,28)]+
          [(s*.504,.341,.03),(s*.49,.225,.03),(s*.481,.211,.029),(s*.43,.204,.03)],trim,.012)
    fascia(1,'Cooling duct',[(y*s,.214+.03*t,.383+.078*t-.048*t**9)
           for t in seq(0,1,24) for y in [.552+.219*t]],black,.018)
    for j in range(4):
        strip(1,'Guide vane',[(s*y,.231+j*.042+.21*(y-.556),.033) for y in seq(.565,.752,12)],trim,.009)
    strip(1,'Intake rim',[(s*.573,.207,.028),(s*.545,.239,.03),(s*.542,.371,.03),
          (s*.562,.391,.03),(s*.712,.438,.026),(s*.763,.435,.022)],paint,.014)
    strip(1,'Monogram',[(s*.05,.546,.014),(0,.493,.015),(s*.012,.55,.015)],alloy,.006)
    # Lens wraps up the outside of the nose. Each optical barrel gets a
    # reflector, a dark lens and a pinpoint of light.
    def aim(t):
        return .507+.042*t+.016*t*t
    fascia(1,'Lamp surround',[(s*(.301+.485*t),aim(t)-.056+.031*t**8,
           aim(t)+.069-.026*(1-t)**7-.018*t**10) for t in seq(0,1,45)],trim,.015)
    fascia(1,'Light bucket',[(s*(.309+.47*t),aim(t)-.044+.035*t**8,
           aim(t)+.054-.023*(1-t)**7-.02*t**10) for t in seq(0,1,44)],lens,.019)
    for t in [.22,.39,.56]:
        y0,z0 = s*(.301+.485*t),aim(t)-.002
        for r,mat,thick in [(.033,disc,.0035),(.025,alloy,.003),(.016,lens,.007),(.009,led,.006)]:
            strip(1,'Projector',[(y0+r*cos(a),z0+r*sin(a),.026) for a in seq(0,2*pi,24)],mat,thick)
    strip(1,'Running lamp',[(s*(.314+.452*t),aim(t)+.043-.022*(1-t)**6-.013*t**9,.027)
           for t in seq(0,1,34)]+[(s*.767,.553,.026),(s*.736,.54,.025),(s*.644,.508,.027)],led,.0075)
    for j in range(4):
        y = .638+.025*j
        strip(1,'Turn repeater',[(s*y,.531+.005*j,.026),(s*(y+.014),.56+.005*j,.027)],amber,.005)

# Batch the grille honeycomb into a single object.
v,f = [],[]
for j in range(7):
    for k in range(-24,25):
        y,z = (k+.5*(j%2))*.0207,.215+.029*j
        if abs(y)>.48 or z>.412-.052*(y/.5)**6 or z<.201+.022*(y/.5)**4:
            continue
        base = len(v)
        for q in range(6):
            a = q*pi/3
            for r in [.01184,.00965]:
                v.append(face(1,y+r*cos(a),z+r*1.52*sin(a),.024))
            u = base+2*q
            b = base+2*((q+1)%6)
            f.append((u,b,b+1,u+1))
part('Honeycomb',v,f,mesh_metal)

# Slim ducktail, smoked lamps and a recessed number plate surround.
skin('Ducktail',[[face(-1,y,.921-.02*(y/.82)**4+z,d) for d,z in
      [(-.102,-.006),(-.047,.012),(.015,.033),(.046,.036),(.052,.031),(.044,.018),(.001,-.017)]]
      for y in seq(-.825,.825,70)],trim,False)
fascia(-1,'Smoked lamp panel',[(y,.642+.046*(y/.82)**6,.838-.039*(y/.82)**8)
         for y in seq(-.851,.851,84)],trim,.015)
strip(-1,'Brake strip',[(y,.791-.008*(y/.8)**2,.028) for y in seq(-.792,.792,70)],red,.0085)
for s in [-1,1]:
    fascia(-1,'Red optical backing',[(s*(.357+.455*t),.676+.025*t,.816-.018*t**6) for t in seq(0,1,34)],ruby,.022)
    strip(-1,'Lamp perimeter',[(s*y,.788,.035) for y in seq(.384,.788,36)]+
          [(s*.797,.779,.036),(s*.788,.753,.036),(s*.722,.705,.035),(s*.653,.7,.035),
           (s*.402,.695,.036),(s*.389,.707,.035)],red,.009)
    for i in range(17):
        y = .423+i*.0183
        strip(-1,'Optical flute',[(s*y,.711+.01*(i/17),.031),(s*(y+.025),.766,.031)],
              red if i%5==0 else carmine,.0045)
    strip(-1,'Reverse light',[(s*y,.655+.054*y*y,.019) for y in seq(.455,.661,20)],disc,.006)
    strip(-1,'Reflector',[(s*y,.425+.034*(y/.8)**6,.016) for y in seq(.558,.768,20)],ruby,.012)
    strip(-1,'Liftgate',[(s*.367,.618,.017),(s*.332,.58,.009),(s*.28,.472,.006),
          (s*.241,.444,.007),(s*.204,.438,.005),(0,.438,.005)],trim,.003)
fascia(-1,'Diffuser shroud',[(y,.157+.029*(y/.84)**6,.374+.024*(y/.84)**4)
         for y in seq(-.84,.84,90)],trim,.028)
for y in seq(-.38,.38,5):
    box('Diffuser',face(-1,y,.169,-.068),(.266,.018,.143),black,.008,(0,.275,0))
for s in [-1,1]:
    for y in [.532,.68]:
        # Rolled oval stainless tips, with a darker inner pipe.
        for mat,profile_points in [(alloy,[(.059,.021),(.062,.075),(.06,.082),(.054,.084),(.052,.081)]),
                                   (black,[(.052,.081),(.049,.035),(.001,.034)])]:
            skin('Exhaust',[[face(-1,y*s+1.119*r*cos(t),.278+.821*r*sin(t),d)
                  for t in seq(0,2*pi,44)[:-1]] for r,d in profile_points],mat,False,True)
box('Plate pocket',(-2.276,0,.526),(.043,.401,.183),trim,.021)
box('Plate',(-2.301,0,.522),(.011,.33,.157),plate,.005)
for y in [-.109,.109]:
    box('Plate screw',(-2.308,y,.572),(.007,.012,.012),alloy,.003)
    box('Plate lamp',(-2.3,y,.608),(.017,.061,.006),led,.003)
badge('C A Y O',-2.294,.727,.085,alloy)
badge('G T   2 8',-2.309,.519,.081,trim)
badge('F L O R I D A',-2.309,.577,.024,trim)
badge('SUNSHINE STATE',-2.309,.468,.017,trim)

body = list(scene.objects)


def lathe(name, section, mat, steps=80):
    rows = [[(r*cos(t),y,r*sin(t)) for r,y in section] for t in seq(0,2*pi,steps)]
    skin(name, rows, mat, True, True)


# Hub at the origin, outside face in +Y. The game steers and rolls each one independently.
# The outer bead and tread form one continuous section, with four cut grooves.
tread = [(.263,-.127),(.309,-.132),(.33,-.123),(.344,-.114),(.35,-.103)]
for y in [-.073,-.024,.024,.073]:
    tread += [(.35,y-.006),(.347,y-.0045),(.341,y-.0035),
              (.341,y+.0035),(.347,y+.0045),(.35,y+.006)]
tread += [(.35,.1),(.349,.108),(.344,.116),(.333,.125),(.319,.132),
          (.304,.134),(.285,.135),(.279,.138),(.273,.138),(.268,.134),(.262,.13)]
lathe('Tyre',tread,rubber,100)
for r,y in [(.283,.135),(.289,.135),(.318,.132),(.322,.131)]:
    lathe('Bead detail',[(r-.001,y-.001),(r,y+.001),(r+.001,y)],rubber)
# Repeating siping across the shoulders.
v,f = [],[]
for j in range(74):
    for s in [-1,1]:
        base = len(v)
        for r,y,d in [(.3506,.08,0),(.3506,.099,.013),(.348,.112,.023),(.337,.122,.026),(.33,.127,.027)]:
            for q in [-.005,.005]:
                t = j*2*pi/74+d+q
                v.append((r*cos(t),s*y,r*sin(t)))
        for n in range(base,base+8,2):
            f.append((n,n+1,n+3,n+2))
part('Shoulder siping',v,f,black)
lathe('Barrel',[(.247,-.114),(.272,-.114),(.272,.126),(.267,.141),
                (.251,.142),(.249,.136),(.248,.08)],trim)
lathe('Polished lip',[(.26,.139),(.269,.139),(.268,.144),(.26,.144)],alloy)
lathe('Slotted rotor',[(.047,.03),(.211,.03),(.211,.052),(.209,.056),(.092,.056),(.089,.062),(.047,.062)],disc)
for r in [.117,.138,.178,.198,.206]:
    lathe('Wear ridge',[(r,.056),(r+.001,.0564),(r+.002,.056)],disc,72)
lathe('Hat',[(.001,.055),(.108,.055),(.106,.077),(.077,.081),(.073,.111),(.071,.116),(.001,.116)],trim)
lathe('Hub lip',[(.033,.112),(.04,.112),(.039,.121),(.034,.121)],alloy,48)
lathe('Centre',[(.001,.113),(.035,.113),(.034,.123),(.001,.123)],trim,48)
for s in [-1,1]:
    pipe('Wheel emblem',[(.023*s,.125,.012),(0,.125,-.015),(.006*s,.125,.012)],.003,alloy,6)

# Forged spokes splay in pairs, with a deep dished centre and machined edges.
for i in range(5):
    t = i*2*pi/5
    for side in [-1,1]:
        rows = []
        for r,y,spread,w in [(.057,.106,.052,.023),(.097,.12,.146,.019),
                             (.151,.142,.259,.015),(.209,.149,.329,.013),(.266,.134,.382,.019)]:
            a = t+side*spread
            rows.append([(r*cos(a)-u*sin(a),y+d,r*sin(a)+u*cos(a)) for u,d in
                        [(-w,-.034),(-w,-.005),(-w+.004,0),(w-.004,0),(w,-.006),(w,-.032)]])
        skin('Forged spoke',rows,trim,False,True,False)
        skin('Machined spoke', [[(x,y+.001,z) for x,y,z in row[2:4]] for row in rows],alloy,True)
    x,z = .054*cos(t+.615),.054*sin(t+.615)
    for r,y,mat in [(.013,.117,black),(.008,.12,alloy)]:
        points = [(x+r*cos(a),y,z+r*sin(a)) for a in seq(0,2*pi,6)[:-1]]
        part('Lug',points,[tuple(reversed(range(6)))],mat)
for i in range(20):
    for j in range(4):
        r, a = .138+.019*j,i*pi/10+j*.044
        x,z = r*cos(a),r*sin(a)
        part('Rotor vent',[(x+.004*cos(b),.057,z+.004*sin(b)) for b in seq(0,2*pi,8)[:-1]],
             [tuple(reversed(range(8)))],black)
wheel = [o for o in scene.objects if o not in body]


def export(objects, name):
    # Bake temporary copies so the saved Blender source retains its modifiers and type.
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.duplicate()
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj = bpy.context.object
    obj.name = obj.data.name = name
    # A consistent tangent basis for Unreal even on untextured parts. Project
    # each triangle onto the plane on which it covers the most area.
    triangulate = obj.modifiers.new('Export triangles','TRIANGULATE')
    triangulate.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=triangulate.name)
    mesh = obj.data
    # Text conversion also contributes a mostly empty UV layer.
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    uv = mesh.uv_layers.new(name='PanelUV')
    for poly in mesh.polygons:
        normal = poly.normal
        axis = max(range(3),key=lambda i:abs(normal[i]))
        u, v = (axis+1)%3, (axis+2)%3
        if normal[axis] < 0:
            u,v = v,u
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv = (co[u],co[v])
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),use_selection=True,
                              export_format='GLB',export_tangents=True,export_cameras=False,export_lights=False)
    bpy.ops.object.delete()


export(body,'SM_Cayo')
export(wheel,'SM_CayoWheel')
for x in [-1.38,1.38]:
    for s in [-1,1]:
        hub = bpy.data.objects.new('Hub',None)
        scene.collection.objects.link(hub)
        hub.location = (x,s*.83,.35)
        hub.rotation_euler.z = pi if s<0 else 0
        for src in wheel:
            obj = src.copy()
            scene.collection.objects.link(obj)
            obj.parent = hub
for obj in wheel:
    bpy.data.objects.remove(obj,do_unlink=True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active
            view.shading.color_type = 'MATERIAL'
            view.overlay.show_extras = False
            view.region_3d.view_distance = 6
            view.region_3d.view_location = (0,0,.65)
            view.region_3d.view_rotation = Vector((-6,-6,-2)).to_track_quat('-Z','Y')
bpy.ops.wm.save_as_mainfile(filepath=str(Path(__file__).with_name('CayoGT.blend')),compress=True)
