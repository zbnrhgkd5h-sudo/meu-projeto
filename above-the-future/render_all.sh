#!/bin/bash
# Renders every key frame of the film; safe to re-run, finished frames are skipped. usage: render_all.sh scene.blend outdir
cd "$(dirname "$0")"; R="python3 render.py $1 $2 1920x1080 ${SPP:-5}"
$R 3 A:0:72;  $R 2 A:72:132 A:73:131; $R 3 A:132:252 A:133:142 A:134:143; $R 3 D:477:720 D:550:577 D:551:578 D:580:640 D:581:641; $R 3 B:236:371; $R 4 C:356:432; $R 4 E:416:492
echo ALL_DONE
