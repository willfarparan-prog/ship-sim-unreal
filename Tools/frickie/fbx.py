"""A small reader for binary FBX 7.x: just what the yacht needs (meshes,
their transforms, materials, UVs). Run with python3 -I."""
import struct, sys, zlib
import site; sys.path.append(site.getusersitepackages())
import numpy as np


class Node:
    __slots__ = ('name', 'props', 'kids')

    def __init__(self, name, props, kids):
        self.name, self.props, self.kids = name, props, kids

    def all(self, name):
        return [k for k in self.kids if k.name == name]

    def first(self, name):
        for k in self.kids:
            if k.name == name:
                return k
        return None


def _prop(b, o):
    t = chr(b[o]); o += 1
    if t in 'YCIFDL':
        fmt = {'Y': '<h', 'C': '<B', 'I': '<i', 'F': '<f', 'D': '<d', 'L': '<q'}[t]
        return struct.unpack_from(fmt, b, o)[0], o + struct.calcsize(fmt)
    if t in 'fdlib':
        n, enc, clen = struct.unpack_from('<III', b, o); o += 12
        raw = b[o:o + clen]; o += clen
        if enc:
            raw = zlib.decompress(raw)
        dt = {'f': '<f4', 'd': '<f8', 'l': '<i8', 'i': '<i4', 'b': '<i1'}[t]
        return np.frombuffer(raw, dtype=dt, count=n), o
    if t in 'SR':
        n = struct.unpack_from('<I', b, o)[0]; o += 4
        raw = b[o:o + n]
        return (raw.decode('utf-8', 'replace') if t == 'S' else raw), o + n
    raise ValueError('property type ' + t)


def load(path):
    b = open(path, 'rb').read()
    assert b[:18] == b'Kaydara FBX Binary'
    ver = struct.unpack_from('<I', b, 23)[0]
    wide = ver >= 7500
    head = '<QQQB' if wide else '<IIIB'
    hl = struct.calcsize(head)

    def node(o):
        end, nprops, _, nlen = struct.unpack_from(head, b, o)
        if end == 0:
            return None, o + hl
        o += hl
        name = b[o:o + nlen].decode('ascii'); o += nlen
        props = []
        for _ in range(nprops):
            v, o = _prop(b, o)
            props.append(v)
        kids = []
        while o < end:
            k, o = node(o)
            if k is None:
                break
            kids.append(k)
        return Node(name, props, kids), end

    o, top = 27, []
    while o < len(b) - hl:
        k, o = node(o)
        if k is None:
            break
        top.append(k)
    return ver, Node('', [], top)


def p70(node):
    out = {}
    p = node.first('Properties70') if node else None
    if p:
        for k in p.all('P'):
            out[k.props[0]] = k.props[4:]
    return out


def euler(rx, ry, rz):
    a, b, c = np.radians([rx, ry, rz])
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def T(v):
    m = np.eye(4); m[:3, 3] = v; return m


def R(v):
    m = np.eye(4); m[:3, :3] = euler(*v); return m


def S(v):
    m = np.eye(4); m[:3, :3] = np.diag(v); return m


