"""Photographs the printed page: a 3D book, rendered with Blender (Cycles)."""
import bpy,math,sys,random
import numpy as np
# usage: book.py texture.png out.png seed [percent] [samples]
TEX,OUT,SEED=sys.argv[1],sys.argv[2],int(sys.argv[3])
PCT=int(sys.argv[4]) if len(sys.argv)>4 else 100; SPP=int(sys.argv[5]) if len(sys.argv)>5 else 72
# Four "photo shoots", so the page does not repeat the same picture:
#      camera         tilt  sun angle  sun colour      cloth colour
LOOK=[((-7.5,5.0,45),.035,(-38,46),(1,.80,.55),(.66,.56,.44)),
      ((-5.5,2.5,46),-.02,(-52,38),(1,.86,.66),(.60,.57,.52)),
      ((-9.0,7.0,44),.055,(-25,50),(1,.74,.46),(.58,.43,.32)),
      ((-6.0,8.0,45.5),.01,(-44,42),(1,.88,.72),(.42,.44,.38))][SEED%4]
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection
PW,PH=14.0,19.5   # units = cm
def zt(x):  # page height across the page: outer edge 0 -> gutter PW
    return 2.05+.22*math.sin(min(x/11,1)*math.pi*.62)-1.55*math.exp(-(PW-x)/1.05)
def mesh(name,v,f,uv=None,smooth=True):
    m=bpy.data.meshes.new(name); m.from_pydata(v,[],f); m.update()
    if uv:
        l=m.uv_layers.new()
        for p in m.polygons:
            for li in p.loop_indices: l.data[li].uv=uv[m.loops[li].vertex_index]
    if smooth: m.polygons.foreach_set('use_smooth',[True]*len(m.polygons))
    o=bpy.data.objects.new(name,m); C.objects.link(o); return o
