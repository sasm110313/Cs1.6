"""Generate Valve 220 geometry and source models from design.json."""
import argparse
import json
import math
from pathlib import Path

from annex import furnish
from circulation import room_shell,connect
from materials import make_materials, write_wad

ROOT = Path(__file__).resolve().parent
DESIGN = json.loads((ROOT / "design.json").read_text())
TAU = math.tau


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    X, Y, Z = b
    return y * Z - z * Y, z * X - x * Z, x * Y - y * X


def normal(face):
    value = cross(subtract(face[1], face[0]), subtract(face[2], face[0]))
    length = math.sqrt(dot(value, value))
    return tuple(v / length for v in value)


def center(points):
    return tuple(sum(axis) / len(points) for axis in zip(*points))


def vector(point):
    return " ".join(f"{n:.5f}" for n in point)


def ring(x, y, radius, sides=8):
    return [(x + radius * math.cos(TAU * j / sides),
             y + radius * math.sin(TAU * j / sides)) for j in range(sides)]


class Exhibit:
    def __init__(self, images, connected=False):
        self.images = images
        self.connected = connected
        self.shell = []
        self.details = []
        self.entities = []
        self.preview = []
        self.light_sources = []
        self.spotlights = []
        self.models = []

    def brush(self, vertices, faces, material, *, group="detail", fit=False):
        middle = center(vertices)
        result = []
        for indices in faces:
            points = [vertices[i] for i in indices]
            n = normal(points)
            if dot(n, subtract(middle, points[0])) > 0:
                points.reverse()
                n = normal(points)
            selector = material
            if isinstance(material, dict):
                key = "top" if n[2] > .7 else "bottom" if n[2] < -.7 else "side"
                selector = material.get(key, material["side"])
            u = (1, 0, 0)
            v = (0, -1, 0) if abs(n[2]) > .7 else (0, 0, -1)
            if abs(n[2]) <= .7:
                length = math.hypot(n[0], n[1])
                u = (-n[1] / length, n[0] / length, 0)
            sx, sy = (.82, 1.24) if selector in ("carpet", "redcarpet") else (.75, .45) if selector in ("brick", "oldbrick") else (.42, .42)
            ox = oy = 0
            if fit:
                width, height = self.images[selector].size
                us, vs = [dot(p, u) for p in points], [dot(p, v) for p in points]
                sx, sy = (max(us) - min(us)) / width, (max(vs) - min(vs)) / height
                if sx < .001 or sy < .001:
                    sx = sy = .42
                else:
                    ox, oy = -min(us) / sx, -min(vs) / sy
            result.append((points, selector, u, v, ox, oy, sx, sy))
        if group != "trigger":
            self.preview.extend(result)
        if group == "shell":
            self.shell.append(result)
        elif group == "detail":
            self.details.append(result)
        return result

    def extrude(self, outline, start, end, material, *, transform=None, **options):
        transform = transform or (lambda u, v, h: (u, v, h))
        n = len(outline)
        vertices = [transform(x, y, z) for z in (start, end) for x, y in outline]
        faces = [list(range(n)), list(range(n, 2 * n))]
        faces.extend([i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n))
        return self.brush(vertices, faces, material, **options)

    def box(self, x, X, y, Y, z, Z, material, **options):
        return self.extrude([(x, y), (X, y), (X, Y), (x, Y)], z, Z, material, **options)

    def entity(self, classname, origin=None, brushes=(), **properties):
        keys = {"classname": classname, **properties}
        if origin is not None:
            keys["origin"] = vector(origin)
        self.entities.append((keys, brushes))

    def pointlight(self, position, color=(255, 242, 217), brightness=195, preview=1.0):
        self.entity("light", position, _light=" ".join(map(str, (*color, brightness))))
        self.light_sources.append((position, color, brightness * preview))

    def spotlight(self, position, target, color, brightness, cone, preview):
        name = f"exhibit_spot_{len(self.spotlights)}"
        self.entity("info_target", target, targetname=name)
        self.entity("light_spot", position, target=name, _cone=cone, _cone2=cone + 7,
                    _light=" ".join(map(str, (*color, brightness))))
        self.spotlights.append((position, target, color, preview, cone + 7))

    def room(self, x, X, y, Y, top, floor, wall, ceiling):
        if self.connected:
            room_shell(self,x,X,y,Y,top,floor,wall,ceiling)
            return
        for a, b, c, d in [(x - 24, x, y - 24, Y + 24), (X, X + 24, y - 24, Y + 24),
                           (x, X, y - 24, y), (x, X, Y, Y + 24)]:
            self.box(a, b, c, d, 0, top, wall, group="shell")
        self.box(x - 24, X + 24, y - 24, Y + 24, -24, 0, floor, group="shell")
        self.box(x - 24, X + 24, y - 24, Y + 24, top, top + 24, ceiling, group="shell")

    def arch(self, x, y, width, base, spring, tip, depth, material, orientation=0, fit=False):
        half = width / 2
        silhouette = [(-half, base), (half, base), (half, spring)]
        for t in (0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2):
            silhouette.append((half * (1 - t), spring + (tip - spring) * (1 - abs(1 - t) ** 1.6)))
        cosine, sine = [(1, 0), (0, 1), (-1, 0), (0, -1)][orientation]
        self.extrude(silhouette, -depth, 0, material, fit=fit,
                     transform=lambda u, v, d: (x + u * cosine - d * sine, y + u * sine + d * cosine, v))

    def window(self, x, y, base, orientation=0, scale=1, colored=True):
        rotation = [(1, 0), (0, 1), (-1, 0), (0, -1)][orientation]

        def layer(u, depth, width, lower, spring, tip, thickness, material):
            cosine, sine = rotation
            self.arch(x + scale * (u * cosine + depth * sine), y + scale * (u * sine - depth * cosine),
                      width * scale, base + lower * scale, base + spring * scale,
                      base + tip * scale, thickness * scale, material, orientation, fit=True)

        layer(0, 0, 88, 0, 77, 120, 3, "floral")
        layer(0, 4, 74, 4, 75, 111, 2, "stone")
        layer(0, 7, 64, 8, 72, 103, 2, "glasswhite" if colored else "opal")
        cosine, sine = rotation

        def astragal(a, b, material="white", width=1.6):
            def orient(u, v, d):
                return (x + scale * (u * cosine + d * sine),
                        y + scale * (u * sine - d * cosine), base + v * scale)
            self.strip(a, b, width, 9.3, 10.6, material, orient)

        for z in (29, 51, 72):
            astragal((-31, z), (31, z))
        astragal((0, 9), (0, 101))
        if colored:
            for u, material in [(-20, "stainedblue"), (-7, "stainedred"),
                                (7, "stainedgreen"), (20, "stainedblue")]:
                layer(u, 11, 12, 73, 82, 98 - abs(u) * .61, 1.5, material)
            layer(0, 11, 11, 92, 96, 101, 1.5, "warmglass")
        else:
            for sign in (-1, 1):
                for a, b in [((0, 73), (11, 82)), ((11, 82), (20, 92)),
                             ((30, 73), (20, 84)), ((20, 84), (11, 96))]:
                    astragal((sign * a[0], a[1]), (sign * b[0], b[1]))
                astragal((sign * 18, 9), (sign * 18, 73))
        astragal((-34, 10), (34, 10), "stone", 3.5)

    def strip(self, a, b, width, start, end, material, transform=None):
        dx, dy = b[0] - a[0], b[1] - a[1]
        scale = width / (2 * math.hypot(dx, dy))
        u, v = -dy * scale, dx * scale
        outline = [(a[0] + u, a[1] + v), (a[0] - u, a[1] - v),
                   (b[0] - u, b[1] - v), (b[0] + u, b[1] + v)]
        self.extrude(outline, start, end, material, transform=transform)

    def teleporter(self, coordinates, target):
        self.entity("trigger_teleport", brushes=[self.box(*coordinates, "black", group="trigger")], target=target)

    def sign(self, x, y, z, name, width=82):
        self.box(x - width / 2, x + width / 2, y - 2, y, z, z + width / 2, name, fit=True)


