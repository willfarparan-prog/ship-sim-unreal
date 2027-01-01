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
    return obj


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


# Longitudinal stations in metres. The arch centres match the physics contacts.
rear, nose = -2.23, 2.245
axles = (-1.31, 1.31)
deck, cowl = -1.66, 1.26


def width(x):
    return profile(x,[(rear,.892),(-2.02,.972),(-1.38,1.004),(-.85,.981),
                      (-.41,.935),(.57,.928),(1.31,.979),(1.88,.948),(nose,.846)])


def shoulder(x):
    return profile(x,[(rear,.85),(-1.51,.903),(-.84,.871),(-.12,.806),
                      (.64,.762),(1.12,.793),(1.38,.797),(1.67,.727),(nose,.493)])


def hood(x):
    return profile(x,[(rear,.881),(-1.66,.912),(-.57,.884),(.63,.792),
                      (cowl,.739),(1.83,.601),(nose,.463)])


def arch(x):
    d = abs(abs(x)-1.31)
    return .35+sqrt(max(0,.385**2-d*d)) if d <= .385001 else .139


def bow(y):
    return .105*y*y + .087*(y/.83)**6


def flank(x, y, z):
    bend = max(0, (abs(x)-1.74)/.51)
    return x - (1 if x>0 else -1)*bend**2*bow(y), y, z


def upper(x):
    h, f = shoulder(x), hood(x)
    # Planar bonnet, chamfer, fender and crisp upper character line.
    return [(0,f),(.24,f-.003),(.429,f-.009),(.44,f-.007),(.473,f+.009),
            (.49,f+.012),(.62,.68*f+.32*h+.014),(.77,h+.016),(.852,h+.019),
            (.926,h+.015),(.973,h+.004),(.996,h-.014),(1,h-.023)]


def press(x):
    h, base = shoulder(x)-.023, arch(x)
    waist = max(0,1-(abs(x)/.99)**4)
    return [(1,h),(.999,.93*h+.07*base),(.99-.013*waist,.87*h+.13*base),
            (.988-.069*waist,.28*h+.72*base),(.99-.069*waist,.24*h+.76*base),
            (.99-.009*waist,.122*h+.878*base),(.993,.10*h+.90*base),
            (.99,.019*h+.981*base),(.984,base),(.885,base-.007)]


def shut(x,z,s,d=.002):
    for (a,u),(b,v) in zip(press(x),press(x)[1:]):
        if u >= z >= v:
            return flank(x,s*(width(x)*(a+(b-a)*(u-z)/(u-v))+d),z)
    return flank(x,s*(width(x)+d),z)


def bonnet(x,y,d=0):
    for (a,u),(b,v) in zip(upper(x),upper(x)[1:]):
        if a <= abs(y) <= b:
            return flank(x,y*width(x),u+(v-u)*(abs(y)-a)/(b-a)+d)


def path(points, n=10):
    return [tuple(a+(b-a)*t for a,b in zip(p,q)) for p,q in zip(points,points[1:])
            for t in seq(0,1,n)[:-1]]+[points[-1]]


xs = sorted(set([round(x,6) for x in seq(rear,nose,174)] + [deck,cowl] +
                [c+s*.388 for c in axles for s in [-1,1]] +
                [c+.385*cos(i*pi/62) for c in axles for i in range(63) if i not in (1,61)]))
