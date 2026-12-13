import bpy as b, bmesh,math,os,random,struct
import numpy as np
from math import *
from mathutils import Vector as V, Matrix
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene;s.render.fps=24;s.frame_start=1;s.frame_end=360
s.render.resolution_x=1080;s.render.resolution_y=1920
s.render.engine='CYCLES';s.cycles.use_denoising=False
s.world=b.data.worlds.new('Daylight');s.world.color=(.65,.68,.73)
R=random.Random(244);u=R.uniform
def obj(name,mesh=None):
 o=b.data.objects.new(name,mesh);s.collection.objects.link(o);return o
def rgb(h):return [(int(h[i:i+2],16)/255)**2.2 for i in (0,2,4)]
mats=[];cache={}
def mat(n,c,gloss=.0,texture=0):
 if (n,c,gloss,texture) in cache:return cache[n,c,gloss,texture]
 m=b.data.materials.new(n);m.diffuse_color=(*rgb(c),1)
 m.metallic=max(0,gloss-.08);m.roughness=.21 if gloss>.05 else .55
 if texture in (6,7,8,10):
  m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=m.diffuse_color
  if texture in (6,7):p.inputs['Transmission Weight'].default_value=.95;p.inputs['Roughness'].default_value=.09
  else:p.inputs['Emission Color'].default_value=m.diffuse_color;p.inputs['Emission Strength'].default_value=5
 m['idx']=len(mats);mats.append((*rgb(c),gloss,texture));cache[n,c,gloss,texture]=m;return m
wall=mat('Limewash','e5ded1',0,1);ceil=mat('Ceiling','efeae2',0,1)
oak=mat('Smoked oak','9d7050',.03,2);oakh=mat('Oak edge','a97c55',.035,3)
honey=mat('Maple','c58c56',.03,3);cream=mat('Linen','f1e9dc',.026)
inside=mat('Shadow line','756552');groove=mat('Finger rail','c5b8a4',.12)
black=mat('Blackened steel','19191c',.16);hole=mat('Recess','100e0e')
iron=mat('Cast iron','323235',.14);steel=mat('Inox','a2a1a0',.48,9);chrome=mat('Chrome','b4b0a6',.82,9)
onyx=mat('Polished granite','191919',.24,4);obs=mat('Obsidian','0c0c0d',.19)
glass=mat('Reeded glass','dfc8a3',.09,6);clear=mat('Crystal','eeece2',.07,7)
led=mat('Champagne LED','ffe4ba',0,8);sky=mat('Sky','eff9ff',0,10)
white=mat('Porcelain','faf8f2',.055);grout=mat('Grout','b2b0a0')
line=mat('Graphite','2b4549',0,11);brass=mat('Brass','bc8a44',.55,9)
green=mat('Olive glass','1d2a15',.32);amber=mat('Amber','643311',.24)
pot=mat('Stoneware','aa9480',.03,1)
leaves=[mat('Foliage',c,.025) for c in ['304928','526938','688344','223f20','789852','3b5b2f']]
roots=[];parts=[];cur=None
def motion(n,t=-5,d=1,delta=(0,0,0),scale=(1,1,1),anchor=(0,0,0),rot=0,end=100,draw=False):
 global cur
 cur=obj(n);cur.empty_display_size=.04
 roots.append((cur,t,d,V(delta),V(scale),V(anchor),rot,end,draw));return cur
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
def plant(x,y,z,k=1,count=100):
 lathe(x,y,z,[(r*k,h*k) for r,h in [(.055,0),(.067,.012),(.073,.083),(.068,.14),(.059,.155),(.055,.155),(.054,.138),(.001,.137)]],pot,112,rib=.024)
 cyl(x,y,z+.14*k,.054*k,.004,hole)
 for i in range(count):
  a=u(0,2*pi);r=u(.012,.104);h=u(.035,.16)*(1.22-r*5);base=V((x,y,z+.135*k));tip=base+V((cos(a)*r,sin(a)*r,h))*k
  pipe([base,tip],.00085*k,leaves[0],4)
  for j in (-1,1):
   t=a+j*u(.2,1.1);v=V((cos(t),sin(t),u(-.9,1.4)));w=V((-sin(t),cos(t),u(-.5,.5)))
   p=tip-V((0,0,.02*k))*(j==1);l=k*u(.03,.067);vs=[]
   for f1,fac in [(0,.01),(.32,.19),(.64,.21),(1,.01)]:
    for g in (-1,0,1):vs.append(p+l*(v*f1+w*g*fac+V((0,0,.53*f1-.75*f1*f1+.27*abs(g)*fac))))
   mesh('Leaf',vs,[(q,q+1,q+4,q+3) for q in (0,1,3,4,6,7)],R.choice(leaves),0,True)
