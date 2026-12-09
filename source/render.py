"""Render design-reference views in Blender from the generated scene."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

SCALE = .026
arguments = sys.argv[sys.argv.index("--") + 1:]
build = Path(arguments[0]).resolve()
save_only = "--save-only" in arguments[1:]
selected_views = {arg for arg in arguments[1:] if arg.startswith(("R", "D"))}
data = json.loads((build / "scene.json").read_text())
destination = build / "previews"
destination.mkdir(exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 10 if "--draft" in arguments[1:] else 16
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 5
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_percentage = 60
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -.28


def scaled(point):
    return Vector(point) * SCALE


materials = {}
for path in sorted((build / "textures").glob("*.png")):
    name = path.stem
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    surface = nodes.get("Principled BSDF")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(path))
    material.node_tree.links.new(texture.outputs["Color"], surface.inputs["Base Color"])
    surface.inputs["Roughness"].default_value = .82
    if name in {"glasswhite", "red", "green", "blue", "crystal", "led", "stainedred",
                 "stainedgreen", "stainedblue", "warmglass", "amberlight"}:
        material.node_tree.links.new(texture.outputs["Color"], surface.inputs["Emission Color"])
        surface.inputs["Emission Strength"].default_value = {"glasswhite": .98, "led": 2.8, "crystal": .06, "amberlight": 2.6}.get(name, .42)
    if name in {"gold", "crystal", "chromed", "steel", "darksteel", "mirrorblue", "blueglass"}:
        surface.inputs["Roughness"].default_value = .33
        surface.inputs["Metallic"].default_value = .48
    materials[name] = (len(materials), material, texture.image.size[:])


def mesh_object(name, vertices, faces, properties):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([scaled(v) for v in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    for _, material, _ in materials.values():
        mesh.materials.append(material)
    uv_layer = mesh.uv_layers.new(name="Diffuse UV")
    for polygon, (key, coordinates) in zip(mesh.polygons, properties):
        polygon.material_index = materials[key][0]
        for loop_index, uv in zip(polygon.loop_indices, coordinates):
            uv_layer.data[loop_index].uv = uv
    return obj


vertices, faces, props = [], [], []
for points, key, u, v, ox, oy, sx, sy in data["faces"]:
    start = len(vertices)
    vertices.extend(points)
    faces.append(range(start, start + len(points)))
    w, h = materials[key][2]
    props.append((key, [((Vector(point).dot(u) / sx + ox) / w,
                         1 - (Vector(point).dot(v) / sy + oy) / h) for point in points]))
mesh_object("Valve 220 exhibit brushes", vertices, faces, props)
triangles = data["model_triangles"]
chandelier = mesh_object("Chandelier sources", data["model_vertices"], [triangle[:3] for triangle in triangles],
                         [(triangle[3], [(0, 0), (1, 0), (.5, 1)]) for triangle in triangles])
chandelier.location = scaled(data["models"][0])
for position in data["models"][1:]:
    duplicate = chandelier.copy()
    duplicate.location = scaled(position)
    scene.collection.objects.link(duplicate)


def add_light(position, rgb, energy, radius):
    light = bpy.data.lights.new("Exhibit light", "POINT")
    light.color = [c / 255 for c in rgb]
    light.energy = energy
    light.shadow_soft_size = radius
    obj = bpy.data.objects.new("Exhibit light", light)
    obj.location = scaled(position)
    scene.collection.objects.link(obj)


def add_spotlight(position, aim, rgb, energy, cone):
    lamp = bpy.data.lights.new("Directional window light", "SPOT")
    lamp.color = [c / 255 for c in rgb]
    lamp.energy = energy
    lamp.shadow_soft_size = .08
    lamp.spot_size = math.radians(cone * 2)
    lamp.spot_blend = .29
    obj = bpy.data.objects.new(lamp.name, lamp)
    obj.location = scaled(position)
    obj.rotation_euler = (scaled(aim) - obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(obj)


for position, rgb, brightness in data["light_sources"]:
    add_light(position, rgb, brightness * 4.3, .46)
for position, aim, rgb, energy, cone in data["spotlights"]:
    add_spotlight(position, aim, rgb, energy, cone)
for y in (-440, -240, -40, 160, 360, 480):
    for x in (-281, 281):
        add_light((x, y, 168), (240, 235, 215), 87, .7)
add_light((1800, -180, 90), (221, 234, 255), 480, .8)
add_light((1800, 32, 150), (255, 242, 211), 145, .6)

for station in data["stations"] + data.get("detail_views", []):
    camera = bpy.data.cameras.new(station["id"])
    camera.type = "PERSP"
    camera.sensor_fit = "HORIZONTAL"
    camera.sensor_width = 36
    camera.lens = camera.sensor_width / (2 * math.tan(math.radians(station["fov"]) / 2))
    camera.clip_start = .025
    camera.clip_end = 200
    obj = bpy.data.objects.new(station["id"], camera)
    scene.collection.objects.link(obj)
    obj.location = scaled(station.get("preview_position", station["position"]))
    direction = scaled(station.get("preview_look_at", station["look_at"])) - obj.location
    if abs(direction.normalized().z) > .9999:
        obj.rotation_euler = Matrix.Rotation(math.pi, 3, "X").to_euler()
    else:
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x, scene.render.resolution_y = station["aspect"]
    scene.render.filepath = str(destination / f'{station["id"]}.png')
    if not save_only and (not selected_views or station["id"] in selected_views):
        bpy.ops.render.render(write_still=True)

scene.camera = bpy.data.objects.get("R06") or bpy.data.objects["R04"]
scene.render.resolution_x, scene.render.resolution_y = 1280, 721
scene.render.filepath = str(destination / "R04.png")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(build / "qom_gallery.blend"))
