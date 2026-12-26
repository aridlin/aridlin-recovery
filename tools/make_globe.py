"""Generate offline orthographic land masks and dither textures.

Requires numpy and pycairo only on the build host. Made with Natural Earth.
Map data from https://www.naturalearthdata.com/ (public domain).
Run python tools/make_globe.py path/to/ne_50m_land.geojson [400|800|1600]
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
import urllib.request
import zlib

import cairo
import numpy as np

url = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson'
source = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else urllib.request.urlopen(url,timeout=60).read()
if hashlib.sha256(source).hexdigest() != 'e874b27a51d146452be360cafb3cc50c86001074a67d534113e6534682f9826b':
    raise ValueError('Unexpected Natural Earth data version')
# Rasterize polygons on an equirectangular map with 16 samples per degree.
resolution = 5760
surface = cairo.ImageSurface(cairo.FORMAT_A8, resolution, resolution//2)
ctx = cairo.Context(surface)
ctx.set_antialias(cairo.ANTIALIAS_NONE)
ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
ctx.scale(resolution/360,-resolution/360)
ctx.translate(180,-90)
for feature in json.loads(source)['features']:
    geom = feature['geometry']
    for polygon in ([geom['coordinates']] if geom['type']=='Polygon' else geom['coordinates']):
        for ring in polygon:
            ctx.move_to(*ring[0])
            for point in ring[1:]:
                ctx.line_to(*point)
            ctx.close_path()
        ctx.fill()
earth = np.frombuffer(surface.get_data(),dtype=np.uint8).reshape((resolution//2,resolution))

size = int(sys.argv[2]) if len(sys.argv)>2 else 400
if size not in (400,800,1600):
    raise ValueError('Choose a supported globe diameter in physical pixels')
frames = 720
tilt,roll,start = 20,13,16
# Trace each visible pixel back to a normal on the sphere and undo camera pose.
row,col = np.indices((size,size))
x = (col+.5)*2/size-1
y = 1-(row+.5)*2/size
disc = (x*x+y*y <= 1)
z = np.sqrt(np.maximum(0,1-x*x-y*y))
a,b = np.radians([tilt,roll])
u = x*np.cos(b)-y*np.sin(b)
v = x*np.sin(b)+y*np.cos(b)
lat = np.arcsin(np.clip(v*np.cos(a)+z*np.sin(a),-1,1))
lon = np.arctan2(u,z*np.cos(a)-v*np.sin(a))
lons = (resolution*(lon/(2*np.pi)+start/360+.5)).astype('int32')
lats = np.clip((resolution*(.25-lat/(2*np.pi))).astype('int32'),0,resolution//2-1)

# Directional key from upper left, with a thin strip of grazing light.
diffuse = np.maximum(0,-.55*x+.52*y+.65*z)
light = np.clip(.12+.84*diffuse + .38*(1-z)**5,0,1)
# Leave the screen pattern for runtime to keep it aligned to display pixels.
# Values 254 and 255 mark the grazing light and transparent areas.
shade=np.where(disc,np.where(z<.13,254,light*253),255).astype(np.uint8)
out = Path(__file__).resolve().parents[1] / 'live' / ('globe.bin' if size==400 else f'globe-{size}.bin')
with out.open('wb') as f:
    f.write(struct.pack('<5H',size,frames,tilt,roll,start))
    def record(data):
        packed = zlib.compress(data, 4)
        f.write(struct.pack('<I', len(packed)))
        f.write(packed)
    record(shade)
    # A packed one-bit silhouette per frame keeps the boot medium small.
    for i in range(frames):
        visible = earth[lats,(lons-i*resolution//frames)%resolution]
        record(np.packbits(visible & disc))
print(out,out.stat().st_size)
