"""Casa Casuarina, 1116 Ocean Drive. Architectural dimensions from the local
SKLARarchitecture survey and the photo study in Saved/Landmarks/casa_casuarina.
Export the approved Blender file with casa_casuarina_export.py before building.
"""
import json
import math
from pathlib import Path

import numpy as np

from kit import Mesh

W = 65.2 * .3048          # survey span; estimated interpretation
D = 105.1 * .3048
LOT_WIDTH = 150 * .3048
LOT_DEPTH = 130 * .3048
FRONT_SETBACK = (22 + 8/12) * .3048
MAIN_HEIGHT = 35 * .3048
SOUTH_HEIGHT = 20 * .3048
TOWER_RADIUS = 8.63 * .3048
# OSM supplies the survey frame heading and southeast anchor. Preserve the
# approved facade width instead of stretching it to the Bing-traced 20.32 m.
SOUTH=(-1319.14,-2120.34)
NORTH_OSM=(-1314.70,-2140.17)
factor=W/math.dist(SOUTH,NORTH_OSM)
SITE={'front_south': SOUTH,
      'front_north': [a+factor*(b-a) for a,b in zip(SOUTH,NORTH_OSM)],
      'back_hint': [-1351.80,-2124.22]}
LOT=[-24.0,-9.6,W+1.05,D+.8]
FOOTPRINTS=[[0,-.6,W,D],[-22.6,D-10,0,D],[-.7,-9.28,W+.5,0]]
FOOTPRINT=FOOTPRINTS[0]
NEON_BRIGHTNESS=1.0
DATA=Path(__file__).resolve().parents[2]/'Saved/Landmarks/casa_casuarina'


def lights():
    rows=[]
    def rect(x,z,rise,lm,rgb,width,reach=8,y=-.85):
        rows.append(dict(kind='rect',at=[x,y,z],aim=[0,1,rise],width=width,
                         height=.16,colour=rgb,lumens=lm,reach=reach))
    for x in (1.4,5.4,13.7,18.0):
        rect(x,3.05,1.8,330,[255,92,177],2.6)
    for x in (2.0,6.0,13.5,17.6):
        rect(x,7.3,1.5,155,[255,104,184],2,5)
    for x in (8.01,11.71):
        rect(x,1.45,2.6,100,[255,220,159],.32,6)
    for x,y in ((2.4,-3.4),(5.2,-3.65),(9.75,-4.1),(13.9,-3.5),(17.5,-3.45)):
        rows.append(dict(kind='point',at=[x,y,2.75],colour=[255,220,164],lumens=65,reach=3.5))
    for x in (6.8,13.0):
        rows.append(dict(kind='point',at=[x,-8.25,1.85],colour=[255,178,86],lumens=45,reach=2.8))
    return rows


def build():
    mesh=Mesh()
    mesh.parts={}
    with np.load(DATA/'casa_casuarina_geo.npz') as data:
        for key in json.loads((DATA/'unreal_materials.json').read_text())['slots']:
            p,n,u=(data[key+s] for s in ('_P','_N','_U'))
            mesh.parts[key]=(p,n,u,np.ones((len(p),4),dtype=np.float32))
    mesh.lights=lights()
    return mesh
