"""Third single-view reconstruction. All geometry and materials are procedural."""
from build import *
cam.set_view(883.33354*4/3,54.62497,-18.12589,.75148,1.37,540,546.47*4/3)
def pick(a,z=.765):
 return cam.hit(a[0]*4/3,a[1]*4/3,2,z)
lime=mat('Warm limestone','d1c7b8',.021,1)
marble=mat('Cream quartzite','e1dace',.064,1)
quartz=mat('Gold inclusion','94877a',.027)
shale=mat('Mineral','b8b3af')
sage=mat('Eucalyptus','41554b',.041)
fabric=mat('Boucle','e7dec9',.018,1)
trim=mat('Sand piping','cdc3b0')
gold=mat('Champagne','b58f54',.127)
pale=mat('Pale veneer','e4d1bc',.022,2)
shade=mat('Blind','dbdada',.021)
black=mat('Powder coat','161414',.033)
group('01  Envelope')
B(-4.05,-3.99,-1,3.2,.006,2.47,shade)
B(-4.02,-3.978,-1,3.2,.005,.024,black)
B(-4.02,-3.963,-1,3.2,2.392,2.44,grey)
B(-4.1,1,2.795,2.88,0,2.46,cream)
B(-4.2,1,-1,3,2.44,2.51,cream)
for i in range(6):
 for j in range(5):
  box(-4.32+i*.916,-.4+j*.914,-.016,.9145,.9125,.032,lime,.0006)
for i in range(12):
 box(-3.954+i*.041,2.75,1.22,.029,.064,2.44,pale,.0017)
for i in range(2):B(-3.449+i*.036,-3.447+i*.036,2.791,2.796,0,2.44,wood)
group('02  Slab and sink base')
B(-1.204,-1.183,.87,1.332,.0,.88,marble)
B(-1.204,.5,.87,1.332,.878,.899,marble)
B(-1.204,.5,1.321,1.344,.898,2.55,marble)
B(-1.179,.5,.932,1.321,.062,.85,deep)
B(-1.183,.45,.896,1.321,.833,.878,pale)
B(-1.182,.5,.968,1.31,0,.084,shale)
def front(a,c,z,t,pulls):
 w=.044
 B(a,c,.918,.941,z,t,sage,.002)
 for x in [a,c-w]:B(x,x+w,.901,.92,z,t,sage,.0013)
 for h in [z,t-w]:B(a+w,c-w,.901,.92,h,h+w,sage,.001)
 for x in pulls:
  cyl(x,.902,t-.038,.006,.017,gold,24,'Y')
  cyl(x,.885,t-.038,.013,.005,gold,32,'Y')
front(-1.175,-.934,.083,.83,[-.966])
front(-.931,-.692,.083,.83,[-.904])
for j in range(3):front(-.689,-.145,.083+.25*j,.329+.25*j,[-.417])
B(-1.074,-1.007,1.309,1.326,.963,1.075,white,.005)
for z in [.995,1.031]:
 for x in [-1.049,-1.032]:cyl(x,1.31,z,.0021,.002,grey,16,'Y')
# Sparse vein paths across stone, in object space.
for j in range(25):
 h=u(.91,2.04);freq=u(3,12);slope=u(-.5,.5)
 path=[]
 for i in range(70):
  x=-1.204+i*.012
  path.append((x,1.32075,h+(x+1.2)*slope+.012*sin(x*freq)+.004*sin(x*48)+u(-.003,.003)))
 pipe(path,u(.00024,.0016),shale if j%3 else quartz,5)
for j in range(10):
 y=u(.95,1.27)
 pipe([(-1.2+j1*.013,y+.017*sin(j1*.21+j)+.002*sin(j1*1.73),.8991) for j1 in range(57)],.00065,shale,6)