def grid(name,nx,ny,fn,uvf=None):
    v=[fn(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    f=[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i) for j in range(ny) for i in range(nx)]
    uv=[(uvf or (lambda a,b:(a,b)))(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    return grid_m(name,v,f,uv)
def grid_m(n,v,f,uv): return mesh(n,v,f,uv)
def mat(name): 
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree; return m,n,n.nodes['Principled BSDF'] if 'Principled BSDF' in n.nodes else n.nodes.new('ShaderNodeBsdfPrincipled')
def N(t,k,**kw):
    n=t.nodes.new(k)
    for a,b in kw.items(): setattr(n,a,b)
    return n
def noise(t,scale,detail=6,rough=.6,vec=None):
    n=N(t,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=scale; n.inputs['Detail'].default_value=detail; n.inputs['Roughness'].default_value=rough
    if vec: t.links.new(vec,n.inputs['Vector'])
    return n
def paper(img=None,tone=(.80,.66,.45)):
    m,t,b=mat('paper'); L=t.links.new
    co=N(t,'ShaderNodeTexCoord'); ob=co.outputs['Object']
    mix=N(t,'ShaderNodeMix',data_type='RGBA'); n=noise(t,.5,5,.6,ob); L(n.outputs[0],mix.inputs[0])
    mix.inputs[6].default_value=(*[c*.93 for c in tone],1); mix.inputs[7].default_value=(*[min(1,c*1.06) for c in tone],1)
    col=mix.outputs[2]
    if img:
        im=N(t,'ShaderNodeTexImage'); im.image=bpy.data.images.load(img); im.interpolation='Cubic'
        # ink sits slightly uneven on the fibres
        sp=noise(t,42,3,.7,ob); r=N(t,'ShaderNodeMapRange'); r.inputs[1].default_value=.35; r.inputs[2].default_value=.75; r.inputs[3].default_value=.0; r.inputs[4].default_value=.022
        L(sp.outputs[0],r.inputs[0])
        lift=N(t,'ShaderNodeMix',data_type='RGBA',blend_type='ADD'); L(r.outputs[0],lift.inputs[0]); L(im.outputs[0],lift.inputs[6]); lift.inputs[7].default_value=(1,1,1,1); lift.clamp_result=True
        mu=N(t,'ShaderNodeMix',data_type='RGBA',blend_type='MULTIPLY'); mu.inputs[0].default_value=1.0; L(col,mu.inputs[6]); L(lift.outputs[2],mu.inputs[7]); col=mu.outputs[2]
    L(col,b.inputs['Base Color']); b.inputs['Roughness'].default_value=.88; b.inputs['Specular IOR Level'].default_value=.05
    n1=noise(t,11,8,.62,ob); n2=noise(t,34,4,.6,ob); ad=N(t,'ShaderNodeMath',operation='MULTIPLY_ADD'); L(n2.outputs[0],ad.inputs[0]); ad.inputs[1].default_value=.45; L(n1.outputs[0],ad.inputs[2])
    bp=N(t,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.55; bp.inputs['Distance'].default_value=.05; L(ad.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal'])
    return m
def edges():
    m,t,b=mat('edges'); L=t.links.new
    co=N(t,'ShaderNodeTexCoord'); mp=N(t,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.35,.35,34); L(co.outputs['Object'],mp.inputs[0])
    n=noise(t,1,3,.75,mp.outputs[0]); r=N(t,'ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.32; r.color_ramp.elements[1].position=.68
    r.color_ramp.elements[0].color=(.42,.30,.17,1); r.color_ramp.elements[1].color=(.88,.74,.52,1)
    L(n.outputs[0],r.inputs[0]); L(r.outputs[0],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.9
    bp=N(t,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.8; bp.inputs['Distance'].default_value=.05; L(n.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal'])
    return m
book=bpy.data.objects.new('book',None); C.objects.link(book)
wob=lambda y:.03*math.sin(y*.5+1)+.02*math.sin(y*1.3)
# printed page
top=grid('top',160,40,lambda a,b:(a*PW,b*PH,zt(a*PW)+wob(b*PH)*(1-a)))
top.data.materials.append(paper(TEX))
# a few loose leaves beneath, slightly offset, then the block
rnd=random.Random(4); pl=paper(); ed=edges()
for k in range(1,9):
    dx=-.012*k+rnd.uniform(-.02,.02); dy=rnd.uniform(-.06,-.01)
    o=grid(f'leaf{k}',60,16,lambda a,b,k=k,dx=dx,dy=dy:(dx+a*(PW-dx),b*PH+dy,zt(a*PW)+wob(b*PH)*(1-a)-.021*k))
    o.data.materials.append(pl)
o=grid('fore',14,60,lambda a,b:(.03-.62*(1-a)**1.25,b*(PH-.04),a*(zt(0)+wob(b*PH)-.17))); o.data.materials.append(ed)
o=grid('head',160,1,lambda a,b:(.1+a*(PW-.1),PH-.03,b*(zt(a*PW)-.2))); o.data.materials.append(ed)
# facing page
z2=lambda a:zt((1-a)*PW)
o=grid('facing',160,20,lambda a,b:(PW+a*PW,b*PH,z2(a))); o.data.materials.append(pl)
o=grid('head2',160,1,lambda a,b:(PW+a*PW,PH-.03,b*(z2(a)-.02))); o.data.materials.append(ed)
# cover board
m,t,b=mat('cover'); b.inputs['Base Color'].default_value=(.045,.022,.014,1); b.inputs['Roughness'].default_value=.55
n=noise(t,9,6,.6); bp=N(t,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.4; bp.inputs['Distance'].default_value=.05; t.links.new(n.outputs[0],bp.inputs['Height']); t.links.new(bp.outputs[0],b.inputs['Normal'])
bpy.ops.mesh.primitive_cube_add(size=1,location=(PW,PH/2,-.12)); c=bpy.context.object; c.scale=(2*PW+2.3,PH+.7,.24); c.data.materials.append(m)
bv=c.modifiers.new('b','BEVEL'); bv.width=.08; bv.segments=3
# linen
rs=np.random.default_rng(5+SEED%4); W=[(rs.uniform(-1,1),rs.uniform(.12,.42),rs.uniform(0,6.3)) for _ in range(5)]
def cloth(a,b):
    x=-22+a*62; y=-14+b*56
    z=-.35
    for (d,f,p) in W: z+=.26*math.sin(f*(x*math.cos(d*1.1)+y*math.sin(d*1.1))+p+.5*math.sin(.17*y+p))
    s=(x*.93-(y-PH)*.36)+4.4; z+=1.5*math.exp(-(s/1.0)**2)*(1/(1+math.exp(-(y-PH-1.6)*1.6)))  # soft fold behind
    s=(x*.75-(y-PH)*.66)-6; z+=1.2*math.exp(-(s/1.5)**2)*(1/(1+math.exp(-(y-PH-2.2)*1.6)))
    inside=(1/(1+math.exp(-(x+2.0)*3)))*(1/(1+math.exp((y-PH-1)*3)))
    return (x,y,z*(1-inside)+(-1.2)*inside)
o=grid('cloth',420,380,cloth)
m,t,b=mat('linen'); L=t.links.new; b.inputs['Base Color'].default_value=(*LOOK[4],1); b.inputs['Roughness'].default_value=.95
co=N(t,'ShaderNodeTexCoord'); hs=[]
for dr in ('X','Y'):
    w=N(t,'ShaderNodeTexWave',bands_direction=dr); w.inputs['Scale'].default_value=8.5; w.inputs['Distortion'].default_value=1.6; w.inputs['Detail'].default_value=3; L(co.outputs['Object'],w.inputs[0]); hs.append(w)
mx=N(t,'ShaderNodeMath',operation='ADD'); L(hs[0].outputs[1],mx.inputs[0]); L(hs[1].outputs[1],mx.inputs[1])
bp=N(t,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.45; bp.inputs['Distance'].default_value=.018; L(mx.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal'])
b.inputs['Sheen Weight'].default_value=.25
o.data.materials.append(m)
# light: low window sun, partly shaded by a curtain edge, plus warm room fill
sun=bpy.data.lights.new('sun','SUN'); sun.energy=4.6; sun.angle=math.radians(3.5); sun.color=LOOK[3]
so=bpy.data.objects.new('sun',sun); so.rotation_euler=(math.radians(LOOK[2][0]),math.radians(LOOK[2][1]),0); C.objects.link(so)
ar=bpy.data.lights.new('win','AREA'); ar.energy=12000; ar.size=26; ar.color=(1,.90,.76)
ao=bpy.data.objects.new('win',ar); ao.location=(-26,34,34); C.objects.link(ao)
from mathutils import Vector
ao.rotation_euler=(Vector((6,9,1))-ao.location).to_track_quat('-Z','Y').to_euler()
wd=bpy.data.worlds.new('w'); S.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes.get('Background') or wd.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value=(1,.86,.68,1); bg.inputs[1].default_value=.26
# camera
cam=bpy.data.cameras.new('c'); co_=bpy.data.objects.new('c',cam); C.objects.link(co_); S.camera=co_
tgt=Vector((6.1,11.2,1.6)); co_.location=LOOK[0]
from mathutils import Matrix
f=(tgt-co_.location).normalized(); up=Vector((LOOK[1],1,0)); r=f.cross(up).normalized(); u=r.cross(f)
co_.rotation_euler=Matrix((r,u,-f)).transposed().to_euler()
cam.sensor_fit='VERTICAL'; cam.sensor_height=24; cam.lens=24*47.5/21.0
cam.dof.use_dof=True; cam.dof.focus_distance=(Vector((6.5,10.5,2.2))-co_.location).length; cam.dof.aperture_fstop=.06
S.render.engine='CYCLES'; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.denoiser='OPENIMAGEDENOISE'; S.cycles.max_bounces=5
S.render.resolution_x=1080; S.render.resolution_y=1350; S.render.resolution_percentage=PCT
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=0
S.render.image_settings.file_format='PNG'; S.render.filepath=OUT
bpy.ops.render.render(write_still=True)

# finishing: a little contrast, soft vignette and film grain
import cv2
i=cv2.imread(OUT).astype(np.float32); h,w=i.shape[:2]; r=np.random.default_rng(SEED)
g=cv2.GaussianBlur(r.normal(0,1,(h,w)).astype(np.float32),(0,0),.7); g/=g.std()
y,x=np.mgrid[0:h,0:w]; v=1-.32*(((x-w/2)/w)**2+((y-h/2)/h)**2)
i=((i/255-.5)*1.07+.52)*v[...,None]*255+g[...,None]*2.6
cv2.imwrite(OUT,np.clip(i,0,255).astype(np.uint8))
