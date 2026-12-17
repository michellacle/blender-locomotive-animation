"""Animate the locomotive smoke-test scene and render a short teaching clip.

Run from this directory with:
    blender --background --python animate_locomotive.py

The engine's X position is keyframed. Wheel spin and connecting-rod motion are
Blender drivers that read that position, so the mechanical motion stays linked.
"""

import math
import os
import subprocess
from pathlib import Path

import bpy
from mathutils import Matrix


OUT_DIR = Path(__file__).resolve().parent
SOURCE_BLEND = OUT_DIR / "locomotive.blend"
ANIMATION_BLEND = OUT_DIR / "locomotive_animation.blend"
VIDEO_PATH = OUT_DIR / "locomotive_animation.mp4"

# Reuse the verified still scene; keep the original project untouched.
bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))
scene = bpy.context.scene

START_X = 0.9
END_X = -0.9
START_FRAME = 1
END_FRAME = 60
FPS = 15
WHEEL_RADIUS = 0.55
CRANK_RADIUS = 0.30
WHEEL_Z = 0.77


def new_empty(name, parent=None, display_type="CIRCLE"):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.empty_display_type = display_type
    obj.empty_display_size = 0.38
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def parent_keep_world(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = world


def add_material(name, color, roughness=0.85):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    return mat


STEAM = add_material("Soft silver steam", (0.58, 0.68, 0.74), 0.9)
BRASS = bpy.data.materials.get("Warm polished brass")
if BRASS is None:
    BRASS = add_material("Warm polished brass", (0.72, 0.38, 0.085), 0.3)

# A master empty gives the whole locomotive one clear, editable motion control.
controller = new_empty("TRAIN CONTROL — keyframe X to move", display_type="ARROWS")
controller["lesson"] = "Keyframed X position drives travel; child wheel drivers read it."

track_prefixes = ("Oak sleeper", "Steel rail", "Matte studio floor")
train_parts = []
for obj in list(scene.objects):
    if obj.type not in {"MESH", "CURVE", "FONT"}:
        continue
    if obj.name.startswith(track_prefixes):
        continue
    train_parts.append(obj)
    parent_keep_world(obj, controller)

# The controller eases into and out of the pass using Blender's default
# Bezier keyframe interpolation. Drivers below derive wheel angle from its X.
controller.location.x = START_X
controller.keyframe_insert(data_path="location", index=0, frame=START_FRAME)
controller.location.x = END_X
controller.keyframe_insert(data_path="location", index=0, frame=END_FRAME)


def add_controller_driver(obj, data_path, index, expression):
    curve = obj.driver_add(data_path, index)
    driver = curve.driver
    driver.type = "SCRIPTED"
    variable = driver.variables.new()
    variable.name = "train_x"
    variable.type = "TRANSFORMS"
    target = variable.targets[0]
    target.id = controller
    target.transform_type = "LOC_X"
    target.transform_space = "WORLD_SPACE"
    driver.expression = expression
    return curve


def make_local_spoke(name, parent, location, rotation, dimensions):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, rotation)
    obj.scale = dimensions
    obj.data.materials.append(BRASS)
    bevel = obj.modifiers.new("Rounded spoke edges", "BEVEL")
    bevel.width = 0.012
    bevel.segments = 2
    obj.modifiers.new("Spoke normals", "WEIGHTED_NORMAL")
    return obj


def make_local_pin(name, parent, location):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=0.075,
        depth=0.07,
        location=(0.0, 0.0, 0.0),
    )
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.location = location
    obj.data.materials.append(BRASS)
    for face in obj.data.polygons:
        face.use_smooth = abs(face.normal.z) < 0.5
    bevel = obj.modifiers.new("Crank pin edge", "BEVEL")
    bevel.width = 0.01
    bevel.segments = 2
    return obj


# Each wheel has a stationary axle-oriented pivot and a spinning child control.
# The wheel meshes, brass rings, hubs, and rods are easy to inspect separately.
for side in (-1, 1):
    for number in (1, 2, 3):
        wheel_name = f"{side:+d} wheel {number}"
        wheel = bpy.data.objects.get(wheel_name)
        if wheel is None:
            raise RuntimeError(f"Expected wheel is missing: {wheel_name}")

        wheel_local = wheel.matrix_local.copy()
        base_rotation = wheel_local.to_quaternion()
        wheel["lesson"] = "This wheel object is the axle pivot; its quaternion is driven by train travel."

        attached_names = (
            f"{side:+d} brass wheel rim {number}",
            f"{side:+d} wheel hub {number}",
            f"{side:+d} hub ring {number}",
        )
        for attached_name in attached_names:
            part = bpy.data.objects.get(attached_name)
            if part is None:
                raise RuntimeError(f"Expected wheel detail is missing: {attached_name}")
            relative_transform = wheel_local.inverted() @ part.matrix_local
            part.parent = wheel
            part.matrix_parent_inverse = Matrix.Identity(4)
            part.matrix_basis = relative_transform

        # Brass spokes make the rotation legible; the solid dark wheel remains
        # underneath, so the simple model still reads clearly as a toy engine.
        for spoke_index in range(6):
            angle = spoke_index * (2.0 * math.pi / 6.0)
            radial_center = 0.315
            local_x = -radial_center * math.sin(angle)
            local_y = radial_center * math.cos(angle)
            make_local_spoke(
                f"Spoke {side:+d}/{number}/{spoke_index + 1}",
                wheel,
                (local_x, local_y, 0.145),
                angle,
                (0.072, 0.40, 0.035),
            )

        # Off-center crank pins orbit with the spokes; rods follow via drivers.
        make_local_pin(
            f"Orbital crank pin {side:+d}/{number}",
            wheel,
            (0.0, CRANK_RADIUS, 0.185),
        )

        wheel.rotation_mode = "QUATERNION"
        wheel.rotation_quaternion = base_rotation
        angle_expr = f"-({side}) * (train_x - ({START_X})) / ({WHEEL_RADIUS})"
        half_angle_expr = f"0.5 * ({angle_expr})"
        quaternion_expressions = (
            f"({base_rotation.w}) * cos({half_angle_expr}) - ({base_rotation.z}) * sin({half_angle_expr})",
            f"({base_rotation.x}) * cos({half_angle_expr}) + ({base_rotation.y}) * sin({half_angle_expr})",
            f"({base_rotation.y}) * cos({half_angle_expr}) - ({base_rotation.x}) * sin({half_angle_expr})",
            f"({base_rotation.z}) * cos({half_angle_expr}) + ({base_rotation.w}) * sin({half_angle_expr})",
        )
        for component, expression in enumerate(quaternion_expressions):
            add_controller_driver(wheel, "rotation_quaternion", component, expression)

    # The connecting rod's X/Z offsets are derived from the circular crank path.
    rod = bpy.data.objects.get(f"{side:+d} connecting rod")
    if rod is None:
        raise RuntimeError(f"Expected connecting rod is missing on side {side}")
    rod.location.x = 0.0
    rod.location.y = side * 0.78
    rod.location.z = WHEEL_Z + CRANK_RADIUS
    angle_expr = f"-({side}) * (train_x - ({START_X})) / ({WHEEL_RADIUS})"
    add_controller_driver(rod, "location", 0, f"-({CRANK_RADIUS}) * sin({angle_expr})")
    add_controller_driver(
        rod,
        "location",
        2,
        f"({WHEEL_Z}) + ({CRANK_RADIUS}) * cos({angle_expr})",
    )
    rod["lesson"] = "Rod position follows the crank circle using sine and cosine drivers."

