"""python3 render.py scene.blend outdir WxH spp step TAKE:first:last ... — linear EXR frames with motion vectors."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, shots
bpy.ops.wm.open_mainfile(filepath=sys.argv[1]); sc = bpy.context.scene; out = sys.argv[2]; os.makedirs(out, exist_ok=True)
W, H = map(int, sys.argv[3].split('x')); shots.setup(sc, W, H, int(sys.argv[4])); step = int(sys.argv[5])
bpy.context.view_layer.use_pass_vector = True
im = sc.render.image_settings
try:
    im.media_type = 'MULTI_LAYER_IMAGE'
except Exception:
    pass
im.file_format = 'OPEN_EXR_MULTILAYER'; im.color_depth = '16'; im.exr_codec = 'ZIP'
cam = sc.camera


def key(take, f):                                             # keyed neighbours give Cycles exact previous/next camera transforms
    cam.animation_data_clear(); cam.data.animation_data_clear()
    for o in (-1, 1, 0):
        shots.place(sc, *shots.camera(take, (f + o * step) / shots.FPS)); cam.keyframe_insert('location', frame=f + o); cam.keyframe_insert('rotation_euler', frame=f + o); cam.data.keyframe_insert('lens', frame=f + o)
    shots.controls(sc, f / shots.FPS); sc.frame_set(f)


for job in sys.argv[6:]:
    take, a, b = job.split(':')
    for f in range(int(a), int(b) + 1, step):
        p = os.path.join(out, f'{take}_{f:04d}.exr')
        if os.path.exists(p) and os.path.getsize(p) > 1000:
            continue
        t = time.time(); key(take, f); sc.render.filepath = p + '.tmp.exr'; bpy.ops.render.render(write_still=True); os.replace(p + '.tmp.exr', p); print('frame', take, f, round(time.time() - t, 2), flush=True)
