# Vehículos de la ciudad (assets/vehiculos.glb): sedán, hatchback, taxi, SUV, camioneta, deportivo y de lujo.
# Se ejecuta dentro de Blender 5.x (MCP execute_code o: blender --background --python tools/vehiculos.py).
#
# Cada carrocería se hace por secciones (loft): la parte baja (capó, puertas, maletero) es un rectángulo redondeado
# con caída lateral, que en planta tiene las esquinas redondeadas y en alzado los pasos de rueda en arco; la cabina
# es otro loft encima, donde cada cara es vidrio o chapa según su sitio (parabrisas, ventanillas, pilares, techo).
# Encima: faros, pilotos, intermitentes, parrilla, parachoques, espejos, manijas, juntas de las puertas, placas,
# ruedas (llanta con radios, disco de freno, neumático) y el interior (asientos, tablero, volante).
#
# Dos niveles de detalle por tipo: 0 (cerca) y 1 (lejos, sin interior ni piezas pequeñas).
# Objetos: veh__<tipo>__<lod>__<material>. El juego (index.html) pone los materiales (pintura metalizada con barniz,
# vidrio, cromo...) y los dibuja instanciados: un InstancedMesh por tipo, nivel y material.
# Coordenadas del juego: x hacia delante, y arriba, z a la derecha; origen en el suelo, en el centro del coche.
import bpy, math, os

OUT = globals().get('OUT_DIR') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')

def smooth(a, b, t):
    t = min(1., max(0., (t - a) / (b - a))) if b != a else (1. if t >= b else 0.)
    return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t

