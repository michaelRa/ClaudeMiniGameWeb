# Genera en Blender la ciudad inspirada en el centro de Medellín (Parque Berrío) y sus modelos,
# y los exporta a assets/ (city.glb + city.js, metro.glb, arboles.glb, montanas.glb).
# La ciudad está en tools/ciudad_gen.py; este archivo tiene los modelos singulares y las montañas. Se ejecuta dentro de Blender (5.x), por ejemplo
# desde el MCP de Blender (execute_code) o con: blender City.blend --python tools/blender_city.py
#
# Convenciones: metros, Z arriba en Blender (el exportador glTF lo pasa a Y arriba).
# Cada modelo tiene el origen en el centro de su planta, a nivel del suelo.
# Las colisiones de los edificios singulares están en ciudad_gen.py (palacio_block, torre_block): si cambias un tamaño
# aquí, cámbialo allí. La iglesia (explorable) se construye en interiores.py; build_iglesia queda como modelo suelto.
import bpy, bmesh, math, random, os
import numpy as np
from mathutils import Matrix, Vector

OUT = globals().get('OUT_DIR') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if '__file__' in globals() else '.', 'assets')
os.makedirs(OUT, exist_ok=True)
rng = random.Random(7)
nrng = np.random.default_rng(7)

def lin(h):
    h = h.lstrip('#'); return tuple((int(h[i:i+2], 16) / 255) ** 2.2 for i in (0, 2, 4))
def srgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i+2], 16) / 255 for i in (0, 2, 4)], np.float32)

def coll(name):
    c = bpy.data.collections.get(name)
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c

def image(name, rgb):  # rgb: alto x ancho x 3 (fila 0 = abajo), valores sRGB 0..1
    im = bpy.data.images.get(name)
    if im: bpy.data.images.remove(im)
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.pack()
    return im

def material(name, col, rough=.85, metal=0., img=None, tile=1., tile_v=None, emit=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*lin(col), 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*lin(emit[0]), 1); b.inputs['Emission Strength'].default_value = emit[1]
    for n in [n for n in nt.nodes if n.type == 'TEX_IMAGE']: nt.nodes.remove(n)
    if img:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    m.use_backface_culling = False
    m['tile'] = tile; m['tile_v'] = tile_v or tile
    return m