motion('01  /  Shell')
B(-3.4,3,0,.08,0,2.76,wall,0);B(-3.4,3,-7,.1,2.7,2.8,ceil,0);B(-3.45,-3.3,-7,0,0,2.7,wall,0)
B(-3.4,3,-7,0,-.12,-.026,inside,0)
for j in range(36):
 y=-.094-j*.188;x=-5.28+u(0,1.92)
 while x<3:
  c=R.choice(['cda47b','cfa780','d3ab80','d1a47b','d7ad86','cca17b'])
  box(x+.99,y,-.013,1.9799,.18799,.026,mat('European oak',c,.047,12),.00034);x+=1.98
B(2.91,3,-.67,0,0,2.71,wall);B(2.91,3,-6,-.67,2.44,2.71,wall)
B(2.91,3,-6,-.67,0,.046,cream)
for y in [-.7,-1.6,-1.67,-2.6,-3.53,-4.46]:box(2.955,y,1.25,.094,.053,2.43,white,.003)
for z in [.087,2.404]:box(2.956,-3,z,.097,4.65,.06,white,.003)
box(2.892,-1.61,1.06,.04,.026,.217,iron,.011)
B(3.09,5,-6,0,-.05,0,grout)
for z in [1.06,.17]:box(3.69,-2.5,z,.044,5,.045,steel)
for y in [-.78,-1.54,-2.4,-3.3]:box(3.69,y,.54,.03,.03,1.08,steel)
plant(3.33,-.945,0,2.9,80)
for i in range(56):
 x=u(5,12);y=u(-9,1);z=u(-1.7,1.43)
 box(x,y,z-3,.73,.88,6,mat('Distant city',R.choice(['cfdad5','ebebe4','bfcacb'])),0)
B(13,13.1,-16,3,-5,12,sky,0)
for y in [-1.03,-1.49]:box(-.23,y,2.699,5.88,.014,.006,led)
# appliances left in place
motion('02  /  Refrigerator')
B(-3.26,-2.464,-.644,-.022,.045,2.207,iron,.028)
for a,c in [(.05,1.36),(1.372,2.21)]:
 B(-3.26,-2.464,-.735,-.626,a,c,steel,.029)
 B(-3.226,-2.495,-.738,-.701,1.329,1.399,black,.014)
box(-2.85,-.739,2.08,.102,.003,.014,chrome)
# unfinished services
motion('03  /  Existing fittings',end=5.04)
for x,z in [(-1.24,.53),(-1.04,.53),(.88,.44),(.89,1.89),(-2.04,1.22),(2.56,.62)]:
 cyl(x,0,z,.031,.012,inside,24,'Y');cyl(x,-.012,z,.022,.037,steel,24,'Y');cyl(x,-.05,z,.016,.002,hole,24,'Y')
for x in [-1.58,-.85,.04,.78,1.51,2.25]:
 for z in [1.64,2.39]:cyl(x,0,z,.005,.001,hole,10,'Y')
# drafting lines
def stroke(p,q,t,d=.58,thin=.0026,stop=5.65):
 a=V(p);w=V(q)-a;dims=[thin*2]*3;ax=max(range(3),key=lambda i:abs(w[i]));dims[ax]=abs(w[ax]);sc=[1]*3;sc[ax]=0
 motion('04  /  Pencil',t,d,scale=sc,anchor=p,end=stop,draw=True);box(*(a+w*.5),*dims,line,0)
for z,t in [(.12,.84),(.9,.55),(.866,.81),(1.50,1.2),(2.652,1.02)]:
 stroke((-2.414,-.008,z),(2.906,-.008,z),t,1.25)
for i,x in enumerate([-2.41,-1.66,-1.14,-.62,-.1,.39,1.23,1.77,2.28,2.89]):
 t=1.14+i*.087
 stroke((x,-.008,.025),(x,-.008,2.68 if i in (0,1,9) else .92),t,.5)
 stroke((x,-.008,.9),(x,-.61,.9),t+.33,.32,stop=4.6)
 stroke((x,-.61,.12),(x,-.61,.9),t+.55,.38,stop=4.42)
