"""Quick look: python3 stills.py file.blend out.jpg WxH spp  'x,y,z|tx,ty,tz|lens|t' ..."""
import sys, os, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import shots
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); sc = bpy.context.scene
W, H = map(int, sys.argv[3].split('x')); shots.setup(sc, W, H, int(sys.argv[4]))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.render.image_settings.file_format = 'JPEG'; fs = []
for k, a in enumerate(sys.argv[5:]):
    s = time.time()
    if '|' in a:
        p, q, l, t = a.split('|'); shots.controls(sc, float(t)); shots.place(sc, Vector(eval(p)), Vector(eval(q)), float(l))
    else:
        t = a[1:]; shots.apply(sc, a[0], float(t))
    sc.view_settings.exposure = math.log2(shots.exposure(float(t)))
    f = f'{sys.argv[2]}.{k}.jpg'; sc.render.filepath = f; bpy.ops.render.render(write_still=True); fs.append(f); print('still', k, a, round(time.time() - s, 1), 's', flush=True)
from PIL import Image
c = 2 if len(fs) > 1 else 1; S = Image.new('RGB', (c * W, -(-len(fs) // c) * H))
for i, f in enumerate(fs):
    S.paste(Image.open(f), ((i % c) * W, (i // c) * H)); os.remove(f)
S.save(sys.argv[2], quality=90)