class Asset:
    """Malla única por modelo; cada pieza se proyecta en UV según el eje dominante de su normal."""
    def __init__(s, name, col):
        s.name, s.col = name, col; s.bm = bmesh.new(); s.mats = []; s.uv = s.bm.loops.layers.uv.new('UVMap')
    def _faces(s, verts):
        fs = set()
        for v in verts: fs.update(v.link_faces)
        return fs
    def _fin(s, verts, m, smooth=False, uv=True):
        if m not in s.mats: s.mats.append(m)
        i = s.mats.index(m); tu, tv = m['tile'], m['tile_v']
        for f in s._faces(verts):
            f.normal_update(); f.material_index = i; f.smooth = smooth
            if not uv: continue
            n = f.normal; ax = max(range(3), key=lambda k: abs(n[k]))
            for l in f.loops:
                c = l.vert.co
                u, v = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[ax]
                if ax == 0 and n.x < 0: u = -u
                if ax == 1 and n.y > 0: u = -u
                l[s.uv].uv = (u / tu, v / tv)
    def box(s, cx, cy, z0, w, d, h, m, rot=0.):
        r = bmesh.ops.create_cube(s.bm, size=1, matrix=Matrix.Translation((cx, cy, z0 + h / 2)) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Diagonal((w, d, h, 1)))
        s._fin(r['verts'], m)
    def frustum(s, cx, cy, z0, w, d, h, w2, d2, m):
        vs = []
        for (ww, dd, zz) in ((w, d, z0), (w2, d2, z0 + h)):
            for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(s.bm.verts.new((cx + a * ww / 2, cy + b * dd / 2, zz)))
        F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        for f in F:
            if f == (4, 5, 6, 7) and w2 < 1e-3 and d2 < 1e-3: continue
            try: s.bm.faces.new([vs[i] for i in f])
            except ValueError: pass
        bmesh.ops.remove_doubles(s.bm, verts=vs, dist=1e-4)
        s._fin([v for v in vs if v.is_valid], m)
    def cyl(s, cx, cy, z0, r1, r2, h, m, seg=12, smooth=True, rx=0., ry=0., rz=0.):
        mt = Matrix.Translation((cx, cy, z0)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Translation((0, 0, h / 2))
        r = bmesh.ops.create_cone(s.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=max(r2, 1e-4), depth=h, matrix=mt)
        s._fin(r['verts'], m, smooth)
        return r['verts']
    def sphere(s, cx, cy, cz, rad, m, sx=1, sy=1, sz=1, seg=16, rings=10, smooth=True, half=False):
        r = bmesh.ops.create_uvsphere(s.bm, u_segments=seg, v_segments=rings, radius=rad, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1)))
        vs = r['verts']
        if half:
            low = [v for v in vs if v.co.z < cz - 1e-4]
            bmesh.ops.delete(s.bm, geom=low, context='VERTS'); vs = [v for v in vs if v.is_valid]
        s._fin(vs, m, smooth)
    def blob(s, cx, cy, cz, rad, m, sub=1):
        r = bmesh.ops.create_icosphere(s.bm, subdivisions=sub, radius=rad, matrix=Matrix.Translation((cx, cy, cz)))
        for v in r['verts']: v.co += Vector((rng.uniform(-.15, .15), rng.uniform(-.15, .15), rng.uniform(-.12, .12))) * rad
        s._fin(r['verts'], m)
    def poly(s, pts, faces, m, smooth=False, uvs=None):
        vs = [s.bm.verts.new(p) for p in pts]; out = []
        for f in faces:
            try: out.append(s.bm.faces.new([vs[i] for i in f]))
            except ValueError: pass
        s._fin(vs, m, smooth, uv=uvs is None)
        if uvs is not None:
            idx = {v: i for i, v in enumerate(vs)}
            for f in out:
                for l in f.loops: l[s.uv].uv = uvs[idx[l.vert]]
        return vs
    def build(s):
        me = bpy.data.meshes.new(s.name); s.bm.to_mesh(me); s.bm.free()
        for m in s.mats: me.materials.append(m)
        o = bpy.data.objects.new(s.name, me); s.col.objects.link(o)
        return o

def export(col, fname, draco=False):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in col.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = col.objects[0]
    kw = dict(filepath=os.path.join(OUT, fname), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
              export_image_format='JPEG', export_materials='EXPORT', export_animations=False)
    if draco: kw.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6, export_draco_position_quantization=16, export_draco_texcoord_quantization=14)
    try: bpy.ops.export_scene.gltf(**kw)
    except TypeError:
        kw.pop('export_animations'); bpy.ops.export_scene.gltf(**kw)
    for o in col.objects: o.select_set(False)

# ======================= texturas =======================
def gothic_facade():
    """Un vano de 3 m x una planta de 3,75 m: rombos blancos y negros, ventana ojival y cornisa."""
    W, H = 192, 240; ppm = W / 3
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); X = x / ppm; Y = y / ppm
    a = (X + Y) / .42; b = (X - Y) / .42
    chk = (np.floor(a) + np.floor(b)) % 2
    dark, light, stone = srgb('#2b2b2f'), srgb('#d8d2c2'), srgb('#bdb5a2')
    img = np.where(chk[..., None] > 0, dark, light) * (0.92 + 0.08 * nrng.random((H, W, 1), np.float32))
    band = (Y < .28) | (Y > 3.6); img[band] = stone * .95
    pil = (X < .14) | (X > 2.86); img[pil] = stone
    c, w, spring, sill = 1.5, 1.25, 2.55, .75
    def inside(wi, ext):
        hw = wi / 2
        rect = (np.abs(X - c) <= hw) & (Y >= sill - ext) & (Y <= spring)
        arch = (Y > spring) & (np.hypot(X - (c + hw), Y - spring) <= wi) & (np.hypot(X - (c - hw), Y - spring) <= wi)
        return rect | arch
    outer, inner = inside(w + .26, .1), inside(w, 0)
    img[outer] = stone; img[inner] = srgb('#1a1f25')
    img[inner & (np.abs(X - c) < .035)] = stone * .8
    img[inner & (np.abs(Y - 1.7) < .03)] = stone * .8
    return image('tx_gotico', img)