for s in [-1,1]:
    rows = [[flank(x,s*width(x)*y,z) for y,z in upper(x)[:-1]+press(x)] for x in xs]
    skin('Quarter panel',[r[8:] for r in rows],paint,s<0)
    for test in (lambda x:x<=deck,lambda x:x>=cowl):
        skin('Coachwork',[r[:9] for x,r in zip(xs,rows) if test(x)],paint,s<0)
    skin('Window ledge',[[r[8],(x,s*.724,shoulder(x)-.025)] for x,r in zip(xs,rows)
                         if deck<=x<=cowl],paint,s>0)
    for x in [rear,nose]:
        end = 1 if x>0 else -1
        skin('Bumper return',[[flank(x,s*width(x)*y,z),flank(x-.044*end,s*width(x)*.89,z)]
                              for y,z in press(x)],paint,s>0)
    for cx in axles:
        def lip(t,r,offset):
            x = cx+r*cos(t)
            return (x,s*(width(x)*.985+offset),.35+r*sin(t))
        angles = seq(0,pi,68)
        skin('Pressed arch',[[lip(t,r,d) for r,d in [(.376,-.022),(.377,.002),(.38,.011),
             (.384,.014),(.405,.014),(.417,-.005)]] for t in angles],paint,s<0)
        skin('Arch liner',[[lip(t,.377,-.012), (cx+.38*cos(t),s*.62,.35+.38*sin(t))]
                           for t in angles],black,s>0)
        offset = .15 if cx<0 else -.15
        box('Caliper',(cx+offset,s*.895,.358),(.086,.066,.228),carmine,.027)
        box('Bridge',(cx+offset,s*.929,.358),(.042,.01,.153),carmine,.005)
    skin('Aero sill', [[(x,s*width(x)*y,z+.044*x**6) for y,z in
         [(.915,.168),(1,.124),(1.035,.119),(1.034,.094),(.99,.091),(.82,.096)]]
         for x in seq(-.92,.92,30)],trim,s<0)
    shutline = [(-.56,.824),(-.534,.756),(-.435,.65),(-.189,.304),(-.141,.261),
                (.66,.236),(.747,.249),(.802,.315),(.844,.612),(.84,.706),(.812,.754)]
    pipe('Door shut',[shut(x,z,s) for x,z in path(shutline,15)],.003,black,7)
    # A recessed duct below the leading edge of each rear haunch. A raised
    # blade runs from the trailing edge of the door down into the sill.
    duct = [(-.873,.325,.588),(-.789,.235,.645),(-.535,.231,.679),(-.22,.255,.275)]
    skin('Side inlet',[[shut(x,lo+(hi-lo)*t,s,.009) for t in seq(0,1,18)]
                       for x,lo,hi in path(duct)],black,s>0)
    blade = [(-.892,.65,.007),(-.733,.688,.016),(-.525,.706,.046),
             (-.462,.643,.066),(-.24,.332,.079),(-.155,.244,.052),(.31,.19,.012),(.767,.17,.006)]
    skin('Air blade',[[shut(x,z+dz,s,d*scale) for dz,scale in
         [(-.034,.14),(-.022,1),(.006,1),(.018,.89),(.045,.02)]]
         for x,z,d in path(blade,9)],paint,s>0,False,False)
    for a in [1,2]:
        skin('Inlet return',[[shut(x,row[a],s,.008),shut(x,row[a],s,.029),
                               shut(x,row[a]+(.019 if a==2 else -.019),s,.005)]
                              for row in path(duct) for x in [row[0]]],trim,s>0,False,False)
    for j in range(3):
        pipe('Duct vane',[shut(x,.327+.082*j+.108*(x+.772),s,.018)
                           for x in seq(-.79,-.356-.062*j,18)],.008,trim)
    for a,b,col in [(1.81,2.039,amber),(-2.172,-1.94,ruby)]:
        pipe('Side marker',[shut(x,shoulder(x)-.052,s) for x in seq(a,b,17)],.006,col)
    for z,mat,r,d in [(.734,black,.017,.001),(.735,paint,.009,.015)]:
        pipe('Flush handle',[shut(x,z-.056*(x+.38),s,d) for x in seq(-.46,-.278,12)],r,mat)
    pipe('Bonnet seam',[bonnet(x,s*.436,.001) for x in seq(cowl,nose-.022,44)],.0026,trim)
    box('Mirror stalk',(.69,s*.928,.812),(.065,.228,.037),trim,.014,(s*.29,.05,s*-.43))
    def mirror(t,x,sc):
        return (.631+x,s*(1.057+.115*sc*cos(t)),.851+.049*sc*sin(t)+.018*cos(t)*sc)
    for name,material,pairs,reverse in [
            ('Mirror shell',paint,[(-.062,.93),(-.056,1),(-.026,1.018),(.021,.93),(.056,.74),(.079,.48),(.089,.001)],s>0),
            ('Surround',trim,[(-.056,.97),(-.069,.952),(-.072,.86),(-.067,.83)],s<0),
            ('Mirror lens',alloy,[(-.066,.87),(-.07,.001)],s<0)]:
        skin(name,[[mirror(t,x,sc) for t in seq(0,2*pi,44)[:-1]]
                   for x,sc in pairs],material,reverse,True)
    pipe('Indicator',[mirror(0,x,sc) for x,sc in [(-.053,1),(-.022,1.02),(.022,.94),(.056,.76)]],.004,amber)

