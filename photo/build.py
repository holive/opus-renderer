"""Build an independent Blender scene from fitted measurements. No input images."""
import bpy as b,bmesh,os,random,struct,sys
from math import *
from mathutils import Vector as V,Matrix
import numpy as np
sys.path.insert(0,os.path.dirname(os.path.realpath(__file__)))
import cam
from cam import hit
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.resolution_x=1440;s.render.resolution_y=1920;s.render.resolution_percentage=100
s.world=b.data.worlds.new('Daylight');s.world.color=(.63,.67,.72)
parts=[];roots=[];mats=[];cur=None
finishes=[]
rng=random.Random(2532);u=rng.uniform
def obj(name,mesh=None):
 o=b.data.objects.new(name,mesh);s.collection.objects.link(o);return o
def group(name):
 global cur
 cur=obj(name);cur.empty_display_size=.03;roots.append(cur)
def mat(name,hexcode,spec=.02,tex=0,finish="default"):
 finishes.append(finish)
 m=b.data.materials.new(name);c=[(int(hexcode[i:i+2],16)/255)**2.2 for i in (0,2,4)]
 m.diffuse_color=(*c,1);m.roughness=.38;m.metallic=spec if tex==9 else 0
 m['idx']=len(mats);mats.append((*c,spec,tex))
 if tex in (6,8,10):
  m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
  p.inputs['Base Color'].default_value=m.diffuse_color
  if tex==6:p.inputs['Transmission Weight'].default_value=.99;p.inputs['Roughness'].default_value=.03
  else:p.inputs['Emission Color'].default_value=m.diffuse_color;p.inputs['Emission Strength'].default_value=3
 return m
def mesh(n,v,f,m,be=0,smooth=False):
 me=b.data.meshes.new(n);me.from_pydata(v,[],f);me.update()
 if be:
  bm=bmesh.new();bm.from_mesh(me)
  bmesh.ops.bevel(bm,geom=list(bm.edges),offset=be,segments=3,affect='EDGES',clamp_overlap=True)
  bm.to_mesh(me);bm.free();me.update()
 if smooth:
  for p in me.polygons:p.use_smooth=True
 o=obj(n,me);o.parent=cur;me.materials.append(m);parts.append((len(roots)-1,o));return o
def box(x,y,z,w,d,h,m,be=.001,rot=0):
 a,b1,c=w/2,d/2,h/2
 v=[(x+i*cos(rot)-j*sin(rot),y+i*sin(rot)+j*cos(rot),z+k) for k in (-c,c) for i,j in [(-a,-b1),(a,-b1),(a,b1),(-a,b1)]]
 return mesh(m.name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,min(be,a*.9,b1*.9,c*.9))
def B(x1,x2,y1,y2,z1,z2,m,be=.0015):
 return box((x1+x2)/2,(y1+y2)/2,(z1+z2)/2,x2-x1,y2-y1,z2-z1,m,be)
def lathe(x,y,z,prof,m,N=36,axis='Z',rib=0):
 v=[];f=[]
 for r,h in prof:
  for i in range(N):
   a=2*pi*i/N;rr=r*(1+rib*(-1)**i);xx=rr*cos(a);yy=rr*sin(a)
   v.append((x+xx,y+yy,z+h) if axis=='Z' else (x+xx,y-h,z+yy))
 for j in range(len(prof)-1):
  for i in range(N):
   a=i+j*N;c=(i+1)%N+j*N;f.append((a,c,c+N,a+N))
 return mesh(m.name,v,f,m,0,not rib)
def cyl(x,y,z,r,h,m,N=32,axis='Z'):
 e=min(.001,r*.17,h*.17)
 return lathe(x,y,z,[(.00001,0),(r-e,0),(r,e),(r,h-e),(r-e,h),(.00001,h)],m,N,axis)
def pipe(path,r,m,N=10):
 v=[];f=[];side=V((0,1,0))
 for i,p in enumerate(path):
  a=(V(path[min(i+1,len(path)-1)])-V(path[max(i-1,0)])).normalized()
  if abs(a.dot(side))>.99:side=V((1,0,0))
  b1=a.cross(side).normalized();side=b1.cross(a).normalized()
  for j in range(N):
   v.append(V(p)+r*(cos(2*pi*j/N)*side+sin(2*pi*j/N)*b1))
   if i:
    q=i*N+j;w=i*N+(j+1)%N;f.append((q-N,w-N,w,q))
 return mesh(m.name,v,f,m,0,True)