def tower_facade():
    """Torre blanca: aletas verticales y franjas de vidrio; 1 m x 3,2 m."""
    W, H = 64, 204; y, x = np.mgrid[0:H, 0:W]; X = x / W; Y = y / H * 3.2
    img = np.tile(srgb('#e6e4de'), (H, W, 1)) * (0.95 + 0.05 * nrng.random((H, W, 1), np.float32))
    glass = (X > .28) & (X < .92) & (Y > .35) & (Y < 2.95)
    img[glass] = srgb('#33404c') * (1 + .25 * (Y[glass, None] / 3.2))
    return image('tx_torre', img)

def scales():
    W = 128; y, x = np.mgrid[0:W, 0:W] / W * 2
    a = (x + y) / .25; b = (x - y) / .25; chk = (np.floor(a) + np.floor(b)) % 2
    img = np.where(chk[..., None] > 0, srgb('#3a3d42'), srgb('#5a5e63'))
    return image('tx_pizarra', img)

def mountains_tex():
    """Ladera verde del valle: pasto claro abajo, bosque oscuro arriba, con manchas de vegetación. u = vuelta completa, v = altura 0..220 m."""
    W, H = 2048, 512
    v = (np.arange(H) / H)[:, None, None]
    g_low, g_mid, g_top = srgb('#7a9a4e'), srgb('#557a3c'), srgb('#34502f')
    base = np.where(v < .3, g_low + (g_mid - g_low) * (v / .3), g_mid + (g_top - g_mid) * np.clip((v - .3) / .5, 0, 1))
    img = np.broadcast_to(base, (H, W, 3)).copy()
    def vn(cells):
        g = nrng.random((cells + 1, cells * 4 + 1)).astype(np.float32); g[:, -1] = g[:, 0]
        ys = np.linspace(0, cells, H, endpoint=False); xs = np.linspace(0, cells * 4, W, endpoint=False)
        y0 = ys.astype(int); x0 = xs.astype(int); fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
        return g[y0][:, x0] * (1 - fx) * (1 - fy) + g[y0][:, x0 + 1] * fx * (1 - fy) + g[y0 + 1][:, x0] * (1 - fx) * fy + g[y0 + 1][:, x0 + 1] * fx * fy
    n = vn(6) * .5 + vn(20) * .3 + vn(60) * .2
    img *= (0.78 + 0.4 * n)[..., None]
    forest = (vn(14) > .55)[..., None]
    img = np.where(forest, img * np.array([.72, .82, .7], np.float32), img)
    img *= (0.93 + 0.14 * nrng.random((H, W, 1), np.float32))
    return image('tx_montanas', img)