def roof(exhibit, x, y, ceiling):
    inside = [(x - 142, y), (x - 71, y - 122), (x + 71, y - 122), (x + 142, y),
              (x + 71, y + 122), (x - 71, y + 122)]
    outside = [(x + (a - x) * 1.15, y + (b - y) * 1.15) for a, b in inside]
    for i, p in enumerate(inside):
        j = (i + 1) % 6
        exhibit.extrude([p, inside[j], outside[j], outside[i]], ceiling - 5, ceiling + 10, "mosaic", fit=True)
        exhibit.extrude([p, inside[j], outside[j], outside[i]], ceiling + 10, ceiling + 89, "mosaic", fit=True)
        # A luminous colored panel sits against each interior face.
        a, b = p, inside[j]
        tile_a = tuple(a[k] * .82 + b[k] * .18 for k in range(2))
        tile_b = tuple(a[k] * .18 + b[k] * .82 for k in range(2))

        def panel_point(t, inset):
            position = tuple(tile_a[k] * (1 - t) + tile_b[k] * t for k in range(2))
            return tuple(position[k] + ([x, y][k] - position[k]) * inset for k in range(2))

        for t in range(4):
            lo, hi = t / 4 + .014, (t + 1) / 4 - .014
            footprint = [panel_point(lo, .012), panel_point(hi, .012),
                         panel_point(hi, .036), panel_point(lo, .036)]
            exhibit.extrude(footprint, ceiling + 24, ceiling + 58, "glasswhite")
            exhibit.extrude(footprint, ceiling + 59, ceiling + 72 - abs(1.5 - t) * 4,
                            ["green", "blue", "blue", "red"][t])
    for sx in (-1, 1):
        for sy in (-1, 1):
            exhibit.extrude([(x + sx * 142, y), (x + sx * 142, y + sy * 122),
                             (x + sx * 71, y + sy * 122)], ceiling, ceiling + 14, "plaster")
    exhibit.pointlight((x, y, ceiling + 53), (209, 229, 255), 480, 1.4)


