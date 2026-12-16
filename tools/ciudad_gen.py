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
# Decoración (versión nocturna): generador aparte para no alterar el trazado, las cajas ni las colisiones
RD = random.Random(5150)
def dr(a, b): return a + (b - a) * RD.random()
def dpick(a): return a[int(RD.random() * len(a))]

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
def nmap(name, H, s=1.):
    """Mapa de normales (convención glTF/OpenGL) a partir de una altura en píxeles; la textura es periódica."""
    H = H.astype(np.float32)
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * .5 * s; gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * .5 * s
    n = np.dstack([-gx, -gy, np.ones_like(H)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    im = image(name, n * .5 + .5); im.colorspace_settings.name = 'Non-Color'; return im
def blur(H, k=1):
    for _ in range(k): H = (H * 4 + np.roll(H, 1, 0) + np.roll(H, -1, 0) + np.roll(H, 1, 1) + np.roll(H, -1, 1)) / 8
    return H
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

def brick_h(X, Y, bw=.24, bh=.075, mortar=.012):
    row = np.floor(Y / bh); off = (row % 2) * bw / 2; fx = ((X + off) % bw) / bw * bw; fy = (Y % bh)
    e = np.minimum(np.minimum(fx, bw - fx), np.minimum(fy, bh - fy)) / mortar
    return np.clip(e - .6, 0, 1.2) * 3
def grid(N, M, size_x, size_y):
    y, x = np.mgrid[0:N, 0:M].astype(np.float32)
    return x / M * size_x, y / N * size_y

HT = {}  # alturas de las texturas, para sus mapas de normales
def tex_simple(name, kind, col='#888888', N=256):
    X, Y = grid(N, N, 1, 1); base = C(col)
    img = np.broadcast_to(base, (N, N, 3)).copy(); H = vnoise(N, N, 24, 3) * .6
    if kind == 'plaster':
        img = grime(speckle(img, .06), .18, 5)
    elif kind == 'concrete':
        img = grime(speckle(img, .12), .3, 6)
    elif kind == 'brick':  # 1,6 m
        X, Y = grid(N, N, 1.6, 1.6); img = grime(bricks_np(X, Y, base), .2, 4); H = brick_h(X, Y) + vnoise(N, N, 40, 2) * .5
    elif kind == 'asphalt':
        img = grime(speckle(img, .25), .35, 8)
        for _ in range(14):
            x, y, a = NR.random() * N, NR.random() * N, NR.random() * 6.28
            for k in range(60):
                a += NR.uniform(-.6, .6); x = (x + math.cos(a) * 1.5) % N; y = (y + math.sin(a) * 1.5) % N
                img[int(y), int(x)] *= .45; H[int(y), int(x)] -= 1.5
    elif kind == 'sidewalk':  # 2 m, losetas de 40 cm
        X, Y = grid(N, N, 2, 2); img = speckle(img, .1)
        f = ((X % .4) < .012) | ((Y % .4) < .012); img[f] *= .6
        cell = np.floor(X / .4) * 7 + np.floor(Y / .4) * 13
        img *= (.92 + .1 * ((np.sin(cell) + 1) / 2))[..., None]; img = grime(img, .25, 4)
        H = np.where(f, -2.5, (np.sin(cell * 3.1) * .5) + vnoise(N, N, 30, 2) * .4)
    elif kind == 'pavers':  # adoquín de plaza, 3 m
        X, Y = grid(N, N, 3, 3); row = np.floor(Y / .15); off = (row % 2) * .15; col = np.floor((X + off) / .3)
        hsh = np.sin(row * 12.9 + col * 78.2) * 4375.5; hsh -= np.floor(hsh)
        img = img * (.86 + .2 * hsh[..., None]); m = (((X + off) % .3) < .012) | ((Y % .15) < .012); img[m] = C('#5c574f')
        fx = ((X + off) % .3) / .3; fy = (Y % .15) / .15; H = np.minimum(np.minimum(fx, 1 - fx) * 9, np.minimum(fy, 1 - fy) * 5).clip(0, 1) * 3 + hsh
        img = grime(img, .2, 4)
    elif kind == 'grass':
        img = grime(speckle(img, .35), .35, 10)
    elif kind == 'floor':  # baldosa 2 m, piezas de 33 cm
        X, Y = grid(N, N, 2, 2); cell = np.floor(X / .333) + np.floor(Y / .333)
        img = img * np.where((cell % 2)[..., None] > 0, 1.0, .9); m = ((X % .333) < .01) | ((Y % .333) < .01); img[m] *= .6
        img = speckle(img, .05)
    elif kind == 'wood':
        X, Y = grid(N, N, 1, 1); img = img * (.85 + .15 * np.sin(Y * 90 + vnoise(N, N, 3) * 8))[..., None]
        m = (Y % .2) < .008; img[m] *= .5; H = np.sin(Y * 90 + vnoise(N, N, 3) * 8) * .4 - m * 2
    elif kind == 'corr':  # lámina ondulada, 2,4 m
        X, Y = grid(N, N, 2.4, 2.4); img = img * (1 + .14 * np.sin(X / 2.4 * math.pi * 2 * 16))[..., None]; H = np.sin(X / 2.4 * math.pi * 2 * 16) * 4
        img = grime(img, .35, 5)
        rust = vnoise(N, N, 8) > .62; img[rust] = img[rust] * .6 + C('#7a3e1e') * .4
    elif kind == 'rubble':
        img = grime(speckle(img, .5), .5, 12)
    elif kind == 'roof':  # losa de azotea con manchas
        img = grime(speckle(img, .15), .45, 7)
    elif kind == 'rust':
        img = grime(speckle(img, .4), .5, 9); img = img * .7 + C('#5a2e14') * .3
    elif kind == 'teja':  # teja de barro, 1 m: filas de 33 cm y canales de 20 cm
        X, Y = grid(N, N, 1, 1); ph = np.sin(X / .2 * math.pi * 2); row = (Y % .333) / .333
        H = np.abs(ph) * 3 + row * 1.5; hsh = np.sin(np.floor(Y / .333) * 12.9 + np.floor(X / .2) * 78.2) * 4375.5; hsh -= np.floor(hsh)
        img = img * (.78 + .14 * np.abs(ph) + .16 * hsh)[..., None] * (.75 + .25 * row)[..., None]; img = grime(img, .35, 6)
    elif kind == 'piedra':  # zócalo de piedra: bloques irregulares de 30-60 cm
        X, Y = grid(N, N, 1.2, 1.2); row = np.floor(Y / .3); off = (np.sin(row * 7.1) * .5 + .5) * .5; col = np.floor((X + off) / .45)
        hsh = np.sin(row * 12.9 + col * 78.2) * 4375.5; hsh -= np.floor(hsh)
        fx = ((X + off) % .45) / .45; fy = (Y % .3) / .3; e = np.minimum(np.minimum(fx, 1 - fx) * 6, np.minimum(fy, 1 - fy) * 4).clip(0, 1)
        img = img * (.7 + .4 * hsh[..., None]) * (.55 + .45 * e[..., None]); img = grime(speckle(img, .25), .3, 6); H = e * 3 + vnoise(N, N, 30, 3) * 1.2
    elif kind == 'plain':
        pass
    if kind in ('concrete', 'roof', 'rubble', 'rust'): H = vnoise(N, N, 30, 3) * 1.2 + (NR.random((N, N)) < .01) * -1.5
    if kind == 'grass': H = vnoise(N, N, 60, 2) * 2
    HT[name] = H
    return image(name, np.clip(img, 0, 1))

def facade_tex(name, wall, wallcol, frame='#c9ccc8', N=512, ruin=0.):
    """6 x 6 m: dos vanos y dos plantas. Losa de concreto en cada piso, ventanas de aluminio con estados variados."""
    X, Y = grid(N, N, 6, 6); base = C(wallcol)
    EMI = np.zeros((N, N, 3), np.float32); H = np.zeros((N, N), np.float32)
    if wall == 'brick': img = bricks_np(X, Y, base); H += brick_h(X, Y) * .8
    elif wall == 'glass':
        img = np.broadcast_to(C('#3a5566'), (N, N, 3)).copy() * (0.8 + .35 * (Y % 3 / 3))[..., None]
        m = ((X % 1.5) < .06) | ((Y % 3) < .1) | ((Y % 3) > 2.9); img[m] = C('#b8bcbc')
        office_emis(EMI, X, Y, m); H[m] = 3
        HT[name] = H; EM[name] = EMI
        return image(name, np.clip(grime(img, .12, 3), 0, 1))
    else:
        img = speckle(np.broadcast_to(base, (N, N, 3)).copy(), .08)
        if wall == 'panel':
            m = ((X % 3) < .02) | ((Y % 1.5) < .02); img[m] *= .7; H[m] -= 2
        H += vnoise(N, N, 40, 2) * .6
    img = grime(img, .22, 5)
    for f in range(2):
        band = (Y >= f * 3) & (Y < f * 3 + .24); img[band] = C('#b9b2a4') * (.9 + .1 * NR.random()); H[band] = 4
        img[(Y >= f * 3 + .24) & (Y < f * 3 + .27)] *= .6
        for b in range(2):
            cx, w, y0, y1 = b * 3 + 1.5, 1.75, f * 3 + .95, f * 3 + 2.45
            fr = (np.abs(X - cx) <= w / 2 + .07) & (Y >= y0 - .07) & (Y <= y1 + .07)
            img[fr] = C(frame); H[fr] = 1.5
            gl = (np.abs(X - cx) <= w / 2) & (Y >= y0) & (Y <= y1)
            t = (Y - y0) / (y1 - y0); st = NR.random()
            H[gl] = -4; window_emis(EMI, X, Y, gl, t, cx, w)
            sky = C('#7e95a6')[None, None, :] * (0.65 + .5 * t[..., None]) + C('#2a3036') * (1 - t[..., None]) * .3
            glass = np.where(gl[..., None], sky, img); img = glass
            if st < ruin:  # quemada
                img[gl] = C('#0c0b0a'); EMI[gl] = 0; soot = (np.abs(X - cx) <= w / 2 + .3) & (Y > y1) & (Y < y1 + .9)
                img[soot] *= (.35 + .65 * np.clip((Y[soot] - y1) / .9, 0, 1))[..., None]
            elif st < ruin + .35:  # cortina
                side = NR.random() < .5; cw = NR.uniform(.35, .8) * w
                cm = gl & ((X < cx - w / 2 + cw) if side else (X > cx + w / 2 - cw))
                img[cm] = C(pick(['#c9b48a', '#8a4a3a', '#d8d2c4', '#5a6e8a', '#b07a4a'])) * (.85 + .15 * np.sin(X[cm] * 60))[..., None]
                EMI[cm] = img[cm] * .75 + .12  # la luz atraviesa la cortina
            elif st < ruin + .5:
                img[gl] *= .35
            mul = gl & ((np.abs(X - cx) < .025) | (np.abs(Y - (y0 + (y1 - y0) * .62)) < .025)); img[mul] = C(frame); EMI[mul] = 0; H[mul] = -1
            sill = (np.abs(X - cx) <= w / 2 + .15) & (Y >= y0 - .14) & (Y < y0 - .07); img[sill] = C('#d8d2c4'); H[sill] = 4
            dr = (np.abs(X - cx) <= w / 2) & (Y < y0 - .14) & (Y > y0 - 1.2) & (vnoise(N, N, 40, 2) > .55); img[dr] *= .88
    HT[name] = blur(H, 1); EM[name] = EMI
    return image(name, np.clip(img, 0, 1))

EM = {}  # máscaras de emisión (interior iluminado de cada ventana); el juego decide qué ventanas se encienden
def window_emis(E, X, Y, gl, t, cx, w):
    """Interior de una vivienda visto de noche: techo más claro, muebles oscuros abajo, lámpara a un lado."""
    lx = cx + w * .22; base = .42 + .58 * np.clip(t, 0, 1) ** .7
    lamp = np.exp(-((X - lx) ** 2 * 18 + (t - .82) ** 2 * 30)) * .6
    furn = (t < .3) & (np.sin(X * 9 + cx) > -.2)
    v = (base + lamp) * np.where(furn, .35, 1.)
    E[gl] = (C('#ffe6c4')[None, :] * v[..., None])[gl]
def office_emis(E, X, Y, frame):
    """Oficinas tras un muro cortina: hileras de luminarias en el techo de cada planta (módulos de 1,5 x 3 m)."""
    fy = (Y % 3) / 3; strip = np.exp(-((fy - .86) ** 2) * 260) * .9 + .35 + .25 * fy
    v = strip * (.85 + .15 * np.cos((X % 1.5) / 1.5 * 6.283))
    E[...] = C('#e8f0ff')[None, None, :] * v[..., None]; E[frame] = 0
def shop_tex(name, wallcol, N=512):
    """6 x 3 m: dos locales de 3 m. El letrero va aparte (geometría con texto)."""
    X, Y = grid(N // 2, N, 6, 3); img = speckle(np.broadcast_to(C(wallcol), (N // 2, N, 3)).copy(), .08)
    img = grime(img, .2, 5); EMI = np.zeros_like(img); H = vnoise(N // 2, N, 30, 2) * .6
    img[Y < .15] = C('#3a3c3d')
    for b in range(2):
        x0, x1 = b * 3 + .18, b * 3 + 2.82; y0, y1 = .15, 2.3; st = NR.random()
        m = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
        img[(X >= x0 - .06) & (X <= x1 + .06) & (Y >= y0) & (Y <= y1 + .06)] = C('#2b2f31'); H[m] = -3
        if st < .45:  # cortina metálica
            stripes = (np.floor(Y / .07) % 2)[..., None]
            img[m] = (C('#6e767a') * (.85 + .15 * stripes))[m]
            if NR.random() < .6:
                g = m & (vnoise(N // 2, N, 14, 2) > .6) & (Y < 1.6); img[g] = C(pick(['#c8382c', '#2f6fb5', '#e8e2d8', '#e7b81e']))
            H[m] += (np.floor(Y[m] / .07) % 2) * 1.5
            if st < .2:  # medio abierta
                op = m & (Y < .15 + NR.uniform(.5, 1.2)); img[op] = C('#0d0f10'); EMI[op] = C('#ffd8a0') * .9
        else:  # vitrina con mercancía
            img[m] = C('#151a1e')
            for k in range(4):
                sy = .5 + k * .42; sh = m & (np.abs(Y - sy) < .02); img[sh] = C('#8a8f90')
                for j in range(10):
                    bx = x0 + .15 + j * .25
                    it = m & (X > bx) & (X < bx + .17) & (Y > sy + .02) & (Y < sy + NR.uniform(.12, .3))
                    img[it] = C(pick(['#c8382c', '#e7b81e', '#2f6fb5', '#3a8a3c', '#d8d2c4', '#8a4a3a']))
            EMI[m] = img[m] * 1.6 + C('#fff0d8') * .45  # vitrina iluminada por dentro
            refl = m & ((X - x0) + (Y - y0) * .6 < 1.0) & ((X - x0) + (Y - y0) * .6 > .7); img[refl] = img[refl] * .5 + .35
            img[m & (np.abs(X - (x0 + .9)) < .03)] = C('#2b2f31'); EMI[m & (np.abs(X - (x0 + .9)) < .03)] = 0
    HT[name] = H; EM[name] = EMI
    return image(name, np.clip(img, 0, 1))

NSTR = {'asphalt': .5, 'sidewalk': .35, 'pavers': .4, 'brick': .45, 'facade': .35, 'shop': .35, 'teja': .7, 'piedra': .55, 'corr': .25, 'default': .3}
def pbr_extras(m, img, kind='default'):
    """Mapa de normales (de la altura de la textura) y emisión (máscara de ventanas) en el material: el exportador glTF los lleva al .glb."""
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    for n in [n for n in nt.nodes if n.type in ('NORMAL_MAP',)]: nt.nodes.remove(n)
    b.inputs['Emission Strength'].default_value = 0.
    H = HT.get(img.name)
    if H is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = nmap(img.name + '_n', H, NSTR.get(kind, .3))
        nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    E = EM.get(img.name)
    if E is not None:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = image(img.name + '_e', np.clip(E, 0, 1))
        nt.links.new(t.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1.
    return m
def mat_tex(name, img, tile, tile_v=None, rough=.9, metal=0., cull=True, kind=None):
    m = material(name, '#ffffff', rough, metal, img=img, tile=tile, tile_v=tile_v); m.use_backface_culling = cull
    return pbr_extras(m, img, kind or 'default')
def mat_col(name, col, rough=.85, metal=0., cull=True, emit=None):
    m = material(name, col, rough, metal, tile=1., emit=emit); m.use_backface_culling = cull
    if not emit:
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Emission Strength'].default_value = 0.
    return m
def modern_tex(name, style, N=512):
    """Fachadas modernas de 6 x 6 m (dos plantas): muro cortina de vidrio, vidrio bronce o paneles con ventanas corridas."""
    X, Y = grid(N, N, 6, 6); EMI = np.zeros((N, N, 3), np.float32); fy = (Y % 3) / 3
    if style in ('cristal', 'cristal2'):
        glass = C('#2c4a58') if style == 'cristal' else C('#3a3026')
        img = glass[None, None, :] * (.7 + .5 * fy[..., None]) + C('#8aa4b4' if style == 'cristal' else '#7a6a58') * (np.clip(1 - np.abs(X / 6 - Y / 6 * .4 - .3) * 3, 0, 1) * .25)[..., None]
        spand = fy < .3; img[spand] = C('#1c2328' if style == 'cristal' else '#241d17') * (.9 + .1 * vnoise(N, N, 20, 2)[spand])[..., None]
        mull = ((X % 1.5) < .05) | (np.abs(fy - .3) < .012) | (fy > .985); img[mull] = C('#9aa2a6' if style == 'cristal' else '#4a3e32')
        office_emis(EMI, X, Y, mull | spand)
        if style == 'cristal2': EMI *= C('#ffe2b8')[None, None, :] / C('#e8f0ff')[None, None, :]
        H = np.where(mull, 3., np.where(spand, 1., 0.))
    else:  # paneles blancos con ventanas corridas
        img = speckle(np.broadcast_to(C('#d8dad6'), (N, N, 3)).copy(), .05)
        pan = ((X % 1.2) < .015) | ((Y % 1.0) < .015); img[pan] *= .78
        win = (fy > .38) & (fy < .82); img[win] = C('#26343c') * (.75 + .5 * ((fy[win] - .38) / .44))[..., None]
        mull = win & ((X % 2) < .05); img[mull] = C('#5a6064')
        office_emis(EMI, X, Y, ~win | mull); EMI *= C('#fff2e0')[None, None, :] / C('#e8f0ff')[None, None, :]
        H = np.where(win, -3., 0.) - pan * 1.5; H[mull] = 0
    img = grime(img, .1, 4); HT[name] = H; EM[name] = EMI
    return image(name, np.clip(img, 0, 1))
def billboard_tex(name, a, b, N=256):
    """Fondo de una valla luminosa: degradado de dos colores con formas (el texto va encima, en 3D)."""
    X, Y = grid(N, N * 2, 2, 1); t = np.clip(X / 2 * .8 + Y * .3, 0, 1)
    img = C(a)[None, None, :] * (1 - t[..., None]) + C(b)[None, None, :] * t[..., None]
    for k in range(3):
        cx, cy, r = NR.uniform(.2, 1.8), NR.uniform(.1, .9), NR.uniform(.15, .45)
        d = np.hypot(X - cx, Y - cy); img[d < r] = img[d < r] * .55 + .45 * C('#ffffff') * (1 - d[d < r, None] / r)
    img = img * (.85 + .15 * np.cos(Y * 40))[..., None] ** 0
    EM[name] = img * .9
    return image(name, np.clip(img, 0, 1))

def make_materials():
    # Las texturas de fachada eligen colores de cortina con R y cuántas elige depende de su ruido. La versión original
    # consumía exactamente 50 números de R aquí: se repite para que el trazado, las colisiones y las cajas no cambien.
    r0 = R.getstate()
    MT = {}
    def T(key, m, tu, tv=None, facade=False): MT[key] = dict(m=m, tu=tu, tv=tv or tu, facade=facade)
    T('asfalto', mat_tex('c_asfalto', tex_simple('tx_asfalto', 'asphalt', '#4a4946', 1024), 8, kind='asphalt'), 8)
    T('acera', mat_tex('c_acera', tex_simple('tx_acera', 'sidewalk', '#9c978d', 512), 2, kind='sidewalk'), 2)
    T('adoquin', mat_tex('c_adoquin', tex_simple('tx_adoquin', 'pavers', '#a89a84', 512), 3, kind='pavers'), 3)
    T('cesped', mat_tex('c_cesped', tex_simple('tx_cesped', 'grass', '#557a33', 256), 3), 3)
    T('ladrillo', mat_tex('c_ladrillo', tex_simple('tx_ladrillo', 'brick', '#b0603a', 512), 1.6, kind='brick'), 1.6)
    T('ladrillo2', mat_tex('c_ladrillo2', tex_simple('tx_ladrillo2', 'brick', '#94503a', 512), 1.6, kind='brick'), 1.6)
    for k, col in (('blanco', '#e2ddd0'), ('crema', '#e0c98e'), ('salmon', '#d98e6e'), ('celeste', '#8fb8c8'), ('menta', '#9cc4a0'), ('amarillo', '#e3c04a'), ('lila', '#b8a0c8')):
        T('rev_' + k, mat_tex('c_rev_' + k, tex_simple('tx_rev_' + k, 'plaster', col, 256), 3), 3)
    T('interior', mat_tex('c_interior', tex_simple('tx_interior', 'plaster', '#d8d4c8', 256), 3), 3)
    T('piso', mat_tex('c_piso', tex_simple('tx_piso', 'floor', '#b89a78', 256), 2), 2)
    T('madera', mat_tex('c_madera', tex_simple('tx_madera', 'wood', '#6b4c32', 128), 1), 1)
    T('concreto', mat_tex('c_concreto', tex_simple('tx_concreto', 'concrete', '#a49e94', 256), 3), 3)
    T('techo', mat_tex('c_techo', tex_simple('tx_techo', 'roof', '#8e8a84', 256), 4), 4)
    T('escombro', mat_tex('c_escombro', tex_simple('tx_escombro', 'rubble', '#7a7268', 256), 2), 2)
    T('lamina', mat_tex('c_lamina', tex_simple('tx_lamina', 'corr', '#8e9496', 256), 2.4, rough=.6, metal=.4, kind='corr'), 2.4)
    T('lamina2', mat_tex('c_lamina2', tex_simple('tx_lamina2', 'corr', '#8a7a6a', 256), 2.4, rough=.65, metal=.4, kind='corr'), 2.4)
    for k, col in (('rojo', '#8a3a2a'), ('azul', '#2e5a78'), ('verde', '#4a6a3c'), ('ocre', '#a8843c')):
        T('cont_' + k, mat_tex('c_cont_' + k, tex_simple('tx_cont_' + k, 'corr', col, 128), 2.4, rough=.7, metal=.35), 2.4)
    T('oxido', mat_tex('c_oxido', tex_simple('tx_oxido', 'rust', '#3a2a22', 128), 2), 2)
    # fachadas 6 x 6 m
    T('f_lad1', mat_tex('c_f_lad1', facade_tex('tx_f_lad1', 'brick', '#b0603a', '#c9ccc8'), 6, kind='facade'), 6, facade=True)
    T('f_lad2', mat_tex('c_f_lad2', facade_tex('tx_f_lad2', 'brick', '#9a5238', '#3a3a38'), 6, kind='facade'), 6, facade=True)
    T('f_lad3', mat_tex('c_f_lad3', facade_tex('tx_f_lad3', 'brick', '#a85e3e', '#e8e4dc', ruin=.12), 6, kind='facade'), 6, facade=True)
    T('f_rev1', mat_tex('c_f_rev1', facade_tex('tx_f_rev1', 'plaster', '#d9ceb4', '#4a4e50'), 6, kind='facade'), 6, facade=True)
    T('f_rev2', mat_tex('c_f_rev2', facade_tex('tx_f_rev2', 'plaster', '#c8cfc8', '#e0e0dc'), 6, kind='facade'), 6, facade=True)
    T('f_pan', mat_tex('c_f_pan', facade_tex('tx_f_pan', 'panel', '#a8a59c', '#2e3236', ruin=.1), 6, kind='facade'), 6, facade=True)
    T('f_ruina', mat_tex('c_f_ruina', facade_tex('tx_f_ruina', 'brick', '#8e5038', '#2a2a28', ruin=.55), 6, kind='facade'), 6, facade=True)
    T('f_vidrio', mat_tex('c_f_vidrio', facade_tex('tx_f_vidrio', 'glass', '#3a5566'), 6, rough=.25, metal=.3), 6, facade=True)
    T('loc1', mat_tex('c_loc1', shop_tex('tx_loc1', '#c8beaa'), 6, 3, kind='shop'), 6, 3, facade=True)
    T('loc2', mat_tex('c_loc2', shop_tex('tx_loc2', '#b07050'), 6, 3, kind='shop'), 6, 3, facade=True)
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
    # ---- versión nocturna: materiales nuevos (ninguno usa R: el trazado no cambia)
    T('teja', mat_tex('c_teja', tex_simple('tx_teja', 'teja', '#a4533a', 512), 2, rough=.75, kind='teja'), 2)
    T('teja2', mat_tex('c_teja2', tex_simple('tx_teja2', 'teja', '#6e4a3c', 512), 2, rough=.75, kind='teja'), 2)
    T('piedra', mat_tex('c_piedra', tex_simple('tx_piedra', 'piedra', '#8c8476', 512), 1.2, kind='piedra'), 1.2)
    T('piedra2', mat_tex('c_piedra2', tex_simple('tx_piedra2', 'piedra', '#6a6660', 512), 1.2, kind='piedra'), 1.2)
    T('bordillo', mat_tex('c_bordillo', tex_simple('tx_bordillo', 'concrete', '#b4ada2', 256), 1.5), 1.5)
    T('f_cristal', mat_tex('c_f_cristal', modern_tex('tx_f_cristal', 'cristal'), 6, rough=.12, metal=.55, kind='facade'), 6, facade=True)
    T('f_cristal2', mat_tex('c_f_cristal2', modern_tex('tx_f_cristal2', 'cristal2'), 6, rough=.15, metal=.5, kind='facade'), 6, facade=True)
    T('f_moderno', mat_tex('c_f_moderno', modern_tex('tx_f_moderno', 'moderno'), 6, rough=.4, metal=.1, kind='facade'), 6, facade=True)
    for k, a, b in (('1', '#1a0b3a', '#ff2e88'), ('2', '#00303a', '#19d3ff'), ('3', '#2a1200', '#ffb000'), ('4', '#06280f', '#3dff7a')):
        T('anuncio' + k, mat_tex('c_anuncio' + k, billboard_tex('tx_anuncio' + k, a, b), 6, 3), 6, 3, facade=True)
    for k, col, ro, me in (('rejilla', '#1a1b1c', .5, .6), ('aluminio', '#a9adb0', .3, .8), ('vidrio_osc', '#141b20', .05, .6), ('poste', '#2b2e30', .5, .6),
                           ('papelera', '#2f5a3a', .6, .3), ('verde_seto', '#2e4a26', .9, 0), ('madera2', '#8a6a48', .8, 0), ('marco_b', '#e9e6de', .6, 0),
                           ('marco_v', '#3d5a44', .6, 0), ('marco_n', '#2a2726', .6, .2), ('toldo_r', '#9a3428', .9, 0), ('toldo_v', '#2e6a4a', .9, 0), ('toldo_a', '#2a4a7a', .9, 0)):
        T(k, mat_col('c_' + k, col, ro, me), 1)
    # emisivos: el juego multiplica su intensidad (HDR + bloom). Farolas de sodio (cálidas) y LED (frías).
    for k, col in (('farol_c', '#ffb066'), ('farol_f', '#e6efff'), ('bombillo', '#ffd28a'), ('vidrio_luz', '#ffd9a8'), ('vidrio_luz_f', '#bcd4ff'),
                   ('neon_rosa', '#ff3aa8'), ('neon_cian', '#2ee8ff'), ('neon_verde', '#4dff7c'), ('neon_amar', '#ffd23a'), ('neon_rojo', '#ff3b30'), ('neon_azul', '#5a86ff'),
                   ('neon_blanco', '#f4f1ff'), ('franja', '#bfe6ff'), ('franja_c', '#ffc880'), ('baliza', '#ff2a1a'),
                   ('l_rojo', '#e0483a'), ('l_amar', '#f0c840'), ('l_azul', '#4a8ae0'), ('l_verde', '#4aa84c'), ('l_nar', '#f08a3a'), ('l_blanco', '#f4f0e4'),
                   ('sem_r_ns', '#ff2a1a'), ('sem_a_ns', '#ffb020'), ('sem_v_ns', '#20ff8a'), ('sem_r_ew', '#ff2a1a'), ('sem_a_ew', '#ffb020'), ('sem_v_ew', '#20ff8a')):
        T(k, mat_col('c_' + k, col, .4, 0, cull=k not in ('vidrio_luz', 'vidrio_luz_f'), emit=(col, 1.)), 1)
    int_materials(MT)
    R.setstate(r0)
    for _ in range(50): R.random()
    return MT

# ======================= constructor de mallas (coordenadas del juego) =======================
class Geo:
    def __init__(s, MT):
        s.MT = MT; s.P = {}; s.xf = None
        s.boxes = []; s.grid = {}; s.extra = []  # extra: solo para comprobar huecos (no se exporta)
        s.det = False  # True: piezas pequeñas (barandas, rejas, letreros pequeños) que el juego oculta de lejos
        s.grp = None; s.fine = 0.; s.noexp = False  # grupo de un interior (G.group) y tamaño máximo de sus caras (luz por vértice)
    @staticmethod
    def chunk(x, z):
        """Trozos de 65 m dentro del mapa; fuera del muro, el horizonte en 8 sectores."""
        if max(abs(x), abs(z)) > 131: return 's%d' % (int((math.atan2(z, x) + math.pi) / (2 * math.pi) * 8) % 8)
        return '%d_%d' % (min(3, max(0, int((x + 130) // 65))), min(3, max(0, int((z + 130) // 65))))
    def _get(s, m, pts):
        cx = sum(p[0] for p in pts) / len(pts); cz = sum(p[2] for p in pts) / len(pts)
        k = (m, s.grp, False) if s.grp else (m, s.chunk(cx, cz), s.det)
        if k not in s.P: s.P[k] = ([], [], [])
        return s.P[k]
    def _xf(s, p):
        if not s.xf: return p
        c, sn, tx, ty, tz = s.xf
        return (tx + c * p[0] + sn * p[2], ty + p[1], tz - sn * p[0] + c * p[2])
    def poly(s, m, pts, uvs):
        P = [s._xf(p) for p in pts]; V, F, U = s._get(m, P); i = len(V)
        if s.grp and s.fine and len(P) == 4:  # interiores: caras grandes en rejilla (la luz se guarda por vértice)
            a, b, c, d = P; d_ = lambda p, q: math.dist(p, q)
            nu = max(1, math.ceil(max(d_(a, b), d_(d, c)) / s.fine)); nv = max(1, math.ceil(max(d_(a, d), d_(b, c)) / s.fine))
            if nu * nv > 1:
                for j in range(nv + 1):
                    t = j / nv
                    for k in range(nu + 1):
                        u = k / nu; w = ((1 - u) * (1 - t), u * (1 - t), u * t, (1 - u) * t)
                        V.append(tuple(sum(w[q] * P[q][r] for q in range(4)) for r in range(3)))
                        U.append(tuple(sum(w[q] * uvs[q][r] for q in range(4)) for r in range(2)))
                for j in range(nv):
                    for k in range(nu): F.append((i + j * (nu + 1) + k, i + j * (nu + 1) + k + 1, i + (j + 1) * (nu + 1) + k + 1, i + (j + 1) * (nu + 1) + k))
                return
        V.extend(P); U.extend(uvs); F.append(tuple(range(i, i + len(pts))))
    def mesh(s, m, verts, faces, uv=(0, 0)):
        P = [s._xf(p) for p in verts]; V, F, U = s._get(m, P); i = len(V)
        V.extend(P); U.extend([uv] * len(verts)); F.extend(tuple(i + k for k in f) for f in faces)
    def D(s):
        """Contexto: lo que se crea dentro es detalle (el juego lo oculta de lejos)."""
        G = s
        class _C:
            def __enter__(c): c.p = G.det; G.det = True
            def __exit__(c, *a): G.det = c.p
        return _C()
    def mute(s, on=True, cols=True):
        """Contexto: la geometría creada dentro se descarta (el azar se conserva). Las colisiones se conservan;
        con cols=False solo sirven para colocar cosas y no se exportan."""
        G = s
        class _C:
            def __enter__(c):
                c.p = (G.P, G.noexp)
                if on: G.P = {}
                if on and not cols: G.noexp = True
            def __exit__(c, *a): G.P, G.noexp = c.p
        return _C()
    def quad(s, m, cx, cy, cz, nx, nz, w, h):
        """Rectángulo vertical de una sola cara, mirando hacia (nx, 0, nz)."""
        rx, rz = nz, -nx
        P = [(cx - rx * w / 2, cy - h / 2, cz - rz * w / 2), (cx + rx * w / 2, cy - h / 2, cz + rz * w / 2), (cx + rx * w / 2, cy + h / 2, cz + rz * w / 2), (cx - rx * w / 2, cy + h / 2, cz - rz * w / 2)]
        s.poly(m, P, [(0, 0), (1, 0), (1, 1), (0, 1)])
    # ---- colisiones
    def col(s, x0, y0, z0, x1, y1, z1, export=True):
        b = (x0, y0, z0, x1, y1, z1)
        (s.boxes if export and not s.noexp else s.extra).append(b)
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
    def face(s, m, pts, uvs, want):
        """Polígono plano con la normal hacia want (corrige el orden si la casa está reflejada)."""
        a, b, c = pts[0], pts[1], pts[2]
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]; vx, vy, vz = c[0] - b[0], c[1] - b[1], c[2] - b[2]
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0: pts = pts[::-1]; uvs = uvs[::-1]
        s.poly(m, pts, uvs)
    def dblob(s, x, y, z, r, m, sy=1.):
        """Como blob, pero con el azar de la decoración (no altera el trazado)."""
        t = (1 + 5 ** .5) / 2
        V = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
        F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        n = math.sqrt(1 + t * t); k = [dr(.85, 1.15) for _ in V]
        P = [(x + v[0] / n * r * k[i], y + v[1] / n * r * sy * k[i], z + v[2] / n * r * k[i]) for i, v in enumerate(V)]
        for f in F: s.poly(m, [P[f[0]], P[f[2]], P[f[1]]], [(0, 0), (1, 0), (0, 1)])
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
    rx, rz = nz, -nx  # derecha vista desde fuera (quien mira hacia -normal)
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
        s.doors = []; s.lifts = []; s.interiors = []; s.ilights = []; s.vehicles = []  # interiores (tools/interiores.py) y vehículos (assets/vehiculos.glb)
        s.furn = []; s.lights = []  # [x, y, z, tipo, color]: farolas, letreros, semáforos, balizas... (el juego pone halos, charcos de luz y luces dinámicas)
    # ---------- objetos sueltos ----------
    def crate(s, x, z, y=.15):
        s.crates.append([round(x, 3), round(y, 3), round(z, 3), 0 if rnd() < .5 else 1])
        s.G.col(x - .55, y, z - .35, x + .55, y + .53, z + .35, export=False)
    def crater(s, x, z, r, y=.02): s.craters.append([round(x, 2), round(z, 2), round(r, 2), y])
    def pile(s, x, z, r, base=.15):
        G = s.G; h = min(.42, r * .3); G.col(x - r * .55, base, z - r * .55, x + r * .55, base + h, z + r * .55)
        G.blob(x, base - .05, z, r, 'escombro', sy=h * 1.4 / r)
        with G.D():
            for i in range(int(5 + r * 5)):
                a = rnd() * 6.28; d = rnd() * r * .9; sz = rr(.25, .85) * (1 - d / r * .5)
                G.box(x + math.cos(a) * d, base - sz * .25 + (1 - d / r) * h * .7, z + math.sin(a) * d, sz * rr(.8, 1.6), sz * rr(.35, .8), sz * rr(.8, 1.4),
                      pick(['escombro', 'escombro', 'concreto', 'ladrillo2']), col=False, rot=(rr(-.5, .5), rr(0, 3), rr(-.5, .5)))
        if rnd() < .5:
            for i in range(3):
                bx, bz = x + rr(-r, r) * .5, z + rr(-r, r) * .5
                G.cyl(0, 0, 0, .015, .015, 0, 'oxido', 4, False, a=(bx, base + .1, bz), b=(bx + rr(-.8, .8), base + rr(1, 1.8), bz + rr(-.8, .8)))
    def car(s, x, z, alongX, burnt=None):
        """Coche aparcado: el juego dibuja el modelo (assets/vehiculos.glb, instanciado); aquí, sitio, tipo, color y colisión."""
        G = s.G; ry = (0 if alongX else math.pi / 2) + rr(-.12, .12)
        if burnt is None: burnt = rnd() < .3
        body = 'quemado' if burnt else pick(['taxi', 'taxi', 'taxi', 'rojo', 'azul', 'gris', 'blancoauto', 'negro'])
        typ = 'taxi' if body == 'taxi' else dpick(['sedan', 'sedan', 'hatch', 'suv', 'suv', 'pickup', 'deportivo', 'lujo'])
        paint = {'taxi': '#f2c014', 'rojo': dpick(['#9a1418', '#b8282a', '#6a0e12']), 'azul': dpick(['#14306a', '#2a5c9a', '#0e2238']),
                 'gris': dpick(['#6a6e72', '#8a8e92', '#3a3e42']), 'blancoauto': dpick(['#e8e8e4', '#d8d6d0']), 'negro': dpick(['#0e0f10', '#1a1c20']),
                 'quemado': '#2a221c'}[body]
        if typ == 'deportivo' and body in ('gris', 'blancoauto') and RD.random() < .5: paint = dpick(['#d84a14', '#2a8a4a', '#e8c020'])
        s.vehicles.append([round(x, 2), round(z, 2), round(ry, 3), typ, paint, 1 if burnt else 0, 1 if RD.random() < .18 else 0])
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
        G = s.G; kind = s.lamp_kind(x, z)
        G.cyl(x, y, z, .17, .15, .55, 'poste', 8); G.cyl(x, y + .55, z, .1, .065, 6.6, 'poste', 8)
        G.cyl(0, 0, 0, .045, .04, 0, 'poste', 6, False, a=(x, y + 6.6, z), b=(x + ax * .8, y + 7.12, z + az * .8))
        G.cyl(0, 0, 0, .04, .035, 0, 'poste', 6, False, a=(x + ax * .8, y + 7.12, z + az * .8), b=(x + ax * 1.6, y + 7.08, z + az * 1.6))
        s.lamp_head(x + ax * 1.75, y + 6.98, z + az * 1.75, ax, az, kind)
        G.col(x - .14, y, z - .14, x + .14, y + 4, z + .14)
        s.furn.append((x, z, ax, az))  # papeleras e hidrantes: al final, cuando ya están postes y árboles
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
        k = RD.randint(1, 4); G.box(x - L / 2 - .75, .2, z - Dp / 2 * e, 1.2, 1.9, .14, 'aluminio', col=False, sides={'+z': 'anuncio%d' % k, '-z': 'anuncio%d' % k}, vo=.2)
        G.box(x, 2.44, z, L - .2, .03, .1, 'franja', col=False); s.light(x, 2.2, z, 'sg', '#dfeaff')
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

    # ======================= versión nocturna: decoración (solo usa RD) =======================
    def light(s, x, y, z, kind, col=None):
        s.lights.append([round(x, 2), round(y, 2), round(z, 2), kind] + ([col] if col else []))
    def lamp_kind(s, x, z):
        i = max(0, min(len(SX) - 2, sum(1 for v in SX if v < x) - 1)); j = max(0, min(len(SZ) - 2, sum(1 for v in SZ if v < z) - 1))
        ds = district(i, j)
        if abs(x - SX[BLV]) < 10 or abs(z - SZ[BLV]) < 10 or ds in ('com', 'torre', 'palacio'): return 'lf'
        if ds in ('ruin', 'mix') and RD.random() < .18: return 'lx'
        return 'lc'
    def house_extras(s, x, z, fs, fx, X, Z, vis, col, ext, trim, plinth, style, side_open):
        """Fachada, jardín y tejado de una casa (todo visual salvo las columnas de la cochera)."""
        G = s.G; W, D, t, F, Y0 = 11, 9, .3, 3, .15; Y1 = Y0 + F; yr = Y0 + 2 * F + .25
        L = lambda lx, y, lz: (X(lx), y, Z(lz)); wn = lambda nx, ny, nz: (fx * nx, ny, fs * nz)
        # zócalo de piedra o concreto (sin tapar puertas)
        ph = .55
        for a, b in ((-W / 2 - .03, -.68), (.68, W / 2 + .03)): vis((a + b) / 2, Y0, -D / 2 - .03, b - a, ph, .06, plinth)
        vis(0, Y0, D / 2 + .03, W + .06, ph, .06, plinth); vis(-W / 2 - .03, Y0, 0, .06, ph, D, plinth)
        if side_open:
            for a, b in ((-D / 2, -1.25), (1.25, D / 2)): vis(W / 2 + .03, Y0, (a + b) / 2, .06, ph, b - a, plinth)
        else: vis(W / 2 + .03, Y0, 0, .06, ph, D, plinth)
        # esquineras y cornisa entre plantas
        cm = dpick(['concreto', plinth, 'marco_b']); topc = yr + (.55 if style == 'plana' else 0)
        for a in (-1, 1):
            for b in (-1, 1): vis(a * (W / 2 - .1), Y0, b * (D / 2 - .1), .36, topc - Y0, .36, cm)
        cb = dpick(['concreto', 'marco_b', cm])
        for a, b in ((-W / 2 - .05, -.66), (.66, W / 2 + .05)): vis((a + b) / 2, Y1 - .08, -D / 2 - .04, b - a, .16, .08, cb)
        vis(0, Y1 - .08, D / 2 + .04, W + .1, .16, .08, cb)
        for e in (-1, 1): vis(e * (W / 2 + .04), Y1 - .08, 0, .08, .16, D, cb)
        # aplique junto a la puerta
        vis(1.05, Y0 + 2.1, -D / 2 - .07, .16, .24, .1, 'marco_n'); vis(1.05, Y0 + 2.12, -D / 2 - .125, .11, .15, .012, 'bombillo')
        s.light(X(1.05), Y0 + 2.2, Z(-D / 2 - .35), 'lh')
        # antejardín: sendero, césped, setos y flores; a veces cochera
        carport = RD.random() < .4; gz0, gz1 = -7.3, -4.55
        vis(0, Y0, (gz0 - 5.4) / 2, 1.3, .025, -5.4 - gz0, 'adoquin')
        vis((-W / 2 - .75) / 2, Y0, (gz0 + gz1) / 2, W / 2 - .75, .02, gz1 - gz0, 'cesped')
        vis((W / 2 + .75) / 2, Y0, (gz0 + gz1) / 2, W / 2 - .75, .02, gz1 - gz0, 'concreto' if carport else 'cesped')
        for lx in (-4.6, -3.3, -2.0, 2.0, 3.3, 4.6):
            if carport and lx > 0: continue
            if RD.random() < .75: G.dblob(X(lx + dr(-.3, .3)), Y0 + .25, Z(-4.95), dr(.4, .6), 'verde_seto', .8)
            if RD.random() < .3: G.dblob(X(lx + dr(-.4, .4)), Y0 + .55, Z(-5.05), .18, dpick(['s_rojo', 's_amar', 'guayacan_r', 's_blanco']) if False else dpick(['s_rojo', 's_amar', 's_blanco', 's_nar']), .8)
        for lx in (-4.2, -2.4, 2.4, 4.2):
            if carport and lx > 0: continue
            if RD.random() < .5: G.dblob(X(lx), Y0 + .3, Z(-7.0), dr(.35, .55), 'verde_seto', .9)
        if carport:
            for cxp in (2.3, W / 2 - .25):
                G.cyl(X(cxp), Y0, Z(-7.0), .09, .09, 2.45, 'marco_b', 8); col(cxp, Y0, -7.0, .2, 2.45, .2)
            vis((2.0 + W / 2 + .1) / 2, Y0 + 2.45, -5.9, W / 2 - 1.9, .08, 2.9, 'lamina')
            vis((2.0 + W / 2 + .1) / 2, Y0 + 2.3, -7.0, W / 2 - 1.9, .15, .12, 'marco_b')
            vis(3.8, Y0 + 2.42, -5.9, .5, .03, .5, 'bombillo'); s.light(X(3.8), Y0 + 2.3, Z(-5.9), 'lh')
        # toldos y jardineras
        for wx in (-3.3, 3.3):
            if not (carport and wx > 0) and RD.random() < .4: vis(wx, Y0 + 2.32, -D / 2 - .4, 1.8, .05, .85, dpick(['toldo_r', 'toldo_v', 'toldo_a']), rot=(-.32 * fs, 0, 0))
            if RD.random() < .45:
                vis(wx, Y1 + .62, -D / 2 - .2, 1.5, .22, .28, 'madera2')
                with G.D():
                    for k in range(4): G.dblob(X(wx - .55 + k * .37), Y1 + .9, Z(-D / 2 - .2), .17, dpick(['hoja', 'verde_seto', 's_rojo', 's_amar']), .9)
        if RD.random() < .45: vis(-W / 2 - .18, Y1 + 1.5, dr(-2.5, 2.5), .3, .5, .8, 'gris')
        # cubierta
        o = .55; W2, D2 = W / 2 + o, D / 2 + o; yb = yr - .05; roof = dpick(['teja', 'teja', 'teja2'])
        if style in ('dos_aguas', 'cuatro_aguas'):
            G.face('madera2', [L(-W2, yb - .01, -D2), L(W2, yb - .01, -D2), L(W2, yb - .01, D2), L(-W2, yb - .01, D2)], [(0, 0)] * 4, wn(0, -1, 0))  # alero
            for e in (-1, 1): vis(0, yb - .2, e * D2, 2 * W2, .2, .06, 'madera2'); vis(e * W2, yb - .2, 0, .06, .2, 2 * D2, 'madera2')
            sl = math.hypot(D2, 2.1)
        if style == 'dos_aguas':
            hr = 2.1
            for e in (-1, 1):
                G.face(roof, [L(-W2, yb, e * D2), L(W2, yb, e * D2), L(W2, yb + hr, 0), L(-W2, yb + hr, 0)], [(-W2 / 2, 0), (W2 / 2, 0), (W2 / 2, sl / 2), (-W2 / 2, sl / 2)], wn(0, 1, e))
                yw = yb + hr * o / D2
                G.face(ext, [L(e * W / 2, yb, -D / 2), L(e * W / 2, yb, D / 2), L(e * W / 2, yw, D / 2), L(e * W / 2, yb + hr - .02, 0), L(e * W / 2, yw, -D / 2)], [(0, 0)] * 5, wn(e, 0, 0))
            vis(0, yb + hr - .08, 0, 2 * W2 + .05, .16, .32, 'teja2')
            if RD.random() < .5: vis(-2.6, yb + .6, 1.4, .7, hr + .3, .7, 'ladrillo')
        elif style == 'cuatro_aguas':
            hr = 2.0; rx = W2 - D2
            for e in (-1, 1):
                G.face(roof, [L(-W2, yb, e * D2), L(W2, yb, e * D2), L(rx, yb + hr, 0), L(-rx, yb + hr, 0)], [(-W2 / 2, 0), (W2 / 2, 0), (rx / 2, sl / 2), (-rx / 2, sl / 2)], wn(0, 1, e))
                G.face(roof, [L(e * W2, yb, -D2), L(e * W2, yb, D2), L(e * rx, yb + hr, 0)], [(-D2 / 2, 0), (D2 / 2, 0), (0, sl / 2)], wn(e, 1, 0))
            vis(0, yb + hr - .08, 0, 2 * rx + .1, .16, .3, 'teja2')
        elif style == 'terraza':
            with G.D():
                for e in (-1, 1):
                    vis(0, yr + .95, e * (D / 2 - .05), W, .05, .05, 'metal'); vis(e * (W / 2 - .05), yr + .95, 0, .05, .05, D, 'metal')
                    for k in range(23): vis(-W / 2 + .25 + k * .48, yr, e * (D / 2 - .05), .035, .95, .035, 'metal')
                    for k in range(19): vis(e * (W / 2 - .05), yr, -D / 2 + .25 + k * .45, .035, .95, .035, 'metal')
            for a in (-1, 1):
                for b in (-1, 1): vis(1.5 + a * 2.4, yr, b * 2.6, .14, 2.4, .14, 'madera2')
            for k in range(7): vis(1.5 + (k - 3) * .8, yr + 2.4, 0, .08, .12, 5.8, 'madera2')
            for b in (-1, 1): vis(1.5, yr + 2.3, b * 2.6, 5.2, .14, .14, 'madera2')
            for k in range(9):  # guirnalda de bombillos
                u = k / 8; vis(1.5 - 2.4 + u * 4.8, yr + 2.15 - math.sin(u * math.pi) * .3, -2.6 + u * 5.2, .07, .09, .07, 'bombillo')
            s.light(X(1.5), yr + 1.9, Z(0), 'lb')
            tx = -W / 2 + 1.6; vis(tx, yr, 1.8, 1.2, .3, 1.2, 'concreto'); G.cyl(X(tx), yr + .3, Z(1.8), .55, .5, 1.1, 'tanque', 10)
            for k in range(3): vis(-3.5 + k * 1.1, yr, -3.4, .6, .4, .6, 'madera2'); G.dblob(X(-3.5 + k * 1.1), yr + .65, Z(-3.4), .38, 'hoja', 1.1)
    def lamp_head(s, hx, hy, hz, ax, az, kind):
        G = s.G; lens = 'farol_f' if kind == 'lf' else 'farol_c'
        G.box(hx, hy, hz, .62 if ax else .3, .13, .3 if ax else .62, 'poste', col=False)
        G.box(hx, hy - .025, hz, .5 if ax else .22, .03, .22 if ax else .5, lens, col=False)
        s.light(hx, hy - .1, hz, kind)
    def traffic_light(s, px, pz, ax, az, grp, arm):
        """Semáforo: poste y brazo (ax, az) sobre la calzada; la cabeza mira al tráfico que llega."""
        G = s.G; G.cyl(px, 0, pz, .11, .09, 5.6, 'poste', 8); G.col(px - .12, 0, pz - .12, px + .12, 3, pz + .12)
        G.cyl(0, 0, 0, .06, .05, 0, 'poste', 6, False, a=(px, 5.35, pz), b=(px + ax * arm, 5.45, pz + az * arm))
        hx, hz = px + ax * (arm - .3), pz + az * (arm - .3)
        G.box(hx, 4.25, hz, .36 if grp == 'ns' else .3, 1.05, .3 if grp == 'ns' else .36, 'negro', col=False)
        for k, c in enumerate(('r', 'a', 'v')):
            y = 5.0 - k * .33
            for e in (-1, 1):
                if grp == 'ns': G.box(hx, y, hz + e * .16, .2, .2, .03, 'sem_%s_ns' % c, col=False)
                else: G.box(hx + e * .19, y, hz, .03, .2, .2, 'sem_%s_ew' % c, col=False)
        s.light(hx, 4.65, hz, 's' + grp[0])
        return hx, hz
    def facade_extras(s, sx, z, sw, d, sh, fac, culata, shop, full, dmg):
        G = s.G; top = .15 + sh; modern = fac in ('f_vidrio', 'f_moderno', 'f_cristal', 'f_cristal2'); y0 = 3.15 if shop else .15
        aligned = abs(sw / 3 - round(sw / 3)) < .01 and abs(d / 3 - round(d / 3)) < .01
        if not modern and sh > 3 and aligned and RD.random() < .55:  # pilastras entre vanos
            pm = dpick(['concreto', 'marco_b', 'piedra2'])
            for e in (-1, 1):
                for k in range(int(round(sw / 3)) + 1): G.box(sx - sw / 2 + k * 3, y0, z + e * (d / 2 + .05), .26, top - y0, .1, pm, col=False)
                if not culata:
                    for k in range(int(round(d / 3)) + 1): G.box(sx + e * (sw / 2 + .05), y0, z - d / 2 + k * 3, .1, top - y0, .26, pm, col=False)
        if full and not modern and sh > 3: G.box(sx, top - .38, z, sw + .45, .38, d + .45, dpick(['concreto', 'marco_b', 'piedra2']), col=False)  # cornisa
        if full and not dmg and RD.random() < (.6 if modern else .3):  # franja de LED en el antepecho
            fm = dpick(['franja', 'franja', 'franja_c']); yy = sh + 1.33
            for e in (-1, 1): G.box(sx, yy, z + e * (d / 2 + .02), sw + .04, .08, .06, fm, col=False); G.box(sx + e * (sw / 2 + .02), yy, z, .06, .08, d, fm, col=False)
        if full and not dmg and sh >= 12 and RD.random() < .35:  # valla luminosa en la azotea
            e = dpick([-1, 1]); k = RD.randint(1, 4); yb = sh + .45 + 1.6; bz = z + e * (d / 2 - 1.2)
            for a in (-2.4, 2.4): G.box(sx + a, sh + .45, bz, .14, 1.7, .14, 'poste', col=False); G.box(sx + a, sh + .45, bz - e * .9, .1, 1.7, .1, 'poste', col=False)
            G.box(sx, yb, bz, 6, 3, .2, 'negro', col=False, sides={'+z' if e > 0 else '-z': 'anuncio%d' % k}, vo=yb)
            text3d(G, dpick(['HOTEL', 'SEGUROS', 'BANCO', 'TINTO', 'RADIO 7', 'TAXIS', 'LOTERÍA', 'CERVEZA', 'MOTEL', 'FARMACIA 24H', 'CINE', 'DISCOTECA']), sx, yb + 1.5, bz + e * .1, '+z' if e > 0 else '-z', 5.2, 1.1, 'neon_blanco')
            s.light(sx, yb + 1.5, bz + e * 2, 'bb', ['#ff2e88', '#19d3ff', '#ffb000', '#3dff7a'][k - 1])
        if shop and sh >= 9 and not dmg and RD.random() < .3:  # letrero vertical de neón en la esquina
            e = dpick([-1, 1]); ez = dpick([-1, 1]); px = sx + e * (sw / 2 - .7); pz = z + ez * (d / 2 + .6); word = dpick(['HOTEL', 'BAR', 'CAFÉ', 'BILLAR', 'SALSA', 'PIZZA', 'DISCO', 'TANGO'])
            nm = dpick(['neon_rosa', 'neon_cian', 'neon_rojo', 'neon_amar', 'neon_verde', 'neon_azul']); hgt = len(word) * .5 + .4; ytop = 3.6 + hgt
            G.box(px, 3.6, pz, .14, hgt, .9, 'negro', col=False); G.box(px, ytop - .3, z + ez * (d / 2 + .1), .08, .08, .3, 'poste', col=False)
            for i, ch in enumerate(word):
                for side in (1, -1): text3d(G, ch, px + side * .07, ytop - .45 - i * .5, pz, '+x' if side > 0 else '-x', .6, .38, nm)
            s.light(px, ytop - hgt / 2, pz, 'sg', {'neon_rosa': '#ff3aa8', 'neon_cian': '#2ee8ff', 'neon_rojo': '#ff3b30', 'neon_amar': '#ffd23a', 'neon_verde': '#4dff7c', 'neon_azul': '#5a86ff'}[nm])
        if not modern and full and RD.random() < .5:  # aires acondicionados
            with G.D():
                for k in range(RD.randint(1, 4)):
                    e = dpick([-1, 1]); fl = RD.randint(1, max(1, int(sh / 3) - 1)); bx = sx - sw / 2 + 1.5 + 3 * RD.randint(0, max(0, int(sw / 3) - 1))
                    G.box(bx + dr(-.5, .5), fl * 3 + .5, z + e * (d / 2 + .2), .75, .45, .35, 'gris', col=False)
        if full and top >= 24: G.box(sx + sw / 2 - .4, sh + 1.35, z + d / 2 - .4, .22, .22, .22, 'baliza', col=False); s.light(sx + sw / 2 - .4, sh + 1.45, z + d / 2 - .4, 'b')
    def modern_tower(s, x, z, w, d):
        """Torre de oficinas: vestíbulo acristalado de doble altura, dos cuerpos con retranqueo, aletas de aluminio,
        último piso acristalado (interior explorable, con ascensor) y coronación con LED."""
        G = s.G; F = RD.randint(18, 30); fm = dpick(['f_cristal', 'f_cristal', 'f_cristal2', 'f_moderno']); h1 = int(F * dr(.6, .72))
        crown = dpick(['franja', 'franja', 'franja_c']); y1 = 3.15 + (h1 - 1) * 3; y2 = y1 + (F - h1) * 3
        LT = 6.15; w2, d2 = w - 1.2, d - 1.2; ytop = y2 - 3.6; e = dpick([-1, 1])
        G.box(x, LT, z, w, y1 - LT, d, fm, col=False, sides={'-y': 'techo', '+y': 'techo'}, vo=3.15)
        G.box(x, y1, z, w2, ytop - y1, d2, fm, col=False, sides={'-y': None, '+y': None}, vo=3.15)
        G.box(x, ytop - .2, z, w2 + .12, .2, d2 + .12, 'aluminio', col=False)
        G.box(x, y2, z, w2 + .3, .4, d2 + .3, 'techo', col=False)
        for (tw, td, ya, yb) in ((w, d, LT, y1), (w2, d2, y1, y2)):
            for k_ in (-1, 1):
                for k in range(int(round(tw / 3)) + 1): G.box(x - tw / 2 + 3 * k, ya, z + k_ * (td / 2 + .12), .08, yb - ya, .24, 'aluminio', col=False)
                for k in range(int(round(td / 3)) + 1): G.box(x + k_ * (tw / 2 + .12), ya, z - td / 2 + 3 * k, .24, yb - ya, .08, 'aluminio', col=False)
                yc = yb + (.26 if yb == y2 else -.14)
                G.box(x, yc, z + k_ * (td / 2 + .26), tw + .6, .14, .06, crown, col=False); G.box(x + k_ * (tw / 2 + .26), yc, z, .06, .14, td + .6, crown, col=False)
            for f in range(4, int((yb - ya) / 3), 4):
                if ya + f * 3 < ytop - 1: G.box(x, ya + f * 3 - .06, z, tw + .5, .12, td + .5, 'aluminio', col=False)
        G.box(x, y2 + .4, z, w2 * .5, 3.2, d2 * .5, 'metal', col=False)
        G.cyl(x, y2 + 3.6, z, .16, .05, 9, 'aluminio', 6); G.box(x, y2 + 12.6, z, .3, .3, .3, 'baliza', col=False); s.light(x, y2 + 12.75, z, 'b')
        cz = z + e * (d / 2 + 1.1)
        G.box(x, 3.0, cz, 5.2, .15, 2.2, 'aluminio', col=False); G.box(x, 2.97, cz, 4.8, .03, 1.8, 'franja_c', col=False)
        for a in (-2.3, 2.3): G.cyl(x + a, .15, z + e * (d / 2 + 2), .07, .07, 2.85, 'aluminio', 8)
        name = dpick(['TORRE CENTRAL', 'EDIFICIO DEL RÍO', 'TORRE NORTE', 'CENTRO EMPRESARIAL', 'TORRE ALAMEDA', 'TORRE ORIENTAL'])
        text3d(G, name, x, 3.55, z + e * (d / 2 + 2.15), '+z' if e > 0 else '-z', 4.6, .38, 'neon_blanco')
        s.light(x, 2.6, z + e * (d / 2 + 1.6), 'lf')
        bid = 'int_t%d' % len(s.lifts)
        s.acc_building(bid, x, z, w, d, e, LT, [(x - w / 2, z - d / 2, x + w / 2, z + d / 2, LT, y1), (x - w2 / 2, z - d2 / 2, x + w2 / 2, z + d2 / 2, y1, ytop)],
                       (x - w2 / 2, z - d2 / 2, x + w2 / 2, z + d2 / 2, ytop, y2), 'fblr', name, lobby='gggg', nfloors=F)
        G.col(x - w / 2, .15, z - d / 2, x + w / 2, y1, z + d / 2, export=False); G.col(x - w2 / 2, y1, z - d2 / 2, x + w2 / 2, y2, z + d2 / 2, export=False)
    def skyline(s):
        """Horizonte fuera del mapa: torres y edificios que siguen por el valle (sin colisión), sobre la falda de las montañas."""
        G = s.G; placed = []
        def hm(x, z):  # misma altura que build_montanas (en Blender, y = -z)
            y = -z; dd = max(abs(x), abs(y)) - 130
            if dd <= 0: return 0.
            t = min(1., dd / 330); a = math.atan2(y, x); side = .45 + .55 * abs(math.cos(a)) ** 1.3
            H = 205 * side * (1 + .16 * math.sin(5 * a + 1) + .09 * math.sin(11 * a + 2.3) + .05 * math.sin(23 * a + .7))
            return H * (3 * t * t - 2 * t * t * t) ** 1.1
        tries = 0
        while len(placed) < 72 and tries < 6000:
            tries += 1; side = RD.randint(0, 3); u = dr(-215, 215); v = dr(146, 235)
            x, z = [(u, -v), (u, v), (-v, u), (v, u)][side]
            if abs(x - 6) < 16 and abs(z) > 120: continue  # corredor del metro
            w = RD.choice([9, 12, 15, 18, 21, 24]); d = RD.choice([9, 12, 15, 18, 21])
            if any(abs(x - px) < (w + pw) / 2 + 5 and abs(z - pz) < (d + pd) / 2 + 5 for px, pz, pw, pd in placed): continue
            base = min(hm(x + a * w / 2, z + b * d / 2) for a in (-1, 1) for b in (-1, 1)) - 1.5
            ns = abs(z) > abs(x); hgt = (dr(24, 105) if ns else dr(12, 48)) * (1.35 if RD.random() < .12 else 1); hgt = max(9, round(hgt / 3) * 3)
            fm = dpick(['f_cristal', 'f_cristal', 'f_cristal2', 'f_moderno', 'f_rev1', 'f_rev2', 'f_lad1', 'f_lad2', 'f_pan', 'f_vidrio'])
            G.box(x, base, z, w, hgt, d, fm, col=False, sides={'+y': 'techo', '-y': None}, vo=base + .15); placed.append((x, z, w, d))
            top = base + hgt
            if fm in ('f_cristal', 'f_cristal2', 'f_moderno') and RD.random() < .65:
                cr = dpick(['franja', 'franja_c', 'franja'])
                for e in (-1, 1): G.box(x, top - .2, z + e * (d / 2 + .03), w + .08, .2, .06, cr, col=False); G.box(x + e * (w / 2 + .03), top - .2, z, .06, .2, d, cr, col=False)
            if hgt > 54: G.box(x, top, z, .35, .35, .35, 'baliza', col=False); s.light(x, top + .2, z, 'b')
            if RD.random() < .18 and hgt < 50:
                k = RD.randint(1, 4); e = -1 if (z > 0 if ns else x > 0) else 1
                if ns: G.box(x, top, z + e * (d / 2 - 1), 9, 4.5, .3, 'negro', col=False, sides={'+z' if e > 0 else '-z': 'anuncio%d' % k}, vo=top)
                else: G.box(x + e * (w / 2 - 1), top, z, .3, 4.5, 9, 'negro', col=False, sides={'+x' if e > 0 else '-x': 'anuncio%d' % k}, vo=top)
    def street_furniture(s, x, z, ax, az):
        """Junto a una farola: papelera, a veces hidrante (si hay sitio)."""
        G = s.G; ux, uz = (0, 1) if ax else (1, 0)
        if RD.random() < .3:
            bx, bz = x + ux * 1.3, z + uz * 1.3
            if not G.inside(bx, .5, bz, .35):
                G.cyl(bx, 0, bz, .22, .22, .85, 'papelera', 10); G.cyl(bx, .85, bz, .24, .24, .05, 'aluminio', 10); G.col(bx - .22, 0, bz - .22, bx + .22, .9, bz + .22)
        if RD.random() < .08:
            hx, hz = x - ux * 1.6, z - uz * 1.6
            if not G.inside(hx, .4, hz, .3): G.cyl(hx, 0, hz, .13, .11, .62, 'amarillo', 8); G.cyl(hx, .62, hz, .14, .02, .14, 'amarillo', 8); G.col(hx - .14, 0, hz - .14, hx + .14, .75, hz + .14)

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
            cx = x0 + k * 3 + 1.5; col = pick(SIGNC); txt = pick(SHOPS); st = RD.random()
            LC = {'s_rojo': '#e0483a', 's_amar': '#f0c840', 's_azul': '#4a8ae0', 's_verde': '#4aa84c', 's_nar': '#f08a3a', 's_blanco': '#f4f0e4'}
            if st < .55:  # caja de luz: el letrero brilla y las letras se recortan oscuras
                G.box(cx, y0 + 2.32, fz + e * .06, 2.7, .62, .12, 'l_' + col[2:], col=False)
                text3d(G, txt, cx, y0 + 2.63, fz + e * .12, nz, 2.4, .36, 'letra_n'); s.light(cx, y0 + 2.4, fz + e * .5, 'sg', LC[col])
            elif st < .85:  # neón sobre fondo oscuro
                nm = dpick(['neon_rosa', 'neon_cian', 'neon_verde', 'neon_amar', 'neon_rojo', 'neon_azul', 'neon_blanco'])
                G.box(cx, y0 + 2.32, fz + e * .06, 2.7, .62, .12, 'negro', col=False)
                text3d(G, txt, cx, y0 + 2.63, fz + e * .12, nz, 2.4, .36, nm)
                s.light(cx, y0 + 2.4, fz + e * .5, 'sg', {'neon_rosa': '#ff3aa8', 'neon_cian': '#2ee8ff', 'neon_verde': '#4dff7c', 'neon_amar': '#ffd23a', 'neon_rojo': '#ff3b30', 'neon_azul': '#5a86ff', 'neon_blanco': '#f4f1ff'}[nm])
            else:  # apagado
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
                        with G.D():
                            for i in range(8): G.box(xc - 1.12 + i * .32, yb + .09, fz + e * 1.07, .035, .96, .035, 'metal', col=False)
                            for q in (-1, 1): G.box(xc + q * 1.15, yb + 1.05, fz + e * .55, .06, .06, 1.1, 'metal', col=False)
                        if rnd() < .3: G.box(xc + rr(-.6, .6), yb + .09, fz + e * .7, .5, .6, .3, pick(['s_verde', 'hoja', 'cont_ocre']), col=False)
                    elif rnd() < .12: G.box(xc + .7, yb + .25, fz + e * .25, .75, .5, .45, 'gris', col=False)
                xc += 3
    def building(s, x, z, w, d, floors=None, fac=None, shop=True, dmg=None, balc=.15, culata=None, tower=False, ent=None):
        G = s.G
        if tower:  # se genera el edificio original sin dibujarlo (mismo azar y colisiones) y encima la torre
            nt, nf = len(s.tall), len(s.fires)
            with G.mute(cols=False): s.building(x, z, w, d, floors, fac, shop, dmg, balc, culata)
            del s.tall[nt:]; del s.fires[nf:]
            s.modern_tower(x, z, max(6, math.floor(w / 3) * 3), max(6, math.floor(d / 3) * 3)); return
        w = max(6, math.floor(w / 3) * 3); d = max(6, math.floor(d / 3) * 3)
        floors = floors or ri(3, 7); h = floors * 3; fac = fac or pick(FAC_RES)
        dmg = (rnd() < .3) if dmg is None else dmg
        if dmg and fac != 'f_vidrio': fac = 'f_ruina' if rnd() < .6 else fac
        if culata is None: culata = rnd() < .5
        if not dmg and fac in ('f_rev1', 'f_rev2', 'f_pan') and RD.random() < .3: fac = 'f_moderno'  # algunas fachadas modernas
        shopm = pick(['loc1', 'loc2'])
        n = ri(2, 3) if dmg else 1
        n = max(1, min(n, int(w // 6))); sw = w / n; x0 = x - w / 2
        acc = ent is not None and not dmg and floors >= 7 and n == 1 and shop
        for k in range(n):
            full = (not dmg) or rnd() < .4
            sh = h if full else max(3, round(h * rr(.25, .8) / 3) * 3)
            sx = x0 + sw * (k + .5)
            side = {'+x': 'ladrillo', '-x': 'ladrillo'} if culata else {}
            if acc:  # planta baja con vestíbulo acristalado y último piso acristalado
                fs = '+z' if ent > 0 else '-z'; bs = '-z' if ent > 0 else '+z'; yt0 = .15 + sh - 3
                G.box(sx, .15, z, sw, 3, d, shopm, col=False, sides=dict(side, **{'+y': None, '-y': None, fs: None}), vo=.15)
                G.box(sx, 3.15, z, sw, yt0 - 3.15, d, fac, col=False, sides=dict(side, **{'-y': None, '+y': None}), vo=3.15)
                G.box(sx, yt0, z, sw, 3, d, fac, col=False, sides={fs: None, bs: None, '+y': None, '-y': None, '+x': side.get('+x', fac), '-x': side.get('-x', fac)}, vo=3.15)
                for zz, ee in ((z + d / 2, 1), (z - d / 2, -1)):  # mismo orden que los locales de antes (consumen R)
                    if ee == ent:
                        nl = len(s.lights)
                        with G.mute(cols=False): s.shop_front(sx - sw / 2, sx + sw / 2, zz, ee)
                        del s.lights[nl:]
                    else: s.shop_front(sx - sw / 2, sx + sw / 2, zz, ee)
                name = dpick(['EDIFICIO LOS ANDES', 'EDIFICIO SAN JUAN', 'RESIDENCIAS LA PLAYA', 'EDIFICIO ARANJUEZ', 'EDIFICIO JUNÍN', 'RESIDENCIAS BOSTON'])
                text3d(G, name, sx, 3.5, z + ent * (d / 2 + .02), fs, min(sw - 2, 7), .42, 'neon_blanco')
                bid = 'int_a%d' % len(s.lifts)
                s.acc_building(bid, sx, z, sw, d, ent, 3.15, [(sx - sw / 2, z - d / 2, sx + sw / 2, z + d / 2, 3.15, yt0)], (sx - sw / 2, z - d / 2, sx + sw / 2, z + d / 2, yt0, .15 + sh),
                               'fb', name, lobby='gwww', kind='apartamento', nfloors=floors)
                G.col(sx - sw / 2, .15, z - d / 2, sx + sw / 2, .15 + sh, z + d / 2, export=False)
            elif shop:
                G.box(sx, .15, z, sw, 3, d, shopm, col=False, sides=dict(side, **{'+y': None, '-y': None}) if side else {'+y': None, '-y': None}, vo=.15)
                if sh > 3: G.box(sx, 3.15, z, sw, sh - 3, d, fac, col=False, sides=dict(side, **{'-y': None}), vo=3.15)
                s.shop_front(sx - sw / 2, sx + sw / 2, z + d / 2, 1); s.shop_front(sx - sw / 2, sx + sw / 2, z - d / 2, -1)
            else:
                G.box(sx, .15, z, sw, sh, d, fac, col=False, sides=side, vo=.15)
            if not acc: G.col(sx - sw / 2, .15, z - d / 2, sx + sw / 2, .15 + sh, z + d / 2)
            for f in range(1, int(sh / 3)): G.box(sx, f * 3 + .1, z, sw + .12, .14, d + .12, 'concreto', col=False)
            s.facade_extras(sx, z, sw, d, sh, fac, culata, shop, full, dmg)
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
        style = dpick(['plana', 'terraza', 'dos_aguas', 'dos_aguas', 'cuatro_aguas', 'cuatro_aguas']); trim = dpick(['marco', 'marco_b', 'marco_b', 'marco_v', 'marco_n'])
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
                P(c - w / 2 + FT / 2, yb + sill, 0, FT, top - sill, t + .04, trim); P(c + w / 2 - FT / 2, yb + sill, 0, FT, top - sill, t + .04, trim)
                P(c, yb + top - FT, 0, w, FT, t + .04, trim)
                if sill > 0:
                    P(c, yb + sill, 0, w, FT, t + .04, trim); P(c, yb + sill - .06, sg * (t / 2 + .07), w + .24, .06, .14, 'concreto')
                    if rnd() < .45: P(c, yb + sill + (top - sill) * .55, 0, w - 2 * FT, (top - sill) * .45 - FT, .02, 'vidrio')
                    if RD.random() < .42:  # ventana iluminada: una sola cara hacia fuera (desde dentro no tapa la vista)
                        o = n + sg * (t / 2 - .06); ph = top - sill - 2 * FT; py = yb + sill + FT + ph / 2; pm = 'vidrio_luz' if RD.random() < .75 else 'vidrio_luz_f'
                        if along_x: G.quad(pm, X(c), py, Z(o), 0, fs * sg, w - 2 * FT, ph)
                        else: G.quad(pm, X(o), py, Z(c), fx * sg, 0, w - 2 * FT, ph)
                    if yb < 1 and rnd() < .75:  # reja en las ventanas de la planta baja
                        with G.D():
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
        plinth = dpick(['concreto', 'piedra', 'piedra', 'piedra2'])
        wallX(fz, Y0, [door(0), win(-3.3), win(3.3)]); wallX(bz, Y0, [win(3)])
        wallZ(-sx, Y0, [win(-1.6)])
        rs = [(0, 2.4, .35, 2.7)] if rnd() < .4 else [win(0)]  # mismo orden de azar que antes
        wallZ(sx, Y0, rs)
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
        with G.mute(style != 'plana'):  # con tejado o terraza, el antepecho, el tanque y las varillas no se dibujan (el azar se consume igual)
            for e in (-1, 1): vis(0, Y0 + 2 * F + .25, e * (D / 2 - .1), W, .55, .2, ext); vis(e * (W / 2 - .1), Y0 + 2 * F + .25, 0, .2, .55, D - .4, ext)
            vis(W / 2 - .25, Y0, -D / 2 - .08, .1, 2 * F + .2, .1, 'metal')
            tx = -W / 2 + 1.6; vis(tx, Y0 + 2 * F + .25, 1.8, 1.2, .3, 1.2, 'concreto'); G.cyl(X(tx), Y0 + 2 * F + .55, Z(1.8), .55, .5, 1.1, 'tanque', 10)
            with G.D():
                for (a, b) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    for k in range(3): G.cyl(X(a * (W / 2 - .2) + k * .06 * a), Y0 + 2 * F + .25, Z(b * (D / 2 - .2)), .012, .012, rr(.8, 1.3), 'oxido', 4, False)
        s.house_extras(x, z, fs, fx, X, Z, vis, col, ext, trim, plinth, style, rs[0][2] < .5)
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
                fl = ri(7, 14); fc = pick(FAC_COM); dm = rnd() < .2  # mismo orden que los argumentos de antes
                s.building(lx, lz, BW / 2 - 3, BD / 2 - 3, floors=fl, fac=fc, dmg=dm, balc=.08, tower=not dm and RD.random() < .85)
        if rnd() < .7: e = -1 if rnd() < .5 else 1; s.bus_stop(cx + rr(-4, 4), z0 - 1.4 if e < 0 else z1 + 1.4, e)
    def apt_block(s, x0, x1, z0, z1):
        BW, BD = x1 - x0, z1 - z0; cx = (x0 + x1) / 2
        fl = ri(5, 9); fc = pick(FAC_RES); dm = rnd() < .3  # mismo orden que los argumentos de antes
        s.building(cx, z0 + 7, BW - 5, 9, floors=fl, fac=fc, dmg=dm, balc=.4, ent=-1)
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
        s.landmark('torre', cx, cz, [])
        s.acc_building('int_aguja', cx, cz, 20, 14, 1, 5.0, [(cx - 9, cz - 6, cx + 9, cz + 6, 5.0, 66.0)], (cx - 9, cz - 6, cx + 9, cz + 6, 66.0, 72.0), 'fblr',
                       'TORRE DEL VALLE', lobby='gggg', kind='mirador', style='marmol', nfloors=24)
        G = s.G; G.col(cx - 9.6, 72, cz - 6.6, cx + 9.6, 94, cz + 6.6); G.col(cx - 10, 0, cz - 7, cx + 10, 104, cz + 7, export=False)
        for e in (-1, 1): s.planter(cx + e * 11.4, cz, 1.6, 8); s.tree(cx + e * 11.4, cz - e * 9.4)
        s.tree(x0 + 2.5, z0 + 2.5); s.tree(x1 - 2.5, z1 - 2.5)
        s.car(cx - 6, z1 - 2.8, True); s.dumpster(x1 - 2, z0 + 3, True); s.crate(cx + 6, z1 - 3)
        if rnd() < .6: s.bus_stop(cx + rr(-4, 4), z1 + 1.4, 1)
    def iglesia_block(s, x0, x1, z0, z1):
        cx, cz = (x0 + x1) / 2, z0 + 15
        s.iglesia(cx, cz)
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
            paint(e * (L / 2 - 3.1), -e * (hw - .3) / 2 - e * (.25 if hw > 7 else 0), .4, hw - .6 - (1.1 if hw > 7 else 0))  # línea de detención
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
        G.col(MX - 4.3, DECK, -VL / 2, MX + 4.3, DTOP, VL / 2)
        for q in range(15):
            zc, SL = -VL / 2 + (q + .5) * VL / 15, VL / 15
            G.box(MX, DECK, zc, 8.6, DTOP - DECK, SL, 'concreto', col=False)
            for e in (-1, 1): G.box(MX + e * 4.2, DTOP, zc, .25, 1.05, SL, 'concreto', col=False); G.box(MX + e * 4.33, DECK + .15, zc, .06, .6, SL, 'oscuro', col=False)
            for t in (-1.9, 1.9):
                G.box(MX + t, DTOP, zc, 2.8, .08, SL, 'escombro', col=False)
                for r_ in (-.72, .72): G.box(MX + t + r_, DTOP + .08, zc, .07, .15, SL, 'metal', col=False)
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
            G.box(MX + e * 5.6, DTOP + 5.9, STC, .12, .05, STL - 1, 'franja', col=False)
            for q in range(4): s.light(MX + e * 5.6, DTOP + 5.6, STC - STL / 2 + 3 + q * (STL - 6) / 3, 'lf')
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
        for a in range(4):
            for b in range(4): G.box(-131 + 32.75 + a * 65.5, -.02, -131 + 32.75 + b * 65.5, 65.5, .02, 65.5, 'asfalto', col=False, bottom=False)
        for i in range(len(SX) - 1):
            for j in range(len(SZ) - 1):
                x0, x1, z0, z1 = SX[i] + hwX(i), SX[i + 1] - hwX(i + 1), SZ[j] + hwZ(j), SZ[j + 1] - hwZ(j + 1); cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
                ds = district(i, j)
                G.box(cx, 0, cz, x1 - x0, .15, z1 - z0, 'adoquin' if ds in ('berrio', 'palacio', 'iglesia', 'torre') else 'acera')
                G.box(cx, 0, z0 + .1, x1 - x0 + .04, .16, .24, 'bordillo', col=False, bottom=False); G.box(cx, 0, z1 - .1, x1 - x0 + .04, .16, .24, 'bordillo', col=False, bottom=False)
                G.box(x0 + .1, 0, cz, .24, .16, z1 - z0 - .4, 'bordillo', col=False, bottom=False); G.box(x1 - .1, 0, cz, .24, .16, z1 - z0 - .4, 'bordillo', col=False, bottom=False)
                for (ax_, c_, a0_, a1_) in ((True, z0 - .3, x0, x1), (True, z1 + .3, x0, x1), (False, x0 - .3, z0, z1), (False, x1 + .3, z0, z1)):
                    v_ = a0_ + dr(3, 9)
                    while v_ < a1_ - 3:
                        if ax_: G.box(v_, 0, c_, .9, .014, .42, 'rejilla', col=False, bottom=False)
                        else: G.box(c_, 0, v_, .42, .014, .9, 'rejilla', col=False, bottom=False)
                        v_ += dr(16, 26)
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
            G.col(-129, 0, e * 127.5 - 1.5, 129, 3.5, e * 127.5 + 1.5); G.col(e * 127.5 - 1.5, 0, -129, e * 127.5 + 1.5, 3.5, 129)
            for k in range(4):
                G.box(-129 + 32.25 + k * 64.5, 0, e * 127.5, 64.5, 3.5, 3, 'concreto', col=False); G.box(e * 127.5, 0, -129 + 32.25 + k * 64.5, 3, 3.5, 64.5, 'concreto', col=False)
            for k in range(14):
                G.box(rr(-125, 125), 3.5, e * 127.5, rr(1, 3), rr(.5, 1.5), rr(1, 3), 'escombro', col=False, rot=(rr(-.3, .3), rr(0, 3), 0))
                G.box(e * 127.5, 3.5, rr(-125, 125), rr(1, 3), rr(.5, 1.5), rr(1, 3), 'escombro', col=False, rot=(0, rr(0, 3), rr(-.3, .3)))
        # extracción: el juego dibuja el anillo; aquí, el poste
        G.box(118 + 3.5, 0, 118 + 3.5, .15, 3, .15, 'metal'); s.crater(118, 118, 5, .03)
        s.plant()
        # semáforos en los cruces interiores: cuatro por cruce (dos para cada sentido)
        for i in range(1, len(SX) - 1):
            for j in range(1, len(SZ) - 1):
                x, z, hx, hz = SX[i], SZ[j], hwX(i), hwZ(j)
                for (cx_, cz_, ax_, az_, grp) in ((x + hx + .9, z + hz + .9, -1, 0, 'ns'), (x - hx - .9, z - hz - .9, 1, 0, 'ns'),
                                                  (x + hx + .9, z - hz - .9, 0, 1, 'ew'), (x - hx - .9, z + hz + .9, 0, -1, 'ew')):
                    if G.inside(cx_, 1, cz_, .12): continue
                    arm = (hx if grp == 'ns' else hz) * (.55 if (i == BLV and grp == 'ns') or (j == BLV and grp == 'ew') else .7)
                    s.traffic_light(cx_, cz_, ax_, az_, grp, arm)
                    if grp == 'ns' and ax_ < 0:  # placas con el nombre de las calles
                        for (txt, nrm, ox, oz) in (('CALLE %d' % (58 - 2 * j) if j != BLV else 'AV. COLOMBIA', '+x', .12, 0), ('CARRERA %d' % (55 - 2 * i) if i != BLV else 'CRA. BOLÍVAR', '+z', 0, .12)):
                            if nrm == '+x': G.box(cx_ + .08, 3.1, cz_, .04, .26, 1.5, 'cartel_v', col=False)
                            else: G.box(cx_, 3.4, cz_ + .08, 1.5, .26, .04, 'cartel_v', col=False)
                            text3d(G, txt, cx_ + ox, (3.23 if nrm == '+x' else 3.53), cz_ + oz, nrm, 1.35, .15, 'letra')
        s.skyline()
        for f in s.furn: s.street_furniture(*f)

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
    coli = coll('Interiores')
    for me in [m for m in bpy.data.meshes if m.users == 0 and m.name.startswith(('ciudad_', 'ch_', 'chd_', 'int_'))]: bpy.data.meshes.remove(me)
    nverts = 0; groups = {}
    for (key, ck, det), (V, F, U) in G.P.items():
        if F: groups.setdefault((ck, det), []).append((key, V, F, U))
    # objetos: ch_<trozo> (siempre visible) y chd_<trozo> (detalle: el juego lo oculta a distancia)
    for (ck, det), parts in sorted(groups.items()):
        AV, AF, AU, MI = [], [], [], []; keys = []
        for key, V, F, U in parts:
            o0 = len(AV); keys.append(key); AV.extend(V); AU.extend(U)
            AF.extend(tuple(o0 + i for i in f) for f in F); MI.extend([len(keys) - 1] * len(F))
        name = ck if ck.startswith('int_') else ('chd_' if det else 'ch_') + ck
        me = bpy.data.meshes.new(name)
        me.from_pydata([(v[0], -v[2], v[1]) for v in AV], [], AF)
        uv = me.uv_layers.new(name='UVMap'); vi = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi)
        uv.data.foreach_set('uv', np.asarray(AU, np.float32)[vi].ravel())
        for key in keys: me.materials.append(MT[key]['m'])
        me.polygons.foreach_set('material_index', np.asarray(MI, np.int32)); me.update()
        o = bpy.data.objects.new(name, me); (coli if ck.startswith('int_') else col).objects.link(o); nverts += len(AV)
    # edificios singulares (los mismos modelos de blender_city.py)
    for name, x, z in S.landmarks:
        o, c = {'palacio': build_palacio, 'iglesia': build_iglesia, 'torre': build_torre}[name]()
        for oc in list(o.users_collection): oc.objects.unlink(o)
        col.objects.link(o); o.location = (x, -z, 0)
    for n in ('Palacio', 'Iglesia', 'Torre'):
        c = bpy.data.collections.get(n)
        if c and not c.objects: bpy.data.collections.remove(c)
    S.baked = bake_interiors(list(coli.objects), S.ilights)
    data = dict(v=3, doors=S.doors, lifts=S.lifts, interiors=S.interiors, vehicles=S.vehicles, boxes=[round(v, 3) for b in G.boxes for v in b], crates=S.crates, cars=S.cars, tallRoofs=S.tall, fireSpots=S.fires, houses=S.houses,
                wires=[round(v, 2) for v in S.wires], craters=S.craters, puddles=S.puddles, lights=S.lights,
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
    coli = bpy.data.collections.get('Interiores')
    if coli and coli.objects:
        for o in coli.objects: o.select_set(True)
        bpy.context.view_layer.objects.active = coli.objects[0]
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'interiores.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                                  export_image_format='JPEG', export_materials='EXPORT', export_animations=False, export_vertex_color='ACTIVE',
                                  export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                                  export_draco_position_quantization=16, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
        for o in coli.objects: o.select_set(False)

# interiores explorables (iglesia, vestíbulos, ascensores, últimos pisos)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interiores.py'), encoding='utf-8').read(), globals())
