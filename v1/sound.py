import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
from scipy.io.wavfile import write
sr=48000
n=sr*15
rng=np.random.default_rng(470)
u=rng.uniform
pi=np.pi
out=np.zeros((n,2))
def tlen(d):return np.arange(round(d*sr))/sr
def band(x,f,ty='bandpass',order=2):return sosfilt(butter(order,f,ty,fs=sr,output='sos'),x)
def noise(t,lo,hi):
 a=band(rng.normal(size=t.size),[lo,hi]);return a/(np.std(a)+1e-8)
def put(t,sig,pan=0):
 i=round(t*sr);end=min(n,i+len(sig))
 if i>=n:return
 out[i:end]+=np.outer(sig[:end-i],np.sqrt(np.array([1-pan,1+pan])*.5))
def key(note):return 440*2**((note-69)/12)
def pluck(at,note,vol=.12,dec=.95,pan=0,soft=0):
 f=key(note);a=tlen(min(4.8,dec*6));x=np.zeros_like(a)
 for j,v in enumerate([1,.39,.166,.056,.032,.021,.016,.006]):
  k=j+1;freq=f*k*(1+.000125*k*k)
  start=u(-.15,.15)
  y=np.sin(2*pi*freq*a+start)+.59*np.sin(2*pi*(freq*1.002)*a+start)
  x+=v*y*np.exp(-a*(1+.53*j)/dec)
 x*=.61*(1-np.exp(-a/(.005+soft*.075)))
 x+=noise(a,670,1760)*.028*np.exp(-a/.019)*np.minimum(900*a,1)
 put(at,vol*x,pan)
def pad(at,notes,vol,d):
 t=tlen(d);e=np.sin(np.pi*t/d)**1.66
 for i,k in enumerate(notes):
  f=key(k)
  for p in [-1,1]:
   x=sum(np.sin(2*pi*t*f*m*(1+p*.0015)+u(0,6.28)+.048*np.sin(2*pi*t*.57))*(1/m**2) for m in (1,2,3))
   put(at,x*e*vol,p*.66)
def wood(at,f=139,v=.18,p=0):
 t=tlen(.45);x=0
 for a,h,d in [(1,1,.061),(1.66,.71,.039),(2.28,.38,.024),(3.374,.33,.017),(6.38,.24,.012),(10.17,.21,.007)]:
  x+=h*np.sin(2*pi*f*a*t+1.5*(1-np.exp(-t*90)))*np.exp(-t/d)
 x+=noise(t,460,3900)*np.exp(-t/.012)*.22
 put(at,x*v*np.minimum(t*1800,1),p)
def brush(at,d,v,p,lo=190,hi=1780):
 t=tlen(d);y=noise(t,lo,hi)
 env=np.sin(pi*t/d)**1.58
 put(at,y*env*v*(.85+.12*np.sin(2*pi*t*8.2)),p)
def tick(at,f,v,p,dec=.25):
 t=tlen(1.63);env=(1-np.exp(-t*1500))
 y=sum(a*np.sin(2*pi*t*f*k)*np.exp(-t/(dec*life)) for k,a,life in [(1,1,1),(1.003,.55,.85),(2.674,.26,.46),(4.06,.057,.19)])
 put(at,v*y*env,p)
# Air and paper
for p in [-.78,.78]:
 t=tlen(15);put(0,noise(t,80,625)*.0037+noise(t,3000,10500)*.00075,p)
for i,(a,d) in enumerate([(.54,.58),(1.16,.29),(1.51,.366),(1.96,.19),(2.16,.341),(2.58,.58),(3.206,.17)]):
 t=tlen(d);v=np.interp(t,np.linspace(0,d,round(95*d)),u(.35,1.15,round(95*d)))
 env=np.sin(pi*t/d)**.55
 x=(noise(t,2400,7800)*.013+noise(t,730,1840)*.015+noise(t,4050,4550)*.003)*v*env
 pan=(-.44 if i%2==0 else .35)
 put(a,x,pan);wood(a,621,.016,pan)
