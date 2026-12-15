# Ciudad completa inspirada en el centro de Medellín, generada en Blender.
# Se ejecuta después de blender_city.py (usa sus utilidades: material, image, coll, Asset, export,
# build_palacio, build_iglesia, build_torre). Produce:
#   assets/city.glb  geometría y texturas de toda la ciudad (con Draco)
#   assets/city.js   datos de juego: cajas de colisión, casas, cajas de botín, árboles, cráteres, cables, fuegos
# Todo se genera con una semilla fija: el resultado es siempre el mismo.
#
# Coordenadas: las del juego (x este, y arriba, z sur). Al crear las mallas se pasan a Blender con (x, -z, y);
# el exportador glTF las devuelve a las del juego.
import bpy, math, random, os, json
import numpy as np

R = random.Random(73019)
rnd = R.random
def rr(a, b): return a + (b - a) * R.random()
def ri(a, b): return R.randint(a, b)
def pick(a): return a[int(R.random() * len(a))]
NR = np.random.default_rng(73019)

# ======================= texturas (numpy, sRGB 0..1, fila 0 = abajo) =======================
def vnoise(h, w, cells, octaves=4):
    acc = np.zeros((h, w), np.float32); amp, tot = 1., 0.
    for o in range(octaves):
        gh, gw = max(2, int(cells * 2 ** o * h / max(h, w))), max(2, int(cells * 2 ** o * w / max(h, w)))
        g = NR.random((gh + 1, gw + 1)).astype(np.float32); g[-1, :] = g[0, :]; g[:, -1] = g[:, 0]
        ys = np.arange(h) / h * gh; xs = np.arange(w) / w * gw
        y0 = ys.astype(int); x0 = xs.astype(int); fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
        fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
        a = g[y0][:, x0]; b = g[y0][:, x0 + 1]; c = g[y0 + 1][:, x0]; d = g[y0 + 1][:, x0 + 1]
        acc += (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy) * amp
        tot += amp; amp *= .5
    return acc / tot

def C(h): return srgb(h)
def grime(img, k=.25, cells=6):
    n = vnoise(img.shape[0], img.shape[1], cells)
    return img * (1 - k / 2 + k * n)[..., None]
def speckle(img, k=.08):
    return img * (1 - k / 2 + k * NR.random(img.shape[:2], np.float32))[..., None]

def bricks_np(X, Y, base, bw=.24, bh=.075, mortar=.012, var=.14, mcol='#8a8276'):
    row = np.floor(Y / bh); off = (row % 2) * bw / 2; col = np.floor((X + off) / bw)
    hsh = np.sin(row * 12.9898 + col * 78.233) * 43758.5453; hsh = hsh - np.floor(hsh)
    fx = (X + off) / bw - col; fy = Y / bh - row
    m = (fx * bw < mortar) | (fy * bh < mortar)
    img = base[None, None, :] * (1 - var + 2 * var * hsh[..., None])
    img[m] = C(mcol)
    return img

def grid(N, M, size_x, size_y):
    y, x = np.mgrid[0:N, 0:M].astype(np.float32)
    return x / M * size_x, y / N * size_y

def tex_simple(name, kind, col='#888888', N=256):
    X, Y = grid(N, N, 1, 1); base = C(col)
    img = np.broadcast_to(base, (N, N, 3)).copy()
    if kind == 'plaster':
        img = grime(speckle(img, .06), .18, 5)
    elif kind == 'concrete':
        img = grime(speckle(img, .12), .3, 6)
    elif kind == 'brick':  # 1,6 m
        X, Y = grid(N, N, 1.6, 1.6); img = grime(bricks_np(X, Y, base), .2, 4)
    elif kind == 'asphalt':
        img = grime(speckle(img, .25), .35, 8)
        for _ in range(14):
            x, y, a = NR.random() * N, NR.random() * N, NR.random() * 6.28
            for k in range(60):
                a += NR.uniform(-.6, .6); x = (x + math.cos(a) * 1.5) % N; y = (y + math.sin(a) * 1.5) % N
                img[int(y), int(x)] *= .45
    elif kind == 'sidewalk':  # 2 m, losetas de 40 cm
        X, Y = grid(N, N, 2, 2); img = speckle(img, .1)
        f = ((X % .4) < .012) | ((Y % .4) < .012); img[f] *= .6
        cell = np.floor(X / .4) * 7 + np.floor(Y / .4) * 13
        img *= (.92 + .1 * ((np.sin(cell) + 1) / 2))[..., None]; img = grime(img, .25, 4)
    elif kind == 'pavers':  # adoquín de plaza, 3 m
        X, Y = grid(N, N, 3, 3); row = np.floor(Y / .15); off = (row % 2) * .15; col = np.floor((X + off) / .3)
        hsh = np.sin(row * 12.9 + col * 78.2) * 4375.5; hsh -= np.floor(hsh)
        img = img * (.86 + .2 * hsh[..., None]); m = (((X + off) % .3) < .012) | ((Y % .15) < .012); img[m] = C('#5c574f')
        img = grime(img, .2, 4)
    elif kind == 'grass':
        img = grime(speckle(img, .35), .35, 10)
    elif kind == 'floor':  # baldosa 2 m, piezas de 33 cm
        X, Y = grid(N, N, 2, 2); cell = np.floor(X / .333) + np.floor(Y / .333)
        img = img * np.where((cell % 2)[..., None] > 0, 1.0, .9); m = ((X % .333) < .01) | ((Y % .333) < .01); img[m] *= .6
        img = speckle(img, .05)
    elif kind == 'wood':
        X, Y = grid(N, N, 1, 1); img = img * (.85 + .15 * np.sin(Y * 90 + vnoise(N, N, 3) * 8))[..., None]
        m = (Y % .2) < .008; img[m] *= .5
    elif kind == 'corr':  # lámina ondulada, 2,4 m
        X, Y = grid(N, N, 2.4, 2.4); img = img * (1 + .14 * np.sin(X / 2.4 * math.pi * 2 * 16))[..., None]
        img = grime(img, .35, 5)
        rust = vnoise(N, N, 8) > .62; img[rust] = img[rust] * .6 + C('#7a3e1e') * .4
    elif kind == 'rubble':
        img = grime(speckle(img, .5), .5, 12)
    elif kind == 'roof':  # losa de azotea con manchas
        img = grime(speckle(img, .15), .45, 7)
    elif kind == 'rust':
        img = grime(speckle(img, .4), .5, 9); img = img * .7 + C('#5a2e14') * .3
    elif kind == 'plain':
        pass
    return image(name, np.clip(img, 0, 1))

def facade_tex(name, wall, wallcol, frame='#c9ccc8', N=512, ruin=0.):
    """6 x 6 m: dos vanos y dos plantas. Losa de concreto en cada piso, ventanas de aluminio con estados variados."""
    X, Y = grid(N, N, 6, 6); base = C(wallcol)
    if wall == 'brick': img = bricks_np(X, Y, base)
    elif wall == 'glass':
        img = np.broadcast_to(C('#3a5566'), (N, N, 3)).copy() * (0.8 + .35 * (Y % 3 / 3))[..., None]
        m = ((X % 1.5) < .06) | ((Y % 3) < .1) | ((Y % 3) > 2.9); img[m] = C('#b8bcbc')
        return image(name, np.clip(grime(img, .12, 3), 0, 1))
    else:
        img = speckle(np.broadcast_to(base, (N, N, 3)).copy(), .08)
        if wall == 'panel':
            m = ((X % 3) < .02) | ((Y % 1.5) < .02); img[m] *= .7
    img = grime(img, .22, 5)
    for f in range(2):
        band = (Y >= f * 3) & (Y < f * 3 + .24); img[band] = C('#b9b2a4') * (.9 + .1 * NR.random())
        img[(Y >= f * 3 + .24) & (Y < f * 3 + .27)] *= .6
        for b in range(2):
            cx, w, y0, y1 = b * 3 + 1.5, 1.75, f * 3 + .95, f * 3 + 2.45
            fr = (np.abs(X - cx) <= w / 2 + .07) & (Y >= y0 - .07) & (Y <= y1 + .07)
            img[fr] = C(frame)
            gl = (np.abs(X - cx) <= w / 2) & (Y >= y0) & (Y <= y1)
            t = (Y - y0) / (y1 - y0); st = NR.random()
            sky = C('#7e95a6')[None, None, :] * (0.65 + .5 * t[..., None]) + C('#2a3036') * (1 - t[..., None]) * .3
            glass = np.where(gl[..., None], sky, img); img = glass
            if st < ruin:  # quemada
                img[gl] = C('#0c0b0a'); soot = (np.abs(X - cx) <= w / 2 + .3) & (Y > y1) & (Y < y1 + .9)
                img[soot] *= (.35 + .65 * np.clip((Y[soot] - y1) / .9, 0, 1))[..., None]
            elif st < ruin + .35:  # cortina
                side = NR.random() < .5; cw = NR.uniform(.35, .8) * w
                cm = gl & ((X < cx - w / 2 + cw) if side else (X > cx + w / 2 - cw))
                img[cm] = C(pick(['#c9b48a', '#8a4a3a', '#d8d2c4', '#5a6e8a', '#b07a4a'])) * (.85 + .15 * np.sin(X[cm] * 60))[..., None]
            elif st < ruin + .5:
                img[gl] *= .35
            img[gl & (np.abs(X - cx) < .025)] = C(frame); img[gl & (np.abs(Y - (y0 + (y1 - y0) * .62)) < .025)] = C(frame)
            sill = (np.abs(X - cx) <= w / 2 + .15) & (Y >= y0 - .14) & (Y < y0 - .07); img[sill] = C('#d8d2c4')
            dr = (np.abs(X - cx) <= w / 2) & (Y < y0 - .14) & (Y > y0 - 1.2) & (vnoise(N, N, 40, 2) > .55); img[dr] *= .88
    return image(name, np.clip(img, 0, 1))

