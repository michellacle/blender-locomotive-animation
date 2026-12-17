import math
from pathlib import Path

import bpy
from mathutils import Vector


OUT_DIR = Path(__file__).resolve().parent
BLEND_PATH = OUT_DIR / "locomotive.blend"
RENDER_PATH = OUT_DIR / "locomotive.png"


# Start from an empty scene so the script is safe to rerun.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.materials, bpy.data.curves, bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
    for block in list(datablocks):
        if block.users == 0:
            datablocks.remove(block)


def make_material(name, color, metallic=0.0, roughness=0.4):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


RED = make_material("Heritage crimson enamel", (0.43, 0.025, 0.035), 0.28, 0.27)
RED_DARK = make_material("Cabin shadow red", (0.20, 0.012, 0.021), 0.18, 0.34)
IRON = make_material("Blued steel", (0.035, 0.052, 0.065), 0.78, 0.28)
IRON_DARK = make_material("Track iron", (0.018, 0.024, 0.03), 0.72, 0.34)
BRASS = make_material("Warm polished brass", (0.72, 0.38, 0.085), 0.72, 0.23)
GOLD = make_material("Number plate gold", (0.92, 0.66, 0.22), 0.48, 0.25)
GLASS = make_material("Smoky cab glass", (0.025, 0.11, 0.16), 0.38, 0.18)
LAMP = make_material("Warm headlamp glass", (1.0, 0.72, 0.27), 0.12, 0.18)
WOOD = make_material("Dark oak sleepers", (0.16, 0.075, 0.035), 0.0, 0.78)
GROUND = make_material("Studio ground", (0.115, 0.16, 0.19), 0.08, 0.78)


def assign(obj, mat):
    obj.data.materials.append(mat)
    return obj


