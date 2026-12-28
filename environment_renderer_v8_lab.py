#!/usr/bin/env python3
"""FCE V8 geometry lab: a bounded, original CPU 3D environment prototype.

This is an isolated experiment, not a replacement for V3/V5/V7. It builds
triangle meshes for a riverbank, stone paving, a temple mass, and a
space-colonization tree; projects and depth-sorts triangles; and shades them
with a compact diffuse/specular model. Pillow + NumPy only. No photos/network.
"""
from __future__ import annotations
import argparse, math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

@dataclass
class Camera:
    pos: np.ndarray
    target: np.ndarray
    focal: float
    width: int
    height: int

class Mesh:
    def __init__(self):
        self.v=[]; self.f=[]; self.material=[]
    def triangle(self,a,b,c,color,rough=.8):
        i=len(self.v); self.v.extend([a,b,c]); self.f.append((i,i+1,i+2))
        self.material.append((np.array(color,dtype=np.float32),float(rough)))
    def quad(self,a,b,c,d,color,rough=.8):
        self.triangle(a,b,c,color,rough); self.triangle(a,c,d,color,rough)

def unit(v):
    n=float(np.linalg.norm(v))
    return v/n if n>1e-8 else np.array([0.,0.,1.])

def camera_basis(cam):
    forward=unit(cam.target-cam.pos)
    right=unit(np.cross(forward,np.array([0.,0.,1.])))
    up=unit(np.cross(right,forward))
    return right,up,forward

def project(points,cam,basis):
    right,up,forward=basis
    rel=points-cam.pos
    z=rel@forward
    safe=np.maximum(z,.05)
    x=cam.width*.5+(rel@right)*cam.focal/safe
    y=cam.height*.53-(rel@up)*cam.focal/safe
    return np.stack([x,y,z],axis=1)

def tube(mesh,a,b,r0,r1,color,sides=6):
    axis=unit(b-a); helper=np.array([0.,0.,1.])
    if abs(float(axis@helper))>.92: helper=np.array([0.,1.,0.])
    u=unit(np.cross(axis,helper)); v=unit(np.cross(axis,u))
    ring0=[]; ring1=[]
    for k in range(sides):
        ang=2*math.pi*k/sides
        off=math.cos(ang)*u+math.sin(ang)*v
        ring0.append(a+off*r0); ring1.append(b+off*r1)
    for k in range(sides):
        j=(k+1)%sides
        mesh.quad(ring0[k],ring0[j],ring1[j],ring1[k],color,.88)

def ellipsoid(mesh,center,scale,color,steps=5):
    # UV sphere, deliberately low-poly geometry with per-face lighting.
    rings=steps; seg=steps*2
    verts=[]
    for i in range(rings+1):
        phi=math.pi*i/rings
        row=[]
        for j in range(seg):
            th=2*math.pi*j/seg
            row.append(center+np.array([math.sin(phi)*math.cos(th)*scale[0],
                math.sin(phi)*math.sin(th)*scale[1],math.cos(phi)*scale[2]]))
        verts.append(row)
    for i in range(rings):
        for j in range(seg):
            k=(j+1)%seg
            mesh.quad(verts[i][j],verts[i][k],verts[i+1][k],verts[i+1][j],color,.72)

