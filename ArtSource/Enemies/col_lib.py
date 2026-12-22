# Общие примитивы для Сборщика (исполняется через exec из build_collector.py).
# Blender: Z вверх, персонаж смотрит в -Y, его левая сторона = +X.
import bpy, bmesh, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

from mathutils import noise

MAT_NAMES = ["COL_Skin", "COL_Metal", "COL_Dark", "COL_Bone", "COL_Wound", "COL_Hide"]
MI = {"Skin": 0, "Metal": 1, "Dark": 2, "Bone": 3, "Wound": 4, "Hide": 5}


def make_mat(name, color, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*color, 1)
    return m


def build_mats():
    return [
        make_mat("COL_Skin", (0.215, 0.16, 0.145), 0.0, 0.6),    # бледная грязно-серо-розовая кожа
        make_mat("COL_Metal", (0.15, 0.143, 0.13), 0.75, 0.62),  # грязный тёмный металл
        make_mat("COL_Dark", (0.022, 0.02, 0.019), 0.1, 0.55),   # резина, ремни, копыта, глаза
        make_mat("COL_Bone", (0.36, 0.30, 0.21), 0.0, 0.45),     # пожелтевшие клыки
        make_mat("COL_Wound", (0.085, 0.02, 0.018), 0.0, 0.35),  # запёкшаяся плоть у болтов
        make_mat("COL_Hide", (0.06, 0.05, 0.045), 0.0, 0.85),    # тёмная щетинистая шкура
    ]


# ---------------------------------------------------------------- bmesh-примитивы
def R(z, w, d, c=0.01, cx=0.0, cy=0.0):
    return (z, w, d, c, cx, cy)


def ring_pts(w, d, c, cx, cy):
    c = max(0.0015, min(c, w * 0.45, d * 0.45))
    pts = [(w / 2 - c, -d / 2), (w / 2, -d / 2 + c), (w / 2, d / 2 - c), (w / 2 - c, d / 2),
           (-w / 2 + c, d / 2), (-w / 2, d / 2 - c), (-w / 2, -d / 2 + c), (-w / 2 + c, -d / 2)]
    return [(x + cx, y + cy) for x, y in pts]


def loft(specs, cap0=True, cap1=True):
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, y in ring_pts(w, d, c, cx, cy)] for (z, w, d, c, cx, cy) in specs]
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if cap0:
        bm.faces.new(list(reversed(rings[0])))
    if cap1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def box(c, s, ch=0.004):
    cx, cy, cz = c
    sx, sy, sz = s
    return loft([R(cz - sz / 2, sx, sy, ch, cx, cy), R(cz + sz / 2, sx, sy, ch, cx, cy)])


def _align(d):
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()


def cyl_between(p1, p2, r, segs=10, r2=None):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=d.length,
                          matrix=Matrix.Translation((p1 + p2) / 2) @ _align(d))
    return bm


def box_between(p1, p2, sx, sy, ch=0.003):
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    bm = loft([R(0, sx, sy, ch), R(d.length, sx, sy, ch)])
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p1) @ _align(d), verts=bm.verts)
    return bm


def sphere(c, r, u=10, v=6, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r,
                              matrix=Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))
    return bm


def bolt(p, n, r=0.011, h=0.008, segs=6):
    """Шестигранная головка болта в точке p, ось — нормаль n."""
    n = Vector(n).normalized()
    return cyl_between(Vector(p) - n * h * 0.3, Vector(p) + n * h * 0.7, r, segs)


def tube(points, r, segs=8, samples=None, r_end=None):
    """Трубка по сплайну Catmull-Rom через точки. Возвращает (bm, список параметра s 0..1 по вершинам)."""
    P = [Vector(p) for p in points]
    n = samples or max(8, 6 * (len(P) - 1))
    pts = []
    for i in range(n + 1):
        t = i / n * (len(P) - 1)
        k = min(int(t), len(P) - 2)
        u = t - k
        p0, p1, p2, p3 = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        pts.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
    bm = bmesh.new()
    rings, svals = [], []
    prev_n = None
    for i, p in enumerate(pts):
        tdir = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        if prev_n is None:
            a = Vector((0, 0, 1)) if abs(tdir.z) < 0.9 else Vector((1, 0, 0))
            prev_n = tdir.cross(a).normalized()
        nn = (prev_n - tdir * prev_n.dot(tdir)).normalized()
        prev_n = nn
        bn = tdir.cross(nn)
        rr = r if r_end is None else r + (r_end - r) * i / n
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring.append(bm.verts.new(p + (nn * math.cos(a) + bn * math.sin(a)) * rr))
            svals.append(i / n)
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, svals


def bevel(bm, width, angle=35):
    if width <= 0:
        return
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > math.radians(angle)]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=width, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)


def xf(bm, M):
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    if M.to_3x3().determinant() < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------- деталь с весами
class Part:
    """Набор жёстких деталей. Вес каждой детали: имя кости, словарь {кость: вес} или функция(вершина)->словарь."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.dl = self.bm.verts.layers.deform.verify()
        self.groups = []

    def gi(self, b):
        if b not in self.groups:
            self.groups.append(b)
        return self.groups.index(b)

    def add(self, piece, mat, weight, bev=0.0, sharp=True, extra=None):
        bevel(piece, bev)
        for f in piece.faces:
            f.material_index = MI[mat]
            f.smooth = True
        for e in piece.edges:
            if sharp and e.is_manifold and e.calc_face_angle(0) > math.radians(32):
                e.smooth = False
        me = bpy.data.meshes.new("_tmp")
        piece.to_mesh(me)
        coords = [v.co.copy() for v in piece.verts]
        piece.free()
        n0 = len(self.bm.verts)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.bm.verts.ensure_lookup_table()
        for i, v in enumerate(self.bm.verts[n0:]):
            if isinstance(weight, str):
                w = {weight: 1.0}
            elif callable(weight):
                w = weight(coords[i], i)
            else:
                w = weight
            for b, x in w.items():
                if x > 1e-4:
                    v[self.dl][self.gi(b)] = x

    def build(self, mats):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        for g in self.groups:
            ob.vertex_groups.new(name=g)
        return ob


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def box_uv(ob, scale=1.0):
    """Простая кубическая развёртка (для будущих текстур грязи и чтобы Unity мог считать касательные)."""
    me = ob.data
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            uvl.data[li].uv = (u * scale, v * scale)