# ======================= modelos =======================
def build_palacio():
    """Palacio gótico de rombos (inspirado en el Palacio de la Cultura). Planta 24 x 18 m; torre de cúpula 9 x 9 en la esquina (-x, -y)."""
    c = coll('Palacio')
    tx = gothic_facade(); sc = scales()
    fac = material('pal_fachada', '#ffffff', .8, img=tx, tile=3., tile_v=3.75)
    stone = material('pal_piedra', '#bdb5a2', .85, tile=2.)
    slate = material('pal_pizarra', '#ffffff', .6, .1, img=sc, tile=2.)
    dark = material('pal_oscuro', '#1d2126', .5)
    A = Asset('palacio', c)
    A.box(0, 0, 0, 24, 18, .6, stone)                      # zócalo
    A.box(0, 0, .6, 24, 18, 14.4, fac)                     # cuerpo (4 plantas)
    A.box(0, 0, 15, 24.6, 18.6, .6, stone)                 # cornisa
    A.frustum(1.5, 0, 15.6, 21, 18, 4.2, 15, 10, slate)    # mansarda
    for x in (-6, 0, 6):                                   # buhardillas ojivales
        for sy in (-1, 1):
            A.box(x + 1.5, sy * 7.7, 15.6, 2.2, 1.6, 2.6, stone); A.frustum(x + 1.5, sy * 7.7, 18.2, 2.2, 1.6, 1.4, .1, .1, slate)
    for x, y in ((12, -9), (12, 9), (-12, 9)):               # torreones de esquina
        A.cyl(x, y, 0, 1.25, 1.25, 17.2, fac, seg=10, smooth=False)
        A.cyl(x, y, 17.2, 1.45, 1.45, .4, stone, seg=10)
        A.sphere(x, y, 17.6, 1.3, slate, sz=1.4, half=True, seg=12, rings=8)
        A.cyl(x, y, 19.4, .08, .02, 1.6, stone, seg=6)
    # torre de la cúpula
    tx0, ty0 = -7.5, -4.5
    A.box(tx0, ty0, 0, 9, 9, 22, fac)
    A.box(tx0, ty0, 22, 9.6, 9.6, .6, stone)
    for x in (-1, 1):
        for y in (-1, 1):
            A.cyl(tx0 + x * 4.3, ty0 + y * 4.3, 22.6, .5, .5, 2.4, stone, seg=8, smooth=False)
            A.cyl(tx0 + x * 4.3, ty0 + y * 4.3, 25, .55, .05, 2.2, slate, seg=8, smooth=False)
    A.cyl(tx0, ty0, 22.6, 3.8, 3.8, 4.2, fac, seg=8, smooth=False)   # tambor octogonal
    A.cyl(tx0, ty0, 26.8, 4.1, 4.1, .4, stone, seg=8, smooth=False)
    A.sphere(tx0, ty0, 27.2, 3.8, slate, sz=1.55, half=True, seg=16, rings=12)
    A.cyl(tx0, ty0, 32.6, .9, .9, 2.0, stone, seg=8, smooth=False)  # linterna
    A.sphere(tx0, ty0, 34.6, .95, slate, sz=1.3, half=True, seg=10, rings=6)
    A.cyl(tx0, ty0, 35.8, .1, .02, 2.4, stone, seg=6)
    # portada principal (lado -y, hacia el sur del juego) y escalinata
    A.box(4, -9.4, 0, 6, .8, 7.5, stone); A.frustum(4, -9.4, 7.5, 6, .8, 2.5, .2, .8, stone)
    A.box(4, -9.85, .6, 3, .1, 4.6, dark)
    A.box(4, -10.6, 0, 7, 1.6, .3, stone); A.box(4, -10.3, .3, 7, 1, .3, stone)
    return A.build(), c

def build_iglesia():
    """Iglesia colonial de dos torres. Nave 12 x 24 m (eje y); fachada en +y con torres de 4,4 x 4,4."""
    c = coll('Iglesia')
    white = material('igl_blanco', '#cfc8b8', .9, tile=3.)
    trim = material('igl_ocre', '#a88a5e', .85, tile=2.)
    roof = material('igl_teja', '#9a5236', .8, tile=2.)
    dark = material('igl_hueco', '#18191c', .6)
    A = Asset('iglesia', c)
    A.box(0, 0, 0, 12, 24, 13, white)
    A.box(0, 0, 13, 12.4, 24.4, .5, trim)
    A.poly([(-6.6, -12.2, 13.5), (6.6, -12.2, 13.5), (0, -12.2, 18.5), (-6.6, 10.2, 13.5), (6.6, 10.2, 13.5), (0, 10.2, 18.5)],
           [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], roof)
    for y in range(-9, 9, 4):
        for sx in (-1, 1): A.box(sx * 6.02, y, 6, .1, 1.4, 4, dark)
    # fachada
    A.box(0, 11.2, 0, 7.4, 1.6, 15, white)
    A.poly([(-3.7, 12.01, 15), (3.7, 12.01, 15), (0, 12.01, 19)], [(0, 1, 2)], white)
    A.poly([(-3.7, 10.4, 15), (3.7, 10.4, 15), (0, 10.4, 19)], [(2, 1, 0)], white)
    A.box(0, 11.2, 15, 8, 1.8, .4, trim)
    A.box(0, 12.05, 0, 3, .1, 5.2, dark); A.sphere(0, 12.05, 5.2, 1.5, dark, sy=.07, seg=16, rings=6, half=True)
    A.cyl(0, 12.08, 10.5, 1.3, 1.3, .1, dark, seg=16, rx=math.pi / 2)
    A.box(0, 12.12, 5.2, 4.2, .2, .35, trim); A.box(0, 12.12, 13.4, 7.6, .2, .35, trim)
    for sx in (-1, 1):
        x = sx * 5.9
        A.box(x, 10.8, 0, 4.4, 4.4, 20, white)
        for z in (6.6, 13.2, 20): A.box(x, 10.8, z - .4, 4.8, 4.8, .4, trim)
        A.box(x, 10.8, 20, 3.6, 3.6, 4.6, white)
        for (ox, oy, w, d) in ((0, 1.82, 1.4, .1), (0, -1.82, 1.4, .1), (1.82, 0, .1, 1.4), (-1.82, 0, .1, 1.4)):
            A.box(x + ox, 10.8 + oy, 21, w, d, 2.6, dark)
        A.box(x, 10.8, 24.6, 4, 4, .35, trim)
        A.frustum(x, 10.8, 24.95, 3.4, 3.4, 4.2, .15, .15, roof)
        A.box(x, 10.8, 29.1, .12, .12, 1.4, trim); A.box(x, 10.8, 29.8, .7, .12, .12, trim)
        A.box(x, 12.04, 8.5, 1, .1, 2, dark)
    A.box(0, 12.6, 0, 9, 1.4, .25, trim)  # atrio
    return A.build(), c

