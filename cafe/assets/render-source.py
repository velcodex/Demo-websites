import bpy, bmesh, math, random, sys, os
import numpy as np
from mathutils import Vector, Matrix, noise as mnoise

args = sys.argv[1:]
FLAV = args[0]; SAMPLES = int(args[1]); W = int(args[2]); OUT = args[3]
random.seed({"espresso":1,"matcha":7,"strawberry":11,"blueberry":23}.get(FLAV,3))
rng = np.random.default_rng(len(FLAV)*13+ord(FLAV[0]))

def lin(c):
    c=c.lstrip('#'); v=[int(c[i:i+2],16)/255 for i in (0,2,4)]
    return tuple((x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4) for x in v)+(1,)
def srgb(c): c=c.lstrip('#'); return np.array([int(c[i:i+2],16)/255 for i in (0,2,4)],np.float32)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def obj(name, verts, faces, mat=None, smooth=True):
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth=True
    o=bpy.data.objects.new(name,me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o

def principled(name, color, rough=0.4, emit=0.0, sss=0.0, spec=0.5, coat=0.0, bump=None, bscale=30):
    m=bpy.data.materials.new(name); m.use_nodes=True
    nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=lin(color)
    b.inputs['Roughness'].default_value=rough
    b.inputs['Specular IOR Level'].default_value=spec
    b.inputs['Coat Weight'].default_value=coat
    if emit:
        b.inputs['Emission Color'].default_value=lin(color); b.inputs['Emission Strength'].default_value=emit
    if sss:
        b.inputs['Subsurface Weight'].default_value=1; b.inputs['Subsurface Scale'].default_value=sss
    if bump:
        tc=nt.nodes.new('ShaderNodeTexCoord'); n=nt.nodes.new('ShaderNodeTexNoise'); bp=nt.nodes.new('ShaderNodeBump')
        n.inputs['Scale'].default_value=bscale; n.inputs['Detail'].default_value=4
        nt.links.new(tc.outputs['Object'],n.inputs['Vector'])
        bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=0.05
        nt.links.new(n.outputs['Fac'],bp.inputs['Height']); nt.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m

# ---------------- liquid texture ----------------
TW,TH=1536,1280
def vnoise(x,y,z,seed=0):
    g=np.random.default_rng(seed).random((64,64,64)).astype(np.float32)
    xi,yi,zi=[np.floor(a).astype(np.int32) for a in (x,y,z)]
    xf,yf,zf=[(a-np.floor(a)).astype(np.float32) for a in (x,y,z)]
    xf,yf,zf=[f*f*(3-2*f) for f in (xf,yf,zf)]
    r=0
    for dx in (0,1):
        for dy in (0,1):
            for dz in (0,1):
                r=r+g[(xi+dx)&63,(yi+dy)&63,(zi+dz)&63]*(xf if dx else 1-xf)*(yf if dy else 1-yf)*(zf if dz else 1-zf)
    return r
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def mix(a,b,t): return a+(b-a)*t[...,None]

def liquid_textures():
    th=(np.arange(TW)/TW*2*math.pi).astype(np.float32)
    v=(np.arange(TH)/(TH-1)).astype(np.float32)   # 0 bottom
    T,V=np.meshgrid(th,v); cx,cy=np.cos(T),np.sin(T)
    def fbm(f,fz,seed,oct=4):
        s=0;a=0.5;tot=0
        for o in range(oct):
            k=2**o
            s=s+a*vnoise(cx*f*k+9,cy*f*k+9,V*fz*k+3,seed+o); tot+=a; a*=0.55
        return s/tot
    warp=(fbm(2.2,2.5,1)-0.5); warp2=(fbm(5,6,5)-0.5)
    wx=warp*0.34+warp2*0.12
    streak=fbm(7,1.6,9)
    streak2=fbm(12,2.4,17)
    pal={
     "espresso":  dict(bot="#f1e6d4",mid="#b4651f",top="#3b1a09",deep="#230e05",a=0.48,b=0.80,drip="#a65a1b",ice="#a7672f"),
     "matcha":    dict(bot="#f2eedc",mid="#92ab3c",top="#46651a",deep="#324b10",a=0.47,b=0.79,drip="#819e2f",ice="#a7be62"),
     "strawberry":dict(bot="#b81f3b",mid="#f7d3d2",top="#e9798d",deep="#cf4f68",a=0.30,b=0.82,drip="#c5304a",ice="#f4aab3"),
     "blueberry": dict(bot="#2e1047",mid="#c3a9da",top="#76509e",deep="#4f2d78",a=0.33,b=0.80,drip="#4c2370",ice="#b697d0"),
    }[FLAV]
    bot,mid,top,deep,drip,ice=[srgb(pal[k]) for k in ("bot","mid","top","deep","drip","ice")]
    h=V+wx*0.55
    col=np.broadcast_to(bot,V.shape+(3,)).copy()
    a,b=pal["a"],pal["b"]
    col=mix(col,mid,smooth(a-0.09,a+0.09,h))
    col=mix(col,top,smooth(b-0.16,b+0.04,h))
    col=mix(col,deep,smooth(0.92,1.02,h))
    if FLAV in("espresso","matcha"):
        # ribbons sinking into the milk
        reach=a-0.40*smooth(0.45,0.8,streak)
        d=smooth(0.48,0.62,fbm(9,1.7,31)+warp2*0.45)*smooth(reach-0.03,reach+0.12,V+warp*0.1)*(1-smooth(a+0.02,a+0.2,h))
        col=mix(col,drip,d*0.92)
        d2=smooth(0.54,0.68,streak2+warp*0.5)*smooth(0.08,0.4,V)*(1-smooth(a,a+0.1,h))
        col=mix(col,drip,d2*0.65)
        col=mix(col,bot,smooth(0.55,0.75,fbm(6,3,41))*smooth(a-0.05,a+0.1,h)*(1-smooth(a+0.15,b,h))*0.55)
    else:
        # syrup climbing the wall
        reach=a+0.34*smooth(0.45,0.8,streak)
        d=smooth(0.50,0.66,fbm(8,1.5,31)+warp2*0.3)*(1-smooth(reach-0.14,reach+0.03,V+warp*0.1))
        col=mix(col,drip,d*0.9)
        d2=smooth(0.6,0.72,streak2+warp*0.3)*smooth(0.55,0.75,V)
        col=mix(col,drip,d2*0.55)
    height=np.zeros_like(V)
    R=0.86
    def local(tc,vc,ang):
        dx=(np.angle(np.exp(1j*(T-tc)))*R).astype(np.float32); dz=(V-vc)*2.5
        c,s=math.cos(ang),math.sin(ang)
        return dx*c+dz*s+warp2*0.13+warp*0.04, -dx*s+dz*c+warp*0.09-warp2*0.08
    # ice cubes pressed against the wall
    ic=[]
    for i in range(48):
        tc=rng.uniform(0,2*math.pi); vc=rng.uniform(0.54,0.97)
        if i<9: tc=1.5*math.pi+(i-4)*0.27+rng.uniform(-.1,.1); vc=[.9,.72,.83,.62,.93,.70,.57,.85,.66][i]
        if any(abs(np.angle(np.exp(1j*(tc-t))))<0.24 and abs(vc-z)<0.075 for t,z in ic): continue
        ic.append((tc,vc))
        x,y=local(tc,vc,rng.uniform(-0.7,0.7)); s=rng.uniform(0.13,0.23); pw=rng.uniform(2.6,4.5); strength=rng.uniform(0.45,1.0)
        q=(np.abs(x/s)**pw+np.abs(y/(s*rng.uniform(.75,1.1)))**pw)**(1/pw)
        inside=(1-smooth(0.72,1.08,q))*strength
        edge=np.exp(-((q-0.88)/0.065)**2)*strength*smooth(0.3,0.6,fbm(9,14,61+i%5,2)) 
        lit=np.clip(0.5+(y-x)/(2.4*s),0,1)
        base=mix(col,ice,np.full_like(V,0.42))
        shade=base*(0.78+0.42*lit)[...,None]
        col=mix(col,np.clip(shade,0,1),inside*0.7)
        col=mix(col,np.clip(col*1.35+0.22,0,1),np.clip(edge*lit*1.3,0,0.85))
        col=col*(1-0.28*(edge*(1-lit))[...,None])
        height=np.maximum(height,inside*(0.8+0.2*np.clip(1-q,0,1)))
    if FLAV=="strawberry":
        for tc,vc,ang in [(4.25,.33,.3),(5.05,.19,-.5),(5.42,.47,.9),(3.85,.14,-.2),(1.2,.3,.4),(2.6,.22,-.7),(0.2,.4,.2)]:
            x,y=local(tc,vc,ang); s=0.2
            q=np.sqrt((x/s)**2/(1+0.5*np.clip(y/s,-1,1))+(y/(s*1.12))**2)
            m=1-smooth(0.92,1.02,q)
            fl=mix(np.broadcast_to(srgb("#c8142e"),col.shape),srgb("#ee6672"),1-smooth(0.55,0.86,q))
            rays=smooth(0.55,0.9,np.cos(np.arctan2(y,x)*13)*0.5+0.5)*smooth(0.25,0.5,q)*(1-smooth(0.6,0.82,q))
            fl=mix(fl,srgb("#ffd5cf"),rays*0.75)
            fl=mix(fl,srgb("#fff0e8"),1-smooth(0.1,0.34,np.sqrt((x/(s*.55))**2+(y/s)**2)))
            col=mix(col,fl,m*0.93); height=np.maximum(height,m*0.5)
    if FLAV=="blueberry":
        for i in range(34):
            tc=rng.uniform(0,2*math.pi) if i>13 else 1.5*math.pi+rng.uniform(-1.1,1.1)
            vc=rng.uniform(0.05,0.34) if i%5 else rng.uniform(0.34,0.52)
            x,y=local(tc,vc,0); s=rng.uniform(0.055,0.09)
            q=np.sqrt(x*x+y*y)/s; m=1-smooth(0.9,1.04,q)
            lit=np.exp(-(((x+0.35*s)/s)**2+((y-0.35*s)/s)**2)*3)
            c=mix(np.broadcast_to(srgb("#1d1238"),col.shape),srgb("#5d5a99"),np.clip(1-q*q,0,1)*0.6)
            c=mix(c,srgb("#b9b6e6"),lit*0.7)
            col=mix(col,c,m*0.95); height=np.maximum(height,m*np.sqrt(np.clip(1-q*q,0,1)))
    grain=(vnoise(cx*60+5,cy*60+5,V*150,77)-0.5)
    col=np.clip(col+grain[...,None]*0.035,0,1)
    height=height+fbm(16,30,55)*0.12
    return col,height

def img(name,arr,noncolor=False):
    im=bpy.data.images.new(name,TW,TH,alpha=True)
    if noncolor: im.colorspace_settings.name='Non-Color'
    if arr.ndim==2: arr=np.repeat(arr[...,None],3,2)
    rgba=np.ones((TH,TW,4),np.float32); rgba[...,:3]=np.clip(arr,0,1)
    im.pixels.foreach_set(rgba.ravel()); im.pack(); return im

def Rz(z): return 0.70+0.31*(z/2.75)

def tube(name,profile,seg=160,mat=None,uv=False,H0=0,H1=1):
    verts=[];faces=[]
    n=seg+1
    for r,z in profile:
        for i in range(n):
            t=i/seg*2*math.pi; verts.append((r*math.cos(t),r*math.sin(t),z))
    for j in range(len(profile)-1):
        for i in range(seg):
            a=j*n+i; faces.append((a,a+1,a+n+1,a+n))
    o=obj(name,verts,faces,mat)
    if uv:
        lay=o.data.uv_layers.new(name='u')
        for p in o.data.polygons:
            for li in p.loop_indices:
                vi=o.data.loops[li].vertex_index
                lay.data[li].uv=((vi%n)/seg,(verts[vi][2]-H0)/(H1-H0))
    return o

def clear_mat(name,base,edge,rough,tint=(1,1,1,1)):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    out=nt.nodes['Material Output']
    tr=nt.nodes.new('ShaderNodeBsdfTransparent'); gl=nt.nodes.new('ShaderNodeBsdfGlossy'); mx=nt.nodes.new('ShaderNodeMixShader')
    gl.inputs['Roughness'].default_value=rough; gl.inputs['Color'].default_value=tint
    lw=nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value=0.5
    pw=nt.nodes.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=3.0
    mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value=base; mr.inputs['To Max'].default_value=edge
    nt.links.new(lw.outputs['Facing'],pw.inputs[0]); nt.links.new(pw.outputs[0],mr.inputs['Value'])
    nt.links.new(mr.outputs[0],mx.inputs['Fac']); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(gl.outputs[0],mx.inputs[2])
    nt.links.new(mx.outputs[0],out.inputs['Surface'])
    return m

def cup():
    col,height=liquid_textures()
    m=principled('liq','#888888',rough=0.34,spec=0.35)
    nt=m.node_tree; b=nt.nodes['Principled BSDF']
    t=nt.nodes.new('ShaderNodeTexImage'); t.image=img('c',col)
    th=nt.nodes.new('ShaderNodeTexImage'); th.image=img('h',height,True)
    nt.links.new(t.outputs['Color'],b.inputs['Base Color']); nt.links.new(t.outputs['Color'],b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value=0.13
    bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=0.6; bp.inputs['Distance'].default_value=0.06
    nt.links.new(th.outputs['Color'],bp.inputs['Height']); nt.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    Z0,Z1=0.07,2.56
    prof=[(0.02,Z0),(Rz(Z0)-0.09,Z0),(Rz(Z0)-0.035,Z0+0.02)]+[(Rz(z)-0.018,z) for z in np.linspace(Z0+0.08,Z1,60)]+[(0.02,Z1+0.02)]
    tube('liquid',prof,256,m,True,Z0,Z1)
    shell=clear_mat('pet',0.022,0.45,0.04)
    tube('shell',[(Rz(0)-0.06,0.0),(Rz(0.02),0.02)]+[(Rz(z),z) for z in np.linspace(0.08,2.74,40)],200,shell)
    rim=clear_mat('rim',0.16,0.7,0.08)
    def torus(R,r,z,mat):
        tube('t',[(R+r*math.cos(a),z+r*math.sin(a)) for a in np.linspace(0,2*math.pi,24)],200,mat)
    torus(Rz(2.75)+0.012,0.032,2.755,rim)
    torus(Rz(2.66),0.008,2.66,rim)
    torus(Rz(0.03)-0.012,0.022,0.028,rim)
    torus(Rz(0.17),0.006,0.17,rim)
    # condensation
    dm=clear_mat('drop',0.10,0.9,0.02)
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
    me=bpy.data.meshes.new('d'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    me.materials.append(dm)
    for i in range(1100):
        t=random.uniform(math.pi*0.95,math.pi*2.05); z=random.uniform(0.15,2.55)
        s=0.004+0.019*random.random()**4
        o=bpy.data.objects.new('d',me); sc.collection.objects.link(o)
        n=Vector((math.cos(t),math.sin(t),-0.11)).normalized()
        o.location=Vector((math.cos(t)*Rz(z),math.sin(t)*Rz(z),z))
        o.rotation_euler=n.to_track_quat('Z','Y').to_euler()
        o.scale=(s,s*random.uniform(1.0,1.35),s*0.45)

# ---------------- cream & toppings ----------------
def piped(name,mat,turns,R0,z0,height,r0,seg=900,ring=96,ridges=9):
    path=[]
    for i in range(seg+1):
        t=i/seg; a=t*turns*2*math.pi+2.2
        R=R0*(1-t)**0.85
        path.append((Vector((R*math.cos(a),R*math.sin(a),z0+height*t**1.05)),t))
    verts=[];faces=[]
    for i,(p,t) in enumerate(path):
        nxt=path[min(i+1,seg)][0]; prv=path[max(i-1,0)][0]
        T=(nxt-prv).normalized()
        N=Vector((p.x,p.y,0)); N=(N-T*N.dot(T))
        N=N.normalized() if N.length>1e-4 else Vector((1,0,0))
        B=T.cross(N).normalized()
        rad=r0*(1-0.72*t**1.3)*min(1,0.25+t*18)
        if t>0.93: rad*=max(0.04,(1-t)/0.07)
        for k in range(ring):
            f=k/ring*2*math.pi
            star=1+0.27*(abs(math.cos((f*ridges+t*26)/2))**0.7-0.6)
            q=p+(N*math.cos(f)+B*math.sin(f))*rad*star
            q+=Vector((0,0,0.006*mnoise.noise(q*9)))
            verts.append(q[:])
    for i in range(seg):
        for k in range(ring):
            a=i*ring+k; b=i*ring+(k+1)%ring
            faces.append((a,b,b+ring,a+ring))
    faces.append(tuple(range(ring))[::-1]); faces.append(tuple(seg*ring+k for k in range(ring)))
    return obj(name,verts,faces,mat)

def dust(o,color,n,zmin):
    m=principled('dust',color,rough=0.8)
    polys=[p for p in o.data.polygons if p.normal.z>0.45 and p.center.z>zmin]
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=1,radius=1)
    me=bpy.data.meshes.new('g'); bm.to_mesh(me); bm.free(); me.materials.append(m)
    made=0
    while made<n:
        p=random.choice(polys)
        # clumped distribution
        if mnoise.noise(p.center*4.3)<random.uniform(-0.15,0.35): continue
        g=bpy.data.objects.new('g',me); sc.collection.objects.link(g)
        jit=Vector((random.gauss(0,.012),random.gauss(0,.012),random.gauss(0,.006)))
        g.location=p.center+p.normal*0.004+jit
        s=0.003+0.008*random.random()**3
        g.scale=(s,s,s*0.5); g.rotation_euler=(random.random()*3,random.random()*3,random.random()*3)
        made+=1

def bean(loc,rot,s):
    m=principled('bean','#4a2110',rough=0.3,bump=0.25,bscale=14)
    nu,nv=96,64; verts=[];faces=[]
    for j in range(nv+1):
        ph=-math.pi/2+math.pi*j/nv
        for i in range(nu):
            t=2*math.pi*i/nu
            x=math.cos(ph)*math.cos(t)*0.72; y=math.sin(ph)*1.0; z=math.cos(ph)*math.sin(t)*0.52
            if z>0:
                xc=0.09*math.sin(y*3.1)
                z-=0.24*math.exp(-((x-xc)/0.085)**2)*max(0,1-y*y*0.9)
            else: z*=1.05
            verts.append((x,y,z))
    for j in range(nv):
        for i in range(nu):
            a=j*nu+i;b=j*nu+(i+1)%nu
            faces.append((a,b,b+nu,a+nu))
    o=obj('bean',verts,faces,m); o.location=loc; o.rotation_euler=rot; o.scale=(s,s,s); return o

def leaf(loc,rot,s,color='#3f7a22'):
    m=principled('leaf',color,rough=0.42,emit=0.04,bump=0.2,bscale=18)
    nu,nv=48,40; verts=[];faces=[]
    for j in range(nv+1):
        t=j/nv
        wid=0.56*math.sin(math.pi*t**0.82)**0.9*(1+0.07*((t*11)%1))
        for i in range(nu+1):
            u=i/nu*2-1
            x=u*wid; y=t*2-1
            vein=-0.035*math.exp(-(u/0.07)**2)-0.022*abs(math.sin((t*7-abs(u)*2.2)*math.pi))**0.3
            z=0.34*abs(u)**1.6*wid+0.18*y*y+vein
            verts.append((x,y,z))
    n=nu+1
    for j in range(nv):
        for i in range(nu):
            a=j*n+i; faces.append((a,a+1,a+n+1,a+n))
    o=obj('leaf',verts,faces,m); o.location=loc; o.rotation_euler=rot; o.scale=(s,s,s); return o

def strawberry(loc,rot,s):
    red=principled('straw','#c70f1f',rough=0.24,emit=0.05,coat=0.4)
    def rad(t): # t 0 tip -> 1 shoulder
        return 0.82*math.sin(min(1,t*0.86+0.02)*math.pi*0.62)**0.85*(1 if t<0.86 else math.sqrt(max(0,1-((t-0.86)/0.14)**2)))
    nu,nv=120,80; verts=[];faces=[]
    seeds=[]
    ga=math.pi*(3-5**0.5)
    for k in range(120):
        t=0.07+0.82*(k+0.5)/120; a=k*ga
        seeds.append(Vector((rad(t)*math.cos(a),rad(t)*math.sin(a),t*1.9-0.95)))
    for j in range(nv+1):
        t=j/nv
        for i in range(nu):
            a=2*math.pi*i/nu
            p=Vector((rad(t)*math.cos(a),rad(t)*math.sin(a),t*1.9-0.95))
            d=min((p-q).length for q in seeds)
            f=1-0.075*math.exp(-(d/0.06)**2)
            verts.append((p.x*f,p.y*f,p.z))
    for j in range(nv):
        for i in range(nu):
            a=j*nu+i;b=j*nu+(i+1)%nu
            faces.append((a,b,b+nu,a+nu))
    root=bpy.data.objects.new('sroot',None); sc.collection.objects.link(root)
    obj('berry',verts,faces,red).parent=root
    sm=principled('seed','#e6b846',rough=0.35)
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
    me=bpy.data.meshes.new('sd'); bm.to_mesh(me); bm.free(); me.materials.append(sm)
    for q in seeds:
        o=bpy.data.objects.new('sd',me); sc.collection.objects.link(o); o.parent=root
        o.location=q*0.965; o.location.z=q.z
        o.rotation_euler=Vector((q.x,q.y,0.2)).to_track_quat('Z','Y').to_euler()
        o.scale=(0.024,0.036,0.016)
    for k in range(7):
        a=k/7*2*math.pi+0.3
        l=leaf((0.38*math.cos(a),0.38*math.sin(a),1.0),(random.uniform(-.25,.15),0,a-math.pi/2),0.42,'#3c6f1f')
        l.scale=(0.3,0.44,0.34); l.parent=root
    root.location=loc; root.rotation_euler=rot; root.scale=(s,s,s); return root

def blueberry(loc,rot,s):
    m=principled('blue','#2b2f66',rough=0.5,emit=0.02,bump=0.1,bscale=8)
    nt=m.node_tree; b=nt.nodes['Principled BSDF']
    tc=nt.nodes.new('ShaderNodeTexCoord'); n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=2.2; n.inputs['Detail'].default_value=8
    r=nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].position=0.38; r.color_ramp.elements[0].color=lin('#1c1a45')
    r.color_ramp.elements[1].position=0.72; r.color_ramp.elements[1].color=lin('#5c6aa8')
    nt.links.new(tc.outputs['Object'],n.inputs['Vector']); nt.links.new(n.outputs['Fac'],r.inputs['Fac']); nt.links.new(r.outputs['Color'],b.inputs['Base Color'])
    nu,nv=72,48; verts=[];faces=[]
    for j in range(nv+1):
        ph=-math.pi/2+math.pi*j/nv
        for i in range(nu):
            t=2*math.pi*i/nu
            p=Vector((math.cos(ph)*math.cos(t),math.cos(ph)*math.sin(t),math.sin(ph)*0.92))
            d=math.hypot(p.x,p.y)
            if p.z>0:
                p.z-=0.2*math.exp(-(d/0.2)**2)
                p.z+=0.07*math.exp(-((d-0.27)/0.07)**2)*(0.55+0.45*math.cos(5*t))
            verts.append(p[:])
    for j in range(nv):
        for i in range(nu):
            a=j*nu+i;b2=j*nu+(i+1)%nu
            faces.append((a,b2,b2+nu,a+nu))
    o=obj('bb',verts,faces,m); o.location=loc; o.rotation_euler=rot; o.scale=(s,s,s); return o

def toppings():
    tint={"espresso":"#f6ead6","matcha":"#eef0d8","strawberry":"#fbdde0","blueberry":"#e6d9f0"}[FLAV]
    cm=principled('cream',tint,rough=0.55,emit=0.07,bump=0.05,bscale=40)
    tube('creambase',[(Rz(2.56)-0.03,2.54),(0.93,2.66),(0.86,2.78),(0.6,2.9),(0.02,2.98)],128,cm)
    o=piped('cream',cm,3.3,0.74,2.79,0.86,0.245)
    bpy.context.view_layer.update()
    if FLAV=="espresso":
        dust(o,'#5a2a10',2600,2.8)
        bean((-0.12,-0.80,3.19),(1.05,0.5,0.7),0.175)
        bean((0.2,-0.79,3.13),(1.15,-0.4,-0.6),0.175)
    elif FLAV=="matcha":
        dust(o,'#5c7d17',3400,2.8)
        leaf((-0.26,-0.76,3.27),(0.75,-0.35,1.15),0.34)
        leaf((0.25,-0.74,3.24),(0.8,0.4,-1.05),0.29,'#4f8a28'); leaf((0.02,-0.55,3.48),(1.25,0.1,0.15),0.22,'#66a032')
    elif FLAV=="strawberry":
        strawberry((0.14,-0.82,3.2),(0.5,-0.55,0.3),0.33)
        leaf((-0.34,-0.74,3.1),(1.15,0.2,1.1),0.23)
        dust(o,'#c7283f',450,2.9)
    else:
        for p,s in [((-0.19,-0.8,3.15),.175),((0.17,-0.83,3.09),.19),((0.02,-0.68,3.38),.155),((0.49,-0.62,3.02),.125)]:
            blueberry(p,(random.uniform(.6,1.3),random.uniform(-.5,.5),random.random()*6),s)
        leaf((-0.44,-0.66,3.27),(1.15,0.1,1.1),0.25)
        dust(o,'#5b2e86',550,2.9)

# ---------------- lighting / camera ----------------
def area(loc,target,power,size,color=(1,1,1),sy=None,cam=False):
    l=bpy.data.lights.new('a','AREA'); l.energy=power; l.size=size; l.color=color
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('a',l); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    o.visible_camera=cam
    return o

def lights(tc):
    rimc={"espresso":(1,.70,.45),"matcha":(.88,1,.75),"strawberry":(1,.82,.82),"blueberry":(.82,.72,1)}.get(FLAV,(1,.9,.8))
    area((-4.5,-5,4.5),tc,230,3.0,(1,.96,.91))
    area((5.5,-4,2.0),tc,55,3.5,(1,.97,.95))
    area((-3.6,2.4,2.6),tc,230,0.9,rimc,4.5)
    area((3.6,2.2,2.8),tc,260,0.9,rimc,4.5)
    area((0,-0.5,7),tc,90,2.5)
    area((-2.7,-2.6,1.8),tc,16,0.14,(1,1,1),4)
    area((3.1,-1.9,1.8),tc,14,0.10,(1,1,1),4)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
    bg=w.node_tree.nodes['Background']; bg.inputs['Color'].default_value=(0.55,0.5,0.47,1); bg.inputs['Strength'].default_value=0.42

def camera(center,height,w,h,elev):
    c=bpy.data.cameras.new('c'); c.lens=110; c.sensor_fit='VERTICAL'; c.sensor_height=36
    o=bpy.data.objects.new('c',c); sc.collection.objects.link(o)
    d=height*110/36
    e=math.radians(elev)
    o.location=Vector(center)+Vector((0,-math.cos(e),math.sin(e)))*d
    o.rotation_euler=(Vector(center)-o.location).to_track_quat('-Z','Y').to_euler()
    sc.camera=o
    sc.render.resolution_x=w; sc.render.resolution_y=h

if FLAV.startswith('p_'):
    k=FLAV[2:]
    if k=='bean': bean((0,0,0),(1.25,0.35,0.55),1.0)
    if k=='leaf': leaf((0,0,0),(1.0,0.35,0.7),1.05)
    if k=='strawberry': strawberry((0,0,0),(0.35,-0.45,0.2),0.78)
    if k=='blueberry': blueberry((0,0,0),(0.85,0.3,0.4),0.92)
    lights((0,0,0)); camera((0,0,0),2.5,W,W,4)
else:
    cup(); toppings(); lights((0,0,1.9)); camera((0,0,1.89),4.08,W,int(W*1.56),9)

sc.render.engine='CYCLES'
sc.cycles.samples=SAMPLES; sc.cycles.use_denoising=True; sc.cycles.adaptive_threshold=0.02
sc.cycles.max_bounces=8; sc.cycles.transparent_max_bounces=24
sc.render.film_transparent=True
sc.view_settings.view_transform='Khronos PBR Neutral'
sc.view_settings.exposure=-0.1
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'
sc.render.filepath=OUT
bpy.ops.render.render(write_still=True)
