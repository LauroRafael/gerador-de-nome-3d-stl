"""Motor de geração do chaveiro/tag de nome (geometria + STL). Sem dependência de GUI."""
from dataclasses import dataclass
import math
import numpy as np
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
from shapely.geometry import Polygon, Point, LineString, MultiPolygon
from shapely.ops import unary_union, nearest_points
from shapely import affinity
import trimesh


@dataclass
class Params:
    text: str = "Camila"
    font_path: str = ""
    font_size: float = 20.0      # mm (tamanho da fonte)
    margin: float = 2.0          # mm de fundo ao redor das letras
    smooth: float = 1.5          # mm, fecha vãos entre letras (fundo contínuo)
    fill_inner: bool = True      # preenche buracos internos (ex.: miolo do "a")
    base_h: float = 2.0          # mm altura do fundo
    text_h: float = 1.5          # mm altura do nome em alto relevo
    # chanfro/borda do nome em relevo (topo das letras)
    text_bevel_on: bool = False
    text_bevel: float = 0.5      # mm, quanto o topo "encolhe" / raio do arredondado
    text_bevel_type: str = "redondo"  # "reto" (chanfro 45°) ou "redondo" (filete)
    # chanfro/borda do fundo (topo da base; a base continua plana embaixo)
    base_bevel_on: bool = False
    base_bevel: float = 0.6
    base_bevel_type: str = "redondo"  # "reto" ou "redondo"
    hole_on: bool = True
    hole_d: float = 4.0          # mm diâmetro do furo
    hole_wall: float = 2.0       # mm de parede em volta do furo
    hole_x: float = -2.0         # mm, relativo ao centro do texto
    hole_y: float = 0.0
    line_gap: float = 1.1        # espaçamento entre linhas (multi-linha)
    text_expand: float = 0.2     # mm, engrossa os traços (0 = original)


def _ring_orientation(coords):
    x, y = np.asarray(coords).T
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def text_polygon(p: Params):
    """Converte texto em polígono shapely (regra de enrolamento não-zero)."""
    fp = FontProperties(fname=p.font_path) if p.font_path else FontProperties()
    lines = [l for l in p.text.split("\n")] or [""]
    geoms = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        tp = TextPath((0, 0), line, size=p.font_size, prop=fp)
        rings = [r for r in tp.to_polygons(closed_only=True) if len(r) >= 3]
        if not rings:
            continue
        signed = [(_ring_orientation(r), r) for r in rings]
        # orientação do contorno externo = sinal do maior contorno
        big = max(signed, key=lambda s: abs(s[0]))
        outer_sign = np.sign(big[0])
        outers, holes = [], []
        for a, r in signed:
            poly = Polygon(r)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty:
                continue
            (outers if np.sign(a) == outer_sign else holes).append(poly)
        g = unary_union(outers)
        if holes:
            g = g.difference(unary_union(holes))
        # centraliza a linha horizontalmente
        minx, miny, maxx, maxy = g.bounds
        g = affinity.translate(g, -(minx + maxx) / 2, -i * p.font_size * p.line_gap)
        geoms.append(g)
    if not geoms:
        return Polygon()
    full = unary_union(geoms)
    minx, miny, maxx, maxy = full.bounds
    return affinity.translate(full, 0, -(miny + maxy) / 2)  # centro em (0,0)


def _fill_holes(g):
    if isinstance(g, Polygon):
        return Polygon(g.exterior)
    return unary_union([Polygon(x.exterior) for x in g.geoms])