def build_torre():
    """Torre aguja blanca. Planta 18 x 12 m, cuerpo de 72 m y remate en punta hasta ~104 m (el vestíbulo y el mirador son interiores)."""
    c = coll('Torre')
    fac = material('tor_fachada', '#ffffff', .5, .1, img=tower_facade(), tile=1., tile_v=3.2)
    white = material('tor_blanco', '#ecebe6', .6, tile=3.)
    dark = material('tor_vidrio', '#26313b', .25, .3)
    A = Asset('torre', c)
    # el vestíbulo acristalado y el mirador de lo alto (66-72 m) los hace interiores.py con vidrio transparente
    A.box(0, 0, 5, 18, 12, 61, fac)
    A.box(0, 0, 65.7, 18.3, 12.3, .3, white)
    A.box(0, 0, 4.6, 20.4, 14.4, .5, white)
    for sx in (-1, 1): A.box(sx * 9.2, 0, 5, .6, 12.4, 67, white)  # cantos macizos
    A.frustum(0, 0, 72, 18.6, 12.6, 22, 1.6, 1.2, white)
    A.frustum(0, 0, 72.4, 15, 12.8, 14, 1.2, 12.8, dark)  # hendidura de vidrio
    A.cyl(0, 0, 94, .5, .05, 10, white, seg=8)
    return A.build(), c

def build_metro():
    """Vagón del metro (blanco con franjas amarilla y verde). Largo 17,6 m en el eje y, ancho 2,9 m."""
    c = coll('Metro')
    white = material('met_blanco', '#eef0ee', .35, .1, tile=2.)
    yellow = material('met_amarillo', '#e7b81e', .4); green = material('met_verde', '#2f8a3a', .4)
    glass = material('met_vidrio', '#1a2229', .15, .3); grey = material('met_gris', '#6d7276', .5, .4)
    dark = material('met_oscuro', '#202224', .7, .3); lamp = material('met_faro', '#fff4d0', .3, emit=('#fff4d0', 3.))
    out = []
    for name, cabs in (('vagon_cabina', (1,)), ('vagon', ())):
        A = Asset(name, c); L = 17.6
        for y in (-5.8, 5.8): A.box(0, y, .1, 2.3, 2.6, .8, dark)
        A.box(0, 0, .85, 2.8, L - .4, .15, dark)
        A.box(0, 0, 1.0, 2.9, L, 1.0, white)
        A.box(0, 0, 2.0, 2.92, L, .1, green); A.box(0, 0, 2.1, 2.92, L, .12, yellow)
        A.box(0, 0, 2.22, 2.86, L - .2, 1.0, glass)
        for y in np.arange(-L / 2 + .3, L / 2 - .2, 1.45): A.box(0, y, 2.22, 2.9, .28, 1.0, white)
        A.box(0, 0, 3.22, 2.9, L, .8, white); A.box(0, 0, 4.02, 2.5, L - .6, .25, grey)
        for y in (-5, -1.6, 1.6, 5):
            for sx in (-1, 1): A.box(sx * 1.46, y, 1.05, .04, 1.3, 2.9, grey)
        for e in cabs:
            ye = e * L / 2
            A.box(0, ye + e * .04, 2.1, 2.3, .1, 1.4, glass)
            A.box(0, ye + e * .05, 1.15, 2.6, .1, .12, yellow)
            for sx in (-1, 1): A.box(sx * .95, ye + e * .06, 1.45, .36, .06, .16, lamp)
        out.append(A.build())
    return out, c