box('Floor',(0,0,.191),(4.22,1.361,.134),black,.055)
box('Rear bulkhead',(-1.162,0,.537),(1.018,1.568,.711),trim,.1)
# The driver's side is +Y in Blender. Position on the dashboard is measured
# looking forward, so the left edge of the instrument display has the largest Y.
suede = finish('Alcantara',(.036,.038,.044),.72)
hide = finish('Nappa',(.022,.023,.027),.435)
satin = finish('SatinAluminium',(.33,.353,.388),.31,.67)
thread = finish('Mandarin',(.95,.158,.009),.45,.03)
screen = finish('DriverDisplay',(.003,.006,.012),.18)
illum = finish('KeyLight',(.78,.88,1),.36,glow=.46)
bronze = finish('Copper',(.84,.328,.024),.24,.69)


def panel(name,x,outline,depth,material,bevel=.002,tilt=0):
    # Extrude a YZ outline into the dash. The visible face looks toward -X.
    n = len(outline)
    area = sum(a*d-b*c for (a,b),(c,d) in zip(outline,outline[1:]+outline[:1]))
    if area < 0:
        outline = outline[::-1]
    verts = [(x+dx+tilt*z,y,z) for dx in (0,depth) for y,z in outline]
    faces = [tuple(range(n))[::-1],tuple(range(n,2*n))]
    for i in range(n):
        j = (i+1)%n
        faces.append((i,j,n+j,n+i))
    return part(name,verts,faces,material,bevel)


def hexagon(y,z,w,h,cut):
    return [(y+a,z+b) for a,b in [(-w+cut,-h),(w-cut,-h),(w,0),
                                   (w-cut,h),(-w+cut,h),(-w,0)]]


def lettering(word,x,y,z,size,material):
    obj = badge(word,x,z,size,material)
    obj.location.y = y
    obj.data.extrude = .0004


box('Dash core',(.806,0,.521),(.556,1.506,.366),rubber,.045)
box('Upper pad',(.832,0,.693),(.646,1.515,.075),suede,.033)
box('Brow',(.91,0,.73),(.53,1.47,.034),hide,.014)
for i in range(5):
    box('Demister',(.87+.021*i,.344,.747),(.011,.4,.003),black,.001)
for i in range(2):
    pipe('Dash seam',[(.695+.008*i,y,.748) for y in seq(-.694,.69,22)],.0013,thread if i==0 else black)
box('Mirror mount',(.246,0,1.111),(.081,.077,.021),hide,.009,(0,.251,0))
box('Centre tunnel',(.036,0,.31),(1.264,.225,.254),trim,.07)
for s in [-1,1]:
    box('Door card',(-.032,s*.746,.466),(1.756,.146,.593),hide,.06)
    box('Window ledge',(.275,s*.742,.738),(.983,.147,.06),suede,.027,(0,.052,0))
    pipe('Door piping',[(x,s*.676,.749-.052*(x-.275)) for x in seq(-.21,.74,24)],.0022,thread)
    box('Armrest',(.051,s*.677,.514),(.69,.086,.069),suede,.029)
    pipe('Door inlay',[(x,s*.666,z) for x,z in [(-.391,.598),(.128,.598),(.243,.665),(.536,.665)]],.007,thread)
    pipe('Door pull',[(.044,s*.642,.588),(.151,s*.632,.653),(.25,s*.651,.653)],.012,satin)
    box('Seat cushion',(-.166,s*.386,.255),(.57,.53,.147),hide,.071)
    box('Backrest',(-.452,s*.386,.603),(.181,.478,.663),suede,.087,(0,-.217,0))
    for dy in [-.197,.197]:
        box('Seat bolster',(-.391,s*.386+dy,.585),(.204,.117,.562),hide,.055,(0,-.224,0))
        pipe('Seat welt',[(-.338,s*.386+dy,.461),(-.435,s*.386+dy,.868)],.003,thread)
    box('Headrest',(-.534,s*.386,.949),(.155,.257,.216),hide,.067,(0,-.158,0))
    pipe('Pillar trim',[(.136,s*.565,1.066),(.435,s*.62,1.004),
                       (.843,s*.69,.856),(1.094,s*.746,.749)],.031,suede,14)

# Stitching along the brow and two angular satin ribbons across the passenger side.
for a,b in [(-.703,.155),(.59,.721)]:
    pipe('Stitched edge',[(.522,y,.727) for y in seq(a,b,10)],.0019,thread,7)
    for y in seq(a,b-.009,round((b-a)/.014)):
        pipe('Top stitch',[(.516,y,.718),(.516,y+.008,.718)],.00095,thread,5)