class Mesh:
    """Acumula geometría por material (coordenadas del juego)."""
    def __init__(s): s.M = {}
    def _g(s, m): return s.M.setdefault(m, ([], []))
    def quad(s, m, a, b, c, d):
        V, F = s._g(m); i = len(V); V.extend([a, b, c, d]); F.append((i, i + 1, i + 2, i + 3))
    def tri(s, m, a, b, c):
        V, F = s._g(m); i = len(V); V.extend([a, b, c]); F.append((i, i + 1, i + 2))
    def poly(s, m, pts):
        V, F = s._g(m); i = len(V); V.extend(pts); F.append(tuple(range(i, i + len(pts))))
    def loft(s, rings, matf, cap0=None, cap1=None):
        """rings: secciones con el mismo número de puntos (ciclo cerrado); matf(i, j) da el material del cuadrilátero
        entre las secciones i, i+1 y los puntos j, j+1."""
        n = len(rings[0])
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            for j in range(n):
                k = (j + 1) % n; m = matf(i, j)
                if m: s.quad(m, A[j], B[j], B[k], A[k])
        if cap0: s.poly(cap0, list(rings[0]))
        if cap1: s.poly(cap1, list(reversed(rings[-1])))
    def box(s, m, cx, cy, cz, w, h, d, ry=0.):
        """Caja centrada en (cx, cy, cz) de w (x) x h (y) x d (z), girada ry sobre y."""
        c, sn = math.cos(ry), math.sin(ry)
        P = lambda x, y, z: (cx + x * c + z * sn, cy + y, cz - x * sn + z * c)
        x, y, z = w / 2, h / 2, d / 2
        v = [P(-x, -y, -z), P(x, -y, -z), P(x, y, -z), P(-x, y, -z), P(-x, -y, z), P(x, -y, z), P(x, y, z), P(-x, y, z)]
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)):
            s.poly(m, [v[k] for k in f])
    def rbox(s, m, x0, x1, cy, cz, h, d, r, seg=3, ax='x'):
        """Barra de sección redondeada (h x d, radio r) a lo largo de x (o de z)."""
        ring = rrect(d / 2, -h / 2, h / 2, min(r, h / 2 - .001, d / 2 - .001), min(r, h / 2 - .001, d / 2 - .001), 0, seg)
        if ax == 'x': R = [[(x, cy + y, cz + z) for (z, y) in ring] for x in (x0, x1)]
        else: R = [[(cz + z, cy + y, x) for (z, y) in ring] for x in (x0, x1)]
        if ax == 'z': R = [list(reversed(r_)) for r_ in R]
        s.loft(R, lambda i, j: m, m, m)
    def lathe(s, m, prof, cx, cy, cz, seg, axis='z', a0=0., a1=2 * math.pi, caps=False):
        """Sólido de revolución: prof = [(radio, desplazamiento a lo largo del eje)]; eje z (ruedas) o y."""
        full = abs(a1 - a0 - 2 * math.pi) < 1e-6; n = seg if full else seg + 1
        rings = []
        for (r, t) in prof:
            ring = []
            for k in range(n):
                a = a0 + (a1 - a0) * k / seg
                if axis == 'z': ring.append((cx + r * math.cos(a), cy + r * math.sin(a), cz + t))
                else: ring.append((cx + r * math.cos(a), cy + t, cz + r * math.sin(a)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            for k in range(n if full else n - 1):
                k2 = (k + 1) % n; s.quad(m, A[k], A[k2], B[k2], B[k])

def rrect(w, yb, yt, rb, rt, tumble, seg):
    """Sección (z, y) en sentido antihorario, mirando hacia +x: rectángulo redondeado de semiancho w entre yb e yt,
    con caída lateral (los costados se cierran 'tumble' en la parte alta)."""
    pts = []
    wt = w - tumble
    def arc(cz, cy, r, a0, a1):
        for k in range(seg + 1): a = a0 + (a1 - a0) * k / seg; pts.append((cz + r * math.cos(a), cy + r * math.sin(a)))
    arc(w - rb, yb + rb, rb, -math.pi / 2, 0)            # abajo a la derecha
    arc(wt - rt, yt - rt, rt, 0, math.pi / 2)             # arriba a la derecha
    arc(-wt + rt, yt - rt, rt, math.pi / 2, math.pi)      # arriba a la izquierda
    arc(-w + rb, yb + rb, rb, math.pi, 1.5 * math.pi)     # abajo a la izquierda
    return pts

# ---------------- tipos ----------------
# L largo, W semiancho, R radio de rueda, xf/xr ejes, cl altura libre, belt línea de cintura, nose/tail alturas de
# capó y maletero en los extremos, ws/wt base y alto del parabrisas, rt/rb fin del techo y base de la luneta,
# roof altura del techo, bp pilares B (y C), pick: caja de carga, taxi: letrero en el techo
TYPES = {
    'sedan':     dict(L=4.62, W=.90, R=.33, xf=1.42, xr=-1.32, cl=.17, belt=.98, nose=.74, tail=.92, ws=.86, wt=.02, rt=-.92, rb=-1.48, roof=1.46, bp=[-.42], tw=.2),
    'hatch':     dict(L=4.02, W=.86, R=.31, xf=1.28, xr=-1.20, cl=.16, belt=.96, nose=.72, tail=.98, ws=.80, wt=.0, rt=-1.55, rb=-1.92, roof=1.49, bp=[-.5], tw=.19),
    'taxi':      dict(L=4.02, W=.86, R=.31, xf=1.28, xr=-1.20, cl=.16, belt=.96, nose=.72, tail=.98, ws=.80, wt=.0, rt=-1.55, rb=-1.92, roof=1.49, bp=[-.5], tw=.19, taxi=True),
    'suv':       dict(L=4.72, W=.95, R=.38, xf=1.45, xr=-1.38, cl=.24, belt=1.17, nose=.95, tail=1.12, ws=.95, wt=.12, rt=-1.95, rb=-2.24, roof=1.76, bp=[-.48, -1.42], tw=.24, rack=True),
    'pickup':    dict(L=5.28, W=.95, R=.39, xf=1.78, xr=-1.62, cl=.26, belt=1.2, nose=1.02, tail=1.16, ws=1.12, wt=.30, rt=-.55, rb=-.66, roof=1.82, bp=[-.18], tw=.25, pick=True),
    'deportivo': dict(L=4.42, W=.95, R=.34, xf=1.38, xr=-1.30, cl=.12, belt=.80, nose=.56, tail=.80, ws=.70, wt=-.30, rt=-.95, rb=-1.72, roof=1.18, bp=[], tw=.25, spoiler=True),
    'lujo':      dict(L=5.05, W=.93, R=.35, xf=1.62, xr=-1.45, cl=.16, belt=1.0, nose=.78, tail=.94, ws=.98, wt=.10, rt=-1.05, rb=-1.62, roof=1.48, bp=[-.5], tw=.21, chrome=True),
}

def build(t, P, lod):
    M = Mesh(); hi = lod == 0
    L, W, R, xf, xr, cl = P['L'], P['W'], P['R'], P['xf'], P['xr'], P['cl']
    X0, X1 = -L / 2, L / 2
    RS = 5 if hi else 2         # segmentos de los arcos de la sección
    ARC = R + .055              # radio del paso de rueda
    # --- planta (semiancho) y alzado (abajo / arriba de la parte baja)
    def half(x):
        c = .42 if not P.get('pick') else .36
        d = max(0., abs(x) - (L / 2 - c)) / c
        return W * (.6 + .4 * math.sqrt(max(0., 1 - d * d)))
    def top(x):
        if x >= P['ws']: return lerp(P['belt'] - .02, P['nose'], smooth(P['ws'], X1, x) ** .8)
        if x <= P['rb']: return lerp(P['belt'], P['tail'], smooth(P['rb'], X0, x))
        return P['belt']
    def bottom(x):
        y = cl + .12 * (smooth(X1 - .55, X1, x) + smooth(X0 + .5, X0, x))
        for xw in (xf, xr):
            dx = x - xw
            if abs(dx) < ARC: y = max(y, R + math.sqrt(ARC * ARC - dx * dx) * .98)
        return y
    def end(x):  # remate redondeado de los extremos (en alzado)
        e = max(smooth(X1 - .16, X1, x), smooth(X0 + .16, X0, x)); return e
    # secciones de la parte baja: densas en los extremos y en los pasos de rueda
    xs = set()
    n = 44 if hi else 14
    for k in range(n + 1): xs.add(round(lerp(X0, X1, k / n), 4))
    for xw in (xf, xr):
        for k in range(-8 if hi else -3, (8 if hi else 3) + 1): xs.add(round(xw + ARC * k / (8 if hi else 3) * 1.0, 4))
        xs.add(round(xw + ARC + .001, 4)); xs.add(round(xw - ARC - .001, 4))
    for k in range(6 if hi else 2): xs.add(round(X1 - .16 * (1 - k / (6 if hi else 2)) ** 2, 4)); xs.add(round(X0 + .16 * (1 - k / (6 if hi else 2)) ** 2, 4))
    xs = sorted(x for x in xs if X0 <= x <= X1)
    rings, tags = [], None
    for x in xs:
        e = end(x); w = half(x) * (1 - .1 * e); yb = bottom(x) + .05 * e; yt = top(x) - .07 * e
        h = yt - yb; rb = min(.08, h * .3); rt = min(.13 if not P.get('pick') else .09, h * .4)
        sec = rrect(w, yb, yt, rb, rt, .035, RS)
        rings.append([(x, y, z) for (z, y) in sec])
    nseg = RS + 1   # puntos por arco
    def lower_mat(i, j):
        # j: 0..nseg-1 abajo dcha, nseg..2nseg-1 arriba dcha, 2nseg.. arriba izq, 3nseg.. abajo izq; el último une con el primero
        if j == 4 * nseg - 1 or j < nseg // 2 or j >= 4 * nseg - nseg // 2: return 'bajo'
        xm = (xs[i] + xs[i + 1]) / 2
        if P.get('pick') and P['rb'] - .05 > xm > X0 + .22 and nseg + nseg // 2 <= j < 3 * nseg - nseg // 2: return 'plastico'  # lona de la caja
        return 'pintura'
    M.loft(rings, lower_mat, 'pintura', 'pintura')
    # --- cabina
    ws, wt, rt, rb, roof = P['ws'], P['wt'], P['rt'], P['rb'], P['roof']
    def roofy(x):
        if x >= wt: return lerp(roof - .02, top(ws), smooth(wt, ws, x) ** 1.15)
        if x <= rt: return lerp(roof - .03, top(rb), smooth(rt, rb, x) ** 1.1)
        return roof + .015 * math.cos((x - (wt + rt) / 2) / (wt - rt) * math.pi)
    nc = 26 if hi else 8
    cx = sorted(set([round(lerp(rb, ws, k / nc), 4) for k in range(nc + 1)] + [round(b + d, 4) for b in P['bp'] for d in (-.05, .05)] +
                    [round(wt, 4), round(rt, 4), round(lerp(rb, rt, .3), 4), round(lerp(ws, wt, .3), 4)]))
    CR = 4 if hi else 1
    crings = []
    for x in cx:
        yb = top(x) - .005; yt = max(yb + .001, roofy(x)); wb = half(x) - .045; wtp = wb - .1 - .1 * (yt - yb)
        r = min(.11, (yt - yb) * .45 + .001)
        pts = [(wb, yb), (lerp(wb, wtp, .86), lerp(yb, yt - r, .86))]
        for k in range(CR + 1): a = math.pi / 2 * k / CR; pts.append((wtp - r + r * math.cos(a), yt - r + r * math.sin(a)))
        pts += [(-z, y) for (z, y) in reversed(pts)]
        crings.append([(x, y, z) for (z, y) in pts])
    nside = 2; nhalf = len(crings[0]) // 2
    ws0 = lerp(ws, wt, .3); rs0 = lerp(rb, rt, .3)
    def cab_mat(i, j):
        xm = (cx[i] + cx[i + 1]) / 2
        if j == len(crings[0]) - 1: return None  # cara de abajo (queda sobre la carrocería)
        jj = j if j < nhalf else len(crings[0]) - 2 - j   # simetría
        if jj == 0:   # ventanilla
            if xm > ws0 or xm < rs0: return 'pintura'
            if any(abs(xm - b) < .05 for b in P['bp']): return 'marco'
            return 'vidrio'
        if jj == 1: return 'marco'   # marco superior de la ventanilla
        if jj >= nside + CR - 1 or jj == nhalf - 1:   # techo
            if xm > wt or xm < rt: return 'vidrio'
            return 'pintura'
        return 'vidrio' if (xm > wt + .02 or xm < rt - .02) else 'pintura'  # esquinas del techo: pilares A y C
    M.loft(crings, cab_mat)
    # --- ruedas, discos y pasos de rueda
    tw = P['tw']; seg = 22 if hi else 9
    for xw in (xf, xr):
        for sd in (-1, 1):
            zc = sd * (W - tw / 2 - .025)
            zo, zi = zc + sd * tw / 2, zc - sd * tw / 2
            ri = R * .66
            prof = [(ri, zi), (R - .05, zi - sd * .005), (R, zi + sd * .03), (R, zo - sd * .03), (R - .05, zo + sd * .005), (ri, zo)]
            if sd < 0: prof = list(reversed(prof))
            M.lathe('caucho', prof, xw, R, 0, seg)
            # llanta: plato cóncavo, aro y radios
            rr = ri + .005; zf = zo - sd * .02
            dish = [(rr, zf), (rr * .92, zf - sd * .012), (rr * .3, zf - sd * .05), (.06, zf - sd * .03), (.0, zf - sd * .025)]
            if sd < 0: dish = list(reversed(dish))
            M.lathe('rin', dish if hi else dish[:2] + dish[-1:], xw, R, 0, seg)
            if hi:
                M.lathe('rin', [(rr, zf), (rr, zi + sd * .02)] if sd < 0 else [(rr, zi + sd * .02), (rr, zf)], xw, R, 0, seg)
                for k in range(5 if t != 'deportivo' else 10):
                    a = 2 * math.pi * k / (5 if t != 'deportivo' else 10)
                    r0, r1 = .06, rr * .93; ww = .045 if t != 'deportivo' else .022
                    c0 = (xw + r0 * math.cos(a), R + r0 * math.sin(a)); c1 = (xw + r1 * math.cos(a), R + r1 * math.sin(a))
                    px, py = -math.sin(a) * ww, math.cos(a) * ww
                    z1, z2 = zf + sd * .004, zf - sd * .03
                    M.poly('rin', [(c0[0] - px, c0[1] - py, z1), (c1[0] - px, c1[1] - py, z1), (c1[0] + px, c1[1] + py, z1), (c0[0] + px, c0[1] + py, z1)][::(1 if sd > 0 else -1)])
                    M.quad('rin', (c0[0] + px, c0[1] + py, z1), (c1[0] + px, c1[1] + py, z1), (c1[0] + px, c1[1] + py, z2), (c0[0] + px, c0[1] + py, z2))
                    M.quad('rin', (c0[0] - px, c0[1] - py, z2), (c1[0] - px, c1[1] - py, z2), (c1[0] - px, c1[1] - py, z1), (c0[0] - px, c0[1] - py, z1))
                M.lathe('metal', sorted([(rr * .78, zc - sd * .02), (rr * .78, zc - sd * .045)], key=lambda p: p[1]), xw, R, 0, 14)
                M.box('freno', xw + rr * .55, R + rr * .2, zc - sd * .035, .1, .16, .05)
                M.lathe('cromo', [(.045, zf + sd * .005), (.0, zf + sd * .012)] if sd > 0 else [(.0, zf + sd * .012), (.045, zf + sd * .005)], xw, R, 0, 10)
            # forro del paso de rueda (semicilindro interior)
            ws_ = seg // 2 + 2
            prof = sorted([(ARC - .005, sd * (W - .02)), (ARC - .005, sd * (W - tw - .25))], key=lambda p: -p[1])  # cara hacia la rueda
            M.lathe('bajo', prof, xw, R, 0, ws_, a0=-.15, a1=math.pi + .15)
    # --- frente: parrilla, faros, parachoques, placa
    def side_at(x, y):  # semiancho de la carrocería en (x, y)
        return half(x) * (1 - .1 * end(x)) - .035 * smooth(bottom(x), top(x), y)
    fx = X1 - .012
    hy = lerp(top(X1 - .1), bottom(X1 - .1), .28)
    gw = W * (.62 if t != 'lujo' else .5); gh = .17 if t not in ('suv', 'pickup') else .28
    if t == 'lujo':
        gh = .3; M.box('cromo', fx + .01, hy - .06, 0, .03, gh + .04, gw + .04)
        if hi:
            for k in range(9): M.box('cromo', fx + .025, hy - .06, -gw / 2 + gw * (k + .5) / 9, .02, gh - .01, .012)
    M.box('parrilla', fx, hy - .06 - (.02 if t == 'deportivo' else 0), 0, .03, gh, gw)
    if hi and t not in ('lujo',):
        for k in range(3): M.box('cromo' if t in ('suv', 'pickup') else 'plastico', fx + .012, hy - .06 - gh / 2 + gh * (k + .5) / 3, 0, .012, .012, gw)
    hl_w = .3 if t != 'deportivo' else .36; hl_h = .1 if t != 'suv' else .13
    for sd in (-1, 1):
        zc = sd * (side_at(fx, hy) - hl_w / 2 - .05)
        M.box('faro', fx - .01, hy + .02, zc, .05, hl_h, hl_w)
        M.box('cromo', fx - .025, hy + .02, zc, .035, hl_h + .02, hl_w + .02)
        M.box('intermitente', fx - .005, hy - .04, zc + sd * (hl_w / 2 - .04), .04, .025, .07)
        if hi: M.box('faro', fx - .03, bottom(fx) + .1, sd * (W * .7), .04, .05, .14)  # antiniebla
        # retrovisor
        mx = ws - .08; my = top(mx) + .08; mz = sd * (half(mx) + .1)
        M.rbox('pintura', mx - .07, mx + .07, my, mz, .12, .17, .04, 2 if hi else 1)
        M.box('espejo', mx - .072, my, mz, .005, .1, .14)
        M.box('plastico', mx + .02, my - .07, sd * (half(mx) + .01), .07, .04, .14)
    # parachoques delantero y trasero
    for (xe, sg) in ((X1, 1), (X0, -1)):
        bx = xe - sg * .1; by = bottom(bx) + .1
        M.rbox('plastico' if t != 'lujo' else 'pintura', bx - .1, bx + .1 + sg * .015, by, 0, .12, 2 * half(bx) * .97, .05, 2 if hi else 1)
        if hi and t in ('suv', 'pickup'): M.rbox('cromo', bx - .03 + sg * .12, bx + .03 + sg * .12, by + .02, 0, .06, 2 * W * .7, .02, 1)
    M.box('placa', fx + .14, bottom(fx) + .2, 0, .02, .12, .44)
    # --- atrás: pilotos, placa, tercera luz, escape
    bxr = X0 + .012; ty = lerp(top(X0 + .1), bottom(X0 + .1), .3)
    for sd in (-1, 1):
        zc = sd * (side_at(bxr, ty) - .17)
        M.box('stop', bxr + .01, ty, zc, .05, .12 if t != 'suv' else .26, .3 if t != 'deportivo' else .4)
        M.box('intermitente', bxr + .005, ty - (.09 if t != 'suv' else .16), zc, .04, .04, .12)
        M.box('reversa', bxr + .005, ty + (.09 if t != 'suv' else .16) * (0 if t == 'suv' else 1) - .0, zc - sd * .2, .04, .04, .08)
    if t == 'deportivo':
        M.box('stop', bxr + .01, ty, 0, .045, .04, 1.0)
    M.box('placa', bxr - .01, ty - .14, 0, .02, .12, .4)
    if hi:
        ex = X0 + .05; ey = bottom(X0 + .3) + .02
        for k in range(10):
            a, b = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
            M.quad('metal', (ex - .12, ey + .035 * math.sin(a), W * .55 + .035 * math.cos(a)), (ex, ey + .035 * math.sin(a), W * .55 + .035 * math.cos(a)),
                   (ex, ey + .035 * math.sin(b), W * .55 + .035 * math.cos(b)), (ex - .12, ey + .035 * math.sin(b), W * .55 + .035 * math.cos(b)))
    # tercera luz de freno
    if t not in ('pickup', 'deportivo'): M.box('stop', rb + .03 if t not in ('hatch', 'taxi', 'suv') else rt - .02, roofy(rt - .02) - .04 if t in ('hatch', 'taxi', 'suv') else top(rb) + .02, 0, .03, .03, .36)
    # --- juntas de puertas y manijas (en la parte baja del costado)
    if hi:
        edges = [ws - .03, (P['bp'][0] if P['bp'] else (ws + rb) / 2)]
        if t in ('sedan', 'lujo', 'suv', 'hatch', 'taxi'): edges.append((P['bp'][-1] - .02) if t != 'suv' else P['bp'][-1] + .02)
        if t == 'suv': edges = [ws - .03, P['bp'][0] + .03, P['bp'][0] - .03, P['bp'][1] + .05]
        if t == 'pickup': edges = [ws - .03, P['bp'][0] + .03, P['bp'][0] - .03, rb + .02]
        if t == 'deportivo': edges = [ws - .03, rb + .25]
        for sd in (-1, 1):
            for ex in edges:
                yb0, yt0 = max(bottom(ex) + .05, cl + .1), top(ex) - .03
                z = sd * (side_at(ex, (yb0 + yt0) / 2) + .004)
                M.box('junta', ex, (yb0 + yt0) / 2, z, .008, yt0 - yb0, .006)
            for k in range(len(edges) - 1):
                hx = edges[k] - .14 if k == 0 or t != 'suv' else edges[k + 1] + .3
                if k % 2 == 1 and t in ('suv', 'pickup'): continue
                hy_ = top(hx) - .12; z = sd * (side_at(hx, hy_) + .012)
                M.box('cromo' if t in ('lujo', 'suv') else 'manija', hx, hy_, z, .16, .03, .02)
        for (x0_, sg) in ((ws + .25 * (X1 - ws), 1), (rb - .05, -1)):  # líneas del capó y del maletero
            if t == 'pickup' and sg < 0: continue
            y = top(x0_) + .004; w_ = half(x0_) - .12
            M.box('junta', x0_, y, 0, .006, .004, 2 * w_)
        # moldura cromada de las ventanillas (lujo)
        if t == 'lujo':
            for sd in (-1, 1):
                for k in range(len(cx) - 1):
                    xm = (cx[k] + cx[k + 1]) / 2
                    if rs0 < xm < ws0:
                        y = top(xm) + .01; z = sd * (half(xm) - .043)
                        M.box('cromo', xm, y, z, cx[k + 1] - cx[k] + .002, .02, .012)
    # --- caja de la camioneta (bordes) y extras
    if P.get('pick'):
        bx0, bx1 = X0 + .12, rb - .05
        for sd in (-1, 1): M.rbox('pintura', bx0, bx1, P['belt'] + .02, sd * (half((bx0 + bx1) / 2) - .07), .05, .1, .02, 1)
        M.rbox('pintura', -.001 + bx0, bx0 + .08, P['belt'] + .02, 0, .05, 2 * W - .2, .02, 1, ax='x')
        if hi:
            M.box('cromo', bx1 - .02, P['belt'] + .2, 0, .05, .05, 2 * W - .3)  # barra antivuelco
            for sd in (-1, 1): M.box('cromo', bx1 - .02, P['belt'] + .1, sd * (W - .2), .05, .2, .05)
    if P.get('rack') and hi:
        for sd in (-1, 1): M.rbox('metal', rt + .1, wt - .1, roof + .05, sd * (half(0) - .3), .035, .04, .015, 1)
        for x_ in (rt + .1, wt - .1):
            for sd in (-1, 1): M.box('metal', x_, roof + .025, sd * (half(0) - .3), .06, .05, .06)
    if P.get('spoiler'):
        M.box('pintura', X0 + .12, top(X0 + .12) + .08, 0, .22, .025, 1.5)
        for sd in (-1, 1): M.box('plastico', X0 + .16, top(X0 + .16) + .03, sd * .55, .06, .09, .03)
    if P.get('taxi'):
        M.rbox('taxi', -.42, -.02, roofy(-.2) + .085, 0, .16, .55, .04, 2 if hi else 1)
        if hi: M.box('taxiluz', -.22, roofy(-.2) + .09, 0, .3, .1, .56)
    # antena
    if hi: M.box('plastico', rt + .15, roofy(rt + .15) + .06, 0, .05, .12, .02)
    # --- interior (solo cerca)
    if hi:
        fl = max(cl + .15, top(0) - .62)
        sx = (ws + rb) / 2 + .15 if t != 'pickup' else (ws + rb) / 2 + .1
        for sd in (-1, 1):
            z = sd * W * .45
            M.box('asiento', sx, fl + .2, z, .5, .14, .5)
            M.box('asiento', sx - .25, fl + .5, z, .12, .62, .48, ry=0.)
            M.box('asiento', sx - .28, fl + .88, z, .1, .2, .28)
        if t not in ('deportivo', 'pickup'):
            M.box('asiento', sx - .95, fl + .2, 0, .5, .14, 2 * W * .85)
            M.box('asiento', sx - 1.15, fl + .5, 0, .12, .6, 2 * W * .85)
        dx = ws - .15
        M.box('tablero', dx, top(dx) - .12, 0, .38, .24, 2 * W * .92)
        M.box('pantalla', dx - .19, top(dx) - .05, 0, .01, .1, .18)
        M.box('tablero', sx + .2, fl + .2, 0, .5, .16, .18)
        sz = -W * .45  # volante a la izquierda
        cxw, cyw = dx - .3, top(dx) - .02
        for k in range(16):
            a, b = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
            q = lambda ang, r: (cxw + r * math.sin(ang) * .35, cyw + r * math.sin(ang) * .94, sz + r * math.cos(ang))
            M.quad('volante', q(a, .19), q(b, .19), q(b, .16), q(a, .16))
        M.box('volante', cxw + .04, cyw, sz, .1, .04, .04)
    return M

MATS = {'pintura': ('#ffffff', .3, .6), 'vidrio': ('#2a3540', .05, .2), 'cromo': ('#e8e8e8', .08, 1.), 'caucho': ('#1a1a1a', .85, 0.),
        'rin': ('#b8bcc0', .25, .9), 'metal': ('#505458', .4, .8), 'freno': ('#8a1a1a', .5, .2), 'plastico': ('#1c1d1f', .6, 0.), 'parrilla': ('#0e0f10', .5, .2),
        'bajo': ('#0c0c0c', .9, 0.), 'faro': ('#f0f4ff', .1, 0.), 'stop': ('#c01010', .2, 0.), 'intermitente': ('#ff8a10', .2, 0.), 'reversa': ('#ffffff', .2, 0.),
        'placa': ('#f0e8c0', .5, 0.), 'espejo': ('#c0c8d0', .05, 1.), 'junta': ('#080808', .8, 0.), 'manija': ('#1a1a1a', .4, .3), 'marco': ('#121314', .4, .1),
        'asiento': ('#2a2622', .8, 0.), 'tablero': ('#1a1a1c', .7, 0.), 'pantalla': ('#203048', .2, 0.), 'volante': ('#141414', .6, 0.), 'taxi': ('#f2c014', .35, .3), 'taxiluz': ('#fff4d0', .3, 0.)}

def bmat(name, col, rough, metal):
    m = bpy.data.materials.get('v_' + name) or bpy.data.materials.new('v_' + name)
    m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    h = col.lstrip('#'); b.inputs['Base Color'].default_value = (*[(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)], 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    return m

def to_blender(p): return (p[0], -p[2], p[1])

def run():
    c = bpy.data.collections.get('Vehiculos')
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        c = bpy.data.collections.new('Vehiculos'); bpy.context.scene.collection.children.link(c)
    for me in [m for m in bpy.data.meshes if m.name.startswith('veh__')]: bpy.data.meshes.remove(me)
    mats = {k: bmat(k, *v) for k, v in MATS.items()}
    stats = {}
    for t, P in TYPES.items():
        for lod in (0, 1):
            M = build(t, P, lod); nt = 0
            for m, (V, F) in M.M.items():
                me = bpy.data.meshes.new('veh__%s__%d__%s' % (t, lod, m))
                me.from_pydata([to_blender(v) for v in V], [], F)
                me.validate()
                me.materials.append(mats[m])
                o = bpy.data.objects.new(me.name, me); c.objects.link(o)
                # une vértices repetidos para que las superficies curvas se sombreen suaves
                import bmesh
                bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
                bm.to_mesh(me); bm.free()
                for p_ in me.polygons: p_.use_smooth = True
                try: me.set_sharp_from_angle(angle=math.radians(38 if m not in ('caucho', 'rin', 'pintura', 'vidrio') else 50))
                except Exception: pass
                nt += sum(len(p_.vertices) - 2 for p_ in me.polygons)
            stats['%s_%d' % (t, lod)] = nt
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in c.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = c.objects[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'vehiculos.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                              export_materials='EXPORT', export_animations=False, export_draco_mesh_compression_enable=True,
                              export_draco_mesh_compression_level=6, export_draco_position_quantization=14, export_draco_normal_quantization=10)
    for o in c.objects: o.location = (0, 0, -200); o.hide_set(True)
    stats['bytes'] = os.path.getsize(os.path.join(OUT, 'vehiculos.glb'))
    return stats

STATS = run()
print(STATS)
