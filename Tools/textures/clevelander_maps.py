"""Original image-based PBR detail maps; uses no downloaded photographs.

Run with Tools/roads/.venv/bin/python -I Tools/textures/clevelander_maps.py.
The large-scale stucco/concrete/terrazzo grain comes from the existing CC0
Poly Haven scans; these maps add material detail and facade-specific wear.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'Tools/landmarks/models/clevelander_tex'
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'Tools/landmarks'))
import clevelander as C
rng = np.random.default_rng(1020)

def save(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype('uint8')).save(OUT / name)

def normal(name, height, strength=1.0):
    dy, dx = np.gradient(height.astype(float))
    v = np.stack([-dx * strength, -dy * strength, np.ones_like(dx)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    save(name, (v * .5 + .5) * 255)

n = 1024
y, x = np.mgrid[:n, :n]
fine = rng.normal(0, 1, (n,n))
weave = np.sin(x * np.pi/2) * .55 + np.sin(y * np.pi/2) * .55
fabric = 205 + fine*4 + weave*9
save('fabric_color.png', np.repeat(fabric[:,:,None],3,-1))
save('fabric_roughness.png', 200 + weave*8 + fine*2)
normal('fabric_normal.png', weave + fine*.12, .14)
save('metal_roughness.png', 95 + fine*5 + 8*np.sin(y*.08))
save('glass_roughness.png', 20 + fine*1.4 + 3*np.sin(x*.013)*np.cos(y*.021))

bark = 103 + 12*np.sin(x*.033) + 5*np.sin(x*.27) + fine*4
scars = np.exp(-((y % 83 - 10)/3.5)**2)*34
bark -= scars
save('palm_bark_color.png', np.stack([bark*1.02,bark*.89,bark*.72],-1))
save('palm_bark_roughness.png', 205 + fine*3)
normal('palm_bark_normal.png', bark, .07)
veins = np.cos(x*.55)*3 + np.exp(-((x-n/2)/12)**2)*10
leaf = 1 + .08*np.sin(y*.004) + .07*np.sin(x*.017) + fine*.008
save('palm_leaf_color.png', np.stack([leaf*49+veins,leaf*95+veins,leaf*26+veins],-1))
save('palm_leaf_roughness.png', 145 + fine*4)
normal('palm_leaf_normal.png', veins + fine*.15, .2)
wave = np.sin(x*.029 + np.sin(y*.021)*2) + .5*np.sin(y*.081+x*.043)
normal('water_normal.png', wave, .33)

def weather(name, width, windows, side=False):
    h=1400; w=2200 if side else 1000
    a = Image.new('L',(w,h),255); d=ImageDraw.Draw(a)
    def point(u,z): return (int(u/width*w), int((1-z/19)*h))
    for k,(u0,u1) in enumerate(windows):
        for z0,z1 in C.WINDOW_ROWS:
            for j in range(18):
                u=rng.uniform(u0,u1); length=rng.uniform(.08,.58)
                px,pz=point(u,z0)
                d.line((px,pz,px+int(rng.normal(0,1)),point(u,z0-length)[1]),
                       fill=int(rng.uniform(222,250)),width=int(rng.integers(1,4)))
            p0=point(u0-.03,z1+.17);p1=point(u1+.03,z1+.04)
            d.rectangle((p0[0],p0[1],p1[0],p1[1]),fill=246)
    for j in range(360):
        u=rng.uniform(0,width); z=rng.uniform(.02,.42)
        px,pz=point(u,z);d.ellipse((px-3,pz-6,px+3,pz+6),fill=int(rng.uniform(212,249)))
    a=a.filter(ImageFilter.GaussianBlur(1.3))
    a.save(OUT/name)
weather('wear_front.png',C.W,C.FRONT_BAYS)
weather('wear_side.png',C.D,C.SIDE_BAYS,True)
print('Wrote',len(list(OUT.glob('*.png'))),'original material maps to',OUT)