for dz,r,m in [(0,.009,trim),(.009,.0035,satin),(-.009,.0025,thread)]:
    pipe('Fascia trim',[(.501,y,z+dz) for y,z in [(.176,.577),(-.17,.577),(-.242,.638),
                         (-.488,.638),(-.547,.582),(-.71,.582)]],r,m)
lettering('C A Y O',.525,-.366,.678,.028,satin)
for y,w in [(.641,.062),(.074,.078),(-.089,.078),(-.621,.084)]:
    for x,shrink,mat in [(.499,0,trim),(.494,.006,satin),(.49,.01,black)]:
        panel('Hex vent',x,hexagon(y,.656,w-shrink,.052-shrink,.021),.047,mat)
    for j in range(-2,3):
        span = w-.015-.006*abs(j)
        box('Fin',(.484,y,.656+.014*j),(.023,2*span,.005),mesh_metal,.002,(0,.16,0))
    box('Vent tab',(.468,y,.656),(.019,.032,.011),satin,.003)
    box('Tab notch',(.456,y,.656),(.005,.024,.0035),thread,.001)
# Raked stack with a guarded ignition switch, toggles and knurled dials.
panel('Console',.289,[(-.161,.576),(.161,.576),(.116,.369),(-.116,.369)],.105,trim,.009,.32)
for s in [-1,1]:
    pipe('Console edge',[(.468,.156*s,.571),(.388,.106*s,.382),(.28,.105*s,.364)],.006,satin)
    for r,mat,x in [(.032,black,.399),(.027,satin,.394),(.022,trim,.388)]:
        panel('Dial',x,[(s*.081+r*cos(t),.448+r*sin(t)) for t in seq(0,2*pi,28)[:-1]],.052,mat)
    pipe('Dial tick',[(.386,s*.081,.457),(.386,s*.081,.469)],.002,illum)
for i in range(-3,4):
    y = i*.037
    box('Toggle well',(.446,y,.544),(.033,.033,.039),black,.005)
    box('Toggle',(.424,y,.541),(.026,.021,.017),satin,.003,(0,.32,0))
    box('Indicator',(.425,y,.561),(.006,.013,.003),thread if i==0 else illum,.001)
panel('Starter guard',.38,hexagon(0,.454,.041,.043,.012),.079,carmine,.005)
box('Guard lip',(.369,0,.491),(.04,.071,.012),ruby,.004)
lettering('START',.377,0,.452,.013,illum)

# The screen plane has its own UV coordinates and a named slot for M_Screen.
# Its border and the visor follow the same rake as the LCD.
def display_point(y,z,d=0):
    return (.452+.31*(z-.65)+d,y,z)


part('Instrument LCD',[display_point(y,z) for y,z in
     [(.554,.72),(.194,.72),(.194,.58),(.554,.58)]],[(3,2,1,0)],screen)
for d,w,h,mat in [(.004,.204,.087,black),(.012,.212,.094,trim)]:
    panel('Instrument pack',.452-.31*.65+d,hexagon(.374,.65,w,h,.024),.108,mat,.004,.31)
frame = [(.179,.654),(.199,.579),(.549,.579),(.569,.654),(.549,.721),(.199,.721),(.179,.654)]
pipe('Bezel',[display_point(y,z,-.002) for y,z in frame],.004,satin)
edge = [(.16,.588),(.163,.695),(.211,.752),(.274,.761),(.474,.761),
        (.537,.752),(.585,.695),(.588,.588)]
for m,z,r in [(suede,0,.012),(thread,-.007,.0018)]:
    pipe('Visor piping',[(.379+(h-.68)*.20-(.011 if m==thread else 0),y,h+z)
                          for y,h in edge],r,m,12)
skin('Instrument hood',[[(.379+(z-.68)*.20,y,z),(.485,y,z+.005),(.677,y,z-.027)]
                         for y,z in edge],suede,True,False,False)
pipe('Column',[(.29,.374,.627),(.49,.374,.577)],.039,trim,24)
for s in [-1,1]:
    p = .374+s*.156
    panel('Shift paddle',.344,[(p+s*y,z) for y,z in
         [(-.023,.565),(-.005,.566),(.013,.674),(.009,.722),(-.011,.72),(-.02,.631)]],.015,satin,.004)
    y = p-.001*s
    pipe('Paddle mark',[(.343,y-.008,.705),(.343,y+.008,.705)],.0018,black)
    if s < 0:
        pipe('Paddle mark',[(.343,y,.697),(.343,y,.713)],.0018,black)