for z in [.12,.866,.9]:stroke((-2.41,-.61,z),(2.885,-.61,z),2.01+(z*.18),.97,stop=4.48)
for i,x in enumerate([-2.41,-2.04,-1.66,-1.075,-.49,-.09,.31,.835,1.36,1.76,2.16,2.53,2.89]):
 t=1.63+.065*i
 stroke((x,-.009,2.65),(x,-.009,1.49),t,.51)
 for z in [1.5,2.65]:stroke((x,-.008,z),(x,-.38,z),t+.18,.37,stop=6.29)
 stroke((x,-.38,2.65),(x,-.38,1.5),t+.45,.53,stop=6.32)
for z in [1.5,2.65]:stroke((-2.41,-.38,z),(2.89,-.38,z),2.37,1.03,stop=6.32)
stroke((-1.66,-.38,2.07),(-.49,-.38,2.07),2.68,.58,stop=6.05)
# base
motion('05  /  Plinth',3.28,.76,scale=(0,1,1),anchor=(-2.41,0,0))
B(-2.424,2.265,-.534,-.01,.001,.126,black)
def base(a,c,t,drawers=False):
 motion('06  /  Case',t,.69,scale=(1,1,.01),anchor=(0,0,.12))
 B(a,c,-.565,-.026,.12,.862,inside)
 for x in [a+.0096,c-.0096]:B(x-.009,x+.009,-.586,-.563,.12,.86,cream)
 spans=[(.123,.349),(.386,.594),(.632,.838)] if drawers else [(.123,.838)]
 for lo,hi in spans:B(a,c,-.581,-.564,hi-.014,hi+.035,groove)
 for j,(lo,hi) in enumerate(spans):
  motion('07  /  Drawer' if drawers else '07  /  Front',t+.49+j*.085,.62,(0,-.74,-.055),scale=(1,.35,.001),anchor=(0,-.602,lo))
  B(a+.002,c-.002,-.606,-.583,lo,hi,cream,.002)
for i,(a,c) in enumerate(zip([-2.406,-1.66,-1.14,-.62,-.1,1.23,1.75],[-1.68,-1.14,-.62,-.1,.39,1.75,2.264])):base(a,c,3.52+i*.135,i in (0,4))
motion('08  /  Range',4.54,.89,(0,-.97,0),scale=(1,.18,0),anchor=(0,-.604,.12))
B(.39,1.23,-.605,-.01,.12,.862,cream)
B(.455,1.165,-.616,-.605,.154,.821,steel,.006)
B(.499,1.121,-.622,-.614,.216,.64,obs,.004)
B(.47,1.15,-.621,-.615,.704,.808,black)
for x in [.571,1.049]:
 cyl(x,-.62,.756,.036,.021,chrome,40,'Y');cyl(x,-.642,.756,.031,.003,iron,40,'Y')
 box(x,-.649,.776,.003,.003,.015,white)
 box(x,-.647,.662,.044,.055,.028,black,.003)
box(.81,-.679,.664,.601,.032,.035,steel,.005)
for i in range(2):box(.81,-.623,.343+.123*i,.521,.001,.003,steel)
for i in range(2):box(.81,-.624,.338+.123*i,.526,.001,.002,black)
box(.81,-.625,.243,.055,.001,.006,steel)
for i in range(5):box(.79+i*.01,-.624,.755,.004,.001,.009,led)
motion('09  /  Laundry',4.84,.87,(0,-.86,0),scale=(1,.22,0),anchor=(0,-.604,.013))
B(2.278,2.884,-.611,-.016,.018,.855,white,.015)
for r,d,m in [(.243,.02,steel),(.224,.039,chrome),(.204,.044,black),(.164,.047,obs)]:cyl(2.58,-.605,.395,r,d,m,80,'Y')
cyl(2.58,-.614,.763,.047,.029,steel,48,'Y');box(2.763,-.613,.769,.163,.012,.065,iron)
box(2.39,-.614,.752,.172,.015,.023,cream)
# tile
tiles=[mat('Celadon',c,.105,5) for c in ['859888','91a397','889d8e','879a8c','94a494','8a9f91']]
motion('10  /  Backsplash',4.48,.72,scale=(1,1,0),anchor=(0,0,.893))
B(-1.66,2.89,-.011,0,.86,1.68,grout)
for i in range(65):
 x=-1.625+i*.07
 motion('10  /  Celadon',4.59+.013*i,.51,(0,-.18,0),scale=(1,1,.01),anchor=(0,0,.89))
 for j in range(3):box(x,-.017,1.03+.26*j,.0686,.013,.2587,R.choice(tiles),.0023)
