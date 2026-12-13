"""Compare a reference with renders from a fixed camera and geometry."""
from PIL import Image,ImageOps
import json,sys
import numpy as np
regions={'full':(0,0,1080,1440),'ceiling':(150,35,510,121),'wall':(23,438,75,240),'utility':(135,464,142,211),'door':(352,493,51,347),'display':(447,343,51,688),'navy':(550,330,184,167),'top':(795,254,227,148),'steel':(874,563,117,150),'sky':(865,740,145,113),'bottom':(844,1008,151,132),'microwave':(590,655,138,66),'ash':(534,742,175,15),'cubby':(609,790,101,109),'panel':(655,968,76,153),'floor':(311,1218,235,160),'loose':(596,1311,278,19)}
def read(path):
 with Image.open(path) as im:
  im=ImageOps.exif_transpose(im)
  if abs(im.width/im.height-.75)>.005:raise ValueError('Expected portrait 3:4')
  return np.asarray(im.convert('RGB').resize((1080,1440),Image.Resampling.LANCZOS),np.float32)
def compare(paths,areas):
 a,*ims=map(read,paths);report={}
 for key,(x,y,w,h) in areas.items():
  crops=[v[y:y+h,x:x+w] for v in [a]+ims]
  print(f'{key:12}',*[' '.join('%3.0f'%x for x in c.mean((0,1)))+' ±%2.0f'%c.mean(2).std() for c in crops],end='  ')
  errs=[]
  for c in crops[1:]:
   d=c-crops[0]
   errs.append(dict(mae=round(float(abs(d).mean()),3),rmse=round(float(np.mean(d*d)**.5),3)))
  report[key]=errs
  print(*[r['mae'] for r in errs])
 return report
if __name__=='__main__':
 subset=regions if sys.argv[1]=='blue' else {'full':regions['full']}
 result=compare(sys.argv[2:],subset)
 with open('scores.json','w') as out:json.dump(result,out,indent=2)
