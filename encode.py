"""Encode the animation and finish on a supersampled render from the same lens."""
import math,subprocess
from pathlib import Path
from PIL import Image
size=(1080,1920)
out='Opus-Kitchen-V3.mp4'
video='scale=in_range=full:out_range=limited:out_color_matrix=bt709:flags=lanczos,format=yuv420p,setsar=1,hqdn3d=0.55:0.65:1.25:1.45'
cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-framerate','24','-i','pipe:0','-i','Score.wav','-vf',video,'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:v','libx264','-threads','8','-preset','fast','-profile:v','high','-crf','15','-g','48','-c:a','aac','-b:a','224k','-ar','48000','-movflags','+faststart','-metadata','title=Opus Interiores | Kitchen 03',out]
master=Image.open('large/frames/191.ppm')
def push(amount):
    # Fractional film gate crop with a fixed visual center.
    inset=(1-1/(1+.044*amount))*.5
    a,b=master.width*inset,master.height*inset
    return master.resize(size,Image.Resampling.BICUBIC,box=(a,b,master.width-a,master.height-b))
fine=push(0)
fine.save('Opus-Kitchen-V3.png')
last=Image.open('prints/191.ppm')
with subprocess.Popen(cmd,stdin=subprocess.PIPE) as pipe:
    for i in range(360):
        if i<=191:
            buf=Path(f'prints/{i:03}.ppm').read_bytes()[17:]
        elif i<201:
            buf=Image.blend(last,fine,.5-.5*math.cos(math.pi*(i-191)/10)).tobytes()
        elif i<=227:
            buf=fine.tobytes()
        else:
            q=min(1,(i-227)/122)
            buf=push(.5-.5*math.cos(math.pi*q)).tobytes()
        assert len(buf)==1080*1920*3
        pipe.stdin.write(buf)
if pipe.returncode: raise SystemExit(pipe.returncode)
