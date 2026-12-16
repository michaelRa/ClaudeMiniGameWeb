# Interiores explorables: iglesia, vestíbulos y últimos pisos de los edificios altos, huecos de ascensor.
# Lo ejecuta ciudad_gen.py (comparte sus globales: Geo, City, R, RD, dr, dpick, texturas y materiales).
# Todo usa el azar de la decoración (RD): el trazado, las cajas de botín y los coches no cambian.
#
# Cada interior va en su propio grupo de mallas (G.group('int_...')): se exporta a assets/interiores.glb,
# con la luz de sus lámparas y la oclusión ambiental precalculadas por vértice (bake_interiors). El juego lo carga
# al acercarse y solo lo dibuja cuando se puede ver. Las colisiones van con las del resto de la ciudad (city.js),
# y las puertas, los ascensores y sus luces se describen en city.js (doors, lifts, interiors) para que el juego los anime.
import math
import numpy as np

NI = np.random.default_rng(909)

# ======================= texturas de interior =======================
def _tile_noise(N, cells, oct_=3):
    return vnoise(N, N, cells, oct_)

def tex_marmol(name, base, vein, N=512, dark=.5, seed=0):
    """Mármol con vetas finas (periódico)."""
    X, Y = grid(N, N, 1, 1); t = _tile_noise(N, 3, 5); t2 = _tile_noise(N, 5, 4)
    v = np.abs(np.sin((X * 2 + Y * 1) * math.pi * 2 + t * 7 + seed)); m = np.clip(1 - v / .1, 0, 1) ** 2
    v2 = np.abs(np.sin((X * -1 + Y * 3) * math.pi * 2 + t2 * 9 + seed * 2)); m2 = np.clip(1 - v2 / .05, 0, 1) ** 2 * .6
    cloud = _tile_noise(N, 6, 4)
    img = C(base)[None, None, :] * (.9 + .16 * cloud)[..., None]
    k = np.clip(m + m2, 0, 1)[..., None] * dark
    img = img * (1 - k) + C(vein)[None, None, :] * k
    HT[name] = -k[..., 0] * 1.5 + cloud * .3
    return image(name, np.clip(img, 0, 1))

def tex_ajedrez(name, a, b, va, vb, N=512, tile=.6):
    """Baldosas de mármol en damero (la textura cubre 2 x 2 baldosas) con juntas."""
    X, Y = grid(N, N, 2 * tile, 2 * tile); t = _tile_noise(N, 4, 5)
    cell = (np.floor(X / tile) + np.floor(Y / tile)) % 2
    v = np.abs(np.sin((X / tile * 1.3 + Y / tile * .7) * math.pi * 2 + t * 8)); vm = np.clip(1 - v / .09, 0, 1) ** 2
    ca = C(a)[None, None, :] * (1 - vm[..., None] * .45) + C(va)[None, None, :] * vm[..., None] * .45
    cb = C(b)[None, None, :] * (1 - vm[..., None] * .5) + C(vb)[None, None, :] * vm[..., None] * .5
    img = np.where(cell[..., None] > 0, cb, ca) * (.93 + .1 * _tile_noise(N, 8, 3))[..., None]
    gr = ((X % tile) < .004) | ((Y % tile) < .004) | ((X % tile) > tile - .004) | ((Y % tile) > tile - .004)
    img[gr] = img[gr] * .55
    HT[name] = np.where(gr, -2., 0.) - vm * .4
    return image(name, np.clip(img, 0, 1))

def tex_parquet(name, col, N=512):
    """Tablas de 12 x 96 cm al tresbolillo (la textura cubre 0,96 m)."""
    X, Y = grid(N, N, .96, .96); row = np.floor(Y / .12); off = (row % 4) * .24; col_ = np.floor((X + off) / .96 * 2)
    h = np.sin(row * 12.9898 + col_ * 78.233) * 43758.5453; h -= np.floor(h)
    g = np.sin((X + off) * 140 + _tile_noise(N, 3, 3) * 10 + h * 20) * .5 + .5
    img = C(col)[None, None, :] * (.78 + .3 * h[..., None]) * (.9 + .12 * g[..., None])
    gap = ((Y % .12) < .003) | ((((X + off) % .48)) < .003)
    img[gap] *= .5
    HT[name] = np.where(gap, -2., 0.) + g * .3
    return image(name, np.clip(img, 0, 1))

def tex_tela(name, col, N=256, k=.12):
    X, Y = grid(N, N, .5, .5); w = (np.sin(X * 2 * math.pi * 120) * np.sin(Y * 2 * math.pi * 120)) * .5 + .5
    img = C(col)[None, None, :] * (1 - k + k * w[..., None]) * (.92 + .12 * _tile_noise(N, 6, 3))[..., None]
    HT[name] = w * .6
    return image(name, np.clip(img, 0, 1))

def tex_alfombra(name, col, pat, N=256):
    """Alfombra con rombos (la textura cubre 1 m)."""
    X, Y = grid(N, N, 1, 1); a = np.abs(((X + Y) * 4) % 1 - .5); b = np.abs(((X - Y) * 4) % 1 - .5)
    d = (np.minimum(a, b) < .04)
    img = C(col)[None, None, :] * (.9 + .15 * _tile_noise(N, 10, 3))[..., None]; img[d] = img[d] * .5 + C(pat) * .5
    img = speckle(img, .12); HT[name] = d * 1.0 + _tile_noise(N, 40, 2) * .5
    return image(name, np.clip(img, 0, 1))

def tex_moqueta(name, col, N=256):
    X, Y = grid(N, N, 1, 1); q = ((np.floor(X / .5) + np.floor(Y / .5)) % 2)
    s = np.sin(np.where(q > 0, X, Y) * 2 * math.pi * 40) * .5 + .5
    img = C(col)[None, None, :] * (.9 + .1 * s[..., None]); img = speckle(img, .15)
    HT[name] = s * .5
    return image(name, np.clip(img, 0, 1))

def tex_cepillado(name, col, N=256):
    """Acero cepillado: vetas horizontales."""
    X, Y = grid(N, N, 1, 1); st = NI.random((N, 1)).astype(np.float32); st = np.repeat(st, N, 1)
    st = blur(st, 2); img = C(col)[None, None, :] * (.86 + .22 * st[..., None])
    HT[name] = st * .4
    return image(name, np.clip(img, 0, 1))

def tex_cuero(name, col, N=256):
    n = _tile_noise(N, 30, 3); img = C(col)[None, None, :] * (.85 + .25 * n[..., None]); HT[name] = n * 1.5
    return image(name, np.clip(img, 0, 1))

def tex_vitral(name, pal, N=192, seed=0, ratio=3):
    """Vitral de una ventana entera (u 0..1, v 0..1; alto = ratio x ancho): piezas de colores con plomo, orla y medallón."""
    W, H = N, N * ratio; rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); X = x / W; Y = y / W
    pts = np.c_[rng.random(46) * 1, rng.random(46) * ratio]
    d = np.full((H, W), 9., np.float32); d2 = np.full((H, W), 9., np.float32); idx = np.zeros((H, W), np.int32)
    for i, (px, py) in enumerate(pts):
        dd = np.hypot(X - px, Y - py); nb = dd < d
        d2 = np.where(nb, d, np.minimum(d2, dd)); d = np.where(nb, dd, d); idx = np.where(nb, i, idx)
    P = np.array([srgb(c) for c in pal]); img = P[idx % len(P)] * (.75 + .5 * rng.random(len(pts)))[idx][..., None]
    lead = (d2 - d) < .012
    # medallón central con una cruz luminosa
    cx, cy = .5, ratio * .55; r = np.hypot(X - cx, Y - cy)
    med = r < .36; img[med] = img[med] * .45 + srgb('#ffe9a8') * .55 * (1 - r[med, None] / .36) + srgb('#c8a040') * .3
    cross = med & (((np.abs(X - cx) < .035) & (np.abs(Y - cy) < .26)) | ((np.abs(Y - cy - .07) < .035) & (np.abs(X - cx) < .18)))
    img[cross] = srgb('#fff4d0')
    ring = np.abs(r - .36) < .018; lead |= ring
    bord = (X < .07) | (X > .93) | (Y < .07); img[bord & ~lead] = srgb(pal[0]) * .8
    lead |= (np.abs(X - .07) < .01) | (np.abs(X - .93) < .01) | (np.abs(Y - .07) < .01)
    img[lead] = srgb('#141210')
    return image(name, np.clip(img, 0, 1))

def tex_roseton(name, N=384):
    y, x = np.mgrid[0:N, 0:N].astype(np.float32); X = x / N - .5; Y = y / N - .5
    r = np.hypot(X, Y) * 2; a = np.arctan2(Y, X)
    pet = np.cos(a * 12) * .5 + .5; rings = (np.floor(r * 5) % 2)
    img = np.where(rings[..., None] > 0, srgb('#2a48b8'), srgb('#b8282a')) * (.7 + .5 * pet[..., None])
    img[r < .22] = srgb('#f0c040') * (.8 + .3 * pet[r < .22, None])
    lead = (np.abs(np.cos(a * 12)) > .985) | (np.abs((r * 5) % 1) < .04) | (r > .97)
    img[lead] = srgb('#141210'); img[r > 1] = srgb('#141210')
    return image(name, np.clip(img, 0, 1))

def tex_cuadro(name, style, N=256):
    """Cuadros abstractos para los vestíbulos y oficinas (u 0..1, v 0..1)."""
    rng = np.random.default_rng(hash(name) % 1000)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32); X = x / N; Y = y / N
    pal = {'a': ['#e8e2d4', '#c8462e', '#1f3a5a', '#e0a83a'], 'b': ['#14181c', '#2e6e8a', '#d8d4c8', '#b0402e'], 'c': ['#efe6d2', '#3a5a3a', '#c89a4a', '#2a2622']}[style]
    img = np.broadcast_to(srgb(pal[0]), (N, N, 3)).copy()
    for k in range(9):
        c = srgb(pal[1 + k % 3]); cx, cy, w, h = rng.random(4) * [1, 1, .5, .5]
        if k % 2: m = (np.abs(X - cx) < w / 2 + .05) & (np.abs(Y - cy) < h / 2 + .05)
        else: m = np.hypot(X - cx, Y - cy) < w / 2 + .06
        img[m] = img[m] * .25 + c * .75
    img *= (.92 + .12 * np.sin(X * 300 + Y * 40))[..., None] ** .3
    return image(name, np.clip(img, 0, 1))

