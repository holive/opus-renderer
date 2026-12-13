#!/usr/bin/env bash
set -eu -o pipefail
python3 -u - <<'PY' | ffmpeg -v warning -y -thread_queue_size 8 -framerate 24 -f image2pipe -vcodec ppm -i - -i Room.wav -filter_complex '[0:v]scale=in_range=full:out_range=limited:out_color_matrix=bt709:flags=lanczos,format=yuv420p,setsar=1,split=2[story][master]' -map '[story]' -map 1:a -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:v libx264 -threads 3 -preset fast -profile:v high -crf 16 -g 48 -c:a aac -b:a 224k -ar 48000 -movflags +faststart -metadata title='Opus | Kitchen Reveal' Opus-Kitchen-Story.mp4 -map '[master]' -map 1:a -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:v libx265 -preset veryfast -x265-params 'log-level=error:pools=3:frame-threads=2:keyint=48' -crf 17 -tag:v hvc1 -c:a aac -b:a 256k -ar 48000 -movflags +faststart -metadata title='Opus | Kitchen Reveal' Opus-Kitchen-HEVC.mp4
import time,sys,os
for i in range(360):
 p='prints/%03d.ppm'%i
 start=time.monotonic()
 while not os.path.exists(p) or os.stat(p).st_size!=6220817:
  if time.monotonic()-start>300:raise RuntimeError(p)
  time.sleep(.16)
 sys.stdout.buffer.write(open(p,'rb').read())
 if i%12==0: print('Encoding',i,file=sys.stderr)
PY
