import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
t = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True)
from lib import *
import world, penthouse
M = penthouse.materials(); world.build_sky(); n = world.build_city(); print('buildings', n)
world.build_tower(M); penthouse.build(M)
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera = cam
out = sys.argv[1]; bpy.ops.wm.save_as_mainfile(filepath=out); print('polys', sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'), 'objects', len(bpy.data.objects), 'secs', round(time.time() - t, 1))