def shop_tex(name, wallcol, N=512):
    """6 x 3 m: dos locales de 3 m. El letrero va aparte (geometría con texto)."""
    X, Y = grid(N // 2, N, 6, 3); img = speckle(np.broadcast_to(C(wallcol), (N // 2, N, 3)).copy(), .08)
    img = grime(img, .2, 5)
    img[Y < .15] = C('#3a3c3d')
    for b in range(2):
        x0, x1 = b * 3 + .18, b * 3 + 2.82; y0, y1 = .15, 2.3; st = NR.random()
        m = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
        img[(X >= x0 - .06) & (X <= x1 + .06) & (Y >= y0) & (Y <= y1 + .06)] = C('#2b2f31')
        if st < .45:  # cortina metálica
            stripes = (np.floor(Y / .07) % 2)[..., None]
            img[m] = (C('#6e767a') * (.85 + .15 * stripes))[m]
            if NR.random() < .6:
                g = m & (vnoise(N // 2, N, 14, 2) > .6) & (Y < 1.6); img[g] = C(pick(['#c8382c', '#2f6fb5', '#e8e2d8', '#e7b81e']))
            if st < .2:  # medio abierta
                op = m & (Y < .15 + NR.uniform(.5, 1.2)); img[op] = C('#0d0f10')
        else:  # vitrina con mercancía
            img[m] = C('#151a1e')
            for k in range(4):
                sy = .5 + k * .42; sh = m & (np.abs(Y - sy) < .02); img[sh] = C('#8a8f90')
                for j in range(10):
                    bx = x0 + .15 + j * .25
                    it = m & (X > bx) & (X < bx + .17) & (Y > sy + .02) & (Y < sy + NR.uniform(.12, .3))
                    img[it] = C(pick(['#c8382c', '#e7b81e', '#2f6fb5', '#3a8a3c', '#d8d2c4', '#8a4a3a']))
            refl = m & ((X - x0) + (Y - y0) * .6 < 1.0) & ((X - x0) + (Y - y0) * .6 > .7); img[refl] = img[refl] * .5 + .35
            img[m & (np.abs(X - (x0 + .9)) < .03)] = C('#2b2f31')
    return image(name, np.clip(img, 0, 1))

def mat_tex(name, img, tile, tile_v=None, rough=.9, metal=0., cull=True):
    m = material(name, '#ffffff', rough, metal, img=img, tile=tile, tile_v=tile_v); m.use_backface_culling = cull; return m
def mat_col(name, col, rough=.85, metal=0., cull=True, emit=None):
    m = material(name, col, rough, metal, tile=1., emit=emit); m.use_backface_culling = cull; return m

def make_materials():
    MT = {}
    def T(key, m, tu, tv=None, facade=False): MT[key] = dict(m=m, tu=tu, tv=tv or tu, facade=facade)
    T('asfalto', mat_tex('c_asfalto', tex_simple('tx_asfalto', 'asphalt', '#4a4946', 512), 8), 8)
    T('acera', mat_tex('c_acera', tex_simple('tx_acera', 'sidewalk', '#9c978d', 256), 2), 2)
    T('adoquin', mat_tex('c_adoquin', tex_simple('tx_adoquin', 'pavers', '#a89a84', 512), 3), 3)
    T('cesped', mat_tex('c_cesped', tex_simple('tx_cesped', 'grass', '#557a33', 256), 3), 3)
    T('ladrillo', mat_tex('c_ladrillo', tex_simple('tx_ladrillo', 'brick', '#b0603a', 256), 1.6), 1.6)
    T('ladrillo2', mat_tex('c_ladrillo2', tex_simple('tx_ladrillo2', 'brick', '#94503a', 256), 1.6), 1.6)
    for k, col in (('blanco', '#e2ddd0'), ('crema', '#e0c98e'), ('salmon', '#d98e6e'), ('celeste', '#8fb8c8'), ('menta', '#9cc4a0'), ('amarillo', '#e3c04a'), ('lila', '#b8a0c8')):
        T('rev_' + k, mat_tex('c_rev_' + k, tex_simple('tx_rev_' + k, 'plaster', col, 256), 3), 3)
    T('interior', mat_tex('c_interior', tex_simple('tx_interior', 'plaster', '#d8d4c8', 256), 3), 3)
    T('piso', mat_tex('c_piso', tex_simple('tx_piso', 'floor', '#b89a78', 256), 2), 2)
    T('madera', mat_tex('c_madera', tex_simple('tx_madera', 'wood', '#6b4c32', 128), 1), 1)
    T('concreto', mat_tex('c_concreto', tex_simple('tx_concreto', 'concrete', '#a49e94', 256), 3), 3)
    T('techo', mat_tex('c_techo', tex_simple('tx_techo', 'roof', '#8e8a84', 256), 4), 4)
    T('escombro', mat_tex('c_escombro', tex_simple('tx_escombro', 'rubble', '#7a7268', 256), 2), 2)
    T('lamina', mat_tex('c_lamina', tex_simple('tx_lamina', 'corr', '#8e9496', 256), 2.4, rough=.6, metal=.4), 2.4)
    T('lamina2', mat_tex('c_lamina2', tex_simple('tx_lamina2', 'corr', '#8a7a6a', 256), 2.4, rough=.65, metal=.4), 2.4)
    for k, col in (('rojo', '#8a3a2a'), ('azul', '#2e5a78'), ('verde', '#4a6a3c'), ('ocre', '#a8843c')):
        T('cont_' + k, mat_tex('c_cont_' + k, tex_simple('tx_cont_' + k, 'corr', col, 128), 2.4, rough=.7, metal=.35), 2.4)
    T('oxido', mat_tex('c_oxido', tex_simple('tx_oxido', 'rust', '#3a2a22', 128), 2), 2)
    # fachadas 6 x 6 m
    T('f_lad1', mat_tex('c_f_lad1', facade_tex('tx_f_lad1', 'brick', '#b0603a', '#c9ccc8'), 6), 6, facade=True)
    T('f_lad2', mat_tex('c_f_lad2', facade_tex('tx_f_lad2', 'brick', '#9a5238', '#3a3a38'), 6), 6, facade=True)
    T('f_lad3', mat_tex('c_f_lad3', facade_tex('tx_f_lad3', 'brick', '#a85e3e', '#e8e4dc', ruin=.12), 6), 6, facade=True)
    T('f_rev1', mat_tex('c_f_rev1', facade_tex('tx_f_rev1', 'plaster', '#d9ceb4', '#4a4e50'), 6), 6, facade=True)
    T('f_rev2', mat_tex('c_f_rev2', facade_tex('tx_f_rev2', 'plaster', '#c8cfc8', '#e0e0dc'), 6), 6, facade=True)
    T('f_pan', mat_tex('c_f_pan', facade_tex('tx_f_pan', 'panel', '#a8a59c', '#2e3236', ruin=.1), 6), 6, facade=True)
    T('f_ruina', mat_tex('c_f_ruina', facade_tex('tx_f_ruina', 'brick', '#8e5038', '#2a2a28', ruin=.55), 6), 6, facade=True)
    T('f_vidrio', mat_tex('c_f_vidrio', facade_tex('tx_f_vidrio', 'glass', '#3a5566'), 6, rough=.25, metal=.3), 6, facade=True)
    T('loc1', mat_tex('c_loc1', shop_tex('tx_loc1', '#c8beaa'), 6, 3), 6, 3, facade=True)
    T('loc2', mat_tex('c_loc2', shop_tex('tx_loc2', '#b07050'), 6, 3), 6, 3, facade=True)
    # colores lisos
    for k, col, ro, me in (('metal', '#4a4a48', .6, .5), ('oscuro', '#1c1b1a', .9, 0), ('marco', '#7a756c', .8, 0), ('puerta', '#5a3e2a', .85, 0),
                           ('vidrio', '#5a6a74', .1, .3), ('negro', '#151617', .6, 0), ('tanque', '#1e2224', .5, 0), ('tela', '#6a5a48', 1, 0),
                           ('blanco', '#e8e6e0', .5, 0), ('verdep', '#2c4a36', .7, .3), ('arena', '#a89878', 1, 0), ('bronce', '#6a5434', .45, .6),
                           ('amarillo', '#e7b81e', .45, .1), ('taxi', '#f0c020', .35, .2), ('llanta', '#121212', .9, 0), ('cromo', '#b8bcc0', .25, .8),
                           ('rojo', '#b8322a', .5, .1), ('azul', '#2a5c9a', .5, .1), ('gris', '#8a8e90', .5, .2), ('blancoauto', '#dcdcd6', .4, .1),
                           ('quemado', '#2a221c', .95, .2), ('cartel_v', '#1f6b3a', .6, 0), ('letra', '#f4f1e8', .6, 0), ('letra_n', '#1a1a1a', .6, 0),
                           ('cable', '#202122', .8, 0), ('hoja', '#3f6b2c', .85, 0)):
        T(k, mat_col('c_' + k, col, ro, me), 1)
    for k, col in (('s_rojo', '#c8382c'), ('s_amar', '#e8b820'), ('s_azul', '#2f6fb5'), ('s_verde', '#3a8a3c'), ('s_nar', '#e07a2a'), ('s_blanco', '#ece8dc')):
        T(k, mat_col('c_' + k, col, .7, 0, cull=False), 1)
    return MT

# ======================= constructor de mallas (coordenadas del juego) =======================
class Geo:
    def __init__(s, MT):
        s.MT = MT; s.P = {}; s.xf = None
        s.boxes = []; s.grid = {}; s.extra = []  # extra: solo para comprobar huecos (no se exporta)
    def _get(s, m):
        if m not in s.P: s.P[m] = ([], [], [])
        return s.P[m]
    def _xf(s, p):
        if not s.xf: return p
        c, sn, tx, ty, tz = s.xf
        return (tx + c * p[0] + sn * p[2], ty + p[1], tz - sn * p[0] + c * p[2])
    def poly(s, m, pts, uvs):
        V, F, U = s._get(m); i = len(V)
        V.extend(s._xf(p) for p in pts); U.extend(uvs); F.append(tuple(range(i, i + len(pts))))
    def mesh(s, m, verts, faces, uv=(0, 0)):
        V, F, U = s._get(m); i = len(V)
        V.extend(s._xf(p) for p in verts); U.extend([uv] * len(verts)); F.extend(tuple(i + k for k in f) for f in faces)
    # ---- colisiones
    def col(s, x0, y0, z0, x1, y1, z1, export=True):
        b = (x0, y0, z0, x1, y1, z1)
        (s.boxes if export else s.extra).append(b)
        for i in range(math.floor(x0 / 8), math.floor(x1 / 8) + 1):
            for j in range(math.floor(z0 / 8), math.floor(z1 / 8) + 1):
                s.grid.setdefault((i, j), []).append(b)
        return b
    def near(s, x, z):
        i0, j0 = math.floor(x / 8), math.floor(z / 8); out = set()
        for a in (-1, 0, 1):
            for c in (-1, 0, 1): out.update(s.grid.get((i0 + a, j0 + c), ()))
        return out
    def inside(s, x, y, z, m=0.):
        for b in s.near(x, z):
            if b[0] - m < x < b[3] + m and b[1] - m < y < b[4] + m and b[2] - m < z < b[5] + m: return True
        return False
    # ---- primitivas
    def box(s, x, y, z, w, h, d, m, col=True, rot=None, sides=None, vo=None, bottom=None, top=True):
        """Caja con base en y. sides: {'+x':mat,...} para materiales por cara. vo: origen vertical de las fachadas."""
        x0, x1, z0, z1, y0, y1 = x - w / 2, x + w / 2, z - d / 2, z + d / 2, y, y + h
        faces = {'+x': ((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)), '-x': ((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
                 '+z': ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), '-z': ((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)),
                 '+y': ((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)), '-y': ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))}
        if bottom is None: bottom = rot is not None or y > .2
        ctr = (x, y + h / 2, z)
        if rot:
            rx, ry, rz = rot; cx_, sx_ = math.cos(rx), math.sin(rx); cy_, sy_ = math.cos(ry), math.sin(ry); cz_, sz_ = math.cos(rz), math.sin(rz)
            def R3(p):  # orden XYZ de three: R = Rx * Ry * Rz aplicado al vector
                px, py, pz = p[0] - ctr[0], p[1] - ctr[1], p[2] - ctr[2]
                px, py = px * cz_ - py * sz_, px * sz_ + py * cz_
                px, pz = px * cy_ + pz * sy_, -px * sy_ + pz * cy_
                py, pz = py * cx_ - pz * sx_, py * sx_ + pz * cx_
                return (px + ctr[0], py + ctr[1], pz + ctr[2])
        for k, q in faces.items():
            if k == '-y' and not bottom: continue
            if k == '+y' and not top: continue
            mk = (sides or {}).get(k, m)
            if mk is None: continue
            t = s.MT[mk]; tu, tv = t['tu'], t['tv']
            if t['facade'] and k[1] != 'y' and not rot:
                L = w if k[1] == 'z' else d; H = h; v0 = ((y0 - vo) if vo is not None else 0)
                uvs = [(0, v0 / tv), (L / tu, v0 / tv), (L / tu, (v0 + H) / tv), (0, (v0 + H) / tv)]
            else:
                if k[1] == 'y': uvs = [(p[0] / tu, -p[2] / tv) for p in q]
                else:
                    r = {'+x': (0, 0, -1), '-x': (0, 0, 1), '+z': (1, 0, 0), '-z': (-1, 0, 0)}[k]
                    uvs = [((p[0] * r[0] + p[2] * r[2]) / tu, p[1] / tv) for p in q]
            pts = [R3(p) for p in q] if rot else list(q)
            s.poly(mk, pts, uvs)
        if col: return s.col(x0, y0, z0, x1, y1, z1)
    def cyl(s, x, y, z, r1, r2, h, m, seg=8, caps=True, a=None, b=None):
        """Cilindro vertical (o entre los puntos a y b si se dan)."""
        t = s.MT[m]; tu, tv = t['tu'], t['tv']
        if a is not None:
            ax, ay, az = a; bx, by, bz = b; dx, dy, dz = bx - ax, by - ay, bz - az; L = math.sqrt(dx * dx + dy * dy + dz * dz)
            ux, uy, uz = dx / L, dy / L, dz / L
            px, py, pz = (1, 0, 0) if abs(ux) < .9 else (0, 0, 1)
            vx, vy, vz = uy * pz - uz * py, uz * px - ux * pz, ux * py - uy * px; n = math.sqrt(vx * vx + vy * vy + vz * vz); vx, vy, vz = vx / n, vy / n, vz / n
            wx, wy, wz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            P = lambda ang, r, hh: (ax + (vx * math.cos(ang) + wx * math.sin(ang)) * r + ux * hh, ay + (vy * math.cos(ang) + wy * math.sin(ang)) * r + uy * hh, az + (vz * math.cos(ang) + wz * math.sin(ang)) * r + uz * hh)
            h = L
        else:
            P = lambda ang, r, hh: (x + math.cos(ang) * r, y + hh, z - math.sin(ang) * r)
        for i in range(seg):
            a0, a1 = i / seg * 2 * math.pi, (i + 1) / seg * 2 * math.pi
            u0, u1 = a0 * max(r1, .05) / tu, a1 * max(r1, .05) / tu
            s.poly(m, [P(a0, r1, 0), P(a1, r1, 0), P(a1, r2, h), P(a0, r2, h)], [(u0, 0), (u1, 0), (u1, h / tv), (u0, h / tv)])
        if caps:
            if r2 > .001: s.poly(m, [P(i / seg * 2 * math.pi, r2, h) for i in range(seg)], [(0, 0)] * seg)
            if r1 > .001: s.poly(m, [P(-i / seg * 2 * math.pi, r1, 0) for i in range(seg)], [(0, 0)] * seg)
    def blob(s, x, y, z, r, m, sy=1.):
        """Icosaedro irregular (copas, piedras)."""
        t = (1 + 5 ** .5) / 2
        V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
        F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        n = math.sqrt(1 + t * t); k = [rr(.85, 1.15) for _ in V]
        P = [(x + v[0] / n * r * k[i], y + v[1] / n * r * sy * k[i], z + v[2] / n * r * k[i]) for i, v in enumerate(V)]
        for f in F: s.poly(m, [P[f[0]], P[f[2]], P[f[1]]], [(0, 0), (1, 0), (0, 1)])

# ======================= textos 3D (fuente de Blender) =======================
_TXT = {}
def text_geo(txt):
    if txt in _TXT: return _TXT[txt]
    cu = bpy.data.curves.new('tx_' + txt, 'FONT'); cu.body = txt; cu.size = 1; cu.extrude = .025; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    ob = bpy.data.objects.new('tx_' + txt, cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
    V = [tuple(v.co) for v in me.vertices]; F = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    xs = [v[0] for v in V] or [0]; ys = [v[1] for v in V] or [0]
    _TXT[txt] = (V, F, max(xs) - min(xs), max(ys) - min(ys)); return _TXT[txt]
def text3d(G, txt, x, y, z, normal, maxw, maxh, m):
    """Texto centrado en (x, y, z), mirando hacia normal ('+x','-x','+z','-z'), cabe en maxw x maxh."""
    V, F, W, H = text_geo(txt)
    if not V: return
    sc = min(maxh / max(H, .01), maxw / max(W, .01))
    nx, nz = {'+x': (1, 0), '-x': (-1, 0), '+z': (0, 1), '-z': (0, -1)}[normal]
    rx, rz = -nz, nx  # derecha vista desde fuera
    pts = [(x + rx * v[0] * sc + nx * (v[2] + .03), y + v[1] * sc, z + rz * v[0] * sc + nz * (v[2] + .03)) for v in V]
    G.mesh(m, pts, F)

SHOPS = ['DROGUERÍA', 'PANADERÍA', 'FERRETERÍA', 'CAFÉ', 'MISCELÁNEA', 'AREPAS', 'TINTO', 'BUÑUELOS', 'EMPANADAS', 'PAPELERÍA', 'CACHARRERÍA',
         'PELUQUERÍA', 'ÓPTICA', 'CARNICERÍA', 'LICORERA', 'RESTAURANTE', 'BILLARES', 'CERRAJERÍA', 'FRUTERÍA', 'TIENDA', 'MINIMERCADO', 'ZAPATERÍA', 'SASTRERÍA', 'PAÑALERA']
SIGNC = ['s_rojo', 's_amar', 's_azul', 's_verde', 's_nar', 's_blanco']

# ======================= trazado (igual que el juego: index.html usa las mismas constantes) =======================
SX = [-120, -78, -36, 6, 48, 86, 120]; SZ = [-120, -80, -40, 2, 44, 84, 120]; BLV = 3
def hwX(i): return 9 if i == BLV else 6
def hwZ(j): return 9 if j == BLV else 6
MX, DECK, DTOP, STC, STL = SX[BLV], 7.4, 8.3, 24.5, 23
def nearSpawn(x, z): return math.hypot(x + 120, z + 118) < 9
HEXT = ['ladrillo', 'ladrillo', 'ladrillo2', 'rev_blanco', 'rev_crema', 'rev_salmon', 'rev_celeste', 'rev_menta', 'rev_amarillo', 'rev_lila']
FAC_RES = ['f_lad1', 'f_lad2', 'f_lad3', 'f_rev1', 'f_rev2']
FAC_COM = ['f_lad1', 'f_lad2', 'f_rev1', 'f_pan', 'f_vidrio']

class City:
    def __init__(s, G):
        s.G = G; s.crates = []; s.cars = []; s.tall = []; s.fires = []; s.houses = []; s.wires = []; s.craters = []; s.puddles = []
        s.treeq = []; s.trees = []; s.landmarks = []
    # ---------- objetos sueltos ----------
    def crate(s, x, z, y=.15):
        s.crates.append([round(x, 3), round(y, 3), round(z, 3), 0 if rnd() < .5 else 1])
        s.G.col(x - .55, y, z - .35, x + .55, y + .53, z + .35, export=False)
    def crater(s, x, z, r, y=.02): s.craters.append([round(x, 2), round(z, 2), round(r, 2), y])
    def pile(s, x, z, r, base=.15):
        G = s.G; h = min(.42, r * .3); G.col(x - r * .55, base, z - r * .55, x + r * .55, base + h, z + r * .55)
        G.blob(x, base - .05, z, r, 'escombro', sy=h * 1.4 / r)
        for i in range(int(5 + r * 5)):
            a = rnd() * 6.28; d = rnd() * r * .9; sz = rr(.25, .85) * (1 - d / r * .5)
            G.box(x + math.cos(a) * d, base - sz * .25 + (1 - d / r) * h * .7, z + math.sin(a) * d, sz * rr(.8, 1.6), sz * rr(.35, .8), sz * rr(.8, 1.4),
                  pick(['escombro', 'escombro', 'concreto', 'ladrillo2']), col=False, rot=(rr(-.5, .5), rr(0, 3), rr(-.5, .5)))
        if rnd() < .5:
            for i in range(3):
                bx, bz = x + rr(-r, r) * .5, z + rr(-r, r) * .5
                G.cyl(0, 0, 0, .015, .015, 0, 'oxido', 4, False, a=(bx, base + .1, bz), b=(bx + rr(-.8, .8), base + rr(1, 1.8), bz + rr(-.8, .8)))
    def car(s, x, z, alongX, burnt=None):
        G = s.G; ry = (0 if alongX else math.pi / 2) + rr(-.12, .12)
        if burnt is None: burnt = rnd() < .3
        body = 'quemado' if burnt else pick(['taxi', 'taxi', 'taxi', 'rojo', 'azul', 'gris', 'blancoauto', 'negro'])
        G.xf = (math.cos(ry), math.sin(ry), x, 0, z)
        G.box(0, .3, 0, 4.2, .55, 1.78, body, col=False)
        G.box(-.15, .85, 0, 4.05, .12, 1.74, body, col=False)
        G.box(-.3, .97, 0, 2.2, .5, 1.58, 'oscuro' if burnt else 'vidrio', col=False)
        G.box(-.3, 1.47, 0, 2.0, .08, 1.5, body, col=False)
        for e in (-1, 1):
            G.box(e * 2.12, .32, 0, .1, .28, 1.7, 'negro', col=False)
            if not burnt: G.box(e * 2.16, .62, .6, .04, .14, .3, 'blanco', col=False); G.box(e * 2.16, .62, -.6, .04, .14, .3, 'blanco', col=False)
        if body == 'taxi': G.box(-.3, 1.55, 0, .5, .16, .22, 'blanco', col=False)
        for a in (-1.35, 1.35):
            for b in (-.82, .82):
                G.cyl(0, 0, 0, .33, .33, 0, 'oxido' if burnt else 'llanta', 10, True, a=(a, .33, b - .12), b=(a, .33, b + .12))
        G.xf = None
        if alongX: G.col(x - 2.3, 0, z - 1.1, x + 2.3, 1.7, z + 1.1)
        else: G.col(x - 1.1, 0, z - 2.3, x + 1.1, 1.7, z + 2.3)
        if burnt: s.cars.append([round(x, 2), round(z, 2)])
    def barrier(s, x, z, alongX):
        G = s.G; w, d = (2.8, .6) if alongX else (.6, 2.8)
        G.box(x, 0, z, w, .5, d, 'concreto', col=False); G.box(x, .5, z, 2.8 if alongX else .3, .4, .3 if alongX else 2.8, 'concreto', col=False)
        G.box(x, .62, z, (2.82 if alongX else .32), .12, (.32 if alongX else 2.82), 'rojo', col=False)
        G.col(x - w / 2, 0, z - d / 2, x + w / 2, .9, z + d / 2)
    def sandbags(s, x, z, L, alongX, base=0):
        G = s.G; n = round(L / .55)
        for r in range(3):
            for i in range(n):
                o = -L / 2 + (i + .5 + (r % 2) * .4) * .55
                if o > L / 2: continue
                G.box(x + o if alongX else x, base + r * .3, z if alongX else z + o, .55 if alongX else .42, .3, .42 if alongX else .55, 'arena', col=False, rot=(0, rr(-.08, .08), 0))
        if alongX: G.col(x - L / 2, base, z - .25, x + L / 2, base + .9, z + .25)
        else: G.col(x - .25, base, z - L / 2, x + .25, base + .9, z + L / 2)
    def lamp(s, x, z, y=0., ax=1, az=0):
        """Farola: poste de 7 m con brazo hacia la calzada."""
        G = s.G; G.cyl(x, y, z, .1, .07, 7, 'metal', 6)
        G.cyl(0, 0, 0, .04, .04, 0, 'metal', 4, False, a=(x, y + 6.7, z), b=(x + ax * 1.5, y + 7.1, z + az * 1.5))
        G.box(x + ax * 1.6, y + 6.85, z + az * 1.6, .55 if ax else .25, .14, .25 if ax else .55, 'gris', col=False)
        G.col(x - .14, y, z - .14, x + .14, y + 4, z + .14)
    def barrel(s, x, z, y=.15):
        s.G.cyl(x, y, z, .29, .29, .88, pick(['metal', 'cont_rojo', 'cont_azul']), 10); s.G.col(x - .29, y, z - .29, x + .29, y + .88, z + .29)
    def bench(s, x, z, alongX):
        G = s.G; w, d = (1.8, .5) if alongX else (.5, 1.8)
        G.box(x, .15, z, w, .45, d, 'concreto'); G.box(x, .6, z, w, .06, d, 'madera', col=False)
        G.box(x + (0 if alongX else .22), .66, z + (.22 if alongX else 0), 1.8 if alongX else .06, .4, .06 if alongX else 1.8, 'madera', col=False)
    def low_wall(s, a0, a1, c, alongX, gaps=(), h=1.1, m='ladrillo'):
        G = s.G; cur = a0; spans = []
        for g0, g1 in sorted(gaps):
            if g0 > cur: spans.append((cur, g0))
            cur = max(cur, g1)
        if a1 > cur: spans.append((cur, a1))
        for s0, s1 in spans:
            if s1 - s0 < .2: continue
            L, m0 = s1 - s0, (s0 + s1) / 2
            if alongX: G.box(m0, .15, c, L, h, .25, m); G.box(m0, .15 + h, c, L + .04, .08, .34, 'concreto', col=False)
            else: G.box(c, .15, m0, .25, h, L, m); G.box(c, .15 + h, m0, .34, .08, L + .04, 'concreto', col=False)
            for e in (s0, s1): G.box(e if alongX else c, .15, c if alongX else e, .4, h + .2, .4, 'concreto')
    def fence(s, a0, a1, c, alongX, gaps=()):
        G = s.G; cur = a0; spans = []
        for g0, g1 in sorted(gaps):
            if g0 > cur: spans.append((cur, g0))
            cur = max(cur, g1)
        if a1 > cur: spans.append((cur, a1))
        for s0, s1 in spans:
            if s1 - s0 < .2: continue
            L, m0 = s1 - s0, (s0 + s1) / 2
            if alongX: G.box(m0, .15, c, L, 2.1, .02, 'malla', col=False, bottom=True); G.box(m0, 2.2, c, L, .05, .05, 'metal', col=False); G.col(s0, .15, c - .06, s1, 2.3, c + .06)
            else: G.box(c, .15, m0, .02, 2.1, L, 'malla', col=False, bottom=True); G.box(c, 2.2, m0, .05, .05, L, 'metal', col=False); G.col(c - .06, .15, s0, c + .06, 2.3, s1)
            n = max(1, math.ceil(L / 3))
            for k in range(n + 1):
                v = s0 + k * L / n; G.cyl(v if alongX else c, .15, c if alongX else v, .04, .04, 2.3, 'metal', 6)
    def dumpster(s, x, z, alongZ):
        G = s.G; w, d = (1.1, 1.9) if alongZ else (1.9, 1.1)
        G.box(x, .15, z, w, 1.1, d, 'verdep'); G.box(x, 1.25, z, w + .06, .08, d + .06, 'verdep', col=False, rot=(0, 0, rr(-.3, 0)) if alongZ else (rr(-.3, 0), 0, 0))
        for k in range(ri(1, 3)):
            r = rr(.22, .38); G.blob(x + (rr(-.9, .9) if alongZ else rr(-1.7, 1.7)), .15 + r * .5, z + ((-1 if rnd() < .5 else 1) * (1.4 if alongZ else rr(.8, 1.1))), r, 'negro', .75)
    def bus_stop(s, x, z, e):
        G = s.G; L, Dp = 3.6, 1.4
        for a in (-1, 1):
            for b in (-1, 1): G.box(x + a * L / 2, 0, z + b * Dp / 2 * e, .1, 2.5, .1, 'metal')
        G.box(x, 2.5, z, L + .3, .08, Dp + .3, 'verdep', col=False)
        G.box(x, .5, z - Dp / 2 * e, L, 1.7, .04, 'vidrio'); G.box(x, 0, z - Dp / 2 * e, L, .5, .04, 'metal')
        G.box(x, 0, z + (-Dp / 2 + .3) * e, L * .8, .45, .4, 'metal')
        G.box(x + L / 2 + .6, 0, z + Dp / 2 * e, .08, 2.8, .08, 'metal'); G.box(x + L / 2 + .6, 2.4, z + Dp / 2 * e, .05, .5, .5, 'verdep', col=False)
    def warehouse(s, x, z, w, d):
        G = s.G; h = rr(6, 8); m = pick(['lamina', 'lamina2'])
        G.box(x, .15, z, w, h, d, m); G.box(x, .15 + h, z, w + .3, .25, d + .3, 'metal', col=False)
        for e in (-1, 1): G.box(x, .15 + h + .25 + .18 * d / 4, z + e * d / 4, w + .4, .1, d / 2 + .3, 'lamina', col=False, rot=(-e * .18, 0, 0))
        for e in (-1, 1):
            n = max(1, int(w / 9))
            for k in range(n):
                px = x - w / 2 + (k + .5) * w / n
                G.box(px, .15, z + e * (d / 2 + .05), 4.2, 4.4, .1, 'gris', col=False); G.box(px, 4.55, z + e * (d / 2 + .15), 4.6, .3, .3, 'metal', col=False)
    def container(s, x, z, alongX, y=0.):
        G = s.G; L, Wc, H = 6.06, 2.44, 2.59; w, d = (L, Wc) if alongX else (Wc, L)
        G.box(x, y, z, w, H, d, pick(['cont_rojo', 'cont_azul', 'cont_verde', 'cont_ocre']), bottom=y > 0)
        if y == 0 and rnd() < .35: s.container(x, z, alongX, H)
    def tree(s, x, z, y=.15, kind=None):
        if not kind:
            r = rnd(); kind = 'arbol' if r < .42 else 'arbol_b' if r < .66 else 'guayacan_amarillo' if r < .84 else 'guayacan_rosado'
        s.treeq.append(dict(x=x, z=z, y=y, kind=kind, ry=rnd() * 6.2832, s=rr(.92, 1.08)))

    # ---------- edificios ----------
    def roof_stuff(s, x, z, w, d, top):
        G = s.G
        for e in (-1, 1):
            G.box(x, top, z + e * (d / 2 - .1), w, .9, .2, 'concreto', col=False); G.box(x + e * (w / 2 - .1), top, z, .2, .9, d - .4, 'concreto', col=False)
        for k in range(ri(1, 3)):  # tanques de agua negros
            tx, tz = x + rr(-w / 3, w / 3), z + rr(-d / 3, d / 3)
            G.box(tx, top, tz, 1.3, .4, 1.3, 'concreto', col=False); G.cyl(tx, top + .4, tz, .55, .5, 1.1, 'tanque', 10)
        if rnd() < .6:
            hx, hz = x + rr(-w / 4, w / 4), z + rr(-d / 4, d / 4); G.box(hx, top, hz, 2.4, 2.4, 2.8, pick(['ladrillo', 'concreto']), col=False)
            G.box(hx, top + 2.4, hz, 2.6, .15, 3, 'concreto', col=False)
        if rnd() < .5:
            ax, az = x + rr(-w / 3, w / 3), z + rr(-d / 3, d / 3); G.cyl(ax, top, az, .04, .02, rr(2.5, 5), 'metal', 4)
    def shop_front(s, x0, x1, fz, e, y0=.15):
        """Letreros y toldos sobre los locales de una fachada (e = lado: +1 sur, -1 norte)."""
        G = s.G; nz = '+z' if e > 0 else '-z'
        n = int((x1 - x0) // 3)
        for k in range(n):
            if rnd() < .3: continue
            cx = x0 + k * 3 + 1.5; col = pick(SIGNC); txt = pick(SHOPS)
            G.box(cx, y0 + 2.32, fz + e * .06, 2.7, .62, .12, col, col=False)
            text3d(G, txt, cx, y0 + 2.63, fz + e * .12, nz, 2.4, .36, 'letra_n' if col in ('s_amar', 's_blanco') else 'letra')
            if rnd() < .35:
                G.box(cx, y0 + 2.05, fz + e * .55, 2.6, .05, 1.1, pick(SIGNC), col=False, rot=(e * .25, 0, 0))
    def balconies(s, x, z, w, d, h, prob, faces=('+z', '-z')):
        G = s.G; floors = round(h / 3)
        for fc in faces:
            e = 1 if fc == '+z' else -1; fz = z + e * d / 2
            xc = x - w / 2 + 1.5
            while xc < x + w / 2:
                for f in range(1, floors):
                    yb = f * 3 + .15
                    if rnd() < prob:
                        G.box(xc, yb - .05, fz + e * .55, 2.3, .14, 1.1, 'concreto', col=False)
                        G.box(xc, yb + 1.05, fz + e * 1.07, 2.34, .06, .06, 'metal', col=False)
                        for i in range(8): G.box(xc - 1.12 + i * .32, yb + .09, fz + e * 1.07, .035, .96, .035, 'metal', col=False)
                        for q in (-1, 1): G.box(xc + q * 1.15, yb + 1.05, fz + e * .55, .06, .06, 1.1, 'metal', col=False)
                        if rnd() < .3: G.box(xc + rr(-.6, .6), yb + .09, fz + e * .7, .5, .6, .3, pick(['s_verde', 'hoja', 'cont_ocre']), col=False)
                    elif rnd() < .12: G.box(xc + .7, yb + .25, fz + e * .25, .75, .5, .45, 'gris', col=False)
                xc += 3
    def building(s, x, z, w, d, floors=None, fac=None, shop=True, dmg=None, balc=.15, culata=None):
        G = s.G
        w = max(6, math.floor(w / 3) * 3); d = max(6, math.floor(d / 3) * 3)
        floors = floors or ri(3, 7); h = floors * 3; fac = fac or pick(FAC_RES)
        dmg = (rnd() < .3) if dmg is None else dmg
        if dmg and fac != 'f_vidrio': fac = 'f_ruina' if rnd() < .6 else fac
        if culata is None: culata = rnd() < .5
        shopm = pick(['loc1', 'loc2'])
        n = ri(2, 3) if dmg else 1
        n = max(1, min(n, int(w // 6))); sw = w / n; x0 = x - w / 2
        for k in range(n):
            full = (not dmg) or rnd() < .4
            sh = h if full else max(3, round(h * rr(.25, .8) / 3) * 3)
            sx = x0 + sw * (k + .5)
            side = {'+x': 'ladrillo', '-x': 'ladrillo'} if culata else {}
            if shop:
                G.box(sx, .15, z, sw, 3, d, shopm, col=False, sides=dict(side, **{'+y': None, '-y': None}) if side else {'+y': None, '-y': None}, vo=.15)
                if sh > 3: G.box(sx, 3.15, z, sw, sh - 3, d, fac, col=False, sides=dict(side, **{'-y': None}), vo=3.15)
                s.shop_front(sx - sw / 2, sx + sw / 2, z + d / 2, 1); s.shop_front(sx - sw / 2, sx + sw / 2, z - d / 2, -1)
            else:
                G.box(sx, .15, z, sw, sh, d, fac, col=False, sides=side, vo=.15)
            G.col(sx - sw / 2, .15, z - d / 2, sx + sw / 2, .15 + sh, z + d / 2)
            for f in range(1, int(sh / 3)): G.box(sx, f * 3 + .1, z, sw + .12, .14, d + .12, 'concreto', col=False)
            if full:
                G.box(sx, .15 + sh, z, sw + .2, .3, d + .2, 'techo'); s.roof_stuff(sx, z, sw, d, .45 + sh)
                if h >= 15: s.tall.append([round(sx, 2), round(.65 + sh, 2), round(z, 2)])
                s.balconies(sx, z, sw, d, sh, balc)
            else:
                for q in range(4):
                    G.box(sx + rr(-.35, .35) * sw, .15 + sh - .5, z + rr(-.35, .35) * d, rr(1, 2.6), rr(.6, 1.8), rr(1, 2.6), pick(['concreto', 'escombro', 'ladrillo2']), col=False, rot=(rr(-.5, .5), rr(0, 3), rr(-.5, .5)))
                for f in range(1, int(sh / 3)):
                    if rnd() < .5: G.box(sx, .15 + f * 3 - .1, z + (-1 if rnd() < .5 else 1) * (d / 2 + .35), sw * .7, .2, .7, 'concreto', col=False)
                for q in range(3): G.cyl(0, 0, 0, .02, .02, 0, 'oxido', 4, False, a=(sx + rr(-sw / 2, sw / 2), .15 + sh, z + rr(-d / 2, d / 2)), b=(sx + rr(-sw / 2, sw / 2) * 1.1, .15 + sh + rr(.8, 1.6), z + rr(-d / 2, d / 2)))
                if rnd() < .6: s.pile(sx + rr(-1, 1), z + (-1 if rnd() < .5 else 1) * (d / 2 + rr(1.4, 2)), rr(1, 1.6))
                if rnd() < .12: s.fires.append([round(sx, 2), round(z + d / 2 + 1.2, 2)])
    def ruin(s, x, z, w, d):
        G = s.G; sides = [(x, z - d / 2, w, 0), (x, z + d / 2, w, 0), (x - w / 2, z, d, 1), (x + w / 2, z, d, 1)]; doors = {ri(0, 3), ri(0, 3)}
        for si, (cx, cz, L, v) in enumerate(sides):
            n = max(2, round(L / 2.6)); sl = L / n; door = ri(0, n - 1)
            for k in range(n):
                if si in doors and k == door: continue
                if rnd() < .15: continue
                off = -L / 2 + sl * (k + .5); px, pz = (cx, cz + off) if v else (cx + off, cz)
                hh = rr(.9, 1.5) if rnd() < .3 else rr(2.6, 6); W_, D_ = (.4, sl) if v else (sl, .4)
                if hh > 3.4 and rnd() < .5: G.box(px, .15, pz, W_, 1, D_, 'ladrillo2'); G.box(px, 2.25, pz, W_, hh - 2.1, D_, 'ladrillo2')
                else: G.box(px, .15, pz, W_, hh, D_, 'ladrillo2')
        for a in (-1, 1):
            for b in (-1, 1): G.box(x + a * w / 2, .15, z + b * d / 2, .55, rr(2, 5.5), .55, 'concreto')
        s.pile(x + rr(-w / 5, w / 5), z + rr(-d / 5, d / 5), rr(1, 1.6))
        if rnd() < .6: s.crate(x + rr(-w / 4, w / 4), z + (-1 if rnd() < .5 else 1) * d * .3)
        if rnd() < .4: G.box(x - w / 4, 3.2, z, w / 2, .3, d, 'concreto')

    # ---------- casa transitable de dos plantas (misma distribución que la versión original del juego) ----------
    def house(s, x, z, fs, fx=1):
        G = s.G; W, D, t, F, Y0, FT = 11, 9, .3, 3, .15, .07; Y1 = Y0 + F
        ext = pick(HEXT); intm = 'interior'
        s.houses.append([x, z, fs, fx])
        X = lambda lx: x + fx * lx; Z = lambda lz: z + fs * lz
        def vis(lx, y, lz, w, h, d, m, **o): G.box(X(lx), y, Z(lz), w, h, d, m, col=False, **o)
        def col(lx, y, lz, w, h, d): xc, zc = X(lx), Z(lz); G.col(xc - w / 2, y, zc - d / 2, xc + w / 2, y + h, zc + d / 2)
        def solid(lx, y, lz, w, h, d, m, **o): vis(lx, y, lz, w, h, d, m, **o); col(lx, y, lz, w, h, d)
        def cut(a, b, yb, ops, sh, emit):
            cur = a
            for (c, w0, s0, t0) in sorted(ops):
                w = w0 - 2 * sh; sill = s0 + sh if s0 > 0 else 0; top = t0 - sh; o0 = c - w / 2
                if o0 > cur + .005: emit((cur + o0) / 2, o0 - cur, yb, F)
                if sill > 0: emit(c, w, yb, sill)
                if top < F: emit(c, w, yb + top, F - top)
                cur = c + w / 2
            if b > cur + .005: emit((cur + b) / 2, b - cur, yb, F)
        def clip(c, l, r0, r1):
            a, b = max(c - l / 2, r0), min(c + l / 2, r1); return ((a + b) / 2, b - a) if b - a > .005 else None
        def frames(ops, yb, along_x, n):
            sg = 1 if n > 0 else -1
            def P(u, y, dn, a, h, b, m): (vis(u, y, n + dn, a, h, b, m) if along_x else vis(n + dn, y, u, b, h, a, m))
            for (c, w, sill, top) in ops:
                P(c - w / 2 + FT / 2, yb + sill, 0, FT, top - sill, t + .04, 'marco'); P(c + w / 2 - FT / 2, yb + sill, 0, FT, top - sill, t + .04, 'marco')
                P(c, yb + top - FT, 0, w, FT, t + .04, 'marco')
                if sill > 0:
                    P(c, yb + sill, 0, w, FT, t + .04, 'marco'); P(c, yb + sill - .06, sg * (t / 2 + .07), w + .24, .06, .14, 'concreto')
                    if rnd() < .45: P(c, yb + sill + (top - sill) * .55, 0, w - 2 * FT, (top - sill) * .45 - FT, .02, 'vidrio')
                    if yb < 1 and rnd() < .75:  # reja en las ventanas de la planta baja
                        for k in range(5): P(c - w / 2 + FT + (k + .5) * (w - 2 * FT) / 5, yb + sill, sg * (t / 2 + .02), .03, top - sill, .03, 'metal')
                        for yy in (.35, .7): P(c, yb + sill + (top - sill) * yy, sg * (t / 2 + .02), w - 2 * FT, .03, .03, 'metal')
                elif rnd() < .8:
                    L = w - 2 * FT - .04; hx = c - w / 2 + FT + .03
                    if along_x: vis(hx, yb, n - sg * (t / 2 + L / 2), .05, top - .02, L, 'puerta'); col(hx, yb, n - sg * (t / 2 + L / 2), .05, top - .02, L)
                    else: vis(n - sg * (t / 2 + L / 2), yb, hx, L, top - .02, .05, 'puerta'); col(n - sg * (t / 2 + L / 2), yb, hx, L, top - .02, .05)
        def wallX(lz, yb, ops):
            sg = 1 if lz > 0 else -1
            def e1(c, l, y, h):
                q = clip(c, l, -W / 2, W / 2)
                if q: vis(q[0], y, lz + sg * t / 4, q[1], h, t / 2, ext)
                q = clip(c, l, -W / 2 + t / 2, W / 2 - t / 2)
                if q: vis(q[0], y, lz - sg * t / 4, q[1], h, t / 2, intm)
            cut(-W / 2, W / 2, yb, ops, 0, e1); cut(-W / 2, W / 2, yb, ops, FT, lambda c, l, y, h: col(c, y, lz, l, h, t)); frames(ops, yb, True, lz)
        def wallZ(lx, yb, ops):
            sg = 1 if lx > 0 else -1; a, b = -D / 2 + t / 2, D / 2 - t / 2
            def e1(c, l, y, h):
                q = clip(c, l, a, b)
                if q: vis(lx + sg * t / 4, y, q[0], t / 2, h, q[1], ext)
                q = clip(c, l, -D / 2 + t, D / 2 - t)
                if q: vis(lx - sg * t / 4, y, q[0], t / 2, h, q[1], intm)
            cut(a, b, yb, ops, 0, e1); cut(a, b, yb, ops, FT, lambda c, l, y, h: col(lx, y, c, t, h, l)); frames(ops, yb, False, lx)
        def railX(x0, x1, lz, yb):
            vis((x0 + x1) / 2, yb + .92, lz, x1 - x0, .05, .05, 'metal'); v = x0
            while v <= x1 + .01: vis(v, yb, lz, .03, .92, .03, 'metal'); v += .3
            col((x0 + x1) / 2, yb, lz, x1 - x0, 1, .08)
        def railZ(z0, z1, lx, yb):
            vis(lx, yb + .92, (z0 + z1) / 2, .05, .05, z1 - z0, 'metal'); v = z0
            while v <= z1 + .01: vis(lx, yb, v, .03, .92, .03, 'metal'); v += .3
            col(lx, yb, (z0 + z1) / 2, .08, 1, z1 - z0)
        win = lambda c, w=1.4: (c, w, .9, 2.2); door = lambda c, w=1.3: (c, w, 0, 2.3)
        fz, bz, sx = -D / 2 + t / 2, D / 2 - t / 2, W / 2 - t / 2
        vis(0, Y0, 0, W - 2 * t, .02, D - 2 * t, 'piso')
        solid(0, Y0, -D / 2 - .45, 1.9, .12, .9, 'concreto')
        for e in (-1, 1): vis(0, Y0, e * (D / 2 + .02), W + .04, .45, .04, 'concreto'); vis(e * (W / 2 + .02), Y0, 0, .04, .45, D, 'concreto')
        wallX(fz, Y0, [door(0), win(-3.3), win(3.3)]); wallX(bz, Y0, [win(3)])
        wallZ(-sx, Y0, [win(-1.6)]); wallZ(sx, Y0, [(0, 2.4, .35, 2.7)] if rnd() < .4 else [win(0)])
        ns, run, sw = 15, .28, 1.2; lx0 = -W / 2 + t + .9; lzS = D / 2 - t - sw / 2; holeZ = lzS - .78; sEnd = lx0 + ns * run; z0 = -D / 2 + t; iw = W - 2 * t
        for i in range(ns):
            solid(lx0 + run * (i + .5), Y0, lzS, run, .2 * (i + 1), sw, 'concreto'); vis(lx0 + run * (i + .5), Y0 + .2 * (i + 1), lzS, run + .02, .025, sw + .02, 'madera')
        rz = lzS - sw / 2 + .05
        for i in range(1, ns, 2): vis(lx0 + run * (i + .5), Y0 + .2 * (i + 1), rz, .03, .9, .03, 'metal')
        for i in range(1, ns): col(lx0 + run * (i + .5), Y0 + .2 * (i + 1), rz, run, .9, .06)
        G.cyl(0, 0, 0, .025, .025, 0, 'metal', 6, False, a=(X(lx0 + run * .5), Y0 + .2 + .9, Z(rz)), b=(X(sEnd - run * .5), Y1 + .9, Z(rz)))
        solid(0, Y1 - .2, (z0 + holeZ) / 2, iw, .2, holeZ - z0, 'concreto')
        bx0, bx1 = sEnd + .05, W / 2 - t; solid((bx0 + bx1) / 2, Y1 - .2, (holeZ + D / 2 - t) / 2, bx1 - bx0, .2, D / 2 - t - holeZ, 'concreto')
        vis(0, Y1, (z0 + holeZ) / 2, iw, .015, holeZ - z0, 'piso'); vis((bx0 + bx1) / 2, Y1, (holeZ + D / 2 - t) / 2, bx1 - bx0, .015, D / 2 - t - holeZ, 'piso')
        railX(-W / 2 + t + .05, sEnd, holeZ - .04, Y1)
        wallX(fz, Y1, [door(0), win(-3.3), win(3.3)]); wallX(bz, Y1, [win(-2.8), win(2.8)])
        wallZ(-sx, Y1, [win(-2.2)]); wallZ(sx, Y1, [win(2.2)])
        pz, pt, dc, dw = .5, .12, 2.6, 1.1; a_, b_ = -W / 2 + t, W / 2 - t
        for s0, s1 in ((a_, dc - dw / 2), (dc + dw / 2, b_)): solid((s0 + s1) / 2, Y1, pz, s1 - s0, F, pt, intm)
        solid(dc, Y1 + 2.2, pz, dw, F - 2.2, pt, intm)
        for e in (-1, 1): vis(dc + e * (dw / 2 - .03), Y1, pz, .06, 2.2, pt + .04, 'marco')
        vis(dc, Y1 + 2.16, pz, dw, .06, pt + .04, 'marco')
        bd, bw = 1.4, 3.4
        solid(0, Y1 - .2, -D / 2 - bd / 2, bw, .2, bd, 'concreto')
        railX(-bw / 2, bw / 2, -D / 2 - bd + .04, Y1); railZ(-D / 2 - bd + .04, -D / 2, -bw / 2 + .04, Y1); railZ(-D / 2 - bd + .04, -D / 2, bw / 2 - .04, Y1)
        for a in (-1, 1): vis(a * 1.4, Y1 - .55, -D / 2 - .45, .14, .35, .9, 'concreto')
        # azotea típica: losa, antepecho, tanque de agua negro y varillas a la espera de otro piso
        solid(0, Y0 + 2 * F, 0, W, .25, D, 'techo')
        for e in (-1, 1): vis(0, Y0 + 2 * F + .25, e * (D / 2 - .1), W, .55, .2, ext); vis(e * (W / 2 - .1), Y0 + 2 * F + .25, 0, .2, .55, D - .4, ext)
        vis(W / 2 - .25, Y0, -D / 2 - .08, .1, 2 * F + .2, .1, 'metal')
        tx = -W / 2 + 1.6; vis(tx, Y0 + 2 * F + .25, 1.8, 1.2, .3, 1.2, 'concreto'); G.cyl(X(tx), Y0 + 2 * F + .55, Z(1.8), .55, .5, 1.1, 'tanque', 10)
        for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            for k in range(3): G.cyl(X(a * (W / 2 - .2) + k * .06 * a), Y0 + 2 * F + .25, Z(b * (D / 2 - .2)), .012, .012, rr(.8, 1.3), 'oxido', 4, False)
        solid(2.6, Y0, -1.4, 1.5, .76, .85, 'madera'); solid(W / 2 - t - .25, Y0, -2.6, .45, 1.9, 1.6, 'madera'); solid(W / 2 - t - .35, Y0, 3.2, .65, .9, 1.6, 'madera')
        vis(-2.8, Y0 + .2, -2.4, .5, .45, .5, 'madera', rot=(1.3, .5, 0))
        s.pile(X(1.2), Z(2.4), .7, Y0)
        vis(3.4, Y1, 1.8, 2, .3, 1.4, 'tela'); solid(-2.5, Y1, -2.2, 1.2, .76, .7, 'madera'); solid(-W / 2 + t + .3, Y1, -.3, .5, 1.8, 1.2, 'madera')
        if rnd() < .85: s.crate(X(1.4), Z(-2.6), Y1)
        if rnd() < .6: s.crate(X(-3), Z(-3), Y0)

    # ---------- manzanas ----------
    def res_block(s, x0, x1, z0, z1, hs=(1, 1, 1, 1)):
        hx = [x0 + 7.5, x1 - 7.5]; hz = [z0 + 7.9, z1 - 7.9]; wm = pick(['ladrillo', 'ladrillo2', 'rev_crema', 'rev_blanco']); cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        gN, gS = [], []
        for k, x in enumerate(hx):
            if hs[k]: gN.append((x - 1.5, x + 1.5))
            if hs[2 + k]: gS.append((x - 1.5, x + 1.5))
        if rnd() < .5: gN.append((cx - 1.2, cx + 1.2))
        if not hs[2] and not hs[3]: gS.append((cx - 1.5, cx + 1.5))
        s.low_wall(x0 + .4, x1 - .4, z0 + .4, True, gN, 1.1, wm); s.low_wall(x0 + .4, x1 - .4, z1 - .4, True, gS, 1.1, wm)
        s.low_wall(z0 + .6, z1 - .6, x0 + .4, False, [(cz - 1.3, cz + 1.3)], 1.1, wm); s.low_wall(z0 + .6, z1 - .6, x1 - .4, False, [(cz - 1.3, cz + 1.3)] if rnd() < .5 else [], 1.1, wm)
        for k, x in enumerate(hx):
            if hs[k]: s.house(x, hz[0], 1, 1 if rnd() < .5 else -1)
            if hs[2 + k]: s.house(x, hz[1], -1, 1 if rnd() < .5 else -1)
        s.G.box(cx, .15, cz, 4, .02, 8, 'cesped', col=False)
        for z in (z0 + 4, z1 - 4):
            if rnd() < .8: s.tree(cx + rr(-1, 1), z)
        s.tree(cx, cz + rr(-2, 2), .15, pick(['guayacan_amarillo', 'guayacan_rosado', 'arbol']))
        if rnd() < .6: s.crate(cx + rr(-.6, .6), cz + rr(-2, 2))
    def mix_block(s, x0, x1, z0, z1):
        s.res_block(x0, x1, z0, z1, (1, 1, 0, 0)); BD = z1 - z0
        s.ruin(x0 + 7.5, z1 - BD / 4, rr(9, 11), min(10, BD / 2 - 3))
        if rnd() < .5: s.building(x1 - 7.5, z1 - BD / 4, 10, min(10, BD / 2 - 3), dmg=True, shop=False)
        else: s.pile(x1 - 7.5, z1 - BD / 4, rr(1.8, 2.4)); s.crater(x1 - 6, z1 - BD / 4, 3, .17)
    def com_block(s, x0, x1, z0, z1):
        BW, BD = x1 - x0, z1 - z0; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        for a in (-1, 1):
            for b in (-1, 1):
                lx, lz = cx + a * BW / 4, cz + b * BD / 4
                if rnd() < .1: s.pile(lx, lz, rr(1.6, 2.4)); s.crater(lx + 1, lz - 1, 3, .17); continue
                s.building(lx, lz, BW / 2 - 3, BD / 2 - 3, floors=ri(7, 14), fac=pick(FAC_COM), dmg=rnd() < .2, balc=.08)
        if rnd() < .7: e = -1 if rnd() < .5 else 1; s.bus_stop(cx + rr(-4, 4), z0 - 1.4 if e < 0 else z1 + 1.4, e)
    def apt_block(s, x0, x1, z0, z1):
        BW, BD = x1 - x0, z1 - z0; cx = (x0 + x1) / 2
        s.building(cx, z0 + 7, BW - 5, 9, floors=ri(5, 9), fac=pick(FAC_RES), dmg=rnd() < .3, balc=.4)
        two = BD >= 26 and rnd() < .6
        if two: s.building(x1 - 7.5, (z0 + 13.5 + z1 - 2) / 2, 9, BD - 15.5, floors=ri(4, 6), fac=pick(FAC_RES), dmg=rnd() < .3, balc=.35, shop=False)
        for k in range(3): s.tree(x0 + 3 + rnd() * (BW - 17), z0 + 15 + rnd() * max(1, BD - 18))
        if not two:
            for k in range(ri(1, 2)): s.car(x1 - 6 + rr(-1, 1), z0 + 16 + k * 5, True)
        s.dumpster(x0 + 3, z1 - 2.5, False); s.crate(x0 + 5 + rnd() * 5, z0 + 15 + rnd() * 3)
        if rnd() < .5: s.fires.append([round(cx + rr(-4, 4), 2), round(z0 + 13.2, 2)])
    def ruin_block(s, x0, x1, z0, z1):
        BW, BD = x1 - x0, z1 - z0; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        for a in (-1, 1):
            for b in (-1, 1):
                lx, lz = cx + a * BW / 4, cz + b * BD / 4; r = rnd()
                if r < .4: s.ruin(lx, lz, rr(8, BW / 2 - 3), rr(8, BD / 2 - 3))
                elif r < .7: s.building(lx, lz, rr(9, BW / 2 - 3), rr(9, BD / 2 - 3), dmg=True, shop=rnd() < .5)
                else:
                    s.pile(lx, lz, rr(1.8, 2.6)); s.crater(lx + rr(-2, 2), lz + rr(-2, 2), rr(2.5, 4), .17)
                    if rnd() < .5: s.car(lx + rr(-2, 2), lz + (-3.5 if rnd() < .5 else 3.5), True)
        if rnd() < .5: s.fires.append([round(cx, 2), round(cz, 2)])
    def ind_block(s, x0, x1, z0, z1, i, j):
        BW, BD = x1 - x0, z1 - z0; cx = (x0 + x1) / 2; corner = i == len(SX) - 2 and j == len(SZ) - 2
        s.warehouse(cx - (2 if corner else 0), z0 + BD * .28 + .5, BW - (10 if corner else 7), BD * .5 - 3)
        zc = z0 + BD * .74
        for k in range(int((BW - 8) // 4)):
            if rnd() < .7: s.container(x0 + 5 + k * 4, zc, False)
        for k in range(ri(3, 6)): s.barrel(x0 + 3 + rnd() * (BW - 6), z0 + BD * .55 + rnd() * 1.2)
        s.fence(x0 + .4, x1 - .4, z0 + .4, True, [(cx - 3, cx + 3)]); s.fence(z0 + .4, z1 - .4, x0 + .4, False, [(z0 + BD * .55 - 1, z0 + BD * .55 + 3)])
        if not corner:
            s.fence(x0 + .4, x1 - .4, z1 - .4, True, [(x0 + 2, x0 + 7)]); s.fence(z0 + .4, z1 - .4, x1 - .4, False, [(z0 + BD * .55 - 1, z0 + BD * .55 + 3)])
        s.crate(x0 + 4 + rnd() * (BW - 8), z0 + BD * .6)

    # ---------- centro ----------
    def landmark(s, name, x, z, cols):
        s.landmarks.append((name, x, z))
        for c in cols: s.G.col(x + c[0], c[1], z + c[2], x + c[3], c[4], z + c[5])
    def planter(s, x, z, w, d):
        s.G.box(x, .15, z, w, .55, d, 'concreto'); s.G.box(x, .7, z, w - .3, .06, d - .3, 'cesped', col=False)
    def stall(s, x, z, k):
        G = s.G; G.box(x, .15, z, 1.4, .95, .8, 'madera'); G.box(x, 1.1, z, 1.46, .06, .86, 'blanco', col=False); G.cyl(x, 1.1, z, .03, .03, 1.5, 'metal', 6)
        G.cyl(x, 2.6, z, 1.35, .02, .45, SIGNC[k % 4], 8)
        for q in range(3): G.box(x + rr(-.5, .5), 1.16, z + rr(-.25, .25), .22, .16, .22, pick(['s_rojo', 's_amar', 's_nar', 's_verde']), col=False)
    def statue(s, x, z):
        G = s.G
        G.box(x, .15, z, 6.4, .3, 6.4, 'concreto'); G.box(x, .45, z, 4.6, .35, 4.6, 'concreto'); G.box(x, .8, z, 2.6, 2.3, 2.6, 'rev_blanco'); G.box(x, 3.1, z, 3, .3, 3, 'concreto')
        y = 3.4; G.box(x, y, z, 1.8, .25, .9, 'bronce', col=False)
        G.box(x, y + 1.05, z, 1.7, .75, .6, 'bronce', col=False)
        for a in (-.65, .65):
            for b in (-.2, .2): G.box(x + a, y + .25, z + b, .14, .85, .14, 'bronce', col=False)
        G.box(x + .95, y + 1.45, z, .6, .32, .32, 'bronce', col=False, rot=(0, 0, -.7)); G.box(x + 1.3, y + 1.75, z, .5, .22, .26, 'bronce', col=False, rot=(0, 0, .35))
        G.cyl(x - .05, y + 1.4, z, .2, .16, .75, 'bronce', 8); G.blob(x - .05, y + 2.3, z, .15, 'bronce')
        G.box(x + .25, y + 1.95, z + .1, .6, .07, .07, 'bronce', col=False, rot=(0, 0, .9))
        G.col(x - 1, y, z - .45, x + 1.6, y + 2.5, z + .45)
    def berrio_block(s, x0, x1, z0, z1):
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2; s.statue(cx, cz)
        for k in range(8):
            a = k / 8 * 6.2832 + .39; s.tree(cx + math.cos(a) * 8.6, cz + math.sin(a) * 8.6, .15, 'palma' if k % 2 else 'palma_b')
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)): s.tree(cx + a * 10.8, cz + b * 10.8, .15, 'arbol_b' if a * b > 0 else pick(['guayacan_amarillo', 'guayacan_rosado']))
        for k in range(4): a = k / 4 * 6.2832; s.bench(cx + math.cos(a) * 5.2, cz + math.sin(a) * 5.2, k % 2 == 1)
        s.planter(x0 + 2.2, cz, 1.4, 7); s.planter(cx, z0 + 2.2, 7, 1.4); s.planter(cx, z1 - 2.2, 7, 1.4)
        s.stall(x1 - 2, cz - 6, 0); s.stall(x1 - 2, cz - 1.5, 1); s.stall(x1 - 2, cz + 5, 2); s.stall(cx + 6, z1 - 4.5, 3)
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)): s.lamp(cx + a * 6.4, cz + b * 6.4, .15, a, 0)
        s.sandbags(cx - 6.5, cz + 9.6, 3.2, True, .15); s.crater(cx + 7, cz - 9, 2.6, .17); s.pile(x0 + 2.5, z1 - 8, 1.1)
        s.crate(cx + 5, cz - 10.5); s.crate(x0 + 6, z1 - 2.5)
    def palacio_block(s, x0, x1, z0, z1):
        px, pz = x0 + 14.5, z0 + 10.5
        s.landmark('palacio', px, pz, [[-12, 0, -9, 12, 19.8, 9], [-12, 0, 0, -3, 37, 9], [10.75, 0, 7.75, 13.25, 19, 10.25], [10.75, 0, -10.25, 13.25, 19, -7.75], [-13.25, 0, -10.25, -10.75, 19, -7.75],
                                       [1, 0, 9, 7, 10, 9.8], [.5, 0, 9.8, 7.5, .3, 11.4], [.5, 0, 9.8, 7.5, .6, 10.8]])
        z = z0 + 2
        while z <= z1 - 3: s.tree(x0 + 1.25, z, .15, 'cipres'); z += 2.4
        x = x0 + 4
        while x <= x1 - 1.5:
            if abs(x - (px + 4)) > 4.5: s.tree(x, z1 - 1.5, .15, 'cipres')
            x += 2.5
        s.bench(px - 1.5, z1 - 3.4, True); s.bench(px + 9.5, z1 - 3.4, True); s.crate(px + 11, z1 - 3.2); s.pile(x1 - 2, z0 + 2, 1)
    def torre_block(s, x0, x1, z0, z1):
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        s.landmark('torre', cx, cz, [[-10, 0, -7, 10, 104, 7]])
        for e in (-1, 1): s.planter(cx + e * 11.4, cz, 1.6, 8); s.tree(cx + e * 11.4, cz - e * 9.4)
        s.tree(x0 + 2.5, z0 + 2.5); s.tree(x1 - 2.5, z1 - 2.5)
        s.car(cx - 6, z1 - 2.8, True); s.dumpster(x1 - 2, z0 + 3, True); s.crate(cx + 6, z1 - 3)
        if rnd() < .6: s.bus_stop(cx + rr(-4, 4), z1 + 1.4, 1)
    def iglesia_block(s, x0, x1, z0, z1):
        cx, cz = (x0 + x1) / 2, z0 + 15
        s.landmark('iglesia', cx, cz, [[-6, 0, -12, 6, 18.5, 12], [-3.7, 0, -12, 3.7, 19, -10.4], [3.7, 0, -13, 8.1, 29, -8.6], [-8.1, 0, -13, -3.7, 29, -8.6], [-4.5, 0, -13.3, 4.5, .25, -11.9]])
        z = cz - 6
        while z <= z1 - 3: s.tree(x0 + 2.6, z); s.tree(x1 - 2.6, z); z += 6
        s.low_wall(x0 + .4, x1 - .4, z0 + .4, True, [(cx - 3, cx + 3)], 1.1, 'concreto')
        s.bench(cx - 11, z0 + 3, True); s.bench(cx + 11, z0 + 3, True); s.crate(x1 - 3, cz + 8); s.pile(x0 + 3, z1 - 3, 1.3); s.car(x1 - 3.5, z0 + 5.5, False)

    # ---------- calles ----------
    def pillar(s, x, z, col=True):
        s.G.box(x, .18, z, 1.4, DECK - 1.18, 1.8, 'concreto', col=col); s.G.box(x, DECK - 1, z, 6.8, 1, 2.4, 'concreto', col=col)
    def street_seg(s, alongX, c, a0, a1, hw):
        if a1 - a0 < 4: return
        G = s.G; L = a1 - a0; mid = (a0 + a1) / 2; used = []
        P = (lambda o, l: (mid + o, c + l)) if alongX else (lambda o, l: (c + l, mid + o))
        def free(x, z, r):
            if nearSpawn(x, z): return False
            for u in used:
                if math.hypot(u[0] - x, u[1] - z) < r + u[2]: return False
            used.append((x, z, r)); return True
        def lane():
            l = (-1 if rnd() < .5 else 1) * (rr(3.6, 6.6) if hw > 7 else rr(1.6, 3.6))
            return -l if abs(c + l) > 122 else l
        R2 = L / 2 - 2.5
        def paint(o, l, w_, d_, m='blanco'):
            px, pz = P(o, l); G.box(px, 0, pz, w_ if alongX else d_, .012, d_ if alongX else w_, m, col=False)
        if hw > 7:
            mx, mz = P(0, 0); G.box(mx, 0, mz, L if alongX else 2.2, .18, 2.2 if alongX else L, 'acera')
            if not alongX and c == MX:
                n = max(1, round((L - 10) / 16))
                for k in range(n + 1): px, pz = P(-L / 2 + 5 + k * (L - 10) / n, 0); s.pillar(px, pz)
            else:
                o = -L / 2 + 4
                while o < L / 2 - 2: tx, tz = P(o, 0); s.tree(tx, tz, .18, 'palma'); o += 8
            for sd in (-1, 1):
                o = -L / 2 + 2
                while o <= L / 2 - 2:
                    if rnd() >= .2: paint(o, sd * 5, 2, .12)
                    o += 4
        else:
            o = -L / 2 + 2
            while o <= L / 2 - 2:
                if rnd() >= .2: paint(o, 0, 2, .14, 'amarillo')
                o += 4
        for e in (-1, 1):  # cebras en las esquinas
            o = e * (L / 2 - 1.6); l = -hw + 1
            while l <= hw - 1: paint(o, l, 2.2, .45); l += .9
        for k in range(2):
            if rnd() < (.3 if k else .65):
                o, l = rr(-R2, R2), lane(); px, pz = P(o, l)
                if free(px, pz, 3): s.car(px, pz, alongX)
        if rnd() < .3:
            o, l = rr(-R2, R2), lane(); px, pz = P(o, l)
            if free(px, pz, 2): s.barrier(px, pz, alongX)
        if rnd() < .3:
            o, l = rr(-R2, R2), lane(); px, pz = P(o, l)
            if free(px, pz, 2): s.pile(px, pz, rr(1, 1.6), 0)
        if rnd() < .15:
            o, l = rr(-R2 + 2, R2 - 2), lane(); px, pz = P(o, l)
            if free(px, pz, 3): s.sandbags(px, pz, rr(3, 4.5), alongX)
        if rnd() < .45: px, pz = P(rr(-R2, R2), rr(-hw + 2, hw - 2)); s.crater(px, pz, rr(1.5, 3))
        if rnd() < .6: px, pz = P(rr(-R2, R2), rr(-hw + 1.5, hw - 1.5)); s.puddles.append([round(px, 2), round(pz, 2), round(rr(.8, 2.2), 2), round(rr(.45, .9), 2)])
        if rnd() < .4: px, pz = P(rr(-R2, R2), rr(-1, 1)); G.cyl(px, 0, pz, .35, .35, .02, 'metal', 10)

    # ---------- metro elevado ----------
    def metro(s):
        G = s.G; VL = 690
        G.box(MX, DECK, 0, 8.6, DTOP - DECK, VL, 'concreto')
        for e in (-1, 1): G.box(MX + e * 4.2, DTOP, 0, .25, 1.05, VL, 'concreto', col=False); G.box(MX + e * 4.33, DECK + .15, 0, .06, .6, VL, 'oscuro', col=False)
        for t in (-1.9, 1.9):
            G.box(MX + t, DTOP, 0, 2.8, .08, VL, 'escombro', col=False)
            for r_ in (-.72, .72): G.box(MX + t + r_, DTOP + .08, 0, .07, .15, VL, 'metal', col=False)
        for z in range(-320, 321, 40): G.box(MX, DTOP, z, .22, 5.6, .22, 'metal', col=False); G.box(MX, DTOP + 5.4, z, 7.4, .12, .12, 'metal', col=False)
        for t in (-1.9, 1.9): s.wires.extend([MX + t, DTOP + 5.25, -345, MX + t, DTOP + 5.25, 345])
        for z in range(140, 341, 20):
            for e in (-1, 1): s.pillar(MX, e * z, False)
        z0 = STC - STL / 2
        for e in (-1, 1):
            px = MX + e * 5.75
            G.box(px, DECK + .3, STC, 2.9, DTOP + 1.05 - (DECK + .3), STL, 'concreto', col=False)
            G.box(MX + e * 7.15, DTOP + 1.05, STC, .08, 1.05, STL, 'vidrio', col=False)
            z = z0 + 1
            while z <= z0 + STL - 1: G.box(MX + e * 6.9, DTOP + 1.05, z, .22, 5.4, .22, 'metal', col=False); G.box(px, DECK - .6, z, 2.4, .9, .6, 'concreto', col=False); z += 5.4
            G.box(MX + e * 3.7, DTOP + 6.62, STC, 7.9, .12, STL + 2, 'metal', col=False, rot=(0, 0, -e * .12))
            G.box(MX + e * 7.3, DTOP + 2.85, STC, .1, 1.1, 6, 'cartel_v', col=False)
            text3d(G, 'PARQUE BERRÍO', MX + e * 7.35, DTOP + 3.4, STC, '+x' if e > 0 else '-x', 5.4, .6, 'letra')
        z = z0
        while z <= z0 + STL: G.box(MX, DTOP + 6.2, z, 14.6, .12, .12, 'metal', col=False); z += 2.875

    # ---------- árboles: se plantan cuando ya existen todas las colisiones ----------
    def plant(s):
        K = TREE_KINDS; OFF = [(0, 0)] + [(math.cos(k * .785) * d, math.sin(k * .785) * d) for d in (.8, 1.6, 2.4) for k in range(8)]
        def fits(x, z, y, k, sc):
            r = k['r'] + .2; cr = k['cr'] * sc * .85; cb = y + (k['cb'] * sc if k['cb'] else .6); top = y + k['top'] * sc
            if nearSpawn(x, z) or abs(x) > 124 or abs(z) > 124: return False
            for b in s.G.near(x, z):
                if b[4] > y + .35 and b[1] < y + 2.2 and x + r > b[0] and x - r < b[3] and z + r > b[2] and z - r < b[5]: return False
                if b[4] > cb and b[1] < top:
                    dx = max(b[0] - x, 0, x - b[3]); dz = max(b[2] - z, 0, z - b[5])
                    if dx * dx + dz * dz < cr * cr: return False
            for o in s.trees:
                ko = K[o['kind']]
                if math.hypot(o['x'] - x, o['z'] - z) < max(r + ko['r'] + .6, (cr + ko['cr'] * o['s'] * .85) * .55): return False
            return True
        for t in s.treeq:
            k = K[t['kind']]; ok = False
            for sc in (1, .86, .72):
                for ox, oz in OFF:
                    x, z, sz = t['x'] + ox, t['z'] + oz, t['s'] * sc
                    if fits(x, z, t['y'], k, sz): t.update(x=x, z=z, s=sz); ok = True; break
                if ok: break
            if not ok: continue
            s.trees.append(t); r = k['r'] * t['s']
            s.G.col(t['x'] - r, t['y'], t['z'] - r, t['x'] + r, t['y'] + (k['cb'] * t['s'] if k['cb'] else k['top'] * t['s']), t['z'] + r)

    # ---------- todo ----------
    def generate(s):
        G = s.G
        G.box(0, -.02, 0, 262, .02, 262, 'asfalto', col=False)
        for i in range(len(SX) - 1):
            for j in range(len(SZ) - 1):
                x0, x1, z0, z1 = SX[i] + hwX(i), SX[i + 1] - hwX(i + 1), SZ[j] + hwZ(j), SZ[j + 1] - hwZ(j + 1); cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
                ds = district(i, j)
                G.box(cx, 0, cz, x1 - x0, .15, z1 - z0, 'adoquin' if ds in ('berrio', 'palacio', 'iglesia', 'torre') else 'acera')
                {'res': lambda: s.res_block(x0, x1, z0, z1), 'mix': lambda: s.mix_block(x0, x1, z0, z1), 'com': lambda: s.com_block(x0, x1, z0, z1),
                 'apt': lambda: s.apt_block(x0, x1, z0, z1), 'ruin': lambda: s.ruin_block(x0, x1, z0, z1), 'ind': lambda: s.ind_block(x0, x1, z0, z1, i, j),
                 'berrio': lambda: s.berrio_block(x0, x1, z0, z1), 'palacio': lambda: s.palacio_block(x0, x1, z0, z1),
                 'torre': lambda: s.torre_block(x0, x1, z0, z1), 'iglesia': lambda: s.iglesia_block(x0, x1, z0, z1)}[ds]()
                for (ax, c, a0, a1, e) in ((True, z0 - .6, x0, x1, -1), (True, z1 + .6, x0, x1, 1), (False, x0 - .6, z0, z1, -1), (False, x1 + .6, z0, z1, 1)):
                    if rnd() < .6:
                        v = a0 + 4
                        while v < a1 - 3:
                            lx, lz = (v, c) if ax else (c, v)
                            if not nearSpawn(lx, lz): s.lamp(lx, lz, 0, 0 if ax else e, e if ax else 0)
                            v += rr(12, 18)
                if ds in ('res', 'mix', 'apt', 'ruin') and rnd() < .5:
                    e = -1 if rnd() < .5 else 1; s.dumpster(cx + rr(-6, 6), z0 - 1.6 if e < 0 else z1 + 1.6, False)
        for i in range(len(SX)):
            for j in range(len(SZ) - 1): s.street_seg(False, SX[i], SZ[j] + hwZ(j), SZ[j + 1] - hwZ(j + 1), hwX(i))
        for j in range(len(SZ)):
            for i in range(len(SX) - 1): s.street_seg(True, SZ[j], SX[i] + hwX(i), SX[i + 1] - hwX(i + 1), hwZ(j))
        # postes de energía de concreto y cables
        for idx, alongX in ((1, True), (4, True), (2, False), (5, False)):
            c = SZ[idx] if alongX else SX[idx]; hw = hwZ(idx) if alongX else hwX(idx); cr = SX if alongX else SZ; off = hw - .7; prev = None
            for v in range(-114, 115, 15):
                if any(abs(sv - v) < (hwX(k) if alongX else hwZ(k)) + 2 for k, sv in enumerate(cr)): continue
                px, pz = (v, c + off) if alongX else (c + off, v)
                if G.inside(px, 1, pz, .3): continue
                G.cyl(px, 0, pz, .16, .11, 9, 'concreto', 6); G.box(px, 8.2, pz, .12 if alongX else 1.9, .12, 1.9 if alongX else .12, 'concreto', col=False)
                G.cyl(px + (.3 if not alongX else 0), 7.4, pz + (.3 if alongX else 0), .25, .25, .7, 'gris', 8)
                G.col(px - .16, 0, pz - .16, px + .16, 9, pz + .16)
                if prev and rnd() < .9:
                    for k in (-.75, 0, .75):
                        a = (prev[0], 8.3, prev[1] + k) if alongX else (prev[0] + k, 8.3, prev[1]); b = (px, 8.3, pz + k) if alongX else (px + k, 8.3, pz)
                        sg = math.hypot(px - prev[0], pz - prev[1]) * .04
                        for q in range(10):
                            t0, t1 = q / 10, (q + 1) / 10; yy = lambda t: a[1] - sg * 4 * t * (1 - t)
                            s.wires.extend([a[0] + (b[0] - a[0]) * t0, yy(t0), a[2] + (b[2] - a[2]) * t0, a[0] + (b[0] - a[0]) * t1, yy(t1), a[2] + (b[2] - a[2]) * t1])
                prev = (px, pz)
        s.metro()
        # límites del mapa: muro de contención con escombros
        for e in (-1, 1):
            G.box(0, 0, e * 127.5, 258, 3.5, 3, 'concreto'); G.box(e * 127.5, 0, 0, 3, 3.5, 258, 'concreto')
            for k in range(14):
                G.box(rr(-125, 125), 3.5, e * 127.5, rr(1, 3), rr(.5, 1.5), rr(1, 3), 'escombro', col=False, rot=(rr(-.3, .3), rr(0, 3), 0))
                G.box(e * 127.5, 3.5, rr(-125, 125), rr(1, 3), rr(.5, 1.5), rr(1, 3), 'escombro', col=False, rot=(0, rr(0, 3), rr(-.3, .3)))
        # extracción: el juego dibuja el anillo; aquí, el poste
        G.box(118 + 3.5, 0, 118 + 3.5, .15, 3, .15, 'metal'); s.crater(118, 118, 5, .03)
        s.plant()

def district(i, j):
    sp = {'2,3': 'berrio', '3,3': 'palacio', '3,2': 'torre', '2,4': 'iglesia'}.get(f'{i},{j}')
    if sp: return sp
    if i <= 1 and j <= 1: return 'res'
    if i >= 4 and j >= 4: return 'ind'
    if 2 <= i <= 3 and 2 <= j <= 3: return 'com'
    if i <= 1: return 'ruin' if j >= 4 else 'mix'
    if j <= 1 or i >= 4: return 'apt'
    return 'ruin'

# r = radio del tronco, cb = arranque de la copa, cr = radio de la copa, top = altura (igual que TREE_KINDS en index.html)
TREE_KINDS = {'palma': dict(r=.32, cb=9.4, cr=4.6, top=13.6), 'palma_b': dict(r=.32, cb=11.4, cr=4.6, top=15.6), 'arbol': dict(r=.3, cb=3.1, cr=4, top=8.8),
              'arbol_b': dict(r=.34, cb=3.5, cr=4.6, top=10), 'guayacan_amarillo': dict(r=.27, cb=2.8, cr=3.6, top=8), 'guayacan_rosado': dict(r=.27, cb=2.8, cr=3.6, top=8),
              'cipres': dict(r=.7, cb=0, cr=1.05, top=9.6)}

def build_city():
    MT = make_materials()
    malla = material('c_malla', '#8a8f90', .6, .5); malla.blend_method = 'BLEND' if hasattr(malla, 'blend_method') else None
    try:
        b = next(n for n in malla.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Alpha'].default_value = .35
    except Exception: pass
    malla.use_backface_culling = False; MT['malla'] = dict(m=malla, tu=1, tv=1, facade=False)
    G = Geo(MT); S = City(G); S.generate()
    col = coll('Ciudad')
    nverts = 0
    for key, (V, F, U) in G.P.items():
        if not F: continue
        me = bpy.data.meshes.new('ciudad_' + key)
        me.from_pydata([(v[0], -v[2], v[1]) for v in V], [], F)
        uv = me.uv_layers.new(name='UVMap'); vi = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi)
        uv.data.foreach_set('uv', np.asarray(U, np.float32)[vi].ravel())
        me.materials.append(MT[key]['m']); me.update()
        o = bpy.data.objects.new('ciudad_' + key, me); col.objects.link(o); nverts += len(V)
    # edificios singulares (los mismos modelos de blender_city.py)
    for name, x, z in S.landmarks:
        o, c = {'palacio': build_palacio, 'iglesia': build_iglesia, 'torre': build_torre}[name]()
        for oc in list(o.users_collection): oc.objects.unlink(o)
        col.objects.link(o); o.location = (x, -z, 0)
    for n in ('Palacio', 'Iglesia', 'Torre'):
        c = bpy.data.collections.get(n)
        if c and not c.objects: bpy.data.collections.remove(c)
    data = dict(v=2, boxes=[round(v, 3) for b in G.boxes for v in b], crates=S.crates, cars=S.cars, tallRoofs=S.tall, fireSpots=S.fires, houses=S.houses,
                wires=[round(v, 2) for v in S.wires], craters=S.craters, puddles=S.puddles,
                trees=[[t['kind'], round(t['x'], 2), t['y'], round(t['z'], 2), round(t['ry'], 3), round(t['s'], 3)] for t in S.trees])
    with open(os.path.join(OUT, 'city.js'), 'w', encoding='utf-8') as f:
        f.write('// Generado por tools/ciudad_gen.py (Blender). No editar a mano.\nwindow.CITY=' + json.dumps(data, separators=(',', ':'), ensure_ascii=False) + ';\n')
    return col, nverts, len(G.boxes), len(S.trees), len(S.treeq)

def export_city(col):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in col.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = col.objects[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'city.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                              export_image_format='JPEG', export_materials='EXPORT', export_animations=False,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                              export_draco_position_quantization=18, export_draco_normal_quantization=10, export_draco_texcoord_quantization=14)
    for o in col.objects: o.select_set(False)