box(-.652,1.132,.911,.164,.047,.023,white,.007,.36)
for i in range(6):box(-.697+.015*i,1.116+.0055*i,.923,.005,.014,.001,grey,.0004,.36)
group('03  Workspace')
a,b1,z=cam.hit(478*4/3,182*4/3,1,2.72)
bottom=cam.hit(477*4/3,324*4/3,1,2.72)[2]
B(a,a+1.128,2.72,2.792,bottom,z,black,.007)
B(a+.009,a+1.119,2.719,2.724,bottom+.009,z-.009,mat('Sleeping screen','24242a',.037),.002)
B(-3.941,-1.53,2.34,2.791,.722,.765,pale,.004)
B(-3.489,-2.112,2.42,2.755,.015,.735,pale)
def spline(P,N=6):
 path=[]
 for j in range(len(P)):
  a,b1,c,d=[V(P[i%len(P)]) for i in range(j-1,j+3)]
  for k in range(N):
   t=k/N
   path.append(b1+.5*t*(c-a+t*(2*a-5*b1+4*c-d+t*(3*(b1-c)+d-a))))
 return path
xy=[(201,450),(226,440),(292,425),(395,415),(482,404),(564,407),(563,426),(464,440),(417,449),(388,464),(343,474),(279,475),(225,469),(201,461)]
top=spline([pick(a) for a in xy])
n=len(top)
mesh('Sculpted peninsula',top+[p-V((0,0,.023)) for p in top],[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],marble,.0014)
x,y,z=pick((312,663),0)
cyl(x,y,0,.132,.749,gold,64)
x,y,z=pick((416,399))
cyl(x,y,z,.045,.017,gold);cyl(x,y,z,.004,.174,gold)
lathe(x,y,z+.162,[(.05*cos(j*pi/36),.05*sin(j*pi/36)) for j in range(19)],gold)
x,y,z=pick((453,405))
box(x,y,z+.122,.154,.04,.244,black,.002,-.473)
for i in range(4):box(x-.01,y-.022,z+.119-i*.007,.033+.004*i,.002,.002,cream,.0006,-.473)
group('04  Upholstered chairs')
def chair(x,y,ang,upholstery=fabric,leg=gold):
 def point(r,s,z):return (x+r*cos(ang)-s*sin(ang),y+s*cos(ang)+r*sin(ang),z)
 angled(x,y,.458,.476,.45,.102,upholstery,rz=ang,be=.046)
 for r in [-.183,.183]:
  for s in [-.164,.164]:
   pipe([point(r*1.088,s*1.085,.004),point(r,s,.424)],.0071,leg)
 path=[]
 for j in range(49):
  a=pi*(j/48-.5)
  path.append((.229*sin(a),-.213*cos(a),.802-.139*sin(a)**4))
 v=[];f=[]
 for i,(r,s,h) in enumerate(path):
  for scale,z in [(.88,.398),(1.07,.398),(1.119,h-.03),(1.106,h-.008),(1.055,h),(.989,h),(.936,h-.008),(.905,h-.03)]:
   v.append(point(r*scale,s*scale,z))
  if i:
   for j in range(8):
    k=8*i+j;t=8*i+(j+1)%8
    f.append((k-8,t-8,t,k))
 f.extend([tuple(range(8)),tuple(reversed(range(len(v)-8,len(v))))])
 mesh('Continuous wrap',v,f,upholstery,0,True)
 pipe([point(r*1.083,s*1.083,.449) for r,s,h in path],.008,leg)
 pipe([point(r*1.11,s*1.11,h-.023) for r,s,h in path],.002,trim)
chair(-2.926,1.098,-1.05)
chair(-2.147,1.233,.522)
chair(-3.106,1.723,-2.42)
x,y,z=pick((2,627),0)
cyl(x-.09,y-.049,0,.208,.192,wood)
cyl(x-.09,y-.049,.19,.208,.17,fabric)
group('05  Task chair')
x,y,z=pick((519,481),.657)
angled(x,y,.481,.48,.455,.086,black,rz=1.8,be=.039)
for dx,h,w in [(.197,1.07,.45),(.215,1.288,.326)]:
 angled(x+dx,y,h-.087,.072,w,.211 if w<.4 else .51,coal,ry=.13,rz=.26,be=.034)
for sign in [-1,1]:
 angled(x+.06*sign,y-.248*sign,.674,.245,.051,.026,black,rz=.26,be=.011)
 pipe([(x,y-.222*sign,.468),(x+.06*sign,y-.248*sign,.669)],.014,black)
write_scene('Office')
