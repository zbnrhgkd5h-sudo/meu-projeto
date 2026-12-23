# ABOVE THE FUTURE

A 30-second architectural film of an original futuristic duplex penthouse above Dubai.
3840×2160, 24 fps, 16:9, original score. No people, no text, no logos.

**Film:** [`above-the-future.mp4`](above-the-future.mp4)

| Time | Shot |
|---|---|
| 0–5 s | Aerial flight toward the tower at sunset |
| 5–10 s | Through the panoramic glass into the double-height living room (one continuous move) |
| 10–15 s | Living room, floating stair, onyx bar, mezzanine |
| 15–20 s | Master suite, then the bath |
| 20–25 s | Suspended infinity pool and sky terrace |
| 25–30 s | Pull-back to the whole tower in blue hour (continuous from the pool) |

## How it is made

Everything is one 3D model, path traced in Blender Cycles, so the tower, rooms, furniture and
skyline stay identical from shot to shot. No generative video is involved.

- `world.py`: sky, haze, about 10,000 procedural buildings, sea, traffic and the tower
- `penthouse.py`: glass, living room, stair, suite, bath, terrace, pool, lights
- `shots.py`: camera paths, dissolves, sunset-to-blue-hour curves
- `render.py`, `render_all.sh`: 1920×1080 key frames with motion vectors
- `post.py`: temporal accumulation, in-between frames, motion blur, bloom, grade, grain, upscale to 4K
- `score.py`: score and sound design, synthesized with numpy at 96 BPM (each 5 s section is two bars)

The frames are rendered at 1920×1080 and upscaled to 3840×2160. The fastest passages are rendered
frame by frame; elsewhere every second, third or fourth frame is rendered and the rest are
reconstructed from exact motion vectors.

## Rebuild

Python 3.13 and `ffmpeg`. About 2.5 hours on 4 CPU cores.

```bash
pip install bpy numpy scipy pillow opencv-python-headless OpenEXR opencolorio
python3 fetch_assets.py                      # CC0 skies, materials and plants
python3 build.py scene.blend
./render_all.sh "$PWD/scene.blend" "$PWD/frames"
python3 score.py score.wav
python3 post.py frames above-the-future.mp4 --audio score.wav
```

Skies, scanned materials and plants: [Poly Haven](https://polyhaven.com) and
[ambientCG](https://ambientcg.com), both CC0.
