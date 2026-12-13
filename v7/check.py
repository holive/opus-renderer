"""From lab, run python3 ../v7/check.py [path to unmodified V1 k.bin]."""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

def camera(path):
    with open(path,'rb') as stream:
        nm,ng,np = struct.unpack('<iii',stream.read(12))
        stream.seek(20*nm,1)
        for i in range(np):
            _,_,nv,nt = struct.unpack('<4i',stream.read(16))
            stream.seek(12*nv+48*nt,1)
        track=[]
        for frame in range(360):
            shot=stream.read(28)
            if len(shot)!=28 or len(stream.read(28*ng))!=28*ng:
                raise ValueError('Incomplete camera or pose')
            track.append(shot)
        assert not stream.read(1)
        print(path, np, 'meshes,', ng, 'groups')
        return track

track=camera('k.bin')
if len(sys.argv)>1:
    assert track==camera(sys.argv[1]), 'camera changed'
    print('All 360 camera samples match exactly')

with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)/'smoke.ppm'
    def render(frame,bounce):
        subprocess.run(['./pt','144','8',str(frame),str(out),'1.42','4.05','1.10',str(bounce)],check=True)
        header, pixels=out.read_bytes().split(b'255\n',1)
        assert header==b'P6\n144 256\n' and len(pixels)==144*256*3
        assert 30<sum(pixels)/len(pixels)<240
        return pixels
    final=render(359,3)
    assert final==render(359,3), 'nondeterministic'
    assert final!=render(0,3), 'no change between endpoints'
    assert sum(final)>sum(render(359,0)), 'bounce light missing'
    assert subprocess.run(['./pt','144','8','360',str(out)]).returncode==64
    print('Smoke checks OK')