def cube(name, location, dimensions, mat, bevel=0.0, rotation=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel:
        mod = obj.modifiers.new("Soft manufactured edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def cylinder(name, location, radius, depth, mat, rotation=(0.0, 0.0, 0.0), vertices=48, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    for face in obj.data.polygons:
        face.use_smooth = abs(face.normal.z) < 0.5
    if bevel:
        mod = obj.modifiers.new("Rounded rim", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def torus(name, location, major_radius, minor_radius, mat, rotation=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=48,
        minor_segments=12,
        major_radius=major_radius,
        minor_radius=minor_radius,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj


# Track and sleepers.
for index in range(13):
    x = -3.9 + index * 0.65
    cube(f"Oak sleeper {index + 1:02d}", (x, 0.0, 0.065), (0.28, 1.85, 0.13), WOOD, 0.025)
for side in (-1, 1):
    cube(f"Steel rail {side:+d}", (0.0, side * 0.57, 0.19), (8.25, 0.105, 0.13), IRON_DARK, 0.025)

# Main frame, running board, and front buffer beam.
cube("Locomotive underframe", (0.0, 0.0, 1.04), (4.35, 0.82, 0.32), IRON, 0.07)
for side in (-1, 1):
    cube(f"Running board {side:+d}", (0.0, side * 0.56, 1.16), (3.95, 0.22, 0.12), RED_DARK, 0.035)
cube("Front buffer beam", (-2.18, 0.0, 0.98), (0.22, 1.18, 0.30), RED, 0.045)
for side in (-1, 1):
    cylinder("Steel buffer", (-2.35, side * 0.46, 1.05), 0.14, 0.32, IRON, (0.0, math.pi / 2, 0.0), bevel=0.018)
    cylinder("Brass buffer cap", (-2.525, side * 0.46, 1.05), 0.105, 0.035, BRASS, (0.0, math.pi / 2, 0.0), bevel=0.008)

# Three wheelsets on each side, with brass rims and hubs.
wheel_xs = (-1.35, 0.0, 1.35)
wheel_z = 0.77
for side in (-1, 1):
    face_y = side * 0.68
    wheel_rotation = (math.pi / 2 if side < 0 else -math.pi / 2, 0.0, 0.0)
    for number, x in enumerate(wheel_xs, start=1):
        cylinder(f"{side:+d} wheel {number}", (x, side * 0.55, wheel_z), 0.55, 0.24, IRON, wheel_rotation, vertices=64, bevel=0.025)
        torus(f"{side:+d} brass wheel rim {number}", (x, face_y, wheel_z), 0.465, 0.035, BRASS, wheel_rotation)
        cylinder(f"{side:+d} wheel hub {number}", (x, side * 0.735, wheel_z), 0.17, 0.09, RED, wheel_rotation, bevel=0.018)
        torus(f"{side:+d} hub ring {number}", (x, side * 0.786, wheel_z), 0.125, 0.018, GOLD, wheel_rotation)
    # Side rods connect the three crank pins.
    cube(f"{side:+d} connecting rod", (0.0, side * 0.78, wheel_z + 0.015), (2.72, 0.075, 0.095), BRASS, 0.035)
    for x in wheel_xs:
        cylinder(f"{side:+d} crank pin", (x, side * 0.83, wheel_z), 0.065, 0.065, IRON, wheel_rotation, vertices=32, bevel=0.012)

# Boiler, front smokebox, and decorative bands.
cylinder("Long crimson boiler", (-0.16, 0.0, 1.86), 0.58, 3.05, RED, (0.0, math.pi / 2, 0.0), vertices=64, bevel=0.025)
cylinder("Front smokebox", (-1.72, 0.0, 1.86), 0.60, 0.25, IRON, (0.0, math.pi / 2, 0.0), vertices=64, bevel=0.025)
torus("Smokebox brass rim", (-1.86, 0.0, 1.86), 0.52, 0.035, BRASS, (0.0, math.pi / 2, 0.0))
for x in (-1.15, -0.82, 0.82, 1.13):
    torus(f"Boiler band {x:+.2f}", (x, 0.0, 1.86), 0.575, 0.025, BRASS, (0.0, math.pi / 2, 0.0))

# Tall chimney, steam dome, and whistle.
cylinder("Chimney foot", (-1.08, 0.0, 2.43), 0.29, 0.16, IRON, bevel=0.025)
bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.21, radius2=0.31, depth=0.62, location=(-1.08, 0.0, 2.82))
chimney = bpy.context.object
chimney.name = "Tapered chimney"
assign(chimney, IRON)
for face in chimney.data.polygons:
    face.use_smooth = abs(face.normal.z) < 0.5
cylinder("Chimney brass lip", (-1.08, 0.0, 3.13), 0.32, 0.09, BRASS, bevel=0.018)
cylinder("Chimney dark opening", (-1.08, 0.0, 3.18), 0.235, 0.018, IRON_DARK)
# Dome base ring and rounded dome.
torus("Steam dome base ring", (0.40, 0.0, 2.39), 0.235, 0.035, BRASS)
bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1.0, location=(0.40, 0.0, 2.49))
dome = bpy.context.object
dome.name = "Steam dome"
dome.scale = (0.235, 0.235, 0.30)
assign(dome, RED)
for face in dome.data.polygons:
    face.use_smooth = True
cylinder("Brass whistle", (0.89, 0.0, 2.48), 0.075, 0.26, BRASS, bevel=0.012)

# Cab floor, sidewalls, rear wall, and roof.
cube("Cab floor", (1.86, 0.0, 1.48), (1.28, 1.22, 0.16), RED_DARK, 0.035)
cube("Cab near side", (1.86, -0.60, 2.08), (1.28, 0.12, 1.12), RED, 0.035)
cube("Cab far side", (1.86, 0.60, 2.08), (1.28, 0.12, 1.12), RED, 0.035)
cube("Cab rear wall", (2.49, 0.0, 2.08), (0.12, 1.20, 1.12), RED, 0.035)
cube("Cab roof", (1.86, 0.0, 2.70), (1.55, 1.48, 0.17), RED_DARK, 0.045)
# A dark glazed side window with brass framing gives the cab a readable silhouette.
cube("Cab window glass", (1.90, -0.668, 2.29), (0.58, 0.025, 0.48), GLASS, 0.025)
for x in (1.57, 2.23):
    cube("Cab window upright", (x, -0.688, 2.29), (0.055, 0.035, 0.59), BRASS, 0.012)
for z in (2.00, 2.58):
    cube("Cab window rail", (1.90, -0.688, z), (0.72, 0.035, 0.055), BRASS, 0.012)
cube("Cab front pillar", (1.28, -0.60, 2.08), (0.15, 0.12, 1.12), RED_DARK, 0.025)

# Number plate on the boiler's visible side and raised brass lettering.
cube("Boiler number plate", (-0.20, -0.585, 1.86), (0.78, 0.055, 0.38), IRON_DARK, 0.08)
label_curve = bpy.data.curves.new("Number 07 lettering", type="FONT")
label_curve.body = "07"
label_curve.align_x = "CENTER"
label_curve.align_y = "CENTER"
label_curve.size = 0.29
label_curve.extrude = 0.004
label = bpy.data.objects.new("Raised brass number 07", label_curve)
bpy.context.collection.objects.link(label)
label.location = (-0.20, -0.621, 1.86)
label.rotation_euler = (math.pi / 2, 0.0, 0.0)
assign(label, GOLD)

# Front headlamp: brass casing and a warm glass lens facing the front (-X).
cylinder("Headlamp casing", (-2.00, -0.10, 2.30), 0.19, 0.30, BRASS, (0.0, math.pi / 2, 0.0), bevel=0.025)
cylinder("Headlamp lens", (-2.17, -0.10, 2.30), 0.145, 0.035, LAMP, (0.0, math.pi / 2, 0.0), bevel=0.012)

# Ground plane.
cube("Matte studio floor", (0.0, 0.0, -0.09), (200.0, 200.0, 0.12), GROUND)

# Lighting and orthographic three-quarter camera.
world = bpy.context.scene.world
if world is None:
    world = bpy.data.worlds.new("Locomotive studio world")
    bpy.context.scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.16, 0.21, 0.25, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45


def area_light(name, location, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    light.data.color = color
    light.rotation_euler = (Vector((0.0, 0.0, 1.2)) - light.location).to_track_quat("-Z", "Y").to_euler()
    return light


area_light("Large softbox", (-4.5, -5.5, 8.0), 1150, 5.0, (1.0, 0.78, 0.57))
area_light("Cool fill", (1.5, 4.0, 6.0), 950, 4.0, (0.55, 0.72, 1.0))
area_light("Rear rim light", (4.0, -1.0, 5.5), 800, 3.0, (1.0, 0.43, 0.18))

bpy.ops.object.camera_add(location=(-7.7, -10.5, 6.2))
camera = bpy.context.object
camera.name = "Locomotive portrait camera"
target = Vector((0.0, 0.0, 1.48))
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 9.4
bpy.context.scene.camera = camera

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.render.resolution_x = 1400
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.compression = 18
scene.render.filepath = str(RENDER_PATH)
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.render.image_settings.color_depth = "8"

# Leave the locomotive as the active selection when opened interactively.
bpy.ops.object.select_all(action="DESELECT")
active = bpy.data.objects.get("Long crimson boiler")
if active:
    active.select_set(True)
    bpy.context.view_layer.objects.active = active

bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
bpy.ops.render.render(write_still=True)
print(f"Saved Blender project: {BLEND_PATH}")
print(f"Rendered preview: {RENDER_PATH}")