# stone with true sink opening
motion('11  /  Nero',5.19,.92,(0,-.21,.42),scale=(1,1,.04),anchor=(0,0,.9))
for a,c,v,w in [(-1.66,-1.32,-.645,-.025),(-.848,2.895,-.645,-.025),(-1.32,-.848,-.645,-.542),(-1.32,-.848,-.187,-.025)]:
 B(a,c,v,w,.865,.912,onyx,.0006)
B(-1.66,2.892,-.049,-.023,.912,1.045,onyx)
for a,c,v,w in [(-1.327,-1.306,-.549,-.18),(-.862,-.841,-.549,-.18),(-1.306,-.862,-.549,-.528),(-1.306,-.862,-.201,-.18)]:
 B(a,c,v,w,.838,.915,steel,.002)
B(-1.318,-.847,-.538,-.191,.852,.864,black)
B(-1.297,-.866,-.538,-.520,.884,.889,chrome,.001)
B(-1.304,-.865,-.21,-.194,.888,.892,chrome,.001)
# joinery
motion('12  /  Oak surround',5.18,.97,scale=(1,1,0),anchor=(0,0,.13))
for x in [-2.422,-1.67]:B(x-.01,x+.01,-.614,0,.114,2.696,oak)
B(-2.412,-1.68,-.029,0,.857,2.65,oak)
for z in [.866,1.325,1.697,2.68]:B(-2.413,-1.68,-.606,0,z-.012,z+.012,oakh)
B(-3.3,-2.43,-.596,0,2.654,2.697,oakh)
B(-3.3,-2.43,-.566,0,2.301,2.654,cream)
B(-2.409,-1.68,-.545,0,1.715,2.666,inside)
B(-2.409,-1.68,-.574,-.52,1.712,1.777,groove)
for i in range(2):
 motion('12  /  Tower doors',6.14+i*.083,.67,(0,-.57,-.01),scale=(1,1,0),anchor=(0,0,2.663))
 B(-2.41+.365*i,-2.049+.365*i,-.602,-.573,1.755,2.663,cream)
motion('12  /  Microwave',6.32,.78,(0,-.88,0),scale=(1,.18,0),anchor=(0,-.604,.891))
B(-2.371,-1.728,-.599,-.148,.891,1.281,iron,.009)
B(-2.365,-1.86,-.611,-.598,.9,1.271,obs,.006)
B(-2.316,-1.899,-.613,-.611,.975,1.219,black)
B(-1.86,-1.731,-.613,-.596,.902,1.271,steel)
B(-1.842,-1.75,-.618,-.612,1.183,1.234,black)
for i in range(5):box(-1.817+.01*i,-.6182,1.206,.004,.002,.005,steel)
box(-2.073,-.617,.938,.051,.001,.004,steel)
for i in range(4):
 for j in range(3):cyl(-1.829+j*.031,-.615,1.146-i*.032,.009,.003,groove,16,'Y')
motion('13  /  Pelmet',5.57,.81,scale=(0,1,1),anchor=(-1.66,0,0))
B(-1.66,2.89,-.378,-.013,2.656,2.696,oakh)
for i,(a,c,z) in enumerate([(-.49,.31,1.5),(.31,1.36,1.685),(1.36,2.16,1.5),(2.16,2.89,1.5)]):
 t=5.77+i*.17
 motion('14  /  Upper carcass',t,.72,scale=(1,1,.01),anchor=(0,0,2.655))
 B(a,c,-.338,-.024,z,2.655,inside)
 B(a,c,-.365,-.026,z,z+.043,groove)
 if i==1:
  B(.32,1.348,-.39,-.024,1.618,1.684,steel)
  B(.417,1.257,-.345,-.05,1.614,1.618,iron)
 if i==2:
  for x in [a+.0096,c-.0096]:box(x,-.205,2.096,.02,.406,1.19,oak)
  B(a,c,-.41,-.03,2.655,2.70,oakh);B(a,c,-.41,-.03,1.481,1.503,oakh)
 for j in range(2):
  motion('15  /  Upper fronts',t+.48+j*.11,.67,(0,-.67,-.057),scale=(1,1,0),anchor=(0,0,2.653))
  x=a+(c-a)*(.25+j*.5);w=(c-a)*.5-.004
  if i==2:
   x+=.009 if not j else -.009;w-=.021
   box(x,-.366,2.079,w,.022,1.144,hole)
   for dx in [-1,1]:box(x+dx*(w/2-.032),-.391,2.079,.064,.026,1.144,cream)
   for k in range(12):box(x,-.391,1.54+k*.098,w-.128,.026,.066,cream)
  else:box(x,-.355,(z+.043+2.653)*.5,w,.026,2.653-z-.043,cream,.002)