def scene(path):
    """Returns (settings, meshes). Each mesh: name, V (world), faces (lists of
    corner indices), uv (per corner), nrm (per corner), mat (per face), mats."""
    ver, root = load(path)
    settings = p70(root.first('GlobalSettings'))
    objs = {}
    for o in root.first('Objects').kids:
        objs[o.props[0]] = o
    parents, children = {}, {}
    for c in root.first('Connections').all('C'):
        kind, src, dst = c.props[0], c.props[1], c.props[2]
        parents.setdefault(src, []).append((dst, kind, c.props[3] if len(c.props) > 3 else None))
        children.setdefault(dst, []).append((src, kind, c.props[3] if len(c.props) > 3 else None))

    def name(o):
        return o.props[1].split('\x00')[0]

    def local(m):
        p = p70(m)
        g = lambda k, d: np.array(p.get(k, d), float)
        t = g('Lcl Translation', [0, 0, 0]); r = g('Lcl Rotation', [0, 0, 0]); s = g('Lcl Scaling', [1, 1, 1])
        pre = g('PreRotation', [0, 0, 0]); post = g('PostRotation', [0, 0, 0])
        roff = g('RotationOffset', [0, 0, 0]); rp = g('RotationPivot', [0, 0, 0])
        soff = g('ScalingOffset', [0, 0, 0]); sp = g('ScalingPivot', [0, 0, 0])
        return (T(t) @ T(roff) @ T(rp) @ R(pre) @ R(r) @ np.linalg.inv(R(post)) @ T(-rp)
                @ T(soff) @ T(sp) @ S(s) @ T(-sp))

    def geometric(m):
        p = p70(m)
        g = lambda k, d: np.array(p.get(k, d), float)
        return (T(g('GeometricTranslation', [0, 0, 0])) @ R(g('GeometricRotation', [0, 0, 0]))
                @ S(g('GeometricScaling', [1, 1, 1])))

    def world(mid):
        m = objs[mid]
        w = local(m)
        for dst, _, _ in parents.get(mid, []):
            if dst in objs and objs[dst].name == 'Model':
                return world(dst) @ w
        return w

    def texfile(matid):
        out = {}
        for src, kind, prop in children.get(matid, []):
            o = objs.get(src)
            if o is not None and o.name == 'Texture':
                f = o.first('RelativeFilename') or o.first('FileName')
                out[prop or 'DiffuseColor'] = f.props[0].replace('\\', '/').split('/')[-1] if f else name(o)
        return out

    meshes = []
    for oid, o in objs.items():
        if o.name != 'Geometry' or o.first('Vertices') is None:
            continue
        mid = next(d for d, _, _ in parents[oid] if d in objs and objs[d].name == 'Model')
        W = world(mid) @ geometric(objs[mid])
        V = o.first('Vertices').props[0].reshape(-1, 3)
        V = V @ W[:3, :3].T + W[:3, 3]
        idx = o.first('PolygonVertexIndex').props[0]
        faces, cur, corners, ci = [], [], [], 0
        for i in idx:
            end = i < 0
            cur.append(int(~i if end else i)); corners.append(ci); ci += 1
            if end:
                faces.append((cur, corners)); cur, corners = [], []
        ncorn = ci
        cvert = np.where(idx < 0, ~idx, idx)

        def layer(lname, dname, iname, width):
            L = o.first(lname)
            if L is None:
                return None
            data = L.first(dname).props[0].reshape(-1, width)
            mapping = L.first('MappingInformationType').props[0]
            ref = L.first('ReferenceInformationType').props[0]
            if mapping == 'ByPolygonVertex':
                key = np.arange(ncorn)
            elif mapping in ('ByVertice', 'ByVertex'):
                key = cvert
            else:
                raise ValueError(mapping)
            if ref == 'IndexToDirect':
                key = L.first(iname).props[0][key]
            return data[key]

        uv = layer('LayerElementUV', 'UV', 'UVIndex', 2)
        nrm = layer('LayerElementNormal', 'Normals', 'NormalsIndex', 3)
        if nrm is not None:
            N = np.linalg.inv(W[:3, :3]).T
            nrm = nrm @ N.T
            nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        LM = o.first('LayerElementMaterial')
        if LM is not None:
            mm = LM.first('Materials').props[0]
            if LM.first('MappingInformationType').props[0] == 'AllSame':
                fmat = np.full(len(faces), mm[0])
            else:
                fmat = np.array(mm)
        else:
            fmat = np.zeros(len(faces), int)
        mats = []
        for src, _, _ in children.get(mid, []):
            m = objs.get(src)
            if m is not None and m.name == 'Material':
                p = p70(m)
                mats.append(dict(name=name(m), tex=texfile(src),
                                 diffuse=p.get('DiffuseColor') or p.get('Diffuse'),
                                 opacity=p.get('Opacity'), trans=p.get('TransparencyFactor')))
        meshes.append(dict(name=name(objs[mid]), V=V, faces=faces, uv=uv, nrm=nrm, mat=fmat,
                           mats=mats, det=float(np.linalg.det(W[:3, :3]))))
    return ver, settings, meshes