def palm(A, x, y, h, trunk, crown, leaf, lean=(0, 0)):
    seg = 7
    for i in range(seg):
        t0, t1 = i / seg, (i + 1) / seg
        p0 = Vector((x + lean[0] * t0 ** 2, y + lean[1] * t0 ** 2, h * t0)); p1 = Vector((x + lean[0] * t1 ** 2, y + lean[1] * t1 ** 2, h * t1))
        d = p1 - p0; ry = math.atan2(d.x, d.z); rx = -math.atan2(d.y, d.z)
        A.cyl(p0.x, p0.y, p0.z, .3 - .1 * t0, .3 - .1 * t1, d.length + .05, trunk, seg=8, rx=rx, ry=ry)
    tx, ty = x + lean[0], y + lean[1]
    A.cyl(tx, ty, h, .21, .19, 1.6, crown, seg=8)
    top = Vector((tx, ty, h + 1.5)); nf = 13
    for k in range(nf):
        a = k / nf * 2 * math.pi + rng.uniform(-.15, .15); up = rng.uniform(.4, 1.3); L = rng.uniform(3.6, 4.6)
        dvec = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0))
        pts, faces = [], []; n = 9
        for i in range(n + 1):
            t = i / n; c = top + dvec * (L * t) + Vector((0, 0, up * t * 1.6 - (1.5 + up * .5) * t * t * 1.8))
            w = .75 * math.sin(math.pi * min(1, t * 1.15)) ** .6 + .05
            pts += [c + side * w - Vector((0, 0, .18 * w)), c + Vector((0, 0, .06)), c - side * w - Vector((0, 0, .18 * w))]
            if i: b = (i - 1) * 3; faces += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2)]
        A.poly(pts, faces, leaf, smooth=True)
    for k in range(4):  # racimo
        a = k * 1.6; A.sphere(tx + math.cos(a) * .3, ty + math.sin(a) * .3, h + .1, .22, trunk, seg=6, rings=4)

def broadleaf(A, x, y, trunk, leaf, size=1.):
    th = 3.3 * size
    A.cyl(x, y, 0, .3 * size, .18 * size, th, trunk, seg=8)
    for k in range(3):
        a = k * 2.1 + rng.uniform(-.3, .3); tilt = rng.uniform(.5, .8)
        A.cyl(x, y, th - .2, .15 * size, .07 * size, 2.4 * size, trunk, seg=6, rx=-tilt * math.sin(a), ry=tilt * math.cos(a))
    for k in range(7):
        r = rng.uniform(1.4, 2.2) * size; a = rng.uniform(0, 2 * math.pi); d = rng.uniform(.4, 2.0) * size
        z = max(th + .8 * size + r * .55, rng.uniform(4.6, 6.6) * size)
        A.blob(x + math.cos(a) * d, y + math.sin(a) * d, z, r, leaf)

def build_arboles():
    c = coll('Arboles')
    trunk = material('arb_tronco', '#6b6257', .95, tile=1.); bark = material('arb_corteza', '#4a3b2e', .95, tile=1.)
    crown = material('arb_cuello', '#6c8a4a', .7, tile=1.); frond = material('arb_palma', '#4f7a32', .75, tile=1.)
    greens = [material('arb_verde', '#3f6b2c', .85, tile=1.), material('arb_verde2', '#557a33', .85, tile=1.)]
    yellow = material('arb_guayacan_am', '#e2b52a', .8, tile=1.); pink = material('arb_guayacan_ro', '#d97aa8', .8, tile=1.)
    cyp = material('arb_cipres', '#2c4a2a', .9, tile=1.)
    objs = []
    for name, lean in (('palma', (0, 0)), ('palma_b', (.45, .2))):
        A = Asset(name, c); palm(A, 0, 0, 10.5 if name == 'palma' else 12.5, trunk, crown, frond, lean); objs.append(A.build())
    for name, leaf, size in (('arbol', greens[0], 1.), ('arbol_b', greens[1], 1.15), ('guayacan_amarillo', yellow, .9), ('guayacan_rosado', pink, .9)):
        A = Asset(name, c); broadleaf(A, 0, 0, bark, leaf, size); objs.append(A.build())
    A = Asset('cipres', c); A.cyl(0, 0, 0, .18, .14, 1.2, bark, seg=6)
    A.sphere(0, 0, 5.2, 1.0, cyp, sz=4.4, seg=10, rings=12, smooth=False); objs.append(A.build())
    return objs, c