motion('16  /  Display',5.59,.95,(0,-.3,0),scale=(1,1,.01),anchor=(0,0,2.655))
B(-1.66,-.49,-.038,-.023,1.5,2.655,oak)
for x in [-1.645,-.505]:box(x,-.201,2.077,.03,.349,1.156,oak)
for z in [1.517,2.076,2.638]:
 B(-1.66,-.49,-.369,-.032,z-.016,z+.016,oakh)
 B(-1.66,-.49,-.379,-.365,z-.016,z+.016,black)
 if z>2:B(-1.625,-.526,-.104,-.093,z-.027,z-.016,led)
for x,axis in [(-1.66,1),(-.49,-1)]:
 motion('20  /  Fluted glass',8.45 if axis==1 else 8.88,1.84,anchor=(x,-.393,2.651),rot=-axis*(1.14 if axis==1 else .92))
 mid=x+.2925*axis
 for a in [x+.02*axis,x+.581*axis]:box(a,-.393,2.077,.039 if a==x+.02*axis else .007,.032,1.155,black,.0012)
 for z in [1.52,2.635]:box(mid,-.393,z,.579,.032,.04,black,.0012)
 box(mid,-.392,2.079,.558,.006,1.08,glass,.0004)
# glassware
def wine(x,y,z,k=1):
 lathe(x,y,z,[(a*k,h*k) for a,h in [(.002,0),(.045,.001),(.041,.004),(.013,.006),(.0044,.012),(.0038,.115),(.006,.125),(.023,.131),(.041,.154),(.049,.181),(.05,.205),(.044,.25),(.041,.25),(.047,.205),(.046,.181),(.039,.155),(.022,.135),(.003,.131)]],clear,48)
def bottle(x,y,z,m,k):
 lathe(x,y,z,[(r*k,h*k) for r,h in [(.001,.001),(.039,.001),(.045,.009),(.045,.184),(.042,.196),(.021,.211),(.014,.229),(.014,.28)]],m,48)
 cyl(x,y,z+.25*k,.016*k,.032*k,black);cyl(x,y,z+.244*k,.015*k,.005*k,brass)
 if m==amber:
  cyl(x,y,z+.052*k,.0456*k,.109*k,cream,48)
  for h in [.062,.067,.143]:cyl(x,y,z+h*k,.0459*k,.0015*k,brass)
  box(x,y-.046*k,z+.116*k,.042*k,.001,.005,inside)
  box(x,y-.046*k,z+.098*k,.023*k,.001,.002,inside)
for i in range(6):
 x=-1.531+.163*i+(i>=3)*.075
 motion('17  /  Stemware',6.53+i*.079,.55,(0,-.349,.042),scale=(.1,.1,.1),anchor=(x,-.222,2.093))
 wine(x,-.222,2.093,1.23 if i<3 else 1.06)
for i in range(2):
 motion('17  /  Reserve',6.75+i*.12,.52,(0,-.317,.037),scale=(.15,.15,.15),anchor=(-1.519+.138*i,-.249,1.534));bottle(-1.519+.138*i,-.249,1.534,amber,1.13)
for i in range(4):
 motion('17  /  Tumblers',6.99+i*.075,.47,(0,-.285,.038),scale=(.15,.15,.15),anchor=(-1.23+i*.114,-.232,1.534))
 for y in [-.232]:
  lathe(-1.23+i*.114,y,1.534,[(.001,0),(.04,0),(.041,.004),(.045,.151),(.042,.151),(.038,.01),(.001,.01)],clear,36)
