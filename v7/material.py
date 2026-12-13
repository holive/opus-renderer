"""Build a seamless linear modulation, normal slopes and roughness map from a wood sample."""
from PIL import Image, ImageOps
import numpy as np
from scipy.ndimage import gaussian_filter as blur
import sys
# Calibrated sample on the unobstructed right panel of the Opus photograph.
with Image.open(sys.argv[1]) as im:
    rgb=ImageOps.exif_transpose(im).convert('RGB')
    a=np.asarray(rgb.resize((1536,2048)),dtype=np.float32)[210:1920,916:1490]
x=(a@np.array([.2126,.7152,.0722])/255.)**2.2
grain=np.log(np.maximum(x,.01))
grain-=blur(grain,(95,74))
grain=np.clip(grain,-.42,.42)
# Overlap strips in both dimensions.
def join(a,n):
    t=.5-.5*np.cos(np.pi*np.arange(n)/n)
    return np.concatenate([a[-n:]*(1-t[:,None])+a[:n]*t[:,None],a[n:-n]])
g=join(join(grain,174).T,62).T
h=blur(g,.78,mode='wrap')
gy,gx=np.gradient(h)
with open('oak.bin','wb') as f:
    np.array(g.shape,'<i4').tofile(f)
    np.stack([np.exp(g*1.23),gx*.32,gy*.25,.435+.34*h],axis=-1).astype('<f4').tofile(f)
print('Oak texture',g.shape)