def box(mesh,x0,x1,y0,y1,z0,z1,color):
    p=[np.array([x,y,z],float) for x,y,z in [
        (x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
        (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]]
    faces=[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7),(3,2,1,0)]
    for a,b,c,d in faces: mesh.quad(p[a],p[b],p[c],p[d],color,.86)

def space_colonization_tree(mesh,seed=31):
    rng=np.random.default_rng(seed)
    # Attraction points occupy an irregular crown volume; growth follows them.
    points=[]
    for _ in range(360):
        x,y,z=rng.normal(0,.95),rng.normal(0,.75),rng.uniform(2.0,5.4)
        if (x/1.8)**2+(y/1.25)**2+((z-3.7)/2.0)**2 < 1:
            points.append(np.array([x,y,z]))
    nodes=[np.array([0.,0.,.12])]
    parents=[-1]; radii=[.19]; active=list(range(len(points)))
    step=.31
    for _ in range(22):
        sums=[np.zeros(3) for _ in nodes]; counts=[0]*len(nodes); survivors=[]
        for pi in active:
            p=points[pi]
            ds=[float(np.linalg.norm(p-n)) for n in nodes]
            ni=int(np.argmin(ds)); d=ds[ni]
            if d<.22: continue
            if d>1.18: survivors.append(pi); continue
            sums[ni]+=unit(p-nodes[ni]); counts[ni]+=1; survivors.append(pi)
        new=[]
        for ni,count in enumerate(counts):
            if count:
                direction=unit(sums[ni]/count+np.array([0.,0.,.38]))
                child=nodes[ni]+direction*step
                child[2]=max(child[2],nodes[ni][2]+.08)
                nodes.append(child); parents.append(ni)
                radii.append(max(.018,radii[ni]*.79)); new.append(len(nodes)-1)
        active=survivors
        if not new or len(nodes)>420: break
    bark=(83,58,39)
    for i,p in enumerate(nodes):
        par=parents[i]
        if par>=0: tube(mesh,nodes[par],p,radii[par],radii[i],bark,5)
    # Leaf clusters attach only near branch tips; varied ellipsoids create volume.
    child_count=[0]*len(nodes)
    for p in parents:
        if p>=0: child_count[p]+=1
    for i,p in enumerate(nodes):
        if child_count[i]==0 and p[2]>1.6:
            for _ in range(3):
                c=p+rng.normal(0,.17,3)
                c[2]+=rng.uniform(-.04,.20)
                col=rng.choice([(42,77,43),(58,91,49),(91,112,57),(125,119,67)])
                ellipsoid(mesh,c,(.19,.13,.14),col,4)

def make_scene(seed=23):
    rng=np.random.default_rng(seed); m=Mesh()
    # Water plane with long-wavelength geometry waves.
    nx,ny=34,28
    grid=[]
    for j in range(ny+1):
        row=[]
        y=1.0+j*.48
        for i in range(nx+1):
            x=-8+i*.48
            z=.035*math.sin(x*1.7+y*.8)+.018*math.sin(x*3.1-y*1.6)
            row.append(np.array([x,y,z]))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            a,b=grid[j][i],grid[j][i+1]; c,d=grid[j+1][i+1],grid[j+1][i]
            col=(64,91,91) if rng.random()<.5 else (71,96,93)
            m.quad(a,b,c,d,col,.22)
    # Stone landing: individually modelled blocks, slight height and colour variation.
    for row in range(7):
        y=-2.4+row*.48
        for col in range(13):
            x=-4.8+col*.78+(row%2)*.18
            z=rng.uniform(-.025,.025); c=int(rng.integers(-9,10))
            box(m,x,x+.73,y,y+.43,z,z+.13,(126+c,91+c//2,66+c//3))
    # Temple mass and a stepped roof/spire silhouette.
    box(m,-1.25,1.25,5.4,7.2,0,1.75,(119,91,68))
    box(m,-1.48,1.48,5.25,7.35,1.65,1.82,(145,111,80))
    for cx,wid,ht in [(-.85,.40,2.7),(0,.48,3.2),(.85,.36,2.45)]:
        # tapered square spire as four triangular faces
        base=[np.array([cx-wid,6.0,1.8]),np.array([cx+wid,6.0,1.8]),
              np.array([cx+wid,6.8,1.8]),np.array([cx-wid,6.8,1.8])]
        tip=np.array([cx,6.4,ht])
        for k in range(4): m.triangle(base[k],base[(k+1)%4],tip,(135,103,76))
    # Procedural trees frame the scene, built from branching geometry.
    space_colonization_tree(m,seed)
    # second tree mirrored to right
    left_count=len(m.v)
    # copy geometry by mirroring the tree portion only
    # Add a second, smaller tree with a deterministic mirrored transform.
    temp=Mesh(); space_colonization_tree(temp,seed+4)
    for tri,mat in zip(temp.f,temp.material):
        pts=[temp.v[k].copy() for k in tri]
        for p in pts: p[0]=6.2-p[0]; p[1]-=.8; p[2]*=.88
        m.triangle(*pts,tuple(mat[0]),mat[1])
    return m

def sky_background(w,h):
    y=np.linspace(0,1,h)[:,None]
    stops=np.array([[35,53,70],[92,105,112],[188,147,117],[247,190,137]],float)
    pos=np.array([0,.42,.73,1.])
    out=np.empty((h,w,3),np.float32)
    for c in range(3): out[:,:,c]=np.interp(y[:,0],pos,stops[:,c])[:,None]
    xx=np.linspace(0,1,w)[None,:]
    glow=np.exp(-(((xx-.69)/.22)**2+((y-.70)/.24)**2)*2.5)
    out+=glow[:,:,None]*np.array([35,24,12])[None,None,:]
    return Image.fromarray(np.uint8(np.clip(out,0,255)),"RGB")

def render(width=640,height=360,seed=23):
    cam=Camera(np.array([0.,-11.,5.2]),np.array([0.,5.0,1.3]),width*.92,width,height)
    basis=camera_basis(cam); mesh=make_scene(seed)
    projected=project(np.asarray(mesh.v),cam,basis)
    light=unit(np.array([-.55,-.45,.70])); view=unit(cam.pos-np.array([0.,3.,0.]))
    items=[]
    for fi,face in enumerate(mesh.f):
        pts=np.asarray([mesh.v[k] for k in face])
        pp=projected[list(face)]
        if np.any(pp[:,2]<.1): continue
        n=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
        if n[2]<-.25: n=-n
        base,rough=mesh.material[fi]
        diffuse=max(.10,float(n@light))
        half=unit(light+view)
        spec=max(0.,float(n@half))**(8+72*(1-rough))
        depth=float(np.mean(pp[:,2]))
        # atmospheric perspective: distant surfaces lose contrast and warm slightly
        haze=np.clip((depth-8)/20,0,.48)
        col=base*(.27+.73*diffuse)+np.array([255,190,139])*spec*18
        col=col*(1-haze)+np.array([185,153,130])*haze
        items.append((depth,pp[:,:2],tuple(np.uint8(np.clip(col,0,255)))))
    im=sky_background(width,height); draw=ImageDraw.Draw(im)
    # Painter's order is adequate for this deliberately small opaque test scene.
    for depth,xy,col in sorted(items,key=lambda q:q[0],reverse=True):
        poly=[(int(x),int(y)) for x,y in xy]
        draw.polygon(poly,fill=col)
    # Soft sun disc and physically motivated broken reflection path in water screen region.
    sun=Image.new("RGBA",(width,height),(0,0,0,0)); sd=ImageDraw.Draw(sun)
    sx,sy=int(width*.69),int(height*.48)
    sd.ellipse((sx-9,sy-9,sx+9,sy+9),fill=(255,229,190,225))
    sd.ellipse((sx-34,sy-34,sx+34,sy+34),fill=(255,194,140,35))
    im=Image.alpha_composite(im.convert("RGBA"),sun.filter(ImageFilter.GaussianBlur(8))).convert("RGB")
    arr=np.asarray(im,np.float32).copy()
    yy,xx=np.mgrid[0:height,0:width].astype(np.float32)
    # Reflection is narrow at horizon and broadens toward viewer; broken by waves.
    watermask=np.clip((yy-height*.48)/(height*.52),0,1)
    phase=yy*.48+np.sin(xx*.055+yy*.02)*2.2
    streak=np.clip((np.sin(phase*2.1)-.32)*1.9,0,1)
    path=np.exp(-((xx-width*.69)/(2+watermask*31))**2)
    glint=path*streak*watermask
    arr+=glint[:,:,None]*np.array([68,43,21])[None,None,:]
    im=Image.fromarray(np.uint8(np.clip(arr,0,255)),"RGB")
    return im

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",default="exports/environment-vrindavan-v8-lab.png")
    p.add_argument("--width",type=int,default=640); p.add_argument("--height",type=int,default=360)
    p.add_argument("--seed",type=int,default=23); p.add_argument("--force",action="store_true")
    a=p.parse_args()
    if not (320<=a.width<=1280 and 180<=a.height<=720): p.error("lab resolution must be 320x180 through 1280x720")
    out=Path(a.output).expanduser()
    if out.exists() and not a.force: raise SystemExit(f"Refusing to overwrite: {out}")
    out.parent.mkdir(parents=True,exist_ok=True)
    im=render(a.width,a.height,a.seed); im.save(out,"PNG",optimize=True)
    print(f"FCE_V8_LAB_OK path={out.resolve()} size={a.width}x{a.height} bytes={out.stat().st_size} triangles=mesh")

if __name__=="__main__": main()