def build_montanas():
    """Montañas del valle de Aburrá: empiezan detrás del muro del mapa (130 m) y suben hasta 480 m. El valle va de norte a sur."""
    c = coll('Montanas')
    m = material('mon_ladera', '#ffffff', .95, img=mountains_tex())
    leaves = [material('mon_arbol%d' % k, col, .9) for k, col in enumerate(('#3b6430', '#4d7436', '#2f5230'))]
    trunk = material('mon_tronco', '#4a3b2e', .95)
    A = Asset('montanas', c)
    NA, NR, r0, r1, HMAX = 240, 26, 130., 480., 220.
    def H(a):
        side = .45 + .55 * abs(math.cos(a)) ** 1.3
        return 205 * side * (1 + .16 * math.sin(5 * a + 1) + .09 * math.sin(11 * a + 2.3) + .05 * math.sin(23 * a + .7))
    def height(x, y, noise=0.):
        d = max(abs(x), abs(y)) - 130
        if d <= 0: return -.6
        t = min(1., d / 330); a = math.atan2(y, x)
        return H(a) * (3 * t * t - 2 * t * t * t) ** 1.1 + noise * min(1, d / 40)
    pts, uvs, faces = [], [], []
    for i in range(NA + 1):
        a = i / NA * 2 * math.pi
        for j in range(NR + 1):
            r = r0 + (r1 - r0) * (j / NR) ** 1.25; x, y = math.cos(a) * r, math.sin(a) * r
            z = height(x, y, rng.uniform(-2.5, 2.5) if 0 < j < NR and i not in (0, NA) else 0)
            pts.append((x, y, z)); uvs.append((i / NA, max(0, z) / HMAX))
            if i and j:
                p = (i - 1) * (NR + 1) + j - 1; q = i * (NR + 1) + j - 1
                faces.append((p, q, q + 1, p + 1))
    for j in range(NR + 1): pts[NA * (NR + 1) + j] = pts[j]
    A.poly(pts, faces, m, smooth=True, uvs=uvs)
    # árboles sueltos en las laderas (sin casas ni edificios)
    n = 0
    while n < 650:
        a = rng.uniform(0, 2 * math.pi); r = rng.uniform(150, 440); x, y = math.cos(a) * r, math.sin(a) * r
        if max(abs(x), abs(y)) < 142 or abs(x - 6) < 22: continue
        z = height(x, y) - .3; sc = rng.uniform(.8, 1.6) * (1 + r / 500)
        A.cyl(x, y, z, .25 * sc, .15 * sc, 2.2 * sc, trunk, seg=5, smooth=False)
        A.blob(x, y, z + 2.2 * sc + 1.6 * sc, 2.0 * sc, leaves[n % 3], sub=1); n += 1
    return A.build(), c

results = {}
for fn, fname in ((build_metro, 'metro.glb'), (build_arboles, 'arboles.glb'), (build_montanas, 'montanas.glb')):
    _, col = fn(); export(col, fname, draco=fname == 'montanas.glb')
    results[fname] = os.path.getsize(os.path.join(OUT, fname))
    for k, o in enumerate(col.objects): o.location = (len(results) * 60 - 500, k * 25, 0)
# la ciudad completa (tools/ciudad_gen.py): geometría en city.glb y datos de juego en city.js
if 'build_city' not in globals():
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ciudad_gen.py'), encoding='utf-8').read(), globals())
cc, nv, nb, nt, nq = build_city(); export_city(cc)
for f in ('city.glb', 'city.js'): results[f] = os.path.getsize(os.path.join(OUT, f))
for f in ('palacio.glb', 'iglesia.glb', 'torre.glb'):
    if os.path.exists(os.path.join(OUT, f)): os.remove(os.path.join(OUT, f))
for o in ('Cube',):
    if o in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[o], do_unlink=True)
if bpy.data.filepath: bpy.ops.wm.save_mainfile()
print(results, dict(vertices=nv, colisiones=nb, arboles=nt, arboles_pedidos=nq))
