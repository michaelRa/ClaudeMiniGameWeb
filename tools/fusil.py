# Fusil de la vista en primera persona (assets/fusil.glb): fusil de combate moderno de 6,8 mm con cañón libre,
# guardamanos M-LOK, culata plegable, cargador curvo de polímero, supresor y mira holográfica compacta de perfil bajo.
# Se ejecuta dentro de Blender 5.x (MCP execute_code o: blender --background --python tools/fusil.py).
#
# Medidas tomadas del accesorio 'Utileria' de jorge.glb (tools: el juego lo engancha al mismo hueso), en el espacio del
# modelo: x hacia delante (eje del cañón, 0 = hueco del cargador), y arriba, z a la derecha. El juego lo pasa al hueso:
# x -> +Y del hueso, y -> (1,0,1)/√2, z -> (1,0,-1)/√2. Culata en x = -0,245, boca del supresor en x = 0,665,
# línea de mira a y = 0,079 (el ojo de la animación de apuntar), ánima a y = 0.
# Objetos: fusil__<material>. El retículo rojo lo dibuja el juego sobre la ventana delantera (sin paralaje).
import bpy, math, os

OUT = globals().get('OUT_DIR') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')
_vsrc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vehiculos.py'), encoding='utf-8').read()
exec(_vsrc[:_vsrc.index('# ---------------- tipos')], globals())   # Mesh, rrect, smooth, lerp

def ring_at(c, u, v, pts):
    """Sección plana: pts (a, b) -> c + a*v + b*u (v: lateral, u: 'arriba' de la sección)."""
    return [(c[0] + a * v[0] + b * u[0], c[1] + a * v[1] + b * u[1], c[2] + a * v[2] + b * u[2]) for (a, b) in pts]