def column(exhibit, x, y, h):
    for radius, low, high, material in [(25, 0, 13, "stone"), (21, 13, h - 46, "brick"),
                                        (22, h - 46, h - 42, "gold"), (26, h - 42, h - 13, "capital"),
                                        (33, h - 13, h - 6, "floral"), (37, h - 6, h, "floral")]:
        exhibit.extrude(ring(x, y, radius), low, high, material, fit=material in ("capital", "floral"))


def wires(exhibit, x, X, y, Y, h):
    exhibit.box(x, X, y, Y, h - 8, h, "band")
    for step in (15, 55, 96, 142, 183):
        if X - x > Y - y and x + step + 3 < X:
            exhibit.box(x + step, x + step + 3, y + 2, Y - 2, h - 9.5, h - 8, "led")
        elif y + step + 3 < Y:
            exhibit.box(x + 2, X - 2, y + step, y + step + 3, h - 9.5, h - 8, "led")


def model_mesh():
    spec = DESIGN["chandelier"]
    tips = [(0.04, 0.0), (.19, .10), (.43, .23), (.73, .37), (.98, .51),
            (1, .57), (.84, .64), (.42, .72), (.40, .79), (.28, .84), (.10, .95), (.05, 1.0)]
    vertices, triangles = [], []
    sides = 36

    def mesh_ring(radius, height, count, position=(0, 0)):
        start = len(vertices)
        vertices.extend((x, y, height) for x, y in ring(*position, radius, count))
        return list(range(start, start + count))

    def skin(bottom, top, material):
        for i in range(len(bottom)):
            j = (i + 1) % len(bottom)
            triangles.extend([(bottom[i], bottom[j], top[j], material), (bottom[i], top[j], top[i], material)])

    rows = [mesh_ring(r * spec["radius"], z * spec["height"], sides) for r, z in tips]
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        skin(a, b, "gold" if i in (0, 4, 7, 9) else "crystal")
    for index in range(spec["rings"]):
        z = 8 + index * 6.3
        t = z / spec["height"]
        for (r1, z1), (r2, z2) in zip(tips, tips[1:]):
            if z1 <= t < z2:
                radius = (r1 + (r2 - r1) * (t - z1) / (z2 - z1)) * spec["radius"]
                break
        count = max(6, min(15, int(radius * .63)))
        for j in range(count):
            angle = TAU * (j + index / 2) / count
            position = (math.cos(angle) * radius, math.sin(angle) * radius)
            a = mesh_ring(.42, z - 3.5, 4, position)
            b = mesh_ring(2.4, z, 4, position)
            c = mesh_ring(.42, z + 3, 4, position)
            skin(a, b, "crystal")
            skin(b, c, "crystal")
    return vertices, triangles