box('Rearview housing',(.346,0,1.042),(.043,.243,.066),hide,.016)
box('Anti-glare mirror',(.324,0,1.042),(.005,.228,.055),lens,.002)
pipe('Rearview bracket',[(.355,0,1.04),(.31,0,1.092),(.243,0,1.123)],.012,trim)


# The roof flows forward into the windscreen, with a louvred engine
# cover between painted buttresses behind the two seats.
def canopy(x,t,d=0):
    crown = profile(x,[(deck,.919),(-1.13,1.044),(-.712,1.146),(-.264,1.166),
                       (.087,1.151),(.319,1.101),(.82,.916),(cowl,.764)])
    edge = shoulder(x)+.019
    rise = max(0,crown-edge)
    return (x,t*(.852*width(x)-.522*rise),crown-.121*rise*t*t+d)


cx = seq(deck,cowl,96)
skin('Canopy',[[canopy(x,t) for t in seq(-1,1,30)] for x in cx],glass)
skin('Roof',[[canopy(x,t,.009) for t in seq(-1,1,26)] for x in seq(-.758,.178,32)],paint)
for x in (deck,cowl):
    skin('Cowl seal',[[bonnet(x,t*.852),canopy(x,t)] for t in seq(-1,1,40)],trim,x==deck)
for s in [-1,1]:
    rows = []
    for x in cx:
        a,b,c = canopy(x,s)
        h, w = shoulder(x)+.019, s*.852*width(x)
        rows.append([(x,b,c),(x,.48*b+.52*w+s*.005,.5*(c+h)),(x,w,h)])
    skin('Buttress',rows[:25],paint,s<0)
    # Join the glass and sail on an angled seam without overlapping surfaces.
    def quarter(t):
        u = 38+58*t
        i = int(u)
        return tuple(a+(b-a)*(u-i) for a,b in zip(rows[i][2],rows[i+1][2]))
    side_glass = [[rows[i][0],quarter((i-24)/72)] for i in range(24,96)]
    skin('Side window',side_glass+[[rows[96][0],rows[96][2]]],glass,s<0)
    pipe('Roof rail',[r[0] for r in rows],.021,paint,12)
    pipe('Glass reveal',[canopy(x,s*.955,.003) for x in cx],.009,trim)
    pipe('Weatherstrip',[(x,y+s*.011,z-.018) for (x,y,z),mid,foot in rows[24:-7]],.01,trim)
    pipe('Window seal',[r[2] for r in rows[38:-7]],.013,trim)
    part('Raked sail',[rows[24][0],rows[24][1]]+[r[2] for r in rows[24:39]],
         [tuple(range(17))[::s]],paint)
    pipe('B pillar',[rows[24][0],rows[38][2]],.023,trim)
for x in [deck,-.757,.179,cowl]:
    pipe('Glass border',[canopy(x,t,.003) for t in seq(-1,1,44)],.011,trim)
for i in [-.46,.42]:
    pipe('Wiper',[canopy(1.193-.045*t,i+.352*t,.007) for t in seq(-1,1,26)],.008,trim)
    pipe('Wiper arm',[canopy(1.236,i+.27,.009),canopy(1.219,i+.12,.009),canopy(1.193,i,.008)],.007,trim)
for x in seq(-1.634,-.889,6):
    skin('Engine louvre',[[canopy(x+a,t,d) for a,d in
         [(0,.012),(0,.024),(.011,.028),(.096,.011),(.105,.006)]]
          for t in seq(-.956,.956,32)],trim,True,False,False)
for s in [-1,1]:
    for x in seq(-1.994,-1.735,4):
        skin('Deck vent',[[bonnet(x+a,s*t,d) for a,d in [(0,.006),(.027,.01),(.045,.003)]]
             for t in seq(.135,.716,32)],trim,s>0)

# Keep fascia panels, lighting and splitter on the same curved ends.
def face(end,y,z,d=0):
    x = nose if end>0 else rear
    u,_,_ = flank(x,y,z)
    return (u+end*d,y,z)


def fascia(end,name,points,m,depth=0):
    rows = [[face(end,y,z,depth) for z in (lo,hi)] for y,lo,hi in path(points,12)]
    skin(name,rows,m,points[-1][0]*end<points[0][0]*end)


