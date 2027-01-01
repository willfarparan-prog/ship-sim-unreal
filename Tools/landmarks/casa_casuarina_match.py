"""Fit a pinhole review camera to hand-picked points in the 2025 article photo.

The points and model dimensions are approximate. A residual is a framing check,
not evidence that the reconstruction or the source camera is survey accurate.
Uses only NumPy from Tools/roads/.venv; no SciPy or downloads.
"""
import json
import math
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'Saved/Landmarks/casa_casuarina'
WIDTH,HEIGHT=1333,1000
W=65.2*.3048
POINTS=[
    ('south high cornice', (0,0,10.65),(132,147)),
    ('high cornice north end', (8.48,0,10.65),(584,152)),
    ('north low cornice', (W,0,9.9),(1114,202)),
    ('south first floor sill band', (0,-.15,4.65),(106,443)),
    ('long balcony south corner', (.55,-.66,7.38),(146,300)),
    ('long balcony north corner', (7.56,-.66,7.38),(529,310)),
    ('portal cornice south corner', (9.86-2.38,-.57,7.1),(530,324)),
    ('portal cornice north corner', (9.86+2.38,-.57,7.1),(770,331)),
]
XYZ=np.array([p[1] for p in POINTS]);PIX=np.array([p[2] for p in POINTS])

def project(p):
    eye=p[:3];yaw,pitch,roll=p[3:6];f=math.exp(p[6])
    fw=np.array([math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch)])
    right=np.array([math.cos(yaw),-math.sin(yaw),0.]);up=np.cross(right,fw)
    r=right*math.cos(roll)+up*math.sin(roll);u=up*math.cos(roll)-right*math.sin(roll)
    d=XYZ-eye;depth=d@fw
    return np.column_stack([WIDTH/2+f*(d@r)/depth,HEIGHT/2-f*(d@u)/depth])

def solve():
    p=np.array([2.,-26.,1.65,.28,.15,0.,math.log(1200)])
    free=[0,1,3,4,5,6]  # Hold a plausible pedestrian camera height, not a below-ground fit.
    damping=.01
    for iteration in range(350):
        r=(project(p)-PIX).ravel();J=[]
        for k in free:
            dp=np.zeros(7);dp[k]=1e-5
            J.append(((project(p+dp)-project(p-dp))/(2e-5)).ravel())
        J=np.array(J).T
        delta=np.linalg.solve(J.T@J+damping*np.diag(np.maximum(np.diag(J.T@J),1)),J.T@r)
        candidate=p.copy();candidate[free]-=delta
        if candidate[1]>-5 or abs(candidate[4])>.65:
            damping*=3;continue
        if np.sum((project(candidate)-PIX)**2)<np.sum(r*r):
            p=candidate;damping=max(1e-8,damping*.4)
        else:damping=min(1e10,damping*3)
    yaw,pitch,roll=p[3:6]
    fw=[math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch)]
    residual=np.linalg.norm(project(p)-PIX,axis=1)
    data={'reference':'references/published_2025_12_03.jpg','reference_size':[WIDTH,HEIGHT],
          'eye':p[:3].tolist(),'target':(p[:3]+np.array(fw)*30).tolist(),
          'lens_mm':math.exp(p[6])*36/WIDTH,'roll_radians':roll,
          'mean_residual_px':float(residual.mean()),'max_residual_px':float(residual.max()),
          'method':'Approximate hand-picked feature framing fit; not a calibrated survey or exact lens solve',
          'points':[{'label':label,'model_xyz':list(xyz),'reference_xy':list(px),'projected_xy':q.tolist(),'residual_px':float(e)} for (label,xyz,px),q,e in zip(POINTS,project(p),residual)]}
    (OUT/'camera_match.json').write_text(json.dumps(data,indent=2))
    print(json.dumps({k:v for k,v in data.items() if k!='points'},indent=2))

if __name__=='__main__':solve()