motion('17  /  Shelf greenery',7.21,.51,(0,-.431,.056));plant(-.694,-.215,1.534,.92,64)
# tap
motion('18  /  Brassware',6.01,.69,scale=(1,1,0),anchor=(0,0,.912))
x=-1.102;y=-.128
cyl(x,y,.913,.026,.013,chrome);cyl(x,y,.918,.019,.182,chrome)
pipe([(x,y,1.08)]+[(x,y-.116+.116*cos(pi*i/32),1.263+.116*sin(pi*i/32)) for i in range(33)]+[(x,y-.232,1.189)],.011,chrome,20)
cyl(x,y-.232,1.137,.015,.092,steel);cyl(x,y-.232,1.136,.015,.009,chrome)
cyl(x+.069,y,.916,.018,.09,chrome);cyl(x+.069,y,1.006,.005,.078,chrome)
pipe([(x,y,1.061),(x+.102,y,1.061),(x+.116,y,1.058),(x+.12,y,1.047),(x+.12,y,1.019)],.009,chrome,18)
cyl(x+.12,y,1.013,.012,.018,steel)
cyl(x+.125,y,.914,.017,.041,chrome);cyl(x+.125,y,.954,.009,.044,steel)
cyl(2.013,-.042,1.226,.033,.053,chrome,28,'Y')
pipe([(2.013,-.083,1.226),(2.013,-.135,1.226),(2.013,-.135,1.31),(2.013,-.268,1.31),(2.013,-.268,1.245)],.009,chrome)
# cooktop
motion('18  /  Gas hob',6.24,.58,(0,0,.23),scale=(1,1,.4),anchor=(0,0,.913))
B(.374,1.246,-.575,-.072,.913,.93,obs,.005)
for x in [.533,.81,1.087]:
 for y in [-.204,-.437]:
  if x==.81:
   if y<-.4:continue
   y=-.317
  r=.078 if x==.81 else .058
  cyl(x,y,.93,r,.016,steel);cyl(x,y,.945,r*.98,.011,iron)
  for j in range(4):
   a=j*pi/2
   box(x+.08*cos(a),y+.08*sin(a),.969,.088,.011,.016,iron,.003,a)
   box(x+.117*cos(a),y+.117*sin(a),.948,.012,.011,.04,iron,.002)
for i in range(5):cyl(.689+i*.059,-.53,.93,.018,.024,steel)
# styling
motion('19  /  Chopping boards',6.55,.692,(0,-.07,.11),scale=(1,1,.1),anchor=(0,0,.914))
box(.083,-.088,1.107,.233,.024,.39,honey,.011,-.12)
box(.083,-.088,1.329,.049,.024,.116,honey,.01)
cyl(.083,-.103,1.36,.009,.002,inside,20,'Y')
cyl(-.036,-.128,1.08,.167,.025,oakh,72,'Y');box(-.036,-.141,1.249,.045,.023,.158,oakh,.01)
cyl(-.036,-.154,1.302,.009,.002,hole,24,'Y')
bottle(.131,-.221,.913,green,.81)
box(-.646,-.369,.924,.39,.362,.022,honey,.01)
for x in [-.744,-.648]:
 cyl(x,-.225,.937,.033,.137,white);cyl(x,-.225,1.073,.011,.033,black)
 box(x+.012,-.225,1.106,.045,.011,.007,black)
 for z in [1.015,1.025,1.037]:box(x,-.2585,z,.027,.002,.002,inside)
for i,x in enumerate([1.344,1.439]):
 lathe(x,-.233,.913,[(.031,0),(.035,.008),(.028,.02),(.018,.121),(.024,.151),(.023,.169),(.011,.175),(.025,.18),(.03,.20),(.021,.224),(.005,.226)],honey)
box(2.562,-.246,.959,.337,.308,.092,oakh,.008)
for i in range(4):box(2.56+u(-.01,.01),-.25,1.026+.041*i,.312,.286,.042,white,.02,u(-.04,.04))
for i,(x,y,z,k) in enumerate([(-1.5,-.256,.914,1.14),(.288,-.162,.914,.93),(-2.231,-.417,1.339,.94)]):
 motion('19  /  Greenery',7.12+i*.18,.68,(0,0,.065),scale=(.01,.01,.01),anchor=(x,y,z));plant(x,y,z,k)