def tube(M, m, path, shape, caps=True):
    """Loft a lo largo de un camino en el plano xy: path = [(x, y, w, d)] (semiancho en z y semiprofundidad en el plano)."""
    rings = []
    for i, (x, y, w, d) in enumerate(path):
        a = path[max(0, i - 1)]; b = path[min(len(path) - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, ty) or 1; tx, ty = tx / L, ty / L
        # sección perpendicular al camino: lateral z, 'arriba' = normal del camino en xy
        nx, ny = -ty, tx
        pts = shape(w, d)
        rings.append([(x + b_ * nx, y + b_ * ny, a_) for (a_, b_) in pts])
    # orientar las caras hacia fuera: los anillos van como los de un loft en +x
    M.loft(rings, lambda i, j: m, m if caps else None, m if caps else None)

def rr_shape(r, seg=2):
    return lambda w, d: rrect(w, -d, d, min(r, w * .9, d * .9), min(r, w * .9, d * .9), 0, seg)

def build():
    M = Mesh()
    T, TM, K, KP, R_ = 'f_polimero', 'f_metal', 'f_negro', 'f_negro_pol', 'f_caucho'
    def lx(m, x0, x1, w, yb, yt, rb=.004, rt=.004, seg=2, tumble=0., caps=True):
        R = [[(x, y, z) for (z, y) in rrect(w, yb, yt, rb, rt, tumble, seg)] for x in (x0, x1)]
        M.loft(R, lambda i, j: m, m if caps else None, m if caps else None)
    def cylx(m, x0, x1, r0, r1=None, cy=0., cz=0., seg=20, caps=True):
        r1 = r0 if r1 is None else r1
        prof = [(0, x0), (r0, x0), (r1, x1), (0, x1)] if caps else [(r0, x0), (r1, x1)]
        rings = []
        for (r, t) in prof: rings.append([(t, cy + r * math.sin(2 * math.pi * k / seg), cz + r * math.cos(2 * math.pi * k / seg)) for k in range(seg)])
        M.loft(rings, lambda i, j: m)
    # ---- receptor superior (aluminio anodizado), con ventana de expulsión y palanca de carga lateral
    lx(TM, -.078, .198, .029, -.03, .045, .005, .006, 2, .002)
    M.box(K, .03, .008, .0295, .07, .024, .002)                         # ventana de expulsión
    M.box(TM, .03, .022, .031, .072, .004, .004)                        # tapa guardapolvo
    M.box(TM, .118, .012, -.031, .03, .018, .006); M.box(K, .135, .012, -.036, .014, .012, .01)   # palanca de carga lateral
    M.box(TM, -.03, .014, .03, .028, .016, .005)                        # asistente de cierre
    # ---- riel Picatinny (todo el largo), con sus dientes
    M.box(TM, .195, .05, 0, .55, .01, .022)
    for k in range(52):
        x = -.072 + k * .0105
        M.box(TM, x, .057, 0, .0052, .005, .021)
    # ---- receptor inferior: cajón del cargador, guardamonte, selector y retén
    lx(TM, -.06, .13, .027, -.072, -.029, .006, .003, 2)
    lx(TM, .025, .118, .03, -.095, -.06, .005, .003, 2)                 # brocal del cargador
    M.box(TM, .14, -.05, 0, .025, .03, .05)
    M.box(K, -.045, -.04, .029, .012, .012, .004); M.box(K, -.045, -.04, -.029, .012, .012, .004)  # selector (ambidiestro)
    M.box(K, .02, -.06, .029, .01, .016, .004)                          # retén del cargador
    tube(M, TM, [(-.035, -.083, .009, .004), (-.005, -.093, .009, .004), (.022, -.088, .009, .004), (.03, -.075, .009, .004)], rr_shape(.003))  # guardamonte
    tube(M, K, [(-.006, -.068, .004, .003), (-.004, -.078, .0035, .003), (-.0075, -.088, .003, .0025)], rr_shape(.002))  # cola del disparador
    # ---- empuñadura de pistola (polímero, con estrías)
    grip = [(-.03, -.07, .016, .024), (-.04, -.1, .017, .026), (-.05, -.13, .017, .025), (-.058, -.158, .016, .022), (-.062, -.17, .014, .02)]
    tube(M, T, grip, rr_shape(.009, 3))
    for k in range(6):
        t = .15 + k * .13; x = lerp(-.03, -.062, t) + .023; y = lerp(-.075, -.168, t)
        M.box(KP, x, y, 0, .006, .006, .03)
    # ---- cargador curvo (polímero) con ventana y base
    mag = []
    for k in range(8):
        t = k / 7; a = .26 * t
        mag.append((.072 + .055 * math.sin(a) * 1.1 + .0, -.09 - .105 * t, .0145, .034))
    tube(M, KP, mag, rr_shape(.006, 2))
    M.box(K, mag[-1][0] + .006, mag[-1][1] - .008, 0, .078, .012, .034)
    for k in range(3): M.box('f_polimero', mag[3][0] + .0, -.12 - k * .022, .0155, .04, .004, .002)
    # ---- tubo de la culata y culata plegable ajustable
    cylx(K, -.15, -.078, .015, seg=18)
    stock_top = lambda x: .042 if x < -.17 else lerp(.042, .02, smooth(-.17, -.1, x))
    path = []
    xs = [-.247, -.24, -.225, -.2, -.175, -.15, -.125, -.1, -.085]
    for x in xs:
        yb = lerp(-.105, -.025, smooth(-.24, -.095, x)); yt = stock_top(x)
        path.append((x, (yb + yt) / 2, .02, (yt - yb) / 2))
    rings = [[(x, cy + y, z) for (z, y) in rrect(w, -d, d, .008, .01, .003, 3)] for (x, cy, w, d) in path]
    M.loft(rings, lambda i, j: T, T, T)
    M.box(KP, -.17, -.045, .0205, .09, .04, .002); M.box(KP, -.17, -.045, -.0205, .09, .04, .002)   # vaciado lateral
    lx(R_, -.252, -.244, .021, -.108, .044, .01, .01, 3)                                       # cantonera de goma
    M.box(K, -.08, .0, .0, .012, .05, .036)                                                     # bisagra de la culata
    M.box(K, -.215, -.02, .022, .012, .012, .006)                                               # anilla para correa
    # ---- guardamanos M-LOK flotante (aluminio) con ranuras
    lx(TM, .198, .472, .031, -.036, .046, .012, .008, 3, .002)
    for k in range(6):
        x = .225 + k * .042
        for sd in (-1, 1): M.box(K, x, .004, sd * .0305, .03, .009, .003)
        M.box(K, x, -.0355, 0, .03, .003, .009)
    M.box(K, .46, .005, 0, .012, .07, .062)                                                    # tapa delantera
    # ---- cañón, bloque de gases y supresor
    cylx(K, .472, .53, .0125, seg=16)
    cylx(K, .478, .495, .017, seg=16)
    cylx(K, .515, .668, .0215, seg=24)
    for k in range(7): cylx(TM if k % 3 == 0 else K, .53 + k * .019, .534 + k * .019, .0222, seg=24, caps=False)
    cylx(TM, .662, .668, .0222, .02, seg=24)
    # ---- miras de respaldo plegadas
    M.box(K, -.055, .066, 0, .03, .012, .02); M.box(K, .445, .066, 0, .028, .012, .02)
    # ---- mira holográfica compacta (cuerpo negro anodizado, capucha, dos ventanas)
    H = 'f_mira'
    M.box(H, .05, .0615, 0, .07, .0075, .03)                                                  # montura
    M.box(H, .045, .062, .019, .02, .006, .008); M.box(K, .045, .062, .025, .03, .004, .004)  # palanca de anclaje
    M.box(H, .05, .0685, 0, .08, .007, .056)                                                  # base del cuerpo
    for sd in (-1, 1): M.box(H, .05, .085, sd * .026, .08, .028, .004)                       # costados de la capucha
    M.box(H, .05, .1, 0, .08, .006, .056)                                                     # techo
    for xw in (.012, .087):                                                                   # marcos de las ventanas
        M.box(H, xw, .1, 0, .006, .005, .058); M.box(H, xw, .07, 0, .006, .005, .058)
        for sd in (-1, 1): M.box(H, xw, .085, sd * .0265, .006, .032, .005)
    M.box(H, .006, .07, -.012, .006, .006, .012); M.box('f_boton', .004, .0705, -.012, .003, .004, .008)   # botones de brillo
    M.box(H, .006, .07, .012, .006, .006, .012); M.box('f_boton', .004, .0705, .012, .003, .004, .008)
    for k in range(8):                                                                         # tapa de la pila (cilindro lateral)
        a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
        p = lambda a, z: (.07 + .007 * math.cos(a), .067 + .007 * math.sin(a), z)
        M.quad(H, p(a0, .031), p(a1, .031), p(a1, .036), p(a0, .036))
    M.poly(H, [(.07 + .007 * math.cos(2 * math.pi * k / 8), .067 + .007 * math.sin(2 * math.pi * k / 8), .036) for k in range(8)])
    # vidrios (el delantero lleva el retículo)
    for xw, nm in ((.0885, 'f_vidrio'), (.0105, 'f_vidrio')):
        M.quad(nm, (xw, .0725, -.0235), (xw, .0725, .0235), (xw, .0975, .0235), (xw, .0975, -.0235))
        M.quad(nm, (xw, .0725, -.0235), (xw, .0975, -.0235), (xw, .0975, .0235), (xw, .0725, .0235))
    M.quad('f_reticulo', (.084, .0725, -.0235), (.084, .0725, .0235), (.084, .0975, .0235), (.084, .0975, -.0235))
    M.quad('f_reticulo', (.084, .0725, -.0235), (.084, .0975, -.0235), (.084, .0975, .0235), (.084, .0725, .0235))
    return M

MATS = {'f_polimero': ('#7a6448', .72, 0.), 'f_metal': ('#6e5c44', .42, .55), 'f_negro': ('#1a1a1b', .38, .75), 'f_negro_pol': ('#151515', .75, 0.),
        'f_caucho': ('#101010', .9, 0.), 'f_mira': ('#161718', .45, .6), 'f_boton': ('#2a2a2a', .6, 0.), 'f_vidrio': ('#a0c8c0', .05, 0.), 'f_reticulo': ('#ff2020', .5, 0.)}

def run():
    import bmesh
    c = bpy.data.collections.get('Fusil')
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        c = bpy.data.collections.new('Fusil'); bpy.context.scene.collection.children.link(c)
    for me in [m for m in bpy.data.meshes if m.name.startswith('fusil__')]: bpy.data.meshes.remove(me)
    M = build(); nt = 0
    for m, (V, F) in M.M.items():
        mat = bpy.data.materials.get(m) or bpy.data.materials.new(m); mat.use_nodes = True
        b = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); col, rough, metal = MATS[m]; h = col.lstrip('#')
        b.inputs['Base Color'].default_value = (*[(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)], 1)
        b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
        me = bpy.data.meshes.new('fusil__' + m); me.from_pydata([(v[0], -v[2], v[1]) for v in V], [], F); me.validate(); me.materials.append(mat)
        if m not in ('f_vidrio', 'f_reticulo'):
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.00005); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        try: me.set_sharp_from_angle(angle=math.radians(40))
        except Exception: pass
        o = bpy.data.objects.new(me.name, me); c.objects.link(o); nt += sum(len(p.vertices) - 2 for p in me.polygons)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in c.objects: o.select_set(True)
    bpy.context.view_layer.objects.active = c.objects[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'fusil.glb'), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
                              export_materials='EXPORT', export_animations=False)
    for o in c.objects: o.hide_set(True)
    return dict(tris=nt, bytes=os.path.getsize(os.path.join(OUT, 'fusil.glb')))

STATS = run()
print(STATS)
