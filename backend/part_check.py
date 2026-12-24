"""
What a 3D model is, worked out from its triangles: size, volume, weight if solid, and whether it is closed.

A model a slicer can print is a closed shell: every edge is shared by exactly two triangles, and the
triangles agree on which way is outside. This reads the triangles once, welds corners that sit within a
micron of each other (an STL repeats every corner for each triangle that uses it), and counts the edges.

Nothing here is estimated: the volume is the exact sum over the triangles, and the weight is that volume
times the material's density when the model is solid all the way through. A real print uses less (walls and
sparse infill), so the figure is named as a ceiling. The slicer's own figure is the one to quote for a print.
"""

import math

import gcode_tools

# triangles; above this only size, volume and weight are worked out (a pass of seconds)
MAX_FULL_CHECK = 450_000
WELD = 1000.0                   # corners within a thousandth of a millimetre are one corner
DEFAULT_MATERIAL = "PLA"


def density_of(material):
    """(name, grams per cm3) for a material word such as PLA or PETG-CF; an unknown word falls back to PLA."""
    word = str(material or DEFAULT_MATERIAL).upper().replace(" ", "-").split("-")[0]
    if word in gcode_tools.DENSITY:
        return word, gcode_tools.DENSITY[word]
    return DEFAULT_MATERIAL, gcode_tools.DENSITY[DEFAULT_MATERIAL]


def density_table():
    """Material word to grams per cm3, for a screen that lets the owner pick one."""
    return {name: gcode_tools.DENSITY[name] for name in sorted(gcode_tools.DENSITY)}


def _weld(p):
    return (round(p[0] * WELD), round(p[1] * WELD), round(p[2] * WELD))


def check(triangles, material=DEFAULT_MATERIAL):
    """The facts about a model. `triangles` is a list of three-corner tuples of (x, y, z) in millimetres."""
    count = len(triangles)
    name, density = density_of(material)
    out = {"triangles": count, "material": name, "density": density}
    if not count:
        out.update({"checked": False, "why": "The model holds no triangles"})
        return out
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    volume6 = 0.0
    area2 = 0.0
    for a, b, c in triangles:
        for p in (a, b, c):
            for i in range(3):
                if p[i] < lo[i]:
                    lo[i] = p[i]
                if p[i] > hi[i]:
                    hi[i] = p[i]
        # six times the volume of the tetrahedron between the triangle and the origin, signed by which way it faces
        volume6 += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                    + a[2] * (b[0] * c[1] - b[1] * c[0]))
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        area2 += math.sqrt(nx * nx + ny * ny + nz * nz)
    volume_mm3 = volume6 / 6.0
    out.update({
        "size_mm": [round(hi[i] - lo[i], 2) for i in range(3)],
        "volume_cm3": round(abs(volume_mm3) / 1000.0, 3),
        "area_cm2": round(area2 / 2.0 / 100.0, 2),
    })
    out["weight_g"] = round(out["volume_cm3"] * density, 1)
    if count > MAX_FULL_CHECK:
        out.update({
            "checked": False,
            "why": f"{count:,} triangles is more than the {MAX_FULL_CHECK:,} this check reads, so "
                   "the edges were not counted"
        })
        return out
    out.update(_edges(triangles, volume_mm3))
    out["checked"] = True
    return out


def _edges(triangles, volume_mm3):
    ids = {}
    parent = []

    def corner(p):
        key = _weld(p)
        n = ids.get(key)
        if n is None:
            n = ids[key] = len(parent)
            parent.append(n)
        return n

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    directed = {}
    degenerate = 0
    for a, b, c in triangles:
        i, j, k = corner(a), corner(b), corner(c)
        if i == j or j == k or i == k:
            # two corners welded into one: a sliver with no area, no edges to count
            degenerate += 1
            continue
        for u, v in ((i, j), (j, k), (k, i)):
            directed[(u, v)] = directed.get((u, v), 0) + 1
        for u, v in ((i, j), (j, k)):
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[rv] = ru
    open_edges = non_manifold = wrong_way = 0
    seen = set()
    for (u, v), n in directed.items():
        key = (u, v) if u < v else (v, u)
        if key in seen:
            continue
        seen.add(key)
        back = directed.get((v, u), 0)
        total = n + back
        if total == 1:
            open_edges += 1
        elif total > 2:
            non_manifold += 1
        elif n == 2 or back == 2:
            # two triangles share the edge but run it the same way: one of them faces in
            wrong_way += 1
    # corners that only slivers touch are no piece
    touched = {corner_id for edge in directed for corner_id in edge}
    pieces = len({find(n) for n in touched})
    closed = open_edges == 0 and non_manifold == 0
    inside_out = closed and wrong_way == 0 and volume_mm3 < 0
    out = {
        "watertight": closed,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold,
        "wrong_way_edges": wrong_way,
        "inside_out": inside_out,
        "pieces": pieces,
        "degenerate_triangles": degenerate,
    }
    out["verdict"] = verdict(out)
    return out


def verdict(facts):
    """One plain sentence for a checked model, in the order that matters to a print."""
    if not facts.get("checked", True):
        return facts.get("why") or "Not checked"
    if facts.get("open_edges") or facts.get("non_manifold_edges"):
        bits = []
        if facts.get("open_edges"):
            bits.append(
                f"{facts['open_edges']:,} open edge{'s' if facts['open_edges'] != 1 else ''} (a gap "
                "in the surface)")
        if facts.get("non_manifold_edges"):
            bits.append(
                f"{facts['non_manifold_edges']:,} "
                f"edge{'s' if facts['non_manifold_edges'] != 1 else ''} shared by more than two "
                "faces"
            )
        return "Not closed: " + " and ".join(bits) + ". The slicer may repair it or leave a hole."
    if facts.get("wrong_way_edges"):
        return (
            f"Closed, but {facts['wrong_way_edges']:,} "
            f"edge{'s' if facts['wrong_way_edges'] != 1 else ''} join faces that point opposite "
            "ways. Slicers usually fix this on their own.")
    if facts.get("inside_out"):
        return "Closed, but turned inside out. Slicers usually fix this on their own."
    if facts.get("pieces", 1) > 1:
        return f"Closed, in {facts['pieces']} separate pieces."
    return "Closed and solid: ready to slice."
