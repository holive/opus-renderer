"""Second reconstructed view. The lighting and wood finish are assigned once."""
from build import *
cam.set_view(918.344,37.51295,-2.2039,-1.03525,1.50979,540,692.96)
group('01   Wall and returns')
y=1.0769;x=-2.475;w=.79586
B(-4,2,-1,2.8,-.04,0,white)
B(-4,2,-1,2.8,2.69,2.74,wall)
B(-2.517,1.5,y+.046,y+.121,0,2.71,cream)
B(-2.519,-2.47,y-.046,y+.102,0,2.68,inox)
for z in [.489,1.34,2.213,2.626]:
 cyl(-2.494,y-.048,z,.017,.005,iron,24,'Y')
group('02   White oak wall panels')
oak=mat('Natural oak','dbb98e',.035,2,finish='oak')
aperture=mat('Dark aperture','26272b')
for j in range(4):
 a=x+w*j+.004;c=a+w-.008
 if j!=1: panel(a,c,.003,2.47,y,.038,oak,.0012)
 else:
  panel(a,-1.187,.003,2.47,y,.038,oak,.0003)
  panel(-1.039,c,.003,2.47,y,.038,oak,.0003)
  panel(-1.187,-1.039,.003,2.07,y,.038,oak,.0002)
  panel(-1.187,-1.039,2.189,2.47,y,.038,oak,.0002)
  panel(-1.189,-1.038,2.068,2.191,y+.041,.003,aperture)
 box(a-.004,y+.018,1.23,.008,.013,2.452,wood)
group('03   Socket and service loops')
yellow=mat('Yellow wire','f0be14')
cord=mat('Sheathing','12151b',.037)
brass=mat('Copper tubing','b6804a',.6,9)
panel(-1.838,-1.735,.455,.611,y-.011,.015,white,.007)
cyl(-1.78,y-.011,.531,.013,.048,cord,24,'Y')
def arc(points,r,m):
 path=[]
 p=[points[0]]+points+[points[-1]]
 for i in range(1,len(p)-2):
  a,b,c,d=[V(j) for j in p[i-1:i+3]]
  for j in range(10):
   t=j/10
   path.append((2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)*.5)
 pipe(path,r,m)
def loop(points,r,m,offset=.026):
 arc([cam.hit(a/.75,b/.75,1,y-offset) for a,b in points],r,m)
loop([(128,831),(107,841),(90,874),(105,948),(77,984),(-8,1028),(-21,1040)],.006,cord,.057)
for i in range(3):
 pipe([cam.hit((239+31*cos(t*.066)+i*2.9)/.75,(104+21*sin(t*.066)-11*cos(t*.066)+i*2)/.75,1,y-.037-i*.005) for t in range(99)],.005,deep if i==2 else cord)
loop([(230,89),(253,72),(267,41),(279,-10),(275,-32)],.005,cord)
loop([(233,125),(262,133),(285,163),(283,226),(268,253)],.004,deep)
cyl(-1.133,y+.038,2.13,.031,.046,grey,32,'Y')
cyl(-1.133,y-.004,2.13,.019,.03,iron,32,'Y')
cyl(-1.133,y-.033,2.13,.013,.096,brass,32,'Y')
cyl(-1.133,y-.13,2.13,.008,.002,coal,32,'Y')
loop([(324,201),(311,200),(298,226),(297,297),(315,396),(307,412),(295,415)],.009,cord,.045)
loop([(303,211),(286,240),(270,297),(266,356),(257,403),(241,423)],.0037,yellow,.034)
loop([(305,203),(269,273),(270,342),(262,400),(248,424),(226,433)],.0028,coal,.027)
for i,m in enumerate([coal,deep,ink]):
 loop([(305,412),(292,416),(269,423+i*7),(245,415+i*9),(232+i*10,418+i*11)],.0024,m,.041)
angled(-1.396,y-.05,2.359,.03,.012,.108,cream,ry=-.18)
write_scene('Oak-Panel')