def write_model(build, images):
    vertices, triangles = model_mesh()
    root = 'version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\n'
    model = build / "studio"
    model.mkdir(exist_ok=True)
    (model / "idle.smd").write_text(root)
    lines = [root, "triangles\n"]
    for a, b, c, material in triangles:
        points = [vertices[j] for j in (a, b, c)]
        n = normal(points)
        lines.append(material + ".bmp\n")
        for p, uv in zip(points, ("0 0", "1 0", "0 1")):
            lines.append(f"0 {vector(p)} {vector(n)} {uv}\n")
    lines.append("end\n")
    (model / "chandelier.smd").write_text("".join(lines))
    (model / "chandelier.qc").write_text(
        '$modelname "chandelier.mdl"\n$cd "."\n$cdtexture "."\n'
        '$scale 1\n$body "main" "chandelier"\n$sequence "idle" "idle" fps 1\n')
    for key in ("gold", "crystal"):
        images[key].quantize(colors=256).save(model / f"{key}.bmp")


def portal_destination(exhibit, name, position, yaw, pitch=0):
    exhibit.entity("info_teleport_destination", (*position[:2], 1),
                   targetname=name, angles=f"{pitch} {yaw:.3f} 0")
    # An info_target makes the exhibit point discoverable in the source and engine.
    exhibit.entity("info_target", position, targetname=f"view_{name.lower()}")


def ceiling_coffers(exhibit, x, height, rows):
    for low, high in zip(rows, rows[1:]):
        for left, right in [(-x + 25, -188), (188, x - 25)]:
            for inset, depth in [(0, 3), (6, 6), (11, 8)]:
                outline = [(left + 17 + inset, low + 22 + inset), (right - 17 - inset, low + 22 + inset),
                           (right - inset, low + 39 + inset), (right - inset, high - 38 - inset),
                           (right - 17 - inset, high - 21 - inset), (left + 17 + inset, high - 21 - inset),
                           (left + inset, high - 38 - inset), (left + inset, low + 39 + inset)]
                for a, b in zip(outline, outline[1:] + outline[:1]):
                    exhibit.strip(a, b, 3, height - depth, height, "plaster")


def mihrab(exhibit, wall):
    exhibit.box(-106, 106, wall - 12, wall - 1, 21, 264, "band", fit=True)
    exhibit.box(-84, 84, wall - 15, wall - 12, 24, 249, "niche", fit=True)
    exhibit.arch(0, wall - 16, 107, 30, 138, 220, 2, "black", fit=True)
    exhibit.arch(0, wall - 19, 88, 34, 136, 207, 1, "niche", fit=True)
    outer = [(-62, 33), (-62, 131), (-59, 152), (-49, 175), (-32, 194),
             (-15, 211), (0, 222), (15, 211), (32, 194), (49, 175),
             (59, 152), (62, 131), (62, 33)]
    for index, (width, depth, material) in enumerate([(7, 24, "mosaic"), (3, 29, "gold"), (4, 33, "band")]):
        outline = [(x * (1 - index * .061), z - index * 2) for x, z in outer]
        for a, b in zip(outline, outline[1:]):
            exhibit.strip(a, b, width, wall - depth, wall - 14, material, lambda u, v, d: (u, d, v))
    for z, half in [(151, 34), (168, 29), (185, 19)]:
        for xx in range(-half + 6, half, 12):
            exhibit.arch(xx, wall - 22, 10, z - 10, z - 1, z + 6, 2.4, "gold", fit=True)
            exhibit.arch(xx, wall - 25, 6.4, z - 8, z - 2, z + 3, 1.4, "niche", fit=True)
    for xx in (-36, 36):
        exhibit.extrude(ring(xx, wall - 33, 3, 8), 34, 136, "gold")
    exhibit.box(-38, 38, wall - 36, wall - 18, 30, 35, "stone")
    exhibit.spotlight((0, wall - 49, 185), (0, wall - 25, 120), (255, 202, 132), 105, 35, 185)


def blind_niche(exhibit, x, y, side):
    orientation = 1 if side < 0 else 3
    for depth, width, base, spring, tip, material in [
            (0, 158, 32, 139, 230, "band"), (4, 133, 34, 136, 217, "brick"),
            (7, 58, 45, 122, 160, "niche"), (10, 48, 48, 120, 151, "floral")]:
        exhibit.arch(x - side * depth, y, width, base, spring, tip, 2.5, material,
                     orientation=orientation, fit=material != "brick")