# Tonal bed
pad(0,[45,52,59,62],.015,5.52);pad(3.04,[41,48,57,64],.018,5.38)
pad(6.13,[38,45,53,60],.017,5.27);pad(8.68,[43,50,57,64],.015,4.46)
pad(10.95,[36,48,55,62,64],.018,4.42)
for at,note,v,dec,pan in [
 (.172,52,.106,1.21,-.21),(.258,59,.066,.89,.21),(.95,64,.052,.87,.42),
 (1.756,69,.065,.99,-.18),(2.54,67,.057,.76,.14),(2.935,62,.073,.71,-.19),
 (3.34,41,.152,1.48,0),(3.39,57,.101,.9,-.25),(3.45,60,.072,1.0,.29),
 (4.13,64,.069,.75,.21),(4.93,67,.065,.61,-.28),(5.328,69,.067,.77,.02),
 (5.735,72,.075,.82,.34),(6.118,38,.17,1.22,0),(6.163,53,.086,1.16,-.16),(6.234,60,.072,1.04,.25),
 (6.93,64,.068,.95,.11),(7.33,65,.059,.81,-.19),(7.73,69,.081,1.2,.1),
 (8.527,55,.083,.91,-.22),(8.589,62,.071,1.15,.32),(8.94,71,.065,1.15,.08),
 (9.73,69,.047,1.17,-.27),(10.53,67,.042,1.06,.32),
 (11.538,36,.179,1.61,0),(11.58,55,.107,1.43,-.15),(11.648,64,.072,1.41,.21),
 (11.73,71,.049,1.19,-.29),(12.34,74,.051,1.15,.21),(13.129,67,.052,1.12,-.05)]:
 pluck(at,note,v,dec,pan,.041 if note<70 else .084)
# Carcasses and cupboards
brush(3.18,.88,.038,-.23,77,622)
for i in range(7):
 p=-.63+i*.204
 brush(3.52+i*.135,.61,.008,p,130,920)
 wood(4.19+i*.135,103+i*11,.045,p)
 wood(4.61+i*.135,162+i*13,.038,p)
for i in range(14):tick(5.044+i*.063,u(1630,2490),.007,-.55+.082*i,.036)
brush(5.165,.926,.034,.15,53,514)
wood(6.079,76,.124,.02);wood(6.131,107,.044,-.07)
for i in range(4):
 p=-.45+.276*i
 brush(5.8+i*.17,.73,.012,p,100,881);wood(6.49+i*.17,136+i*7,.042,p)
 brush(6.34+i*.17,.61,.012,p);wood(6.994+i*.17,205+i*14,.04,p)
for j in [0,2,5]:tick(7.07+.079*j,key(88+j),.013,-.32+j*.12,.118)
wood(7.462,278,.039,-.15);wood(7.856,313,.021,.12)
brush(8.024,.493,.013,0,110,1130)
brush(8.47,1.72,.007,-.33,148,670);brush(8.94,1.693,.009,.42,130,780)
tick(8.86,key(95),.018,.12,.38)
for a,p in [(10.28,-.34),(10.713,.34)]:
 wood(a,199,.062,p);wood(a+.023,400,.022,p);tick(a+.012,key(91 if p<0 else 88),.012,p,.263)
brush(11.124,.886,.015,.12,72,720)
tick(11.562,key(84),.009,-.14,.53)
# Room return
dry=out.copy()
for i in range(2):
 t=tlen(1.93)
 ir=band(rng.normal(size=len(t)),[121,5620])*np.exp(-t/.253)
 ir[:900]=0;ir/=np.linalg.norm(ir)
 for delay,amp in [(.027,.28),(.042,.25),(.071,.19),(.102,.16)]:ir[int(sr*(delay+u(-.004,.004)))]+=amp
 out[:,i]+=.227*fftconvolve(dry[:,i]*.57+dry[:,1-i]*.43,ir)[:n]
 out[:,i]=band(out[:,i],34,'highpass')
t=tlen(15)
out*=np.minimum(1,t/.12)[:,None]*np.minimum(1,(15-t)/1.19)[:,None]**1.37
out=np.tanh(1.8*out)
out*=.839/np.max(abs(out))
write('Room.wav',sr,np.int16(out*32767))
