"""Use V1's original story geometry, camera and motion. Adapt V5's material table only."""
from pathlib import Path
import struct
import numpy as np

data = bytearray(Path('unmodified.bin').read_bytes())
nm, ng, parts = struct.unpack_from('<iii', data)
if ng != 225 or parts != 2220:
    raise ValueError("Expected the V1 Opus Kitchen scene export")
materials = np.frombuffer(data, '<f4', count=nm*5, offset=12).reshape(-1,5)
tags = ['default']*nm
tags[2], tags[11], tags[14] = 'oak', 'brushed', 'obsidian'
for i, mat in enumerate(materials):
    if mat[4] == 12:
        mat[4] = 3  # The photo shader uses category 12 for ceramic, V1 for timber.
    if mat[4] == 6:
        mat[:3] = [.755, .837, 1.18]
    if mat[4] == 7:
        mat[:3] = [1, 1, 1.48]
materials[5,:3] *= [.885, .93, .98]
materials[17,:3] *= 1.55
Path('adapted.bin').write_bytes(data)
Path('finishes.txt').write_text('\n'.join(tags)+'\n')
for index in ('000','359'):
    # Move the ceiling fill up to the exposed wall and switch off the
    # display strip until the cabinet exists.
    height, power = (2.86,0) if index == '000' else (2.32,1.62)
    Path(index+'.rig').write_text(f"""-3.6 -3.2 1.72
1.4 -1.28 {height}
-1.10 -.10 1.76
-1.10 -.10 2.57
1 .655 .34
1.014 1.07 1.16
1.50 {power} .68
""")