def hall(exhibit, props):
    spec = DESIGN["hall"]
    x, y, h = spec["width"] // 2, spec["length"] // 2, spec["ceiling"]
    cx, ly = spec["column_x"], spec["lantern_y"]
    exhibit.room(-x, x, -y, y, h + 100, "carpet", "brick", "plaster")
    for a, b, c, d in [(-x, -142, -y, y), (142, x, -y, y),
                       (-142, 142, -y, ly - 122), (-142, 142, ly + 122, y)]:
        exhibit.box(a, b, c, d, h, h + 18, "plaster")
    roof(exhibit, 0, ly, h)
    for yy in spec["column_rows"]:
        for xx in (-cx, cx):
            column(exhibit, xx, yy, h)
            for side in (-1, 1):
                exhibit.box(xx - 7, xx + 7, yy + side * 26 - 3, yy + side * 26 + 3,
                            102, 124, "black")
        wires(exhibit, -x, x, yy - 8, yy + 8, h)
    for xx in (-cx, cx):
        wires(exhibit, xx - 9, xx + 9, -y, y, h)
    for xx in (-x, x - 5):
        exhibit.box(xx, xx + 5, -y, y, h - 67, h - 48, "band")
        exhibit.box(xx, xx + 5, -y, y, 0, 23, "stone")
    for yy in (-y, y - 5):
        exhibit.box(-x, x, yy, yy + 5, h - 67, h - 48, "band")
        if yy == -y and exhibit.connected:
            exhibit.box(-x, 190, yy, yy + 5, 0, 23, "stone")
            exhibit.box(286, x, yy, yy + 5, 0, 23, "stone")
        else:
            exhibit.box(-x, x, yy, yy + 5, 0, 23, "stone")
    ceiling_coffers(exhibit, x, h, spec["column_rows"])
    for yy in (-414, -230, -46, 138, 322):
        exhibit.window(-x + 1, yy, 3 if yy in (-230, 138) else 68, orientation=1,
                       scale=1.82 if yy in (-230, 138) else 1.38, colored=False)
        exhibit.window(x - 1, yy, 68, orientation=3, scale=1.38, colored=False)
    for side in (-1, 1):
        blind_niche(exhibit, side * (x - 1), 471, side)
    for xx in (-122, 122):
        exhibit.window(xx, y - 2, 42, scale=1.62)
        exhibit.window(xx, -y + 2, 48, orientation=2, scale=1.42)
        exhibit.pointlight((xx, y - 42, 127), (226, 232, 247), 145, .64)
    mihrab(exhibit, y)
    exhibit.arch(0, -y + 3, 100, 25, 147, 211, 2, "floral", orientation=2, fit=True)
    exhibit.arch(0, -y + 6, 79, 29, 146, 196, 2, "opal", orientation=2, fit=True)
    for xx in (-232, 0, 232):
        for yy in (-445, -275, -75, 135, 340, 479):
            exhibit.pointlight((xx, yy, h - 23), (248, 243, 230), 118, .61)
    for source, target in [((308, -235, 153), (160, -112, 5)), ((304, 325, 142), (182, 447, 2)),
                           ((-300, -385, 148), (-160, -310, 2))]:
        exhibit.spotlight(source, target, (255, 232, 174), 390, 14, 1640)
    exhibit.spotlight((126, y - 39, 139), (180, y - 148, 4), (190, 216, 255), 335, 17, 1070)
    tip = DESIGN["chandelier"]["tip"]
    for yy, z in [(ly, tip), (-261, tip + 23)]:
        exhibit.entity("cycler_sprite", (0, yy, z), model="models/qom_gallery/chandelier.mdl")
        exhibit.models.append((0, yy, z))
        exhibit.extrude(ring(0, yy, 2.5), z + DESIGN["chandelier"]["height"] - 2,
                        h + (39 if yy == ly else 0), "gold")
        exhibit.pointlight((0, yy, z + 8), (255, 222, 169), 190, .60)
    if props:
        furnishings(exhibit, x, y)
    for station in DESIGN["stations"][:4]:
        p, look = station["position"], station["look_at"]
        pitch = -math.degrees(math.atan2(look[2] - p[2], math.hypot(look[0] - p[0], look[1] - p[1])))
        yaw = -90 if look[1] < p[1] else 90
        portal_destination(exhibit, station["id"], p, yaw, max(-89, pitch))
        if station["id"] == "R03":
            exhibit.box(-10, 10, ly - 10, ly + 10, 0, 1, "portal")
    return_gate(exhibit, 263, -457)