def strip(end,name,points,m,r):
    pipe(name,[face(end,*pt) for pt in path(points,8)],r,m,8)


for end,x in [(-1,rear),(1,nose)]:
    w = width(x)
    for s in [-1,1]:
        rows = []
        for y,top in path(upper(x),5):
            rows.append([face(end,s*y*w*mul,z,depth*(1-y**8)) for z,mul,depth in [
                (.112,.955,-.062),(.139,.982,-.018),(.154,.988,.002),
                (.195,.988,.005),(.235,.99,-.006),(top-.079,.994,-.008),
                (top-.035,.998,.004),(top-.012,.999,.006),(top,1,0)]])
        skin('Bumper skin',rows,paint,end*s<0)
    skin('Splitter',[[face(end,y,.115+z+.016*(y/w)**6,d) for d,z in
         [(-.312,.009),(-.078,.017),(.031,.01),(.06,-.001),(.06,-.016),(.026,-.026),(-.312,-.026)]]
          for y in seq(-w-.062,w+.062,85)],trim,end>0)


def grille(end,inside):
    v,f = [],[]
    for j in range(22):
        for k in range(-29,30):
            y,z = (k+.5*(j%2))*.028,.17+.02425*j
            if not inside(abs(y),z):
                continue
            base = len(v)
            for q in range(6):
                a = (q+.5)*pi/3
                for r in [.0162,.0136]:
                    v.append(face(end,y+r*cos(a),z+r*sin(a),.019))
                u = base+2*q
                b = base+2*((q+1)%6)
                f.append((u,b,b+1,u+1) if end>0 else (u+1,b+1,b,u))
    part('Expanded mesh',v,f,mesh_metal)


grille(1,lambda y,z: (.168<z<.261 and y<.41-.69*(z-.162)) or
       (.18<z<.285+.119*y and .37+.43*(.373-z)<y<.758-.45*(z-.193)))
for s in [-1,1]:
    fascia(1,'Radiator',[(s*y,a,b) for y,a,b in
           [(0,.134,.286),(.329,.134,.289),(.454,.134,.14)]],black,.013)
    fascia(1,'Intake',[(s*y,a,b) for y,a,b in
           [(.342,.32,.337),(.452,.14,.354),(.711,.15,.408),(.81,.168,.273)]],black,.014)
    strip(1,'Intake lip',[(s*y,z,d) for y,z,d in [(.455,.141,.026),(.351,.325,.019),(.357,.334,.019),
          (.711,.407,.018),(.808,.27,.016),(.798,.165,.021)]],trim,.012)
    strip(1,'Blade',[(s*y,z,d) for y,z,d in [(.419,.149,.037),(.578,.233,.048),(.716,.391,.029)]],trim,.019)
    strip(1,'Winglet',[(s*y,z,d) for y,z,d in [(.582,.232,.049),(.73,.218,.039),(.812,.159,.021)]],trim,.014)
    strip(1,'Chin edge',[(0,.138,.033),(s*.43,.138,.032),(s*.59,.135,.027),(s*.818,.153,.026)],trim,.016)
    # Swept optical housings sit on top of the wings. Coordinates are x
    # and fractional width so the lamps follow the bonnet's changing slope.
    lights = [(1.699,.887,.911),(1.821,.756,.936),(2.116,.537,.922),(2.175,.566,.815)]
    for name,mat,inset,d in [('Lamp seal',black,0,.005),('Smoked optic',lens,.013,.009)]:
        skin(name,[[bonnet(x,s*t,d) for t in seq(a+inset*(b-a)*4,b-inset*(b-a)*4,30)]
                   for x,a,b in path(lights,18)],mat,s<0)
    for shift in [0,.154]:
        for line in [[(2.13,.593),(2.048,.717),(1.891,.775)],[(2.048,.717),(2.093,.774)]]:
            pipe('Daytime lights',[bonnet(x-shift*.55,s*(t+shift*.82),.016)
                                    for x,t in path(line,14)],.0066,led)
    for x,y in [(1.858,.851),(1.938,.814)]:
        for r,m,thick in [(.035,disc,.005),(.025,alloy,.004),(.015,lens,.007),(.008,led,.005)]:
            pipe('Projector',[bonnet(x+1.23*r*cos(a),s*(y+r*sin(a)),.018)
                              for a in seq(0,2*pi,24)],thick,m,7)
    pipe('Turn signal',[bonnet(x,s*.921,.016) for x in seq(1.859,2.052,18)],.004,amber)
    pipe('Bonnet emblem',[bonnet(x,s*y,.009) for x,y in
                          [(2.109,.049),(2.193,0),(2.11,.009)]],.006,alloy)

