"""Downloads the CC0 skies, materials and plants (Poly Haven, ambientCG) into ./assets (or $ATF_ASSETS)."""
import io, json, os, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.environ.get('ATF_ASSETS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')); UA = {'User-Agent': 'above-the-future/1.0'}
SKIES = ['qwantani_sunset_puresky', 'syferfontein_0d_clear_puresky']
STONE = ['Marble012', 'Marble016', 'Onyx015', 'Travertine009']
FABRIC = ['wool_boucle', 'curly_teddy_natural', 'smoked_walnut_veneer', 'rough_linen', 'velour_velvet', 'brown_leather']
MODELS = ['island_tree_02', 'pachira_aquatica_01', 'quiver_tree_01']


def read(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()


def save(job):
    url, path = job
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True); data = read(url); open(path, 'wb').write(data)


def stone(name):
    d = os.path.join(ROOT, 'tex', name)
    if not os.path.isdir(d):
        zipfile.ZipFile(io.BytesIO(read(f'https://ambientcg.com/get?file={name}_2K-JPG.zip'))).extractall(d)


jobs = [(f'https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/{h}_4k.hdr', f'{ROOT}/hdri/{h}.hdr') for h in SKIES]
for t in FABRIC:
    f = json.loads(read('https://api.polyhaven.com/files/' + t)); jobs += [(f[m]['2k']['jpg']['url'], f'{ROOT}/tex/{t}/{n}.jpg') for m, n in (('Diffuse', 'diff'), ('Rough', 'rough'), ('Displacement', 'disp')) if m in f]
for m in MODELS:
    b = json.loads(read('https://api.polyhaven.com/files/' + m))['blend']['1k']['blend']; jobs += [(b['url'], f'{ROOT}/models/{m}/{m}.blend')] + [(v['url'], f'{ROOT}/models/{m}/{k}') for k, v in b['include'].items()]
with ThreadPoolExecutor(8) as p:
    list(p.map(save, jobs)); list(p.map(stone, STONE))
print('assets ready in', ROOT)