def chair(exhibit, x, y, facing, upholstered):
    def orient(u, v, z):
        return x + v * facing, y + u, z

    upholstery = "upholstery" if upholstered else "chairamber"
    substrate = "chromed" if upholstered else "black"
    width = 12 if upholstered else 10
    seat = [(-width + 3, -9), (width - 3, -9), (width, -5), (width, 8),
            (width - 3, 11), (-width + 3, 11), (-width, 8), (-width, -5)]
    exhibit.extrude(seat, 17, 20, upholstery, transform=orient)

    def back(u, z, depth):
        return orient(u, depth, z)

    outline = [(-width, 21), (width, 21), (width, 33), (width - 2, 39),
               (width - 6, 42), (-width + 6, 42), (-width + 2, 39), (-width, 33)]
    exhibit.extrude(outline, -14 if upholstered else -12, -10,
                    upholstery if upholstered else "chairback", transform=back, fit=True)
    for u in (-width + 2, width - 2):
        for v in (-8, 8):
            exhibit.strip((v * 1.26, 0), (v, 19), 1.55, u - .8, u + .8, substrate,
                          lambda d, z, side: orient(side, d, z))
    if upholstered:
        for u in (-width, width - 1):
            exhibit.extrude([(u, -10), (u + 1, -10), (u + 1, 10), (u, 10)],
                           26, 28, "chromed", transform=orient)


def desk(exhibit, x, y, width=21, depth=20):
    exhibit.box(x - width / 2, x + width / 2, y - depth / 2, y + depth / 2, 26, 28, "tabletop")
    for dx in (-width / 2 + 2, width / 2 - 2):
        for dy in (-depth / 2 + 2, depth / 2 - 2):
            exhibit.box(x + dx - .75, x + dx + .75, y + dy - .75, y + dy + .75, 0, 26, "chromed")


def flower_stand(exhibit, x, y, index):
    for dx in (-9, 9):
        exhibit.strip((x + dx, 0), (x, 59), 2.3, y - 4, y - 2, "wood",
                      lambda u, v, d: (u, d, v))
    exhibit.extrude(ring(x, y, 4.5, 6), 13, 61, "stem")
    for n in range(34):
        angle = n * 2.39996
        radius = (n % 8) * 2.05
        px, py = x + math.sin(angle) * radius, y + math.cos(angle) * radius * .57
        zz = 35 + (n * 7 + index * 3) % 46
        exhibit.extrude(ring(px, py, 4.05 if n % 5 else 3.2, 5), zz, zz + 4,
                        "warmglass" if n % 13 == 0 else "stem" if n % 5 == 0 else "petal")


def furnishings(exhibit, x, y):
    # A freestanding exhibit divider leaves a continuous viewing strip inside the hall.
    for low, high in [(-453, -297), (-297, -141), (-141, 15), (15, 171), (171, 327), (327, 379)]:
        for yy in range(low, high, 39):
            end = min(yy + 39, high)
            exhibit.box(-224, -219, yy + 1, end - 1, 2, 65, "wood", fit=True)
            exhibit.box(-226, -217, yy, yy + 1.8, 0, 68, "white")
        for bottom in (0, 65.5):
            exhibit.box(-226, -217, low, high, bottom, bottom + 2.5, "white")
    for yy in (-424, -396, -365, -333, -291, -253, -220, -168, -132, -79, -41, 12, 49, 98,
               132, 180, 208, 253, 281, 322, 350):
        chair(exhibit, -194, yy, 1, yy in (-365, -132, 49, 253))
    for yy in (-421, -390, -360, -313, -280, -243, -197, -161, -123, -75, -38, 3, 49,
               86, 133, 179, 216, 260, 304, 346):
        chair(exhibit, x - 31, yy, -1, True)
    for yy in (-411, -351, -270, -186, -114, -33, 38, 122, 194, 265, 333):
        desk(exhibit, -166, yy)
    for xx, yy in [(-181, 446), (171, 458), (263, -344)]:
        exhibit.box(xx - 8, xx + 8, yy - 7, yy + 7, 39, 61, "black")
        exhibit.extrude(ring(xx, yy, 1.6, 6), 0, 39, "chromed")
        exhibit.extrude(ring(xx, yy, 7, 6), 0, 1.5, "black")
    exhibit.box(-25, 25, 438, 462, 0, 21, "cloth")
    exhibit.box(-23, 23, 440, 460, 21, 23, "tabletop")
    exhibit.box(-19, -6, 445, 455, 23, 24.7, "white")
    for index, (xx, yy) in enumerate([(-67, 472), (68, 471), (-110, 481), (109, 480),
                                      (155, 395), (242, -372), (176, -195)]):
        flower_stand(exhibit, xx, yy, index)