def tex_pantalla(name, kind, N=256):
    y, x = np.mgrid[0:N // 2, 0:N].astype(np.float32); X = x / N; Y = y / (N // 2)
    if kind == 'monitor':
        img = np.broadcast_to(srgb('#16304a'), (N // 2, N, 3)).copy()
        for k in range(7):
            yy = .15 + k * .1; m = (np.abs(Y - yy) < .025) & (X > .08) & (X < .08 + .3 + (k * 37 % 50) / 100); img[m] = srgb('#7ab8e8')
        bar = (X > .62) & (X < .92) & (Y > .2) & (Y < .8); img[bar] = srgb('#2a6a9a'); img[bar & (np.sin(X * 60) > .3)] = srgb('#e0a83a')
    else:  # televisor: paisaje nocturno
        img = srgb('#0a1a3a')[None, None, :] * (1 - Y[..., None]) + srgb('#6a3a6a')[None, None, :] * Y[..., None]
        mt = Y < .35 + .12 * np.sin(X * 9) * np.sin(X * 3.1); img[mt] = srgb('#141a22')
        sun = np.hypot(X - .7, (Y - .55) * .5) < .06; img[sun] = srgb('#ffd890')
    return image(name, np.clip(img, 0, 1))

def int_materials(MT):
    """Materiales de los interiores (prefijo i_: el juego les aplica la luz precalculada) y del exterior nuevo (c_)."""
    def T(key, m, tu, tv=None): MT[key] = dict(m=m, tu=tu, tv=tv or tu, facade=False)
    def tx(key, img, tile, rough=.6, metal=0., kind='default'):
        T(key, mat_tex('i_' + key, img, tile, rough=rough, metal=metal, kind=kind), tile)
    tx('marmol_b', tex_marmol('tx_marmol_b', '#ece8e0', '#8a8684', seed=1), 1.6, .18)
    tx('marmol_n', tex_marmol('tx_marmol_n', '#1c1c1e', '#b8b4ac', dark=.6, seed=2), 1.6, .15)
    tx('travertino', tex_marmol('tx_travertino', '#cdb898', '#9a8466', dark=.35, seed=3), 1.2, .45)
    tx('marmol_r', tex_marmol('tx_marmol_r', '#7a2a24', '#d8c8b8', dark=.4, seed=4), 1.2, .2)
    tx('marmol_v', tex_marmol('tx_marmol_v', '#2a4a3c', '#c8d8c8', dark=.45, seed=5), 1.2, .2)
    tx('ajedrez', tex_ajedrez('tx_ajedrez', '#e8e2d6', '#5a3a32', '#9a9490', '#c8b0a0'), 1.2, .22)
    tx('ajedrez_g', tex_ajedrez('tx_ajedrez_g', '#d8d6d0', '#2a2c30', '#a8a6a0', '#7a7c80', tile=.8), 1.6, .2)
    tx('granito', tex_simple('tx_granito', 'concrete', '#3a3836', 256), 1.5, .25)
    tx('parquet', tex_parquet('tx_parquet', '#9a6a42'), .96, .45)
    tx('parquet_o', tex_parquet('tx_parquet_o', '#5a3a24'), .96, .4)
    tx('madera_osc', tex_simple('tx_madera_osc', 'wood', '#3e2618', 256), 1, .5)
    tx('nogal', tex_simple('tx_nogal', 'wood', '#6a4428', 256), 1, .45)
    tx('roble', tex_simple('tx_roble', 'wood', '#b08a5a', 256), 1, .5)
    tx('yeso', tex_simple('tx_yeso', 'plaster', '#e6dcc6', 256), 3, .9)
    tx('yeso_b', tex_simple('tx_yeso_b', 'plaster', '#eeece6', 256), 3, .9)
    tx('piedra', tex_simple('tx_piedra_i', 'piedra', '#b8ae9a', 512), 1.2, .7, kind='piedra')
    tx('alfombra', tex_alfombra('tx_alfombra', '#7a1a1c', '#c8a040'), 1, 1.)
    tx('alfombra_g', tex_alfombra('tx_alfombra_g', '#4a4844', '#6a6660'), 1, 1.)
    tx('moqueta', tex_moqueta('tx_moqueta', '#4a4e52'), 1, 1.)
    tx('acero', tex_cepillado('tx_acero', '#b4b8ba'), 1, .32, .9)
    tx('laton', tex_cepillado('tx_laton', '#c8a056'), 1, .3, 1.)
    tx('oro', tex_cepillado('tx_oro', '#d8aa48'), .6, .28, 1.)
    tx('cuero', tex_cuero('tx_cuero', '#3a2418'), .5, .45)
    tx('cuero_n', tex_cuero('tx_cuero_n', '#18181a'), .5, .4)
    for k, col in (('gris', '#6a6a6c'), ('beige', '#c8b898'), ('azul', '#2a3e5a'), ('verde', '#3a5a4a'), ('rojo', '#7a1e22'), ('crema', '#e4dcc8')):
        tx('tela_' + k, tex_tela('tx_tela_' + k, col), .5, .95)
    for k in 'abc':
        img = tex_cuadro('tx_cuadro_' + k, k); m = mat_tex('i_cuadro_' + k, img, 1, rough=.7); MT['cuadro_' + k] = dict(m=m, tu=1, tv=1, facade=False)
    for k, col, ro, me in (('blanco', '#e8e6e0', .5, 0), ('negro', '#141416', .5, 0), ('metal', '#3a3c3e', .4, .7), ('cromo', '#d0d4d8', .12, 1.),
                           ('vidrio', '#9ab4c0', .05, .2), ('hoja', '#3a6a2a', .8, 0), ('hoja2', '#2a5a30', .8, 0), ('maceta', '#d8d4cc', .6, 0), ('maceta_n', '#262626', .5, 0),
                           ('tierra', '#2a1e16', 1, 0), ('marfil', '#e8dcc4', .5, 0), ('tela_blanca', '#f2efe6', .9, 0), ('bronce', '#6a5030', .35, .8),
                           ('hierro', '#1c1c1e', .6, .6), ('papel', '#ece8dc', .9, 0), ('pizarra', '#f4f4f2', .2, 0), ('caucho', '#1a1a1a', .9, 0),
                           ('azul_manto', '#2a4a8a', .8, 0), ('rojo_manto', '#8a2a22', .8, 0), ('piel', '#c89a78', .6, 0), ('cera', '#efe6d0', .5, 0)):
        T(k, mat_col('i_' + k, col, ro, me), 1)
    # emisivos (el juego multiplica su intensidad)
    for k, col in (('luz', '#ffe0b0'), ('luz_f', '#eef4ff'), ('led', '#fff0d8'), ('led_f', '#d8e8ff'), ('vela', '#ffb060'), ('lampara_roja', '#ff3020'),
                   ('neon_logo', '#9ad8ff'), ('neon_logo_c', '#ffc880')):
        T(k, mat_col('i_' + k, col, .4, 0, emit=(col, 1.)), 1)
    for k, kind in (('pantalla', 'monitor'), ('tv', 'tv')):
        m = mat_tex('i_' + k, tex_pantalla('tx_' + k, kind), 1, rough=.2); b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        t = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'); m.node_tree.links.new(t.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1.
        MT[k] = dict(m=m, tu=1, tv=1, facade=False)
    # exterior: vidrio transparente (vestíbulos, últimos pisos) y vitrales (se ven por las dos caras)
    g = mat_col('c_cristal_t', '#a8c4d0', .04, .3, cull=False)
    try:
        g.blend_method = 'BLEND'; b = next(n for n in g.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Alpha'].default_value = .18
    except Exception: pass
    MT['cristal_t'] = dict(m=g, tu=1, tv=1, facade=False)
    for k, pal, sd in (('vitral1', ['#1a3a9a', '#3a6ad8', '#b82a2a', '#e8b830', '#2a8a4a'], 11), ('vitral2', ['#9a1a2a', '#d84a2a', '#e8c040', '#2a4ab8', '#6a2a8a'], 22),
                       ('vitral3', ['#2a7a5a', '#3a9ad8', '#e8d050', '#b83a2a', '#1a2a8a'], 33)):
        m = mat_tex('c_' + k, tex_vitral('tx_' + k, pal, seed=sd), 1, rough=.15, cull=False)
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); t = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
        m.node_tree.links.new(t.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1.
        MT[k] = dict(m=m, tu=1, tv=1, facade=False)
    for k, img in (('roseton', tex_roseton('tx_roseton')), ('luneto', tex_vitral('tx_luneto', ['#b8282a', '#e8b830', '#2a48b8', '#2a8a4a'], seed=44, ratio=1))):
        m = mat_tex('c_' + k, img, 1, rough=.15, cull=False)
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); t = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
        m.node_tree.links.new(t.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1.
        MT[k] = dict(m=m, tu=1, tv=1, facade=False)
    T('acero_ext', mat_tex('c_acero_ext', tex_cepillado('tx_acero_ext', '#a8acae'), 1, rough=.3, metal=.9), 1)

# ======================= geometría: grupos, muros con vanos, vidrio =======================
def _geo_group(G, name, fine=1.):
    class _C:
        def __enter__(c): c.p = (G.grp, G.fine); G.grp, G.fine = name, fine
        def __exit__(c, *a): G.grp, G.fine = c.p
    return _C()
Geo.group = _geo_group

def wall_rects(L, H, ops):
    """Partes macizas de un muro L x H con huecos [(u0, u1, v0, v1, ...)]."""
    us = sorted(set([0., L] + [o[0] for o in ops] + [o[1] for o in ops]))
    out = []
    for a, b in zip(us, us[1:]):
        if b - a < 1e-4: continue
        m = (a + b) / 2; v = 0.
        for c0, c1 in sorted((o[2], o[3]) for o in ops if o[0] <= m <= o[1]):
            if c0 > v + 1e-4: out.append((a, b, v, c0))
            v = max(v, c1)
        if H > v + 1e-4: out.append((a, b, v, H))
    return out

def _wall(s, ax, c, a0, a1, y0, y1, t, ns, mo, mi, ops=(), gin=None, col=True, reveal=None, arch=()):
    """Muro recto. ax='x': a lo largo de x en z=c (exterior hacia z*ns); ax='z': a lo largo de z en x=c (exterior hacia x*ns).
    ops: huecos (u0, u1, v0, v1, pasa) con u desde a0 y v desde y0; los que no 'pasan' tienen colisión (ventanas).
    mo / mi: material de la cara exterior / interior (None = sin cara); gin: grupo de la cara interior y de los derrames.
    arch: [(u_centro, v_arranque, radio)] rellena las esquinas sobre un hueco para que su remate sea de medio punto."""
    G = s.G; L, H = a1 - a0, y1 - y0
    def P(u, v, off):
        return (a0 + u, y0 + v, c + off) if ax == 'x' else (c + off, y0 + v, a0 + u)
    nrm = (0, 0, ns) if ax == 'x' else (ns, 0, 0)
    def UV(m, p):
        t_ = G.MT[m]; along = p[0] if ax == 'x' else p[2]
        return (along / t_['tu'] * (ns if ax == 'x' else -ns), p[1] / t_['tv'])
    rects = wall_rects(L, H, ops)
    for side, m, sg in ((1, mo, 1), (-1, mi, -1)):
        if m is None: continue
        off = ns * t / 2 * side; want = tuple(n * sg for n in nrm)
        ctx = G.group(gin) if (side < 0 and gin) else None
        if ctx: ctx.__enter__()
        for (u0, u1, v0, v1) in rects:
            pts = [P(u0, v0, off), P(u1, v0, off), P(u1, v1, off), P(u0, v1, off)]
            G.face(m, pts, [UV(m, p) for p in pts], want)
        for (uc, vs, r) in arch:  # esquinas entre el arco y el hueco rectangular
            for q in (-1, 1):
                arc = [P(uc + q * r * math.cos(k / 8 * math.pi / 2), vs + r * math.sin(k / 8 * math.pi / 2), off) for k in range(9)]
                pts = arc + [P(uc + q * r, vs + r, off)]
                G.face(m, pts, [UV(m, p) for p in pts], want)
        if ctx: ctx.__exit__()
    # derrames (grosor del muro en los huecos)
    rv = reveal or mi or mo
    if rv is not None:
        ctx = G.group(gin) if gin else None
        if ctx: ctx.__enter__()
        o1, o2 = ns * t / 2, -ns * t / 2
        U = (1, 0, 0) if ax == 'x' else (0, 0, 1)
        for o in ops:
            u0, u1, v0, v1 = o[:4]; ar = next((a for a in arch if abs(a[0] - (u0 + u1) / 2) < .01), None)
            top = ar[1] if ar else v1
            def F_(pa, pb, want):
                pts = [P(pa[0], pa[1], o1), P(pb[0], pb[1], o1), P(pb[0], pb[1], o2), P(pa[0], pa[1], o2)]
                G.face(rv, pts, [(0, 0), (1, 0), (1, .3), (0, .3)], want)
            if top - v0 > 1e-3:
                F_((u0, v0), (u0, top), U); F_((u1, v0), (u1, top), (-U[0], 0, -U[2]))
            if v0 > .01: F_((u0, v0), (u1, v0), (0, 1, 0))
            if not ar: F_((u0, v1), (u1, v1), (0, -1, 0))
            else:  # intradós del arco
                uc, vs, r = ar
                for k in range(12):
                    a_, b_ = k / 12 * math.pi, (k + 1) / 12 * math.pi
                    F_((uc + r * math.cos(a_), vs + r * math.sin(a_)), (uc + r * math.cos(b_), vs + r * math.sin(b_)),
                       (-math.cos((a_ + b_) / 2) * U[0], -math.sin((a_ + b_) / 2), -math.cos((a_ + b_) / 2) * U[2]))
        if ctx: ctx.__exit__()
    if col:
        for (u0, u1, v0, v1) in rects + [tuple(o[:4]) for o in ops if not (len(o) > 4 and o[4])]:
            p0, p1 = P(u0, v0, -t / 2), P(u1, v1, t / 2)
            G.col(min(p0[0], p1[0]), p0[1], min(p0[2], p1[2]), max(p0[0], p1[0]), p1[1], max(p0[2], p1[2]))
City.wall = _wall

def _glass(s, ax, c, a0, a1, y0, y1, ns, mull=1.5, frame='aluminio', door=None, col=True, transom=True):
    """Muro cortina transparente con montantes; door = (u0, u1, alto): hueco para puertas (las pone el juego)."""
    G = s.G; L = a1 - a0
    def P(u, v, off=0): return (a0 + u, y0 + v, c + off * ns) if ax == 'x' else (c + off * ns, y0 + v, a0 + u)
    nrm = (0, 0, ns) if ax == 'x' else (ns, 0, 0)
    ops = [(door[0], door[1], 0, door[2], True)] if door else []
    for (u0, u1, v0, v1) in wall_rects(L, y1 - y0, ops):
        G.face('cristal_t', [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], [(0, 0), (1, 0), (1, 1), (0, 1)], nrm)
    n = max(1, round(L / mull))
    for k in range(n + 1):
        u = L * k / n
        if door and door[0] - .05 < u < door[1] + .05: continue
        p = P(u, 0, .03); G.box(p[0], y0, p[2], .07 if ax == 'x' else .1, y1 - y0, .1 if ax == 'x' else .07, frame, col=False)
    if door:
        for u in (door[0], door[1]):
            p = P(u, 0, .03); G.box(p[0], y0, p[2], .1 if ax == 'x' else .14, y1 - y0, .14 if ax == 'x' else .1, frame, col=False)
        p = P((door[0] + door[1]) / 2, 0, .03); w_ = door[1] - door[0] + .2
        G.box(p[0], y0 + door[2], p[2], w_ if ax == 'x' else .14, .12, .14 if ax == 'x' else w_, frame, col=False)
    if transom:
        for v in (0, y1 - y0 - .08):
            p = P(L / 2, 0, .03); G.box(p[0], y0 + v, p[2], L if ax == 'x' else .1, .08, .1 if ax == 'x' else L, frame, col=False)
    if col:
        for (u0, u1, v0, v1) in wall_rects(L, y1 - y0, ops):
            p0, p1 = P(u0, v0, -.08), P(u1, v1, .08)
            G.col(min(p0[0], p1[0]), p0[1], min(p0[2], p1[2]), max(p0[0], p1[0]), p1[1], max(p0[2], p1[2]))
City.glass = _glass

class Fr:
    """Marco local de un mueble: origen (ox, oy, oz) y giro de r x 90° (local +z = delante)."""
    def __init__(f, S, ox, oy, oz, r=0): f.S, f.G, f.o, f.r = S, S.G, (ox, oy, oz), r % 4
    def p(f, x, z):
        ox, _, oz = f.o
        return [(ox + x, oz + z), (ox + z, oz - x), (ox - x, oz - z), (ox - z, oz + x)][f.r]
    def box(f, x, y, z, w, h, d, m, col=False):
        X, Z = f.p(x, z); W, D = (w, d) if f.r % 2 == 0 else (d, w)
        f.G.box(X, f.o[1] + y, Z, W, h, D, m, col=False)
        if col: f.G.col(X - W / 2, f.o[1] + y, Z - D / 2, X + W / 2, f.o[1] + y + h, Z + D / 2)
    def cyl(f, x, y, z, r1, r2, h, m, seg=12):
        X, Z = f.p(x, z); f.G.cyl(X, f.o[1] + y, Z, r1, r2, h, m, seg)
    def bar(f, a, b, r, m, seg=8):
        A = f.p(a[0], a[2]); B = f.p(b[0], b[2])
        f.G.cyl(0, 0, 0, r, r, 0, m, seg, True, a=(A[0], f.o[1] + a[1], A[1]), b=(B[0], f.o[1] + b[1], B[1]))
    def blob(f, x, y, z, r, m, sy=1.):
        X, Z = f.p(x, z); f.G.dblob(X, f.o[1] + y, Z, r, m, sy)
    def col(f, x0, y0, z0, x1, y1, z1):
        A, B = f.p(x0, z0), f.p(x1, z1)
        f.G.col(min(A[0], B[0]), f.o[1] + y0, min(A[1], B[1]), max(A[0], B[0]), f.o[1] + y1, max(A[1], B[1]))
    def quad(f, x, y, z, w, h, m, back=False):
        """Lámina vertical (cuadro, pantalla) mirando hacia +z local, con UV 0..1."""
        X0, Z0 = f.p(x - w / 2, z); X1, Z1 = f.p(x + w / 2, z); y0 = f.o[1] + y
        n = f.p(0, 1); o = f.p(0, 0); want = (n[0] - o[0], 0, n[1] - o[1])
        f.G.face(m, [(X0, y0, Z0), (X1, y0, Z1), (X1, y0 + h, Z1), (X0, y0 + h, Z0)], [(0, 0), (1, 0), (1, 1), (0, 1)], want)

def rot_to(nx, nz):
    """Giro (r) que lleva el +z local a la dirección (nx, nz)."""
    return {(0, 1): 0, (1, 0): 1, (0, -1): 2, (-1, 0): 3}[(int(round(nx)), int(round(nz)))]

# ======================= muebles =======================
def m_planta(F, x, z, big=False):
    if big:
        F.cyl(x, 0, z, .34, .28, .55, 'maceta_n', 14); F.cyl(x, .5, z, .3, .3, .04, 'tierra', 12)
        F.cyl(x, .5, z, .04, .035, 1.4, 'nogal', 6)
        for k in range(7):
            a = k * 2.4; F.blob(x + math.cos(a) * .28, 1.4 + (k % 3) * .3, z + math.sin(a) * .28, .38, 'hoja' if k % 2 else 'hoja2', .8)
        F.col(x - .34, 0, z - .34, x + .34, 1.0, z + .34)
    else:
        F.cyl(x, 0, z, .22, .17, .42, 'maceta', 12); F.cyl(x, .4, z, .2, .2, .03, 'tierra', 10)
        for k in range(5):
            a = k * 1.3; F.blob(x + math.cos(a) * .12, .55 + (k % 2) * .18, z + math.sin(a) * .12, .2, 'hoja' if k % 2 else 'hoja2', 1.3)
        F.col(x - .22, 0, z - .22, x + .22, .8, z + .22)

def m_sofa(F, x, z, L, tela, r=0):
    """Sofá de L metros mirando a +z local (girado r x 90° dentro de su propio marco)."""
    X, Z = F.p(x, z); f = Fr(F.S, X, F.o[1], Z, (F.r + r) % 4)
    f.box(0, .08, 0, L, .32, .9, tela); f.box(0, .08, -.35, L, .78, .2, tela)
    for e in (-1, 1): f.box(e * (L / 2 - .1), .08, 0, .2, .6, .9, tela)
    n = max(2, round((L - .4) / .7))
    for k in range(n):
        cx = -L / 2 + .2 + (L - .4) * (k + .5) / n
        f.box(cx, .4, .08, (L - .4) / n - .03, .14, .66, tela); f.box(cx, .5, -.2, (L - .4) / n - .05, .4, .16, tela)
    for e in (-1, 1):
        for q in (-1, 1): f.box(e * (L / 2 - .08), 0, q * .36, .05, .08, .05, 'cromo')
    f.col(-L / 2, 0, -.45, L / 2, .86, .45)

def m_sillon(F, x, z, tela, r=0):
    X, Z = F.p(x, z); f = Fr(F.S, X, F.o[1], Z, (F.r + r) % 4)
    f.box(0, .1, 0, .8, .3, .8, tela); f.box(0, .1, -.32, .8, .72, .16, tela)
    for e in (-1, 1): f.box(e * .34, .1, 0, .12, .52, .8, tela)
    f.box(0, .4, .06, .56, .12, .62, tela)
    for e in (-1, 1):
        for q in (-1, 1): f.cyl(e * .32, 0, q * .32, .025, .02, .1, 'nogal', 6)
    f.col(-.4, 0, -.4, .4, .82, .4)

def m_mesa_centro(F, x, z, w=1.2, d=.6, top='vidrio'):
    F.box(x, .36, z, w, .04, d, top)
    for e in (-1, 1): F.box(x + e * (w / 2 - .05), 0, z, .04, .36, d - .1, 'cromo')
    F.col(x - w / 2, 0, z - d / 2, x + w / 2, .4, z + d / 2)

def m_alfombra(F, x, z, w, d, m):
    F.box(x, 0, z, w, .012, d, m)

def m_lampara_pie(F, x, z, S, gname):
    F.cyl(x, 0, z, .16, .16, .03, 'metal', 12); F.cyl(x, .03, z, .015, .015, 1.45, 'metal', 6)
    F.cyl(x, 1.45, z, .2, .14, .26, 'tela_crema', 14); F.cyl(x, 1.5, z, .05, .05, .1, 'luz', 8)
    X, Z = F.p(x, z); S.ilight(X, F.o[1] + 1.55, Z, '#ffcf98', .55, 4.5, gname, kind='ia', dyn=False)

def m_colgante(F, x, z, top, y, S, gname, col='#ffd6a0', I=1.1, R_=7., shade='metal'):
    F.cyl(x, y, z, .006, .006, top - y, 'negro', 4)
    F.cyl(x, y - .22, z, .26, .08, .22, shade, 16); F.cyl(x, y - .24, z, .2, .2, .03, 'luz', 12)
    X, Z = F.p(x, z); S.ilight(X, F.o[1] + y - .4, Z, col, I, R_, gname, kind='ia')

def m_mesa(F, x, z, w, d, top, leg='cromo', h=.75):
    F.box(x, h - .04, z, w, .04, d, top)
    for e in (-1, 1):
        for q in (-1, 1): F.box(x + e * (w / 2 - .06), 0, z + q * (d / 2 - .06), .05, h - .04, .05, leg)
    F.col(x - w / 2, 0, z - d / 2, x + w / 2, h, z + d / 2)

def m_silla(F, x, z, r, tela='cuero_n'):
    X, Z = F.p(x, z); f = Fr(F.S, X, F.o[1], Z, (F.r + r) % 4)
    f.cyl(0, 0, 0, .26, .26, .03, 'metal', 10); f.cyl(0, .03, 0, .025, .025, .38, 'cromo', 6)
    f.box(0, .41, 0, .48, .08, .46, tela); f.box(0, .49, -.22, .46, .5, .06, tela)

def m_escritorio(F, x, z, S, r=0):
    X, Z = F.p(x, z); f = Fr(F.S, X, F.o[1], Z, (F.r + r) % 4)
    f.box(0, .72, 0, 1.6, .04, .8, 'roble'); f.box(-.76, 0, 0, .04, .72, .76, 'blanco'); f.box(.76, 0, 0, .04, .72, .76, 'blanco')
    f.box(0, .3, -.36, 1.5, .42, .03, 'blanco')
    f.box(0, .76, -.22, .2, .02, .14, 'metal'); f.box(0, .78, -.22, .04, .3, .03, 'metal')
    f.box(0, .98, -.2, .62, .38, .03, 'negro'); f.quad(0, 1.0, -.185, .58, .34, 'pantalla')
    f.box(0, .76, .12, .44, .015, .14, 'negro'); f.box(.36, .76, .1, .08, .02, .12, 'negro')
    f.col(-.8, 0, -.4, .8, .78, .4)
    m_silla(f, 0, .62, 2)

def m_estanteria(F, x, z, w, h, r=0):
    X, Z = F.p(x, z); f = Fr(F.S, X, F.o[1], Z, (F.r + r) % 4)
    for e in (-1, 1): f.box(e * w / 2, 0, 0, .04, h, .35, 'nogal')
    n = int(h / .38)
    for k in range(n + 1):
        y = k * h / n; f.box(0, y, 0, w, .03, .35, 'nogal')
        if k < n:
            u = -w / 2 + .06
            while u < w / 2 - .1:
                bw = dr(.025, .06); bh = dr(.2, .3); f.box(u + bw / 2, y + .03, .02, bw, bh, .22, dpick(['tela_rojo', 'tela_azul', 'tela_verde', 'papel', 'cuero', 'negro'])); u += bw + .003
    f.col(-w / 2, 0, -.18, w / 2, h, .18)

def m_cuadro(F, x, y, z, w, h, k):
    F.box(x, y - .04, z - .02, w + .08, h + .08, .04, 'negro'); F.quad(x, y, z + .005, w, h, 'cuadro_' + k)

# ======================= ascensores =======================
LIFT_W, LIFT_D = 1.9, 1.8  # interior del hueco (ancho a lo largo de la puerta, fondo)
def _lift(s, x, z, nx, nz, floors, names, gnames, hs, clad='acero'):
    """Hueco de ascensor: muros con una puerta por planta (las puertas, la botonera y la cabina las pone el juego).
    (x, z): centro del hueco; (nx, nz): hacia donde miran las puertas; floors: cota del suelo de cada parada; hs: alto libre de cada parada."""
    G = s.G; t = .15; hw, hd = LIFT_W / 2, LIFT_D / 2; top = floors[-1] + 3.0; y0 = floors[0]
    if nx == 0:  # puertas hacia +-z: frente y fondo a lo largo de x
        for v, ns, ops in ((nz * (hd + t / 2), nz, [(hw + t - .55, hw + t + .55, f - y0, f - y0 + 2.25, True) for f in floors]), (-nz * (hd + t / 2), -nz, [])):
            s.wall('x', z + v, x - hw - t, x + hw + t, y0, top, t, ns, None, None, ops)
        for e in (-1, 1): s.wall('z', x + e * (hw + t / 2), z - hd, z + hd, y0, top, t, e, None, None, ())
    else:
        for v, ns, ops in ((nx * (hd + t / 2), nx, [(hw + t - .55, hw + t + .55, f - y0, f - y0 + 2.25, True) for f in floors]), (-nx * (hd + t / 2), -nx, [])):
            s.wall('z', x + v, z - hw - t, z + hw + t, y0, top, t, ns, None, None, ops)
        for e in (-1, 1): s.wall('x', z + e * (hw + t / 2), x - hd, x + hd, y0, top, t, e, None, None, ())
    ex, ez = (hw + t, hd + t) if nx == 0 else (hd + t, hw + t)
    G.col(x - ex, top, z - ez, x + ex, top + .3, z + ez)
    # revestimiento visible en cada planta: frente con marco de acero y laterales
    for f, gname, h in zip(floors, gnames, hs):
        with G.group(gname, 1.):
            F = Fr(s, x, f, z, rot_to(nx, nz)); o = hd + t + .005; h = min(h, 3.2)
            w_ = hw + t - .62
            for e in (-1, 1): F.box(e * (.62 + w_ / 2), 0, o, w_, h, .02, clad)
            F.box(0, 2.38, o, 1.24, h - 2.38, .02, clad)
            for e in (-1, 1): F.box(e * .6, 0, o + .01, .1, 2.38, .06, 'acero')
            F.box(0, 2.25, o + .01, 1.3, .13, .06, 'acero')
            F.box(.95, 1.0, o + .015, .12, .26, .02, 'acero')  # placa de la botonera
            for e in (-1, 1): F.box(e * (hw + t + .01), 0, 0, .02, h, LIFT_D + 2 * t, clad)
    s.lifts.append(dict(x=round(x, 3), z=round(z, 3), nx=nx, nz=nz, fl=[round(f, 3) for f in floors], nm=names, w=LIFT_W, d=LIFT_D))
City.lift = _lift

def _ilight(s, x, y, z, col, I, R_, gname, kind='ia', dyn=True):
    """Luz de un interior: se precalcula en la malla (bake) y, si dyn, el juego puede usarla como luz real cercana."""
    s.ilights.append((x, y, z, col, I, R_, gname))
    if dyn: s.light(x, y, z, kind, col)
City.ilight = _ilight

# ======================= edificios altos: vestíbulo, hueco y último piso =======================
TOP_KINDS = ['oficina', 'reuniones', 'apartamento', 'mirador']
LOBBY_STYLES = {
    'marmol': dict(floor='marmol_b', wall='travertino', desk='marmol_n', wood='nogal', tela='tela_gris', rug='alfombra_g', ceil='yeso_b'),
    'oscuro': dict(floor='marmol_n', wall='nogal', desk='marmol_b', wood='madera_osc', tela='cuero', rug='alfombra_g', ceil='yeso_b'),
    'calido': dict(floor='travertino', wall='marmol_b', desk='nogal', wood='roble', tela='tela_beige', rug='alfombra', ceil='yeso'),
    'verde': dict(floor='ajedrez_g', wall='marmol_v', desk='marmol_b', wood='nogal', tela='tela_verde', rug='alfombra_g', ceil='yeso_b'),
}

def _acc_building(s, bid, x, z, w, d, e, lobby_top, mass, top, glass_sides, name, lobby='gggg', kind=None, style=None, nfloors=None):
    """Edificio alto accesible. (x, z, w, d): planta del vestíbulo; e: lado de la entrada (+1 sur, -1 norte);
    mass: [(x0, z0, x1, z1, y0, y1)] volúmenes macizos entre el vestíbulo y el último piso (se les quita el hueco);
    top = (x0, z0, x1, z1, y0, y1): último piso (y0 suelo, y1 techo); glass_sides: lados acristalados del último piso."""
    G = s.G; y0 = .15
    style = style or dpick(list(LOBBY_STYLES)); ST = LOBBY_STYLES[style]; kind = kind or dpick(TOP_KINDS)
    tx0, tz0, tx1, tz1, ty0, ty1 = top
    # hueco del ascensor: en el eje, contra el fondo del último piso (cabe en las dos plantas)
    sx = x; sz = (tz0 if e > 0 else tz1) + e * (.2 + LIFT_D / 2 + .15)
    gl, gt = bid + '_l', bid + '_t'
    nm_top = 'Piso %d' % nfloors if nfloors else 'Último piso'
    s.lift(sx, sz, 0, e, [y0, ty0], ['Vestíbulo', nm_top], [gl, gt], [lobby_top - y0 - .1, ty1 - ty0 - .05])
    hw_s, hd_s = LIFT_W / 2 + .15, LIFT_D / 2 + .15
    for (a0, b0, a1, b1, ya, yb) in mass:  # macizo con el hueco
        cuts = [(a0, b0, sx - hw_s, b1), (sx + hw_s, b0, a1, b1), (sx - hw_s, b0, sx + hw_s, sz - hd_s), (sx - hw_s, sz + hd_s, sx + hw_s, b1)]
        for (p0, q0, p1, q1) in cuts:
            if p1 - p0 > .01 and q1 - q0 > .01: G.col(p0, ya, q0, p1, yb, q1)
    # ---- vestíbulo
    x0, x1, z0, z1 = x - w / 2, x + w / 2, z - d / 2, z + d / 2; fz = z + e * d / 2
    door = (w / 2 - 1.25, w / 2 + 1.25, 2.6)
    # lados del vestíbulo (lobby: frente, fondo, izquierda, derecha): 'g' vidrio, 'w' muro (la fachada ya está dibujada)
    for k_, (ax, c, a, b, ns) in enumerate((('x', fz, x0, x1, e), ('x', z - e * d / 2, x0, x1, -e), ('z', x - w / 2, z0, z1, -1), ('z', x + w / 2, z0, z1, 1))):
        if lobby[k_] == 'g': s.glass(ax, c, a, b, y0, lobby_top, ns, door=door if k_ == 0 else None)
        else:
            s.wall(ax, c, a, b, y0, lobby_top, .3, ns, None, None, ())
            with G.group(gl, 1.):
                if ax == 'x': G.box((a + b) / 2, y0, c - ns * .16, b - a - .3, lobby_top - y0, .02, 'yeso_b', col=False)
                else: G.box(c - ns * .16, y0, (a + b) / 2, .02, lobby_top - y0, b - a - .3, 'yeso_b', col=False)
    if lobby == 'gggg': G.box(x, lobby_top - .05, z, w + .3, .35, d + .3, 'aluminio', col=False)
    s.doors.append(dict(x=round(x, 3), y=y0, z=round(fz, 3), w=2.4, h=2.55, ax='x', s=-e, k='vidrio'))
    with G.group(gl, 1.):
        G.box(x, y0 - .02, z, w - .02, .03, d - .02, ST['floor'], col=False)
        G.box(x, lobby_top - .07, z, w - .05, .02, d - .05, ST['ceil'], col=False, top=False, bottom=True)
        F = Fr(s, x, y0, z, rot_to(0, e))   # local +z = hacia la entrada
        Wd, Dd = w - .3, d - .3
        # muro del fondo junto al hueco, revestido
        G.box(x, y0, z - e * (d / 2 - .12), w - .3, lobby_top - y0 - .1, .04, ST['wall'], col=False)
        # mostrador de recepción y logotipo
        dx = -Wd / 2 + 1.6 if Wd > 7 else -Wd / 2 + 1.3
        F.box(dx, 0, Dd / 2 - 2.6, 2.2, 1.05, .55, ST['desk'], col=True); F.box(dx, 1.05, Dd / 2 - 2.6, 2.3, .05, .62, ST['wood'])
        F.box(dx, .0, Dd / 2 - 2.35, 2.2, .08, .04, 'led')
        F.box(dx, 0, Dd / 2 - 3.3, .9, .45, .5, ST['wood']); m_silla(F, dx, Dd / 2 - 3.1, 0)
        F.box(dx - .5, 1.1, Dd / 2 - 2.6, .4, .3, .04, 'negro'); F.quad(dx - .5, 1.12, Dd / 2 - 2.575, .36, .26, 'pantalla')
        # sofás, sillones, mesa y alfombra
        sx2 = Wd / 2 - 1.6
        m_alfombra(F, sx2, 0, 2.4, 2.8, ST['rug']); m_sofa(F, sx2 + .75, 0, 2.2, ST['tela'], 3)
        m_sillon(F, sx2 - 1.0, -.7, ST['tela'], 1); m_sillon(F, sx2 - 1.0, .7, ST['tela'], 1)
        m_mesa_centro(F, sx2 - .05, 0, .6, 1.1)
        F.cyl(sx2 - .05, .4, 0, .08, .06, .18, 'blanco', 10); F.blob(sx2 - .05, .65, 0, .12, 'hoja', 1.2)
        # plantas, columnas y cuadros
        for (px, pz) in ((-Wd / 2 + .45, Dd / 2 - .45), (Wd / 2 - .45, Dd / 2 - .45), (-Wd / 2 + .45, -Dd / 2 + .55), (Wd / 2 - .45, -Dd / 2 + .55)):
            m_planta(F, px, pz, big=True)
        if Wd > 10:
            for u in (-Wd / 4, Wd / 4): F.cyl(u, 0, .5, .3, .3, lobby_top - y0, ST['wall'], 18); F.col(u - .3, 0, .2, u + .3, lobby_top, .8)
        for u in (-1, 1):
            if Wd / 2 - 1.6 > 1.5: m_cuadro(F, u * (LIFT_W / 2 + 1.4), 1.3, -Dd / 2 + .08, 1.4, 1.0, dpick('abc'))
        # letrero del edificio sobre el mostrador
        F.box(dx, 1.75, Dd / 2 - 3.72, 2.9, 1.3, .08, ST['wood'])
        X, Z = F.p(dx, Dd / 2 - 3.6); X2, Z2 = F.p(dx, Dd / 2 - 2.6)  # el texto mira hacia la entrada (+v local)
        nrm = ('+x' if X2 > X else '-x') if abs(X2 - X) > abs(Z2 - Z) else ('+z' if Z2 > Z else '-z')
        text3d(G, name, X, y0 + 2.4, Z, nrm, 2.6, .3, 'neon_logo_c' if style in ('calido', 'oscuro') else 'neon_logo')
        # luces: colgantes sobre el mostrador y la sala, bañadores en el techo
        m_colgante(F, dx, Dd / 2 - 2.6, lobby_top - y0 - .08, 2.6, s, gl, I=.9)
        m_colgante(F, sx2 - .05, 0, lobby_top - y0 - .08, 2.9, s, gl, I=1.)
        for (u, v) in ((-Wd / 4, -Dd / 4), (Wd / 4, -Dd / 4), (0, Dd / 4)):
            F.box(u, lobby_top - y0 - .1, v, .6, .02, .6, 'led')
            X, Z = F.p(u, v); s.ilight(X, lobby_top - .5, Z, '#fff2dc', 1.0, 7, gl, kind='ia', dyn=(u == 0))
        F.box(0, lobby_top - y0 - .1, -Dd / 2 + 2.6, LIFT_W + .8, .02, .3, 'led')
        X, Z = F.p(0, -Dd / 2 + 2.8); s.ilight(X, lobby_top - .6, Z, '#fff2dc', .8, 5, gl, kind='ia', dyn=False)
    s.interiors.append(dict(id=gl, k='vestibulo', b=[round(x0, 2), y0 - .2, round(z0, 2), round(x1, 2), round(lobby_top, 2), round(z1, 2)], snd='vestibulo'))
    # ---- último piso
    for side, (ax, c, a, b, ns) in {'f': ('x', tz1 if e > 0 else tz0, tx0, tx1, e), 'b': ('x', tz0 if e > 0 else tz1, tx0, tx1, -e),
                                     'l': ('z', tx0, tz0, tz1, -1), 'r': ('z', tx1, tz0, tz1, 1)}.items():
        if side in glass_sides: s.glass(ax, c, a, b, ty0, ty1, ns, mull=1.5)
        else: s.wall(ax, c, a, b, ty0, ty1, .3, ns, None, None, (), col=True)
    G.col(tx0, ty1, tz0, tx1, ty1 + .35, tz1)
    TW, TD = tx1 - tx0, tz1 - tz0; tcx, tcz = (tx0 + tx1) / 2, (tz0 + tz1) / 2
    with G.group(gt, 1.):
        flo = {'oficina': 'moqueta', 'reuniones': 'parquet_o', 'apartamento': 'parquet', 'mirador': 'marmol_n'}[kind]
        G.box(tcx, ty0 - .02, tcz, TW - .02, .03, TD - .02, flo, col=False)
        G.box(tcx, ty1 - .03, tcz, TW - .02, .02, TD - .02, 'yeso_b', col=False, top=False, bottom=True)
        for side in 'lrfb':
            if side not in glass_sides:
                ax, c = {'l': ('z', tx0 + .16), 'r': ('z', tx1 - .16), 'f': ('x', tz1 - .16 if e > 0 else tz0 + .16), 'b': ('x', tz0 + .16 if e > 0 else tz1 - .16)}[side]
                if ax == 'z': G.box(c, ty0, tcz, .02, ty1 - ty0, TD - .3, 'yeso_b', col=False)
                else: G.box(tcx, ty0, c, TW - .3, ty1 - ty0, .02, 'yeso_b', col=False)
        F = Fr(s, tcx, ty0, tcz, rot_to(0, e)); W2, D2 = TW - .4, TD - .4  # local +z: lado de la fachada de entrada
        H = ty1 - ty0
        # franjas de luz en el techo
        for v in (-D2 / 4, D2 / 4):
            F.box(0, H - .06, v, W2 * .7, .02, .12, 'led_f' if kind == 'oficina' else 'led')
        for (u, v) in ((-W2 / 4, 0), (W2 / 4, 0)):
            X, Z = F.p(u, v); s.ilight(X, ty1 - .4, Z, '#eef2ff' if kind == 'oficina' else '#ffe2bc', .9, 7, gt, kind='iw' if kind == 'oficina' else 'ia', dyn=True)
        build_top(s, F, kind, W2, D2, H, gt, ST)
    s.interiors.append(dict(id=gt, k=kind, b=[round(tx0, 2), round(ty0 - .2, 2), round(tz0, 2), round(tx1, 2), round(ty1, 2), round(tz1, 2)], snd='alto'))
    return kind
City.acc_building = _acc_building

def build_top(s, F, kind, W, D, H, g, ST):
    """Mobiliario del último piso. Marco local: +z hacia la fachada de entrada; el hueco está en -z (fondo, centro)."""
    back = -D / 2 + LIFT_D + .55  # delante del hueco
    if kind == 'oficina':
        cols = max(1, int((W - 1) // 2.1)); rows = max(1, int((D / 2 - .6) // 1.9))
        for i in range(cols):
            for j in range(rows):
                u = -W / 2 + 1.1 + i * 2.1; v = D / 2 - 1.1 - j * 1.9
                if abs(u) < 1.4 and v < back + 1: continue
                m_escritorio(F, u, v, s, 2)
        m_planta(F, -W / 2 + .4, -D / 2 + .4, True); m_planta(F, W / 2 - .4, -D / 2 + .4, True)
        if W > 6: m_estanteria(F, -W / 2 + 1.6, -D / 2 + .25, 1.6, 1.9)
        F.box(W / 2 - 1.6, 1.0, -D / 2 + .05, 1.8, 1.1, .03, 'pizarra')
    elif kind == 'reuniones':
        L = min(W - 2.6, 5.6); m_mesa(F, 0, .3, L, 1.3, ST['wood'], 'cromo')
        n = int(L // .8)
        for k in range(n):
            u = -L / 2 + .4 + k * L / n
            m_silla(F, u, .3 + 1.0, 2); m_silla(F, u, .3 - 1.0, 0)
        F.box(0, .9, -D / 2 + .05 if W < 8 else D / 2 - .05, 2.2, 1.25, .04, 'negro')
        if W < 8: F.quad(0, .95, -D / 2 + .075, 2.1, 1.15, 'tv')
        m_planta(F, -W / 2 + .4, D / 2 - .4, True); m_planta(F, W / 2 - .4, D / 2 - .4, True)
        F.box(-W / 2 + .6, 0, -D / 2 + .6, 1.0, .9, .5, ST['wood'], col=True); F.cyl(-W / 2 + .4, .9, -D / 2 + .6, .09, .06, .3, 'cromo', 10)
        m_colgante(F, 0, .3, H - .05, 1.9, s, g, I=.9, shade='laton')
    elif kind == 'apartamento':
        m_alfombra(F, 0, .4, 3.4, 2.6, ST['rug'])
        m_sofa(F, 0, -.6, 2.8, ST['tela'], 0); m_sillon(F, 1.9, .7, ST['tela'], 3); m_mesa_centro(F, 0, .5, 1.2, .6, 'marmol_b')
        if W > 9:
            m_mesa(F, -W / 2 + 2.2, D / 2 - 1.4, 1.8, .9, ST['wood'], 'negro')
            for k in (-1, 1):
                m_silla(F, -W / 2 + 2.2 + k * .5, D / 2 - .7, 2, 'tela_crema'); m_silla(F, -W / 2 + 2.2 + k * .5, D / 2 - 2.1, 0, 'tela_crema')
            m_colgante(F, -W / 2 + 2.2, D / 2 - 1.4, H - .05, 1.75, s, g, I=.8, shade='laton')
            # cocina: isla y mueble alto
            F.box(W / 2 - 2.0, 0, D / 2 - 1.3, 2.2, .9, .8, 'blanco', col=True); F.box(W / 2 - 2.0, .9, D / 2 - 1.3, 2.3, .04, .9, 'marmol_n')
            for k in (-1, 0, 1): F.box(W / 2 - 2.0 + k * .7, 0, D / 2 - .7, .36, .75, .36, 'cuero_n')
            F.box(W / 2 - .35, 0, 0, .6, 2.2, 2.4, 'nogal', col=True)
            # dormitorio con tabique
            F.box(-W / 2 + 3.4, 0, -D / 2 + 2.2, .12, 2.6, 2.4, 'yeso_b', col=True)
            F.box(-W / 2 + 1.6, 0, -D / 2 + 1.5, 1.7, .45, 2.1, 'tela_blanca', col=True); F.box(-W / 2 + 1.6, .45, -D / 2 + 1.0, 1.7, .12, 1.0, 'tela_azul')
            F.box(-W / 2 + 1.6, 0, -D / 2 + .45, 1.9, 1.1, .1, ST['wood']); F.box(-W / 2 + 1.6, .45, -D / 2 + .65, 1.5, .18, .35, 'tela_blanca')
        # televisor sobre mueble bajo
        F.box(0, 0, -1.9, 2.0, .45, .45, ST['wood'], col=True); F.box(0, .9, -2.05, 1.6, .9, .05, 'negro'); F.quad(0, .93, -2.02, 1.52, .84, 'tv')
        m_lampara_pie(F, -1.9, -.9, s, g); m_planta(F, W / 2 - .4, -D / 2 + .4, True); m_planta(F, -W / 2 + .4, D / 2 - .4, False)
        m_cuadro(F, -2.4, 1.2, -D / 2 + .06, 1.2, .9, 'c')
    else:  # mirador: barra, mesas altas y sillones frente al vidrio
        F.box(0, 0, back + .2, 3.0, 1.05, .6, ST['desk'], col=True); F.box(0, 1.05, back + .2, 3.1, .05, .7, ST['wood'])
        F.box(0, .02, back + .52, 2.9, .05, .02, 'led')
        for k in range(4): F.cyl(-1.1 + k * .73, 0, back + .95, .18, .18, .72, 'cuero_n', 10)
        for i, u in enumerate((-W / 2 + 1.0, W / 2 - 1.0)):
            for v in (D / 2 - 1.0, 0):
                F.cyl(u, 0, v, .25, .25, .03, 'metal', 10); F.cyl(u, .03, v, .03, .03, 1.02, 'cromo', 6); F.cyl(u, 1.05, v, .36, .36, .04, 'marmol_b', 16)
                F.col(u - .36, 0, v - .36, u + .36, 1.09, v + .36)
        m_sillon(F, -.8, D / 2 - 1.1, ST['tela'], 0); m_sillon(F, .8, D / 2 - 1.1, ST['tela'], 0); m_mesa_centro(F, 0, D / 2 - 1.9, .7, .5)
        F.cyl(0, 0, D / 2 - .5, .05, .02, 1.2, 'metal', 6); F.bar((0, 1.25, D / 2 - .5), (0, 1.35, D / 2 - .2), .06, 'negro')  # catalejo
        m_planta(F, -W / 2 + .4, -D / 2 + .4, True); m_planta(F, W / 2 - .4, -D / 2 + .4, True)
        m_colgante(F, -.9, back + .2, H - .05, 2.3, s, g, I=.7, shade='laton'); m_colgante(F, .9, back + .2, H - .05, 2.3, s, g, I=.7, shade='laton')

# ======================= iglesia =======================
def _iglesia(s, cx, cz):
    """Iglesia colonial de dos torres, explorable. Fachada al norte (z = cz - 12); nave de 12 x 24 m."""
    G = s.G; g = 'int_iglesia'; FL = .3  # cota del suelo interior
    X = lambda u: cx + u; Z = lambda v: cz + v
    # ---- muros (cara exterior encalada, interior de yeso cálido)
    win_z = (-6.5, -2.2, 2.2, 6.6)
    side_ops = [(v - (-8.6) - .65, v - (-8.6) + .65, 3.0, 7.0 + .65, False) for v in win_z]
    side_arch = [(v - (-8.6), 7.0, .65) for v in win_z]
    for e in (-1, 1):
        s.wall('z', X(e * 6), Z(-8.6), Z(12.3), 0, 13, .6, e, 'rev_blanco', 'yeso', side_ops, gin=g, arch=side_arch, reveal='rev_blanco')
    s.wall('x', Z(12), X(-6.3), X(6.3), 0, 13, .6, 1, 'rev_blanco', 'yeso', (), gin=g)
    # fachada (1,6 m de grosor): puerta con luneto de medio punto y rosetón
    fops = [(3.7 - 1.5, 3.7 + 1.5, FL, 5.0 + 1.5, True), (3.7 - 1.3, 3.7 + 1.3, 9.2, 11.8, False)]
    s.wall('x', Z(-11.2), X(-3.7), X(3.7), 0, 15, 1.6, -1, 'rev_blanco', 'yeso', fops, gin=g, arch=[(3.7, 5.0, 1.5)], reveal='piedra')
    # el rosetón es circular: relleno de las esquinas del hueco cuadrado por las dos caras
    for zf, want in ((Z(-12.0), -1), (Z(-10.4), 1)):
        for qx in (-1, 1):
            for qy in (-1, 1):
                arc = [(X(qx * 1.3 * math.cos(k / 8 * math.pi / 2)), 10.5 + qy * 1.3 * math.sin(k / 8 * math.pi / 2), zf - want * .001) for k in range(9)]
                corner = (X(qx * 1.3), 10.5 + qy * 1.3, zf - want * .001)
                with (G.group(g) if want > 0 else _nogrp(G)): G.face('rev_blanco' if want < 0 else 'yeso', arc + [corner], [(0, 0)] * 10, (0, 0, want))
    # vitrales (dos caras, emisivos): ventanas laterales, luneto de la puerta y rosetón
    for e in (-1, 1):
        for k, v in enumerate(win_z):
            m = 'vitral%d' % (1 + (k + (e > 0)) % 3); xx = X(e * 6.02)
            pts = [(xx, 3.0, Z(v) - .65), (xx, 3.0, Z(v) + .65), (xx, 7.65, Z(v) + .65), (xx, 7.65, Z(v) - .65)]
            uvs = [(0, 0), (1, 0), (1, 1), (0, 1)] if e > 0 else [(1, 0), (0, 0), (0, 1), (1, 1)]
            G.face(m, pts, uvs, (e, 0, 0))
            s.light(xx + e * .4, 5.2, Z(v), 'sg', '#d8b0ff' if k % 2 else '#ffd890')
    G.face('roseton', [(X(-1.3), 9.2, Z(-11.25)), (X(1.3), 9.2, Z(-11.25)), (X(1.3), 11.8, Z(-11.25)), (X(-1.3), 11.8, Z(-11.25))], [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 0, -1))
    G.face('luneto', [(X(-1.5), 5.0, Z(-11.25)), (X(1.5), 5.0, Z(-11.25)), (X(1.5), 6.5, Z(-11.25)), (X(-1.5), 6.5, Z(-11.25))], [(0, 0), (1, 0), (1, .5), (0, .5)], (0, 0, -1))
    s.light(X(0), 10.5, Z(-12.8), 'sg', '#ffb070')
    s.doors.append(dict(x=round(X(0), 3), y=FL, z=round(Z(-11.2), 3), w=3.0, h=4.7, ax='x', s=1, k='madera'))
    # ---- torres, cubierta, molduras
    for e in (-1, 1):
        tx = X(e * 5.9); tz = Z(-10.8)
        G.box(tx, 0, tz, 4.4, 20, 4.4, 'rev_blanco', col=False, sides={'-x' if e > 0 else '+x': None})
        G.col(tx - 2.2, 0, tz - 2.2, tx + 2.2, 20, tz + 2.2)
        G.box(tx, 0, tz, 4.6, 1.0, 4.6, 'piedra', col=False, sides={'-x' if e > 0 else '+x': None})
        for y in (6.6, 13.2, 20): G.box(tx, y - .4, tz, 4.8, .4, 4.8, 'piedra', col=False)
        G.box(tx, 20, tz, 3.6, 4.6, 3.6, 'rev_blanco', col=False); G.col(tx - 1.8, 20, tz - 1.8, tx + 1.8, 24.6, tz + 1.8)
        for (ox, oz, w_, d_) in ((0, 1.81, 1.4, .1), (0, -1.81, 1.4, .1), (1.81, 0, .1, 1.4), (-1.81, 0, .1, 1.4)):
            G.box(tx + ox, 21, tz + oz, w_, 2.6, d_, 'oscuro', col=False)
        G.cyl(tx, 21.2, tz, .6, .75, 1.3, 'bronce', 14); G.cyl(tx, 22.5, tz, .25, .6, .25, 'bronce', 12)  # campana
        G.box(tx, 24.6, tz, 4, .35, 4, 'piedra', col=False)
        G.cyl(tx, 24.95, tz, 2.4, .1, 4.2, 'teja', 4)
        G.box(tx, 29.1, tz, .12, 1.4, .12, 'piedra', col=False); G.box(tx, 29.8, tz, .7, .12, .12, 'piedra', col=False)
        s.light(tx, 22, tz, 'lh', '#ffc890')
    G.box(X(0), 0, Z(1.875), 12.7, 1.0, 20.95, 'piedra', col=False, sides={'+y': None, '-z': None})  # zócalo
    G.box(X(0), 13, Z(1.875), 12.9, .5, 21.1, 'piedra', col=False, sides={'-y': None})
    for e in (-1, 1):  # pilastras entre ventanas
        for v in (-8.2, -4.35, 0, 4.4, 8.8, 11.7):
            G.box(X(e * 6.32), 0, Z(v), .14, 13, .7, 'piedra', col=False)
    rf = [(X(-6.8), 13.5, Z(-10.4)), (X(6.8), 13.5, Z(-10.4)), (X(0), 18.5, Z(-10.4)), (X(-6.8), 13.5, Z(12.4)), (X(6.8), 13.5, Z(12.4)), (X(0), 18.5, Z(12.4))]
    def U(p): return (p[2] / 2, math.hypot(p[0] - X(0), p[1] - 18.5) / 2)
    G.face('teja', [rf[0], rf[3], rf[5], rf[2]], [U(p) for p in (rf[0], rf[3], rf[5], rf[2])], (-1, 1, 0))
    G.face('teja', [rf[1], rf[2], rf[5], rf[4]], [U(p) for p in (rf[1], rf[2], rf[5], rf[4])], (1, 1, 0))
    G.face('rev_blanco', [rf[3], rf[4], rf[5]], [(0, 0), (1, 0), (.5, .5)], (0, 0, 1))
    # frontón de la fachada, molduras y hornacinas con santos
    G.face('rev_blanco', [(X(-3.7), 15, Z(-12.01)), (X(3.7), 15, Z(-12.01)), (X(0), 19, Z(-12.01))], [(0, 0), (1, 0), (.5, .5)], (0, 0, -1))
    G.face('rev_blanco', [(X(-3.7), 15, Z(-10.4)), (X(3.7), 15, Z(-10.4)), (X(0), 19, Z(-10.4))], [(0, 0), (1, 0), (.5, .5)], (0, 0, 1))
    G.box(X(0), 15, Z(-11.2), 8, .4, 1.8, 'piedra', col=False)
    for k in range(10):
        a = k / 10; G.box(X(-3.7 + a * 3.7 + .18), 15.2 + a * 4 + .1, Z(-12.05), .5, .25, .2, 'piedra', col=False); G.box(X(3.7 - a * 3.7 - .18), 15.2 + a * 4 + .1, Z(-12.05), .5, .25, .2, 'piedra', col=False)
    G.box(X(0), 18.9, Z(-12.05), .14, 1.5, .14, 'piedra', col=False); G.box(X(0), 19.8, Z(-12.05), .7, .14, .14, 'piedra', col=False)
    for e in (-1, 1):
        G.box(X(e * 1.75), FL, Z(-12.1), .5, 6.8, .3, 'piedra', col=False)   # jambas con columnas
        G.cyl(X(e * 2.15), FL, Z(-12.2), .17, .15, 5.0, 'piedra', 12)
        G.box(X(e * 2.6), 7.4, Z(-12.08), .9, 1.9, .16, 'oscuro', col=False)  # hornacina
        G.cyl(X(e * 2.6), 7.45, Z(-12.2), .17, .12, 1.25, 'piedra', 10); G.dblob(X(e * 2.6), 8.85, Z(-12.2), .13, 'piedra')
        s.light(X(e * 2.6), 7.2, Z(-12.9), 'lh', '#ffd8a0')
    G.box(X(0), 6.6, Z(-12.15), 3.6, .3, .3, 'piedra', col=False); G.box(X(0), 13.4, Z(-12.1), 7.6, .35, .3, 'piedra', col=False)
    G.box(X(0), 0, Z(-12.6), 9, .25, 1.4, 'piedra', col=False); G.col(X(-4.5), 0, Z(-13.3), X(4.5), .25, Z(-11.9))  # atrio
    G.box(X(0), .25, Z(-12.15), 3.4, .05, .3, 'piedra', col=False)
    # ---- interior
    with G.group(g, .9):
        IW = 5.7
        G.box(X(0), FL - .15, Z(.65), 2 * IW, .15, 22.1, 'ajedrez', col=False); G.col(X(-IW), 0, Z(-10.4), X(IW), FL, Z(11.7))
        G.box(X(0), .15, Z(-11.2), 3.0, .15, 1.6, 'piedra', col=False); G.col(X(-1.5), 0, Z(-12.0), X(1.5), FL, Z(-10.4))
        G.box(X(0), FL, Z(-1.2), 1.5, .012, 18.6, 'alfombra', col=False)
        # muros laterales del nártex (entre las torres) y zócalo de mármol
        for e in (-1, 1):
            G.box(X(e * 3.72), FL, Z(-9.5), .04, 9.4 - FL, 1.8, 'yeso', col=False)
            G.box(X(e * (IW - .03)), FL, Z(1.4), .06, 1.2, 20.0, 'marmol_r', col=False)
        G.box(X(0), FL, Z(11.67), 2 * IW, 1.2, .06, 'marmol_r', col=False)
        # arquería: columnas, arcos de medio punto y muro superior; naves laterales con techo plano
        cols_z = (-4.4, 0, 4.4); ends = (-8.6, 8.8)
        for e in (-1, 1):
            xa = X(e * 3.3)
            for v in cols_z:
                G.box(xa, FL, Z(v), .8, .5, .8, 'piedra', col=False); G.cyl(xa, FL + .5, Z(v), .3, .27, 5.0, 'piedra', 16)
                G.box(xa, FL + 5.5, Z(v), .8, .3, .8, 'piedra', col=False); G.box(xa, FL + 5.5, Z(v), .86, .08, .86, 'oro', col=False)
                G.col(xa - .4, 0, Z(v) - .4, xa + .4, 9.4, Z(v) + .4)
            for v in ends:
                G.box(xa, FL, Z(v), .6, 5.8, .5, 'piedra', col=True)
            spans = list(zip([ends[0]] + list(cols_z), list(cols_z) + [ends[1]]))
            ops = []; arcs = []
            for (a, b) in spans:
                r = (b - a - .6) / 2; m = (a + b) / 2 - (-8.6)
                ops.append((m - r, m + r, 0, 0 + 0.0001 + 0, True)); arcs.append((m, 0, r))
            s.wall('z', xa, Z(-8.6), Z(8.8), FL + 5.8, 9.4, .5, e, 'yeso', 'yeso', [(o[0], o[1], 0, a_[2], True) for o, a_ in zip(ops, arcs)], gin=None, col=False, arch=arcs, reveal='piedra')
            G.box(xa, 9.1, Z(.1), .6, .3, 17.6, 'piedra', col=False)  # cornisa
            G.box(X(e * 4.625), 9.38, Z(.65), 2.15, .02, 22.1, 'yeso', col=False, top=False, bottom=True)  # techo de la nave lateral
            G.box(X(e * 3.3), 9.4, Z(10.25), .5, .3, 2.9, 'piedra', col=False)
        # bóveda de cañón con arcos fajones dorados
        R_ = 3.05; N_ = 14; zs = [-10.4 + k * 1.105 for k in range(21)]
        for i in range(N_):
            a0, a1 = i / N_ * math.pi, (i + 1) / N_ * math.pi
            for za, zb in zip(zs, zs[1:]):
                p = [(X(R_ * math.cos(a0)), 9.4 + R_ * math.sin(a0), Z(za)), (X(R_ * math.cos(a1)), 9.4 + R_ * math.sin(a1), Z(za)),
                     (X(R_ * math.cos(a1)), 9.4 + R_ * math.sin(a1), Z(zb)), (X(R_ * math.cos(a0)), 9.4 + R_ * math.sin(a0), Z(zb))]
                G.face('yeso', p, [(q[0] / 3, q[2] / 3) for q in p], (-math.cos(a0), -math.sin(a0), 0))
        for v in (-8.6,) + cols_z + (8.8,):
            for i in range(N_):
                a0, a1 = i / N_ * math.pi, (i + 1) / N_ * math.pi; r2 = R_ - .12
                for (zz, wn) in ((Z(v) - .2, -1), (Z(v) + .2, 1)):
                    p = [(X(r2 * math.cos(a0)), 9.4 + r2 * math.sin(a0), zz), (X(r2 * math.cos(a1)), 9.4 + r2 * math.sin(a1), zz),
                         (X(R_ * math.cos(a1)), 9.4 + R_ * math.sin(a1), zz), (X(R_ * math.cos(a0)), 9.4 + R_ * math.sin(a0), zz)]
                    G.face('oro', p, [(0, 0), (1, 0), (1, .1), (0, .1)], (0, 0, wn))
                p = [(X(r2 * math.cos(a0)), 9.4 + r2 * math.sin(a0), Z(v) - .2), (X(r2 * math.cos(a1)), 9.4 + r2 * math.sin(a1), Z(v) - .2),
                     (X(r2 * math.cos(a1)), 9.4 + r2 * math.sin(a1), Z(v) + .2), (X(r2 * math.cos(a0)), 9.4 + r2 * math.sin(a0), Z(v) + .2)]
                G.face('oro', p, [(0, 0), (1, 0), (1, .1), (0, .1)], (-math.cos(a0), -math.sin(a0), 0))
        # techo plano del nártex y del presbiterio a los lados de la bóveda
        for e in (-1, 1):
            G.box(X(e * 3.38), 9.38, Z(-9.5), .65, .02, 1.8, 'yeso', col=False, top=False, bottom=True)
        # coro alto sobre la entrada con órgano
        G.box(X(0), 5.4, Z(-9.3), 7.3, .35, 2.2, 'madera_osc', col=False); G.col(X(-3.65), 5.4, Z(-10.4), X(3.65), 5.75, Z(-8.2))
        G.box(X(0), 5.75, Z(-8.25), 7.3, .95, .08, 'madera_osc', col=False)
        for k in range(18): G.box(X(-3.4 + k * .4), 5.75, Z(-8.22), .05, .9, .05, 'oro', col=False)
        G.box(X(0), 6.65, Z(-8.22), 7.3, .08, .14, 'oro', col=False)
        for k in range(15):
            h = 2.4 - abs(k - 7) * .2; G.cyl(X(-2.1 + k * .3), 6.0, Z(-10.1), .09, .09, h, 'laton', 10); G.cyl(X(-2.1 + k * .3), 6.0 + h, Z(-10.1), .09, .0, .18, 'laton', 10)
        G.box(X(0), 5.75, Z(-10.25), 4.8, .5, .25, 'madera_osc', col=False)
        # bancas: 14 filas a cada lado del pasillo central
        for j in range(14):
            v = -7.2 + j * 1.02
            for e in (-1, 1):
                F = Fr(s, X(e * 1.9), FL, Z(v), 0)
                F.box(0, .43, 0, 2.1, .05, .42, 'madera_osc'); F.box(0, .48, -.24, 2.1, .52, .045, 'madera_osc')
                F.box(0, .97, -.24, 2.14, .05, .08, 'madera_osc')
                for q in (-1, 1): F.box(q * 1.07, 0, -.04, .06, .98, .52, 'madera_osc'); F.cyl(q * 1.07, .98, -.04, .05, .05, .04, 'madera_osc', 8)
                F.box(0, .12, .33, 2.0, .06, .14, 'tela_rojo'); F.box(0, .0, -.04, 2.0, .06, .04, 'madera_osc')
                F.col(-1.1, 0, -.3, 1.1, 1.0, .26)
        # presbiterio: gradas, altar, retablo dorado, crucifijo, sillas, ambón
        for k, (z0_, h) in enumerate(((7.9, .15), (8.25, .3), (8.6, .45))):
            G.box(X(0), FL, Z((z0_ + 11.7) / 2), 2 * IW, h, 11.7 - z0_, 'marmol_b', col=True)
        PY = FL + .45
        G.box(X(0), PY, Z(9.7), 2.4, .95, .9, 'marmol_b', col=True); G.box(X(0), PY + .95, Z(9.7), 2.6, .06, 1.0, 'tela_blanca', col=False)
        G.box(X(0), PY + .25, Z(9.24), 1.6, .5, .02, 'oro', col=False)
        for u in (-.9, -.5, .5, .9):
            G.cyl(X(u), PY + 1.01, Z(9.75), .06, .03, .32, 'laton', 8); G.cyl(X(u), PY + 1.33, Z(9.75), .025, .025, .22, 'cera', 6); G.dblob(X(u), PY + 1.6, Z(9.75), .03, 'vela', 1.8)
        s.ilight(X(0), PY + 1.9, Z(9.6), '#ffb868', .9, 5, g, kind='ic')
        # retablo
        RB = 11.6; G.box(X(0), PY, Z(RB), 6.4, 1.0, .3, 'marmol_r', col=True)
        for u in (-2.8, -1.2, 1.2, 2.8):
            G.cyl(X(u), PY + 1.0, Z(RB - .1), .16, .14, 4.4, 'oro', 12); G.box(X(u), PY + 5.4, Z(RB - .1), .4, .25, .4, 'oro', col=False)
        G.box(X(0), PY + 1.0, Z(RB + .02), 6.4, 5.2, .1, 'madera_osc', col=False)
        G.box(X(0), PY + 5.65, Z(RB - .1), 6.6, .3, .45, 'oro', col=False)
        tri = [(X(-3.0), PY + 5.95, Z(RB - .06)), (X(3.0), PY + 5.95, Z(RB - .06)), (X(0), PY + 7.3, Z(RB - .06))]
        G.face('oro', tri, [(0, 0), (1, 0), (.5, .5)], (0, 0, -1))
        for u in (-2.0, 2.0):
            G.box(X(u), PY + 2.0, Z(RB - .02), 1.0, 2.2, .06, 'azul_manto', col=False)
            G.box(X(u), PY + 1.95, Z(RB - .12), 1.1, .1, .3, 'oro', col=False)
        # crucifijo y santos
        G.box(X(0), PY + 1.4, Z(RB - .15), .16, 4.0, .12, 'madera_osc', col=False); G.box(X(0), PY + 4.3, Z(RB - .15), 1.9, .16, .12, 'madera_osc', col=False)
        G.cyl(X(0), PY + 3.2, Z(RB - .25), .1, .13, .95, 'marfil', 10); G.dblob(X(0), PY + 4.3, Z(RB - .27), .11, 'marfil')
        G.cyl(0, 0, 0, .05, .04, 0, 'marfil', 6, True, a=(X(-.1), PY + 4.1, Z(RB - .25)), b=(X(-.85), PY + 4.4, Z(RB - .25)))
        G.cyl(0, 0, 0, .05, .04, 0, 'marfil', 6, True, a=(X(.1), PY + 4.1, Z(RB - .25)), b=(X(.85), PY + 4.4, Z(RB - .25)))
        G.cyl(X(0), PY + 2.3, Z(RB - .25), .07, .06, .9, 'marfil', 8); G.box(X(0), PY + 3.05, Z(RB - .25), .26, .2, .12, 'tela_blanca', col=False)
        for u, manto in ((-2.0, 'azul_manto'), (2.0, 'rojo_manto')):
            G.box(X(u), PY + 2.05, Z(RB - .3), .5, .2, .4, 'oro', col=False)
            G.cyl(X(u), PY + 2.25, Z(RB - .3), .26, .14, 1.15, manto, 12); G.dblob(X(u), PY + 3.5, Z(RB - .3), .12, 'piel')
            G.cyl(X(u), PY + 3.35, Z(RB - .3), .13, .1, .16, manto, 10)
            G.cyl(0, 0, 0, .17, .17, 0, 'oro', 16, False, a=(X(u), PY + 3.55, Z(RB - .22)), b=(X(u), PY + 3.55, Z(RB - .2)))
        for e in (-1, 1):
            G.box(X(e * 1.3), PY, Z(10.6), .5, .45, .5, 'tela_rojo', col=True); G.box(X(e * 1.3), PY + .45, Z(10.83), .5, .8, .08, 'madera_osc', col=False)
        G.box(X(-3.6), PY, Z(9.0), .8, 1.1, .6, 'madera_osc', col=True); G.box(X(-3.6), PY + 1.1, Z(9.05), .9, .05, .5, 'oro', col=False)
        G.cyl(X(0), PY + 5.0, Z(8.2), .1, .1, .25, 'lampara_roja', 10); G.cyl(X(0), PY + 5.25, Z(8.2), .006, .006, 6.0, 'laton', 4)
        # lámparas del altar (luz precalculada) y velas
        for e in (-1, 1): s.ilight(X(e * 2.2), 8.6, Z(8.4), '#ffdcb0', 2.2, 9, g, kind='ia', dyn=(e > 0))
        s.ilight(X(0), PY + 4.5, Z(9.4), '#ffcf98', 1.0, 6, g, kind='ia', dyn=False)
        # imágenes laterales con velas votivas
        for e, manto in ((-1, 'azul_manto'), (1, 'rojo_manto')):
            bx, bz = X(e * 4.55), Z(7.6)
            G.box(bx, FL, bz, .9, 1.0, .9, 'marmol_b', col=True)
            G.cyl(bx, FL + 1.0, bz, .3, .16, 1.35, manto, 12); G.cyl(bx, FL + 2.35, bz, .15, .11, .2, manto, 10); G.dblob(bx, FL + 2.55, bz, .13, 'piel')
            G.cyl(0, 0, 0, .2, .2, 0, 'oro', 16, False, a=(bx, FL + 2.62, bz + .12), b=(bx, FL + 2.62, bz + .14))
            G.box(bx, FL, bz - 1.0, 1.2, .8, .4, 'hierro', col=True)
            for i in range(10):
                vx = bx - .5 + (i % 5) * .25; vz = bz - 1.08 + (i // 5) * .16
                G.cyl(vx, FL + .8, vz, .035, .035, .08, 'cera', 6); G.dblob(vx, FL + .92, vz, .018, 'vela', 1.6)
            s.ilight(bx, FL + 1.2, bz - 1.0, '#ff9a48', .8, 4.5, g, kind='ic')
            s.ilight(bx, FL + 3.6, bz - .4, '#ffd8a8', .7, 4, g, kind='ia', dyn=False)
        # lámparas colgantes (arañas) en la nave
        for v in (-6.0, -1.0, 4.0):
            cy = 7.2
            G.cyl(X(0), cy + .3, Z(v), .02, .02, 12.45 - cy - .3, 'laton', 4)
            for i in range(16):
                a0 = i / 16 * 2 * math.pi; a1 = (i + 1) / 16 * 2 * math.pi
                G.cyl(0, 0, 0, .03, .03, 0, 'laton', 5, False, a=(X(.75 * math.cos(a0)), cy, Z(v) + .75 * math.sin(a0)), b=(X(.75 * math.cos(a1)), cy, Z(v) + .75 * math.sin(a1)))
            for i in range(8):
                a = i / 8 * 2 * math.pi; px, pz = X(.75 * math.cos(a)), Z(v) + .75 * math.sin(a)
                G.cyl(px, cy, pz, .03, .03, .16, 'cera', 6); G.dblob(px, cy + .22, pz, .035, 'luz', 1.4)
                G.cyl(0, 0, 0, .012, .012, 0, 'laton', 4, False, a=(px, cy, pz), b=(X(0), cy + .3, Z(v)))
            G.cyl(X(0), cy - .25, Z(v), .12, .2, .35, 'laton', 10)
            s.ilight(X(0), cy + .1, Z(v), '#ffc888', 2.0, 11, g, kind='il')
        # apliques en los muros laterales
        for e in (-1, 1):
            for v in (-4.35, 0, 4.4):
                ax_ = X(e * (IW - .12))
                G.box(ax_, 4.2, Z(v), .06, .3, .2, 'laton', col=False); G.cyl(ax_ - e * .08, 4.5, Z(v), .05, .05, .18, 'cera', 6); G.dblob(ax_ - e * .08, 4.75, Z(v), .04, 'luz', 1.4)
                s.ilight(ax_ - e * .3, 4.7, Z(v), '#ffc080', .55, 5.5, g, kind='ic', dyn=False)
        # confesionario, pila bautismal, pilas de agua bendita, cuadros del vía crucis
        F = Fr(s, X(5.2), FL, Z(-1.0), 3)
        F.box(0, 0, 0, 2.4, 2.6, .9, 'madera_osc', col=True); F.box(0, 2.6, 0, 2.5, .15, 1.0, 'madera_osc')
        for u in (-.8, .8): F.box(u, .2, .46, .6, 1.9, .03, 'tela_rojo')
        F.box(0, .2, .46, .55, 2.0, .04, 'madera_osc'); F.box(0, 2.75, 0, .2, .35, .05, 'oro')
        G.cyl(X(-2.4), FL, Z(-9.4), .25, .2, .7, 'piedra', 12); G.cyl(X(-2.4), FL + .7, Z(-9.4), .55, .65, .3, 'marmol_b', 16); G.col(X(-3.05), 0, Z(-10.05), X(-1.75), FL + 1.0, Z(-8.75))
        for e in (-1, 1): G.cyl(X(e * 2.0), FL + .9, Z(-10.25), .2, .12, .2, 'marmol_b', 10)
        for e in (-1, 1):
            for k, v in enumerate((-8.2, -4.35 + 2.2, 0 + 2.2, 4.4 + 2.2)):
                xx = X(e * (IW - .03))
                G.box(xx, 2.2, Z(v + (.0 if k else 1.0)), .04, .5, .4, 'madera_osc', col=False)
        s.ilight(X(0), 4.8, Z(-9.4), '#ffc888', .9, 6, g, kind='il', dyn=False)
    s.interiors.append(dict(id=g, k='iglesia', b=[round(X(-6), 2), 0, round(Z(-12), 2), round(X(6), 2), 13, round(Z(12), 2)], snd='iglesia'))
    for b in ([-6, 0, -12, 6, 18.5, 12], [-3.7, 0, -12, 3.7, 19, -10.4], [3.7, 0, -13, 8.1, 29, -8.6], [-8.1, 0, -13, -3.7, 29, -8.6]):
        G.col(X(b[0]), b[1], Z(b[2]), X(b[3]), b[4], Z(b[5]), export=False)  # macizo para colocar árboles como antes
City.iglesia = _iglesia

class _NoGrp:
    def __init__(s, G): s.G = G
    def __enter__(s): s.p = s.G.grp; s.G.grp = None
    def __exit__(s, *a): s.G.grp = s.p
def _nogrp(G): return _NoGrp(G)

# ======================= luz precalculada (por vértice) =======================
def bake_interiors(objs, lights):
    """COLOR_0 = (luz de las lámparas del interior x 0,25, oclusión ambiental). El juego la suma como emisión
    (luz) y multiplica el color base y la luz ambiente por la oclusión."""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    for o in objs: bm.from_mesh(o.data)
    tree = BVHTree.FromBMesh(bm); bm.free()
    L = [(Vector((x, -z, y)), np.array(srgb(col)) ** 2.2, I, r, gname) for (x, y, z, col, I, r, gname) in lights]
    # direcciones para la oclusión (hemisferio, espiral de Fibonacci)
    K = 10; dirs = []
    for i in range(K):
        t = (i + .5) / K; ph = i * 2.39996; r = math.sqrt(1 - t * t * .85)
        dirs.append((math.cos(ph) * r, math.sin(ph) * r, math.sqrt(max(0., 1 - r * r))))
    total = 0
    for o in objs:
        me = o.data; nv = len(me.vertices); total += nv
        co = np.zeros(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        nrm = np.zeros((nv, 3), np.float32); cnt = np.zeros(nv, np.float32)
        for p in me.polygons:
            n = p.normal
            for vi in p.vertices: nrm[vi] += (n.x, n.y, n.z); cnt[vi] += 1
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
        mine = [l for l in L if o.name.startswith(l[4])]
        out = np.zeros((nv, 4), np.float32)
        for vi in range(nv):
            n = Vector(nrm[vi]); p = Vector(co[vi]) + n * .03; acc = np.zeros(3)
            for (lp, lc, I, r, _) in mine:
                d = lp - p; dist = d.length
                if dist > r or dist < 1e-3: continue
                dn = d / dist; ndl = n.dot(dn)
                if ndl <= 0: continue
                att = (1 - dist / r) ** 2 / (1 + dist * dist * .15)
                hit = tree.ray_cast(p, dn, max(0., dist - .4))
                vis = .12 if hit[0] is not None else 1.
                acc += lc * I * (.25 + .75 * ndl) * att * vis
            # oclusión: rayos cortos en el hemisferio de la normal
            t1 = n.orthogonal().normalized(); t2 = n.cross(t1); occ = 0.
            for (a, b, c) in dirs:
                dd = t1 * a + t2 * b + n * c
                hit = tree.ray_cast(p, dd, 1.6)
                if hit[0] is not None: occ += 1 - hit[3] / 1.6
            ao = 1 - .75 * occ / K
            out[vi, :3] = np.clip(acc * .25 * (.55 + .45 * ao), 0, 1); out[vi, 3] = ao
        attr = me.color_attributes.get('Col') or me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        attr.data.foreach_set('color', out.ravel())
        try: me.color_attributes.active_color = attr
        except Exception: pass
    return total