def panel(a,c,z,t,y,d,m,be=.001):
 return B(a,c,y,y+d,z,t,m,be)
def angled(x,y,z,w,d,h,m,rx=0,ry=0,rz=0,be=.001):
 o=box(x,y,z,w,d,h,m,be)
 R=Matrix.Rotation(rz,3,'Z')@Matrix.Rotation(ry,3,'Y')@Matrix.Rotation(rx,3,'X')
 mid=V((x,y,z))
 for v in o.data.vertices:v.co=mid+R@(v.co-mid)
 o.data.update()
 return o
wall=mat('Chalk plaster','dddfe4',.01,1)
white=mat('Porcelain','f9f7f6')
blue=mat('Midnight lacquer','334362',.055)
deep=mat('Marine','142541',.045)
edge=mat('Edgeband','958372',.028,3,finish="edging")
wood=mat('Smoked ash','88746c',.024,2,finish="ash")
honey=mat('Freijo','a66031',.026,2,finish="freijo")
pine=mat('Cut edge','c6a582',.021,3)
coal=mat('Shadow','15151c',.03)
iron=mat('Galvanised rail','26242b',.09)
ink=mat('Black glass','0a0b12',.21,finish="obsidian")
glass=mat('Clear display','f9fbff',.08,6)
lit=mat('Warm diffuser','ffdb94',.01,8)
light=mat('Ceiling line','fffdf3',.01,8)
inox=mat('Brushed steel','9fa6ae',.54,9,finish="brushed")
fridge=mat('Satin nickel','a6a7ac',.66,9,finish="satin")
mirror=mat('Polished chrome','cdd2df',.89,9)
tile=mat('Limestone porcelain','dfd6c8',.054,12)
stone=mat('Black granite','1b191c',.15,4)
grey=mat('Control panel','989aa3',.18)
red=mat('Bourbon','5d3124',.14,finish="glaze")
cream=mat('Ivory plastic','e4e1da')
def write_scene(name):
 with open("finishes.txt","w") as out: print(*finishes,sep="\n",file=out)
 R=cam.R
 camera=obj('Calibrated camera',b.data.cameras.new('Phone'))
 camera.matrix_world=Matrix(np.column_stack((R[:,0],R[:,2],-R[:,1])).tolist()).to_4x4()
 camera.location=cam.eye;camera.data.sensor_fit='VERTICAL';camera.data.sensor_height=36
 camera.data.lens=36*cam.F/1440
 camera.data.shift_x=(540-cam.center[0])/1440
 camera.data.shift_y=(cam.center[1]-720)/1440
 s.camera=camera
 for area in b.context.screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active;space.region_3d.view_perspective='CAMERA';space.overlay.show_overlays=False;space.shading.color_type='MATERIAL'
 with open('k.bin','wb') as out:
  def wi(*a):out.write(struct.pack('<%di'%len(a),*a))
  def wr(a,dtype='f'):out.write(np.asarray(a,dtype=dtype).tobytes())
  wi(len(mats),len(roots),len(parts));wr(mats)
  for i,o in parts:
   m=o.data;m.calc_loop_triangles();tri=m.loop_triangles
   wi(i,m.materials[0]['idx'],len(m.vertices),len(tri))
   v=np.empty(len(m.vertices)*3,'f');m.vertices.foreach_get('co',v);wr(v)
   ids=np.empty(len(tri)*3,'i');tri.foreach_get('vertices',ids);wr(ids,'i')
   if m.polygons[0].use_smooth:
    m.vertices.foreach_get('normal',v);wr(v.reshape(-1,3)[ids])
   else:
    v=np.empty(len(tri)*3,'f');tri.foreach_get('normal',v);wr(np.repeat(v.reshape(-1,3),3,axis=0))
  for i in range(360):
   wr([*cam.eye,*(cam.eye+R[:,1]),camera.data.lens]);wr([[0,0,0,0,1,1,1]]*len(roots))
 with open('lens.txt','w') as f:print(*R[:,0],*R[:,2],*cam.center,file=f)
 b.context.preferences.filepaths.save_version=0
 b.ops.wm.save_as_mainfile(filepath=os.path.abspath(name+'.blend'),compress=True)
 print('mesh count',len(parts))