# High twin exhausts, cellular cooling panel and a full-width rear diffuser.
skin('Kick-up',[[face(-1,y,.877-.016*(y/.84)**4+z,d) for d,z in
      [(-.133,-.014),(-.041,.008),(.015,.031),(.035,.03),(.039,.02),(.002,-.021)]]
      for y in seq(-.846,.846,74)],paint)
for s in [-1,1]:
    part('Spoiler end',[face(-1,s*.846,.861+z,d) for d,z in
         [(-.133,-.014),(-.041,.008),(.015,.031),(.035,.03),(.039,.02),(.002,-.021)]],
         [tuple(range(6))[::-s]],paint)
fascia(-1,'Rear panel',[(-.855,.642,.76),(-.755,.606,.81),(0,.617,.795),
                         (.755,.606,.81),(.855,.642,.76)],trim,.012)
fascia(-1,'Radiator outlet',[(-.849,.451,.477),(-.735,.346,.593),(.735,.346,.593),
                              (.849,.451,.477)],black,.014)
grille(-1,lambda y,z: .368<z<.569 and y<.803-abs(.46-z))
fascia(-1,'Rear valance',[(-.866,.132,.218),(-.674,.121,.287),(-.39,.114,.323),
                          (.39,.114,.323),(.674,.121,.287),(.866,.132,.218)],trim,.018)
for y in seq(-.596,.596,7):
    box('Diffuser vane',face(-1,y,.183,-.058),(.27,.022,.189),black,.006,(0,.344,0))
strip(-1,'High stop light',[(-.289,.854,.011),(.289,.854,.011)],red,.006)
for s in [-1,1]:
    fascia(-1,'Tail lens',[(s*y,a,b) for y,a,b in
           [(.307,.68,.744),(.378,.653,.756),(.787,.667,.774),(.842,.721,.748)]],ruby,.023)
    for shift in [0,.219]:
        for line in [[(.33,.704),(.459,.71),(.544,.74)],[(.459,.71),(.537,.677)]]:
            strip(-1,'Tail light',[(s*(y+shift),z+shift*.042,.033) for y,z in line],red,.008)
    strip(-1,'Reverse lamp',[(s*.498,.632,.019),(s*.702,.637,.019)],alloy,.006)
    strip(-1,'Reflector',[(s*.614,.321,.016),(s*.761,.308,.016)],ruby,.012)
    strip(-1,'Outlet rim',[(s*.701,.35,.023),(s*.841,.449,.023),(s*.835,.487,.022),(s*.742,.595,.021)],trim,.012)
    for mat,section in [(trim,[(.122,.018),(.111,.051),(.101,.084)]),
                        (alloy,[(.101,.083),(.099,.091),(.091,.092),(.088,.088)]),
                        (black,[(.088,.088),(.083,.027),(.001,.026)])]:
        skin('Tailpipe',[[face(-1,.554*s+1.11*r*cos(t),.453+r*sin(t),d)
              for t in seq(0,2*pi,48)[:-1]] for r,d in section],mat,False,True)
box('Plate pocket',(-2.267,0,.463),(.043,.402,.196),trim,.021)
box('Plate',(-2.292,0,.46),(.011,.33,.157),plate,.005)
for y in [-.109,.109]:
    box('Plate screw',(-2.299,y,.51),(.007,.012,.012),alloy,.003)
    box('Plate lamp',(-2.29,y,.552),(.017,.061,.006),led,.003)
badge('C A Y O',-2.256,.708,.082,alloy)
badge('G T   1 0',-2.3,.457,.081,trim)
badge('F L O R I D A',-2.3,.515,.024,trim)
badge('SUNSHINE STATE',-2.3,.406,.017,trim)

body = list(scene.objects)

# Independent wheel mesh. Local X is the shaft axis, local Z is twelve o'clock.
def ring(t,r=.174):
    return (0,r*cos(t),max(-.139,r*sin(t)))


