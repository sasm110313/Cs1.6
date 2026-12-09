"""Check the compiled BSP resources, entry points, and standing collision hull."""
import json
import math
from collections import deque
import re
import struct
from pathlib import Path


class BSP:
    def __init__(self, path):
        data = path.read_bytes()
        self.version = struct.unpack_from("<i", data)[0]
        if self.version != 30:
            raise ValueError(f"Expected GoldSrc BSP v30, got {self.version}")
        self.lumps = []
        for offset, size in struct.iter_unpack("<ii", data[4:124]):
            if offset < 0 or size < 0 or offset + size > len(data):
                raise ValueError("Invalid BSP lump range")
            self.lumps.append(data[offset:offset + size])
        self.planes = list(struct.iter_unpack("<4fi", self.lumps[1]))
        self.clipnodes = list(struct.iter_unpack("<ihh", self.lumps[9]))
        self.world_hull = struct.unpack_from("<i", self.lumps[14], 40)[0]
        self.entities = [dict(re.findall(rb'"([^"]+)"\s*"([^"]*)"', entity))
                         for entity in re.findall(rb"\{([^{}]*)\}", self.lumps[0])]

        self.solid_submodels = []
        for entity in self.entities:
            if entity.get(b"classname") == b"func_wall" and entity.get(b"model", b"").startswith(b"*"):
                index = int(entity[b"model"][1:])
                bounds = self.brush_bounds(entity)
                root = struct.unpack_from("<i", self.lumps[14], index * 64 + 40)[0]
                self.solid_submodels.append((tuple(v - 36 for v in bounds[:3]),
                                             tuple(v + 36 for v in bounds[3:]), root))

    def hull_clear(self, node, point):
        while node >= 0:
            plane, front, back = self.clipnodes[node]
            x, y, z, distance, _ = self.planes[plane]
            coordinate = x * point[0] + y * point[1] + z * point[2]
            node = front if coordinate >= distance else back
        return node == -1

    def standing_clear(self, point):
        if not self.hull_clear(self.world_hull, point):
            return False
        for low, high, root in self.solid_submodels:
            if all(a <= p <= b for a, p, b in zip(low, point, high)) and not self.hull_clear(root, point):
                return False
        return True

    def brush_bounds(self, entity):
        model = int(entity[b"model"][1:])
        return struct.unpack_from("<6f", self.lumps[14], 64 * model)

    def trigger_approach(self, entity):
        x, y, z, X, Y, Z = self.brush_bounds(entity)
        # Approach the front section of the pad before the sign plinth.
        center_x = (x + X) / 2
        center_y = (y + Y) / 2
        if entity[b"target"] != b"gallery_return":
            center_y = y + min(6, (Y - y) / 2)
        else:
            # The reachable edge of a return pad can overlap a doorway.
            # Sample only points inside the trigger rather than requiring its center.
            center_y = next((candidate for candidate in (center_y, Y - 3, y + 3)
                             if self.standing_clear((center_x, candidate, 38))), center_y)
        return center_x, center_y, (z + Z) / 2

    def standing_path(self, start, end):
        # Grid search with a segment check at each step avoids jumping a thin barrier.
        spacing = 12
        z = 38
        end = end[:2]

        def line(a, b):
            steps = max(1, math.ceil(math.dist(a, b) / 4))
            return all(self.standing_clear((a[0] + (b[0] - a[0]) * i / steps,
                                            a[1] + (b[1] - a[1]) * i / steps, z))
                       for i in range(steps + 1))

        position = start[:2]
        queue = deque([position])
        visited = {position}
        while queue and len(visited) <= 12000:
            a = queue.popleft()
            if math.dist(a, end) <= spacing * 1.5 and line(a, end):
                return True
            for b in [(a[0] - spacing, a[1]), (a[0] + spacing, a[1]),
                      (a[0], a[1] - spacing), (a[0], a[1] + spacing)]:
                if b not in visited and line(a, b):
                    visited.add(b)
                    queue.append(b)
        return False

    def textures(self):
        count, = struct.unpack_from("<i", self.lumps[2])
        result = []
        for index in range(count):
            offset, = struct.unpack_from("<i", self.lumps[2], 4 + 4 * index)
            if offset < 0:
                raise ValueError("Unexpected missing texture")
            name, width, height, mip, *_ = struct.unpack_from("<16s6I", self.lumps[2], offset)
            if not (width and height and mip and offset + mip + width * height <= len(self.lumps[2])):
                raise ValueError(f"External or truncated texture {name!r}")
            result.append(name.rstrip(b"\0").decode())
        return result


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def verify(bsp_path: Path, model: Path, log: Path, variant, report: Path):
    bsp = BSP(bsp_path)
    log_content = log.read_text(errors="replace")
    ensure("BSP generation successful" in log_content and "LEAK" not in log_content.upper(),
           "BSP generation did not produce a sealed world")
    world_leaves = struct.unpack_from("<i", bsp.lumps[14], 52)[0]
    ensure(world_leaves < 8192, f"World exceeds GoldSrc visibility leaf limit: {world_leaves}")
    textures = bsp.textures()
    ensure(bool(bsp.lumps[4] and bsp.lumps[8]), "Visibility or baked lighting is missing")
    studio = model.read_bytes()
    signature, version, _, size = struct.unpack_from("<4si64si", studio)
    ensure(signature == b"IDST" and version == 10 and size == len(studio), "Invalid Studio MDL")
    studio_body_count, studio_body_offset = struct.unpack_from("<ii", studio, 204)
    ensure(studio_body_count == 1, "Expected one Studio body part")
    _, model_count, _, studio_model_offset = struct.unpack_from("<64s3i", studio, studio_body_offset)
    ensure(model_count == 1, "Expected one static Studio model")
    studio_mesh_count, _, studio_vertices = struct.unpack_from("<iii", studio, studio_model_offset + 72)
    ensure(studio_mesh_count > 0 and 0 < studio_vertices < 2048, "Studio vertex count outside GoldSrc budget")
    model_classes = [e for e in bsp.entities if e.get(b"classname") == b"cycler_sprite"]
    ensure(len(model_classes) == 2 and all(e.get(b"model") == b"models/qom_gallery/chandelier.mdl"
                                          for e in model_classes), "Studio resource references mismatch")
    destinations = {e[b"targetname"]: e for e in bsp.entities
                    if e.get(b"classname") == b"info_teleport_destination"}
    expected = {b"R03", b"R04"} if variant == "prototype" else {b"R01", b"R02", b"R03", b"R04", b"R05"}
    if bsp_path.stem.startswith("qom_arch_gallery_v4") and variant != "prototype":
        expected |= {f"R{n:02d}".encode() for n in range(6, 12)}
        ensure({"redcarpet", "books", "crateyellow", "mirrorblue", "crosswhite"}.issubset(textures),
               "Expected annex materials missing")
    portals = [e for e in bsp.entities if e.get(b"classname") == b"trigger_teleport"]
    portal_targets = {e[b"target"] for e in portals}
    ensure(portal_targets == expected | {b"gallery_return"}, "Gallery portals do not match the variant")
    for entity in bsp.entities:
        if entity[b"classname"] in (b"info_player_start", b"info_player_deathmatch"):
            ensure(bsp.standing_clear(tuple(map(float, entity[b"origin"].split()))), "Spawn intersects solids")
    for target in portal_targets:
        x, y, z = map(float, destinations[target][b"origin"].split())
        ensure(bsp.standing_clear((x, y, z + 37)), f"Blocked portal destination {target!r}")
    gallery_start = next(tuple(map(float, e[b"origin"].split())) for e in bsp.entities
                         if e.get(b"classname") == b"info_player_start")
    return_centers = [bsp.trigger_approach(e) for e in portals if e[b"target"] == b"gallery_return"]
    for entry in portals:
        target = entry[b"target"]
        if target == b"gallery_return":
            continue
        ensure(bsp.standing_path(gallery_start, bsp.trigger_approach(entry)), f"Blocked approach to {target!r}")
        arrival = tuple(map(float, destinations[target][b"origin"].split()))
        exit_position = min(return_centers, key=lambda p: math.dist(p[:2], arrival[:2]))
        ensure(bsp.standing_path(arrival, exit_position), f"Blocked return route for {target!r}")
    divider_routes = 0
    if variant == "full":
        north, south = (-274, 425, 38), (-274, -476, 38)
        entries = [tuple(map(float, destinations[station][b"origin"].split()))
                   for station in (b"R01", b"R02")]
        for start, finish in [(entries[0], south), (entries[1], north), (north, south)]:
            ensure(bsp.standing_path(start, finish), "Blocked walk behind the exhibit divider")
            divider_routes += 1
        ensure({"wood", "chairback", "upholstery", "tabletop", "niche"}.issubset(textures),
               "Expected furnishing textures missing from BSP")
    visitor_starts = 0
    if "player_scale" in textures:
        classes = (b"info_player_start", b"info_player_deathmatch")
        starts = [tuple(map(float, e[b"origin"].split())) for e in bsp.entities if e[b"classname"] in classes]
        strip_pads = [bsp.brush_bounds(e) for e in bsp.entities
                      if e[b"classname"] == b"trigger_multiple" and e.get(b"target") == b"gallery_strip"]
        ensure(len(starts) == len(strip_pads) == 4, "Expected four visitor starts and individual strip pads")
        ensure(any(e[b"classname"] == b"player_weaponstrip" and e.get(b"targetname") == b"gallery_strip"
                   for e in bsp.entities), "Missing visitor equipment strip")
        ensure(not any(e[b"classname"] in (b"func_bomb_target", b"info_bomb_target", b"func_buyzone")
                       for e in bsp.entities), "Unexpected competitive objective in the gallery")
        for i, (x, y, z) in enumerate(starts):
            ensure(sum(a <= x <= A and b <= y <= B and c <= z <= C for a, b, c, A, B, C in strip_pads) == 1,
                   f"Visitor start outside its equipment strip pad: {x, y, z}")
            ensure(all(abs(x - X) > 32 or abs(y - Y) > 32 for X, Y, _ in starts[i + 1:]),
                   "Standing visitor hulls would overlap")
            ensure(bsp.standing_path((x, y, z), gallery_start), "Visitor start disconnected from main lobby")
            visitor_starts += 1
    stair_landing_heights = []
    if bsp_path.stem.startswith("qom_arch_gallery_v4") and variant != "prototype":
        # Sweep the standing hull through both runs of the independent stair exhibit.
        route = [(1628, 1378), (1628, 1551), (1727, 1551), (1727, 1392)]
        height = 37
        for start, finish in zip(route, route[1:]):
            steps = math.ceil(math.dist(start, finish) / 4)
            for i in range(steps + 1):
                x = start[0] + (finish[0] - start[0]) * i / steps
                y = start[1] + (finish[1] - start[1]) * i / steps
                next_height = next((h for h in range(max(37, height - 3), height + 19)
                                    if bsp.standing_clear((x, y, h))), None)
                ensure(next_height is not None, "Blocked stair tread with standing player hull")
                height = next_height
            stair_landing_heights.append(height)
        ensure(stair_landing_heights == [92, 92, 148], "Unexpected compiled stair rises")
    output = dict(stair_landing_heights=stair_landing_heights, visitor_starts_checked=visitor_starts, standing_hull_dimensions=[32, 32, 72],
                  divider_routes_checked=divider_routes, standing_routes_checked=len(expected) * 2, bsp_version=bsp.version, sealed_world=True, lighting_bytes=len(bsp.lumps[8]),
                  visibility_bytes=len(bsp.lumps[4]), world_leaves=world_leaves, embedded_textures=textures,
                  studio_version=version, studio_vertices=studio_vertices,
                  clipnodes=len(bsp.clipnodes),
                  tested_standing_portal_destinations=sorted(target.decode() for target in portal_targets))
    report.write_text(json.dumps(output, indent=2) + "\n")
    print(f"Verified BSP v30, {len(textures)} embedded textures, {len(portal_targets)} portal destinations", flush=True)