def return_gate(exhibit, x, y):
    exhibit.box(x - 26, x + 26, y - 13, y + 13, 0, 2, "portal")
    exhibit.sign(x, y + 21, 83, "return", 50)
    exhibit.teleporter((x - 23, x + 23, y - 11, y + 11, 1, 60), "gallery_return")


def entrance(exhibit):
    x = 1800
    exhibit.room(x - 102, x + 102, -270, 156, 252, "stone", "oldbrick", "oldbrick")
    for xx in (x - 103, x + 98):
        exhibit.box(xx, xx + 5, -270, 156, 0, 67, "stone")
    for yy in (-210, -124, -38, 48, 134):
        exhibit.box(x - 102, x + 102, yy, yy + 6, 242, 252, "black")
    # Stage a freestanding grille in front of a recessed decorative backdrop.
    exhibit.arch(x, 153, 154, 0, 120, 206, 3, "oldbrick")
    exhibit.arch(x, 149, 93, 12, 118, 167, 3, "black")
    exhibit.arch(x, 145, 78, 16, 110, 150, 2, "stone")
    exhibit.box(x - 48, x + 48, 96, 142, 0, 6, "stone")
    exhibit.box(x - 44, x + 44, 118, 144, 6, 12, "stone")
    exhibit.box(x - 96, x - 72, 39, 43, 0, 145, "oldbrick")
    exhibit.box(x + 72, x + 96, 39, 43, 0, 145, "oldbrick")

    def metal(a, b, width, material="white"):
        delta_x, delta_z = b[0] - a[0], b[1] - a[1]
        scale = width / (2 * math.hypot(delta_x, delta_z))
        dx, dz = -delta_z * scale, delta_x * scale
        shape = [(x + a[0] + dx, a[1] + dz), (x + a[0] - dx, a[1] - dz),
                 (x + b[0] - dx, b[1] - dz), (x + b[0] + dx, b[1] + dz)]
        exhibit.extrude(shape, 43, 47, material, transform=lambda u, v, d: (u, d, v))

    for side in (-1, 1):
        for u in (50, 72):
            metal((side * u, 0), (side * u, 124), 3)
        for z in range(10, 124, 13):
            for a, b in [((51, z), (61, z + 6)), ((61, z + 6), (71, z)),
                         ((71, z), (61, z - 6)), ((61, z - 6), (51, z))]:
                metal((side * a[0], a[1]), (side * b[0], b[1]), 1.2)
        arch = [(72, 124), (69, 140), (58, 160), (39, 176), (18, 188), (0, 198)]
        for a, b in zip(arch, arch[1:]):
            metal((side * a[0], a[1]), (side * b[0], b[1]), 4)
        for a in range(0, 60, 12):
            metal((side * a, 144), (side * (a + 11), 165 - a * .20), 1.4)
            metal((side * (a + 11), 144), (side * a, 165 - a * .20), 1.4)
    metal((-70, 145), (70, 145), 2)
    exhibit.box(x - 53, x + 53, 38, 42, 105, 149, "black")
    exhibit.sign(x, 38, 107, "r05", 81)
    exhibit.pointlight((x, -181, 178), (214, 231, 255), 372)
    exhibit.pointlight((x, 11, 217), (253, 232, 191), 170)
    exhibit.pointlight((x, 116, 128), (250, 239, 216), 70)
    exhibit.extrude(ring(x, 7, 6, 12), 220, 233, "glasswhite")
    exhibit.extrude(ring(x, 7, 1.2, 6), 233, 250, "black")
    portal_destination(exhibit, "R05", DESIGN["stations"][4]["position"], 90, -14)
    return_gate(exhibit, x + 62, -238)