motion('19  /  Books',7.37,.64,(0,-.43,.06))
for i in range(3):box(-1.909,-.421,1.355+.031*i,.281-.012*i,.177,.03,[cream,groove,cream][i],.002,u(-.069,.069))
for i in range(2):pipe([(-1.91+.045*cos(t)+i*.036,-.434+.043*sin(t)*i,1.473+.044*sin(t)*(1-i)) for t in np.linspace(0,2*pi,41)],.013,honey)
motion('21  /  Cove lighting',7.21,.715,scale=(0,1,1),anchor=(-2.41,0,0))
for a,c,z in [(-1.656,.31,1.497),(.31,1.36,1.614),(1.36,2.889,1.48),(-2.407,-1.68,1.685),(-2.407,-1.68,1.313)]:
 box((a+c)*.5,-.17 if a>-2 else -.26,z,c-a,.015,.007,led)
def ease(a):
 a=max(0,min(1,a));return a*a*(3-2*a)
camera=obj('Story • 36',b.data.cameras.new('Perspective'));s.camera=camera;camera.data.sensor_fit='VERTICAL';camera.data.sensor_height=36
def shot(t):
  q=ease(t/9)
  p=(-3.21+.18*q,-4.18+.365*q,1.265+.046*q,.11-.698*q,-.33,1.265+.046*q,24.8+4.4*q)
  end=(-3.087,-3.947,1.299,-.530,-.33,1.299,28.85)
  k=ease((t-4.55)/(7.958333-4.55))
  a=[v+(w-v)*k for v,w in zip(p,end)]
  return a[:3],a[3:6],a[6]
for t,n in [(0,'Chalk'),(.55,'Sketch'),(3.28,'Plinth'),(5.19,'Granite'),(7.29,'Crystal'),(7.5,'Light'),(8,'Room')]:s.timeline_markers.new(n,frame=1+round(24*t))
def write(arr,dtype='f'):out.write(np.asarray(arr,dtype=dtype).tobytes())
def wi(*a):write(a,'i')
def pose(i,t):
 o,start,d,de,sc,anc,rot,stop,draw=roots[i];r=1-ease((t-start)/d)
 if rot: 
  k=1-ease((t-7.31)/.64);de=V((0,0,0));a=V((1,1,1-k));v=7.31<t;r=0
 else:
  a=V((1,1,1)).lerp(sc,r)
  de=de*r;v=t>start and t<stop
 if draw:a=a.lerp(sc,ease((t-stop+.36)/.36))
 if not v:a=V((0,0,0))
 angle=r*rot
 tr=anc+de-Matrix.Rotation(angle,3,'Z')@(a*anc)
 return tr,angle,a
with open('k.bin','wb') as out:
 wi(len(mats),len(roots),len(parts));write(mats)
 for i,o in parts:
  m=o.data;m.calc_loop_triangles();tri=m.loop_triangles;wi(i,m.materials[0]['idx'],len(m.vertices),len(tri))
  v=np.empty(len(m.vertices)*3,'f');m.vertices.foreach_get('co',v);write(v)
  ids=np.empty(len(tri)*3,'i');tri.foreach_get('vertices',ids);write(ids,'i')
  if m.polygons[0].use_smooth:
   m.vertices.foreach_get('normal',v);write(v.reshape(-1,3)[ids])
  else:
   v=np.empty(len(tri)*3,'f');tri.foreach_get('normal',v);write(np.repeat(v.reshape(-1,3),3,axis=0))
 last={}
 for f in range(360):
  t=f/24;pos,aim,l=shot(t)
  write([*pos,*aim,l])
  camera.location=pos;camera.rotation_euler=(V(aim)-V(pos)).to_track_quat('-Z','Y').to_euler();camera.data.lens=l
  camera.keyframe_insert('location',frame=f+1);camera.keyframe_insert('rotation_euler',frame=f+1);camera.data.keyframe_insert('lens',frame=f+1)
  for i,(o,*_) in enumerate(roots):
   tr,angle,a=pose(i,t+ease((t-6.3)/1.65)*.1);v=(*tr,angle,*a)
   write(v)
   if v!=last.get(i):
    if i in last:
     for ch in ['location','rotation_euler','scale']:o.keyframe_insert(ch,frame=f)
    o.location=tr;o.rotation_euler[2]=angle;o.scale=a
    for ch in ['location','rotation_euler','scale']:o.keyframe_insert(ch,frame=f+1)
    last[i]=v
print('geometry',len(parts),len(roots))
s.frame_set(360)
for area in b.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False;area.spaces.active.shading.color_type='MATERIAL'
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Opus-Kitchen.blend'),compress=True)
