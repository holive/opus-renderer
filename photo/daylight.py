"""Generate a linear analytic sky for the reproducible dome test, no photo required."""
import numpy as np
import sys

def sky(path, w=1024):
    h=w//2
    lon=((np.arange(w)+.5)/w-.5)*2*np.pi
    lat=((np.arange(h)[:, None]+.5)/h-.5)*np.pi
    x,y,z=np.broadcast_arrays(np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat))
    sun=np.exp((.93238*x+.14722*y+.33*z-1)/.012)
    horizon=np.exp(-(z/.22)**2)
    base=np.array([.32,.48,.81])*(1-.36*z[...,None])
    base+=horizon[...,None]*[.63,.56,.39]
    base[z<0]=[.24,.202,.154]
    rgb=base+sun[...,None]*[16.0,12.7,8.5]
    with open(path,'wb') as out:
        out.write(f'PF\n{w} {h}\n-1\n'.encode())
        rgb.astype('<f4').tofile(out)

if __name__=='__main__':
    sky(sys.argv[1])