def gallery(exhibit, prototype):
    x = -1632
    span = 340 if prototype else 704
    exhibit.room(x - span, x + span, -192, 154, 172, "stone", "plaster", "plaster")
    exhibit.box(x - span, x + span, 150, 154, 0, 155, "floral")
    exhibit.entity("info_teleport_destination", (x, -110, 1), targetname="gallery_return", angles="0 90 0")
    exhibit.entity("player_weaponstrip", (x, -167, 16), targetname="gallery_strip")
    for offset, classname in [(-96, "info_player_start"), (-32, "info_player_deathmatch"),
                              (32, "info_player_start"), (96, "info_player_deathmatch")]:
        xx = x + offset
        # Both GoldSrc start classes lead into the same unarmed visitor lobby.
        exhibit.entity(classname, (xx, -143, 38), angle=90)
        exhibit.box(xx - 21, xx + 21, -161, -125, 0, 1, "portal")
        pad = exhibit.box(xx - 23, xx + 23, -163, -123, 1, 76, "black", group="trigger")
        exhibit.entity("trigger_multiple", brushes=[pad], target="gallery_strip", wait=".2")
    exhibit.box(x + span - 4, x + span, -62, 34, 24, 120, "player_scale", fit=True)
    exhibit.pointlight((x + span - 61, -14, 110), (244, 238, 215), 155, .8)
    if not prototype:
        exhibit.pointlight((x - span + 62, -14, 110), (244, 238, 215), 145, .8)
    for i, station in enumerate(DESIGN["stations"]):
        if prototype and station["id"] not in ("R03", "R04"):
            continue
        xx = x + ((i - 2) * 124 if i < 5 else (-620, -496, -372, 372, 496, 620)[i - 5])
        exhibit.box(xx - 42, xx + 42, 111, 150, 0, 125, "plaster")
        exhibit.sign(xx, 108, 67, station["id"].lower())
        exhibit.box(xx - 39, xx + 39, 72, 111, 0, 2, "portal")
        exhibit.teleporter((xx - 35, xx + 35, 75, 109, 1, 60), station["id"])
        exhibit.pointlight((xx, 54, 117), (240, 228, 201), 180)
    for xx in (x - 220, x, x + 220):
        exhibit.pointlight((xx, -90, 133), (250, 239, 215), 200)


def format_brush(brush):
    lines = []
    for points, material, u, v, ox, oy, sx, sy in brush:
        corners = " ".join(f"( {vector(p)} )" for p in reversed(points[:3]))
        lines.append(f"{corners} {material} [ {vector(u)} {ox:.6f} ] [ {vector(v)} {oy:.6f} ] 0 {sx:.6f} {sy:.6f}")
    return "{\n" + "\n".join(lines) + "\n}\n"


def format_entity(keys, brushes):
    return "{\n" + "".join(f'"{key}" "{value}"\n' for key, value in keys.items()) + \
        "".join(format_brush(brush) for brush in brushes) + "}\n"


def generate(build, map_name, props, prototype):
    build.mkdir(parents=True, exist_ok=True)
    images = make_materials(DESIGN["stations"])
    exhibit = Exhibit(images, connected=not prototype)
    gallery(exhibit, prototype)
    hall(exhibit, props)
    if not prototype:
        entrance(exhibit)
        furnish(exhibit, DESIGN["stations"][5:], chair, portal_destination, return_gate)
        connect(exhibit)
    write_wad(build / "qom_gallery.wad", images)
    write_model(build, images)
    entities = [({"classname": "worldspawn", "mapversion": "220", "wad": "qom_gallery.wad",
                  "message": "Qom Architectural Gallery v4"}, exhibit.shell),
                ({"classname": "func_detail", "zhlt_detaillevel": 1}, exhibit.details), *exhibit.entities]
    (build / f"{map_name}.map").write_text("".join(format_entity(*entity) for entity in entities))
    textures = build / "textures"
    textures.mkdir(exist_ok=True)
    for name, image in images.items():
        image.save(textures / f"{name}.png")
    vertices, triangles = model_mesh()
    scene = dict(faces=exhibit.preview, light_sources=exhibit.light_sources, spotlights=exhibit.spotlights, models=exhibit.models,
                 model_vertices=vertices, model_triangles=triangles, stations=DESIGN["stations"], detail_views=DESIGN.get("detail_views", []))
    (build / "scene.json").write_text(json.dumps(scene, separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    parser.add_argument("--bare", action="store_true", help="omit movable furnishings")
    parser.add_argument("--prototype", action="store_true", help="use only the R03 and R04 gallery stations")
    args = parser.parse_args()
    generate(args.out, DESIGN["map"] + ("_prototype" if args.prototype else "_bare" if args.bare else ""),
             not args.bare, args.prototype)