def build(p: Params):
    """Retorna (text_poly, base_poly) já com o furo subtraído do fundo."""
    t = text_polygon(p)
    if t.is_empty:
        return t, Polygon()
    expand = getattr(p, "text_expand", 0.0) or 0.0
    if expand > 1e-9:
        # "negrito" geométrico: dilata os traços p/ o topo caber no bico.
        # Miolos muito pequenos podem fechar — aceitável (letra fica sólida).
        t = t.buffer(expand, join_style=1, resolution=16)
        if t.is_empty:
            t = text_polygon(p)
    base = t.buffer(p.margin, join_style=1, resolution=24)
    if p.smooth > 0:  # fechamento morfológico: cobre vãos entre letras
        base = base.buffer(p.smooth, join_style=1).buffer(-p.smooth, join_style=1)
    hole = None
    if p.hole_on:
        c = Point(p.hole_x, p.hole_y)
        ring = c.buffer(p.hole_d / 2 + p.hole_wall, resolution=48)
        hole = c.buffer(p.hole_d / 2, resolution=48)
        base = unary_union([base, ring])
        # se o furo ficou ilhado (longe do texto), cria uma ponte
        if isinstance(base, MultiPolygon):
            parts = list(base.geoms)
            main = max(parts, key=lambda g: g.area)
            others = [g for g in parts if g is not main]
            bridges = []
            for o in others:
                a, b = nearest_points(o, main)
                bridges.append(LineString([a, b]).buffer(max(p.hole_wall, 1.5)))
            base = unary_union(parts + bridges)
    if p.fill_inner:
        base = _fill_holes(base)
    if hole is not None:
        base = base.difference(hole)
    return t, base


def _extrude(geom, h, z0=0.0):
    polys = [geom] if isinstance(geom, Polygon) else list(geom.geoms)
    meshes = []
    for poly in polys:
        if poly.is_empty or poly.area < 1e-6:
            continue
        m = trimesh.creation.extrude_polygon(poly, h)
        m.apply_translation([0, 0, z0])
        meshes.append(m)
    return trimesh.util.concatenate(meshes) if meshes else None


def _union(parts):
    """Une sólidos em um único manifold (remove faces internas coplanares).

    Sem isso, o STL combinado era só um `concatenate` de base + texto
    se tocando no plano z=base_h — o trimesh diz "watertight", mas o
    fatiador (Cura) vê cascas separadas se tocando e reclama de
    "modelo não fechado" / some com as camadas de topo.
    """
    parts = [m for m in parts if m is not None]
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    try:
        u = trimesh.boolean.union(parts, engine="manifold")
        if isinstance(u, (list, tuple)):
            u = trimesh.util.concatenate(list(u))
        return u
    except Exception:
        # sem manifold3d: concatena (melhor que nada; o overlap de
        # make_meshes já faz o Cura unir os volumes na fatiação).
        return trimesh.util.concatenate(parts)


def _extrude_beveled(geom, h, z0=0.0, bevel=0.0, btype="redondo", n_slices=None, curve_res=24):
    """Extruda com chanfro suavizado no topo.

    - "reto": chanfro de 45° (o topo encolhe `bevel` mm na horizontal
      ao longo de `bevel` mm na vertical).
    - "redondo": filete de raio `bevel` (quarto de círculo).

    Implementado em fatias finas empilhadas: cada fatia é a seção já
    encolhida via buffer(-inset). Com 12 fatias no arredondado, cada
    degrau tem ~bevel/12 mm (ex.: 0,04 mm p/ bevel 0,5) — abaixo da
    altura de camada da impressora, ou seja, liso na prática — e as
    curvas usam resolução alta (24 segmentos/quadrante).
    A base da peça continua plana (boa aderência à mesa).

    `n_slices`/`curve_res` permitem versão leve para preview 3D
    (ex.: n=3~4, res=8) sem mudar a exportação final.
    """
    if geom is None or geom.is_empty or h <= 0:
        return None
    if not bevel or bevel <= 0.01:
        return _extrude(geom, h, z0)
    bevel = max(0.0, min(float(bevel), float(h) * 0.95))
    if bevel <= 0.01:
        return _extrude(geom, h, z0)
    straight_h = h - bevel
    parts = []
    if straight_h > 1e-6:
        m0 = _extrude(geom, straight_h, z0)
        if m0 is not None:
            parts.append(m0)
    else:
        straight_h = 0.0
    if n_slices is None:
        n = 12 if btype == "redondo" else 8
    else:
        n = max(1, int(n_slices))
    RES = int(curve_res)  # segmentos por quadrante nas curvas do chanfro
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        if btype == "redondo":
            th0, th1 = t0 * math.pi / 2, t1 * math.pi / 2
            inset0 = bevel * (1 - math.cos(th0))
            inset1 = bevel * (1 - math.cos(th1))
            z_base = z0 + straight_h + bevel * math.sin(th0)
            z_top = z0 + straight_h + bevel * math.sin(th1)
        else:  # reto: 45 graus
            inset0, inset1 = bevel * t0, bevel * t1
            z_base = z0 + straight_h + bevel * t0
            z_top = z0 + straight_h + bevel * t1
        dz = z_top - z_base
        if dz <= 1e-9:
            continue
        try:
            g = geom.buffer(-inset0, join_style=1, resolution=RES) if inset0 > 1e-9 else geom
        except Exception:
            g = geom
        if g.is_empty:
            break  # detalhe fino demais: sumiu antes do topo
        m = _extrude(g, dz, z_base)
        if m is not None:
            parts.append(m)
    if not parts:
        return None
    return _union(parts)