# Four little steam clouds use scale/location keyframes to demonstrate another
# technique: animating a property over time without a physical simulation.
for puff_number, start in enumerate((5, 21, 37, 53), start=1):
    cloud = new_empty(f"Steam puff {puff_number} — animated scale", controller, "SPHERE")
    cloud.location = (-1.08, 0.0, 3.32)
    cloud.scale = (0.001, 0.001, 0.001)

    for lobe_number, (offset, scale) in enumerate(
        (
            ((0.0, 0.0, 0.0), (0.25, 0.25, 0.29)),
            ((0.17, 0.0, 0.09), (0.20, 0.22, 0.22)),
            ((-0.17, 0.0, 0.10), (0.22, 0.23, 0.24)),
        ),
        start=1,
    ):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=24,
            ring_count=16,
            radius=1.0,
            location=(0.0, 0.0, 0.0),
        )
        lobe = bpy.context.object
        lobe.name = f"Steam lobe {puff_number}/{lobe_number}"
        lobe.parent = cloud
        lobe.matrix_parent_inverse = Matrix.Identity(4)
        lobe.location = offset
        lobe.scale = scale
        lobe.data.materials.append(STEAM)
        for face in lobe.data.polygons:
            face.use_smooth = True

    # Key the invisible state at frame 1, then a rise, expansion, and fade.
    cloud.keyframe_insert(data_path="location", index=2, frame=START_FRAME)
    cloud.keyframe_insert(data_path="scale", frame=START_FRAME)
    puff_keys = (
        (start, 3.32, 0.06),
        (start + 3, 3.55, 0.65),
        (start + 9, 3.95, 1.0),
        (start + 16, 4.35, 1.08),
        (start + 23, 4.75, 0.001),
    )
    for frame, height, size in puff_keys:
        cloud.location.z = height
        cloud.scale = (size, size, size)
        cloud.keyframe_insert(data_path="location", index=2, frame=frame)
        cloud.keyframe_insert(data_path="scale", frame=frame)
    cloud["lesson"] = "Location and scale keyframes create a stylized steam puff."

# Timeline labels make it easier to explore the scene in Blender.
scene.timeline_markers.clear()
scene.timeline_markers.new("Depart / keyframes", frame=START_FRAME)
scene.timeline_markers.new("Passing", frame=30)
scene.timeline_markers.new("End of short pass", frame=END_FRAME)
scene.frame_start = START_FRAME
scene.frame_end = END_FRAME
scene.render.fps = FPS
scene.render.fps_base = 1.0
scene.frame_set(START_FRAME)

# Render a compact MP4 preview. The saved .blend remains editable and keeps the
# full animation data; this lower-cost render is meant for experimentation.
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 6
scene.cycles.use_denoising = True
scene.render.use_persistent_data = True
scene.render.resolution_x = 800
scene.render.resolution_y = 572
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 18
FRAME_DIR = OUT_DIR / "locomotive_animation_frames"
FRAME_DIR.mkdir(exist_ok=True)
scene.render.filepath = str(FRAME_DIR / "frame_")
scene.render.use_file_extension = True
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"

bpy.ops.wm.save_as_mainfile(filepath=str(ANIMATION_BLEND))
print(f"Saved editable animation scene: {ANIMATION_BLEND}")
if os.environ.get("LOCOMOTIVE_SETUP_ONLY") == "1":
    print("SETUP_ONLY_OK: scene saved; render skipped")
else:
    print(f"Rendering {END_FRAME - START_FRAME + 1} frames at {FPS} fps")
    bpy.ops.render.render(animation=True)

    # Blender writes an image sequence; FFmpeg packages it as a broadly playable MP4.
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-framerate",
            str(FPS),
            "-start_number",
            str(START_FRAME),
            "-i",
            str(FRAME_DIR / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(VIDEO_PATH),
        ],
        check=True,
    )
    print(f"Animation render complete: {VIDEO_PATH}")