pipe('Leather rim',[ring(t) for t in seq(0,2*pi,144)],.0185,hide,20)
for s in [-1,1]:
    arc = seq(-.65,.68,42)
    skin('Suede thumb grip',[[(-.002+.021*cos(a),s*(.174+.021*sin(a))*cos(t),
          (.174+.021*sin(a))*sin(t)) for a in seq(0,2*pi,20)[:-1]] for t in arc],suede,s<0,True)
    for t in [-.65,.68]:
        pipe('Grip ferrule',[(.021*cos(a),s*(.174+.021*sin(a))*cos(t),
                              (.174+.021*sin(a))*sin(t)) for a in seq(0,2*pi,24)],.002,satin,7)
    panel('Cross spoke',-.01,[(s*y,z) for y,z in [(.032,.022),(.154,.019),(.173,-.005),
          (.14,-.039),(.057,-.046),(.03,-.028)]],.036,trim,.007)
    panel('Switch surround',-.017,[(s*y,z) for y,z in [(.061,.018),(.141,.014),(.155,-.006),
          (.137,-.036),(.077,-.04)]],.012,satin,.003)
    panel('Switch bank',-.02,[(s*y,z) for y,z in [(.067,.015),(.137,.01),(.15,-.006),
          (.133,-.032),(.079,-.036)]],.009,black,.002)
    for j in [-1,1]:
        y = s*(.108+j*.021)
        box('Wheel button',(-.025,y,-.01),(.011,.027,.031),suede,.004)
        for k in [-1,1]:
            pipe('Button glyph',[(-.031,y+k*.005,-.012),(-.031,y,-.006)],.0012,illum,6)
    box('Roller',(-.029,s*.108,-.011),(.014,.01,.022),satin,.003)
    for j in range(-2,3):
        box('Knurl',(-.036,s*.108,-.011+.004*j),(.0015,.009,.0014),trim,0)
    pipe('Lower spoke',[(0,s*.059,-.039),(0,s*.036,-.098),(0,s*.022,-.14)],.012,trim,12)
    pipe('Chamfer',[(-.012,s*.06,-.039),(-.012,s*.034,-.098),(-.012,s*.021,-.14)],.004,satin)
    for j in range(39):
        t = .017+j*.039
        pipe('Rim stitch',[(-.015,s*.162*cos(a),.162*sin(a)) for a in [t,t+.022]],.0011,thread,5)
for x,w,h,m in [(0,.082,.062,trim),(-.022,.078,.057,satin),(-.031,.074,.054,hide)]:
    panel('Airbag',x,hexagon(0,-.006,w,h,.026),.045,m,.007)
for x,w,h,m in [(-.036,.026,.028,bronze),(-.038,.023,.025,black)]:
    panel('Crest',x,[(0,-h),(-w,-.001),(-w,.015),(0,h*.74),(w,.015),(w,-.001)],.006,m,.001)
for s in [-1,1]:
    pipe('Monogram',[(-.04,s*.014,.009),(-.04,0,-.012),(-.04,s*.004,.009)],.0017,bronze)
panel('Drive selector',-.024,hexagon(0,-.083,.025,.018,.01),.03,carmine,.004)
lettering('GT',-.025,0,-.084,.014,illum)
pipe('Centre mark',[ring(t) for t in seq(pi/2-.032,pi/2+.032,8)],.0193,thread,18)
steering = [o for o in scene.objects if o not in body]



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
lathe('Polished lip',[(.264,.139),(.269,.139),(.268,.144),(.264,.144)],alloy)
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
        for r,y,spread,w in [(.057,.106,.035,.027),(.097,.118,.067,.026),
                             (.151,.142,.095,.022),(.209,.149,.241,.018),(.266,.134,.33,.024)]:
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
wheel = [o for o in scene.objects if o not in body and o not in steering]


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
            if mesh.materials[poly.material_index] == screen:
                uv.data[li].uv = ((.554-co.y)/.36,(co.z-.58)/.14)
            else:
                uv.data[li].uv = (16*co[u],16*co[v]) if name == 'SM_CayoSteering' else (co[u],co[v])
    bpy.ops.export_scene.gltf(filepath=str(out/(name+'.glb')),use_selection=True,
                              export_format='GLB',export_tangents=True,export_cameras=False,export_lights=False)
    bpy.ops.object.delete()


export(body,'SM_Cayo')
export(steering,'SM_CayoSteering')
column = bpy.data.objects.new('Steering column',None)
scene.collection.objects.link(column)
column.location = (.285,.374,.627)
column.rotation_euler.y = 14*pi/180
for obj in steering:
    obj.parent = column
export(wheel,'SM_CayoWheel')
for x in axles:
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