def make_meshes(p: Params):
    t, base = build(p)
    # Overlap proposital (0,1 mm): o texto penetra na base em vez de só
    # "encostar" no plano z=base_h. Isso elimina o contato coplanar que
    # confunde o fatiador — mesmo no fallback sem boolean, o Cura une
    # volumes que se interpenetram muito melhor. O topo final não muda.
    _OVERLAP = 0.1
    base_m = _extrude_beveled(base, p.base_h, 0.0,
                              p.base_bevel if getattr(p, "base_bevel_on", False) else 0.0,
                              getattr(p, "base_bevel_type", "redondo"))
    text_m = _extrude_beveled(t, p.text_h + _OVERLAP, p.base_h - _OVERLAP,
                              p.text_bevel if getattr(p, "text_bevel_on", False) else 0.0,
                              getattr(p, "text_bevel_type", "redondo"))
    return base_m, text_m


def make_preview_meshes(p: Params, max_faces: int = 120000):
    """Versão leve de make_meshes() para o preview 3D reativo.

    - Menos fatias no chanfro (3/2 em vez de 12/8) e menor resolução
      de curva (10 em vez de 24).
    - Se ainda ficar pesado, faz subamostragem de faces (stride)
      para caber em `max_faces` sem nova dependência.

    Retorna (base_m, text_m) com a mesma pose/escala do STL final.
    """
    t, base = build(p)
    if t.is_empty or (hasattr(base, "is_empty") and base.is_empty):
        return None, None
    _OVERLAP = 0.1
    base_m = _extrude_beveled(
        base, p.base_h, 0.0,
        p.base_bevel if getattr(p, "base_bevel_on", False) else 0.0,
        getattr(p, "base_bevel_type", "redondo"),
        n_slices=3, curve_res=10)
    text_m = _extrude_beveled(
        t, p.text_h + _OVERLAP, p.base_h - _OVERLAP,
        p.text_bevel if getattr(p, "text_bevel_on", False) else 0.0,
        getattr(p, "text_bevel_type", "redondo"),
        n_slices=3, curve_res=10)
    return _lighten(base_m, max_faces), _lighten(text_m, max_faces)


def _lighten(mesh, max_faces: int):
    """Reduz faces por subamostragem (stride) se passar de max_faces."""
    if mesh is None:
        return None
    try:
        n = len(mesh.faces)
    except Exception:
        return mesh
    if n <= max_faces or n <= 0:
        return mesh
    try:
        import numpy as _np
        step = max(2, -(-n // max_faces))  # teto(n/max): garante <= max_faces
        faces = _np.ascontiguousarray(mesh.faces[::step])
        verts = mesh.vertices
        m = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
        m.remove_unreferenced_vertices()
        return m
    except Exception:
        return mesh


def mesh_tris(mesh):
    """Devolve (N,3,3) float com os triângulos do mesh, ou None."""
    if mesh is None:
        return None
    try:
        import numpy as _np
        v = _np.asarray(mesh.vertices, dtype=float)
        f = _np.asarray(mesh.faces, dtype=int)
        if len(f) == 0:
            return None
        return v[f]
    except Exception:
        return None


def export_all(p: Params, path_stl: str):
    """Salva: <nome>.stl (junto), <nome>_fundo.stl e <nome>_texto.stl (para 2 cores)."""
    base_m, text_m = make_meshes(p)
    if base_m is None or text_m is None:
        raise ValueError("Nada para gerar: digite um texto e escolha uma fonte válida.")
    stem = path_stl[:-4] if path_stl.lower().endswith(".stl") else path_stl
    both = _union([base_m, text_m])
    both.export(stem + ".stl")
    base_m.export(stem + "_fundo.stl")
    text_m.export(stem + "_texto.stl")
    return [stem + ".stl", stem + "_fundo.stl", stem + "_texto.stl"]
