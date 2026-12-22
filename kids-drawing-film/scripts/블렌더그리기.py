# 블렌더 안에서 도는 스크립트. 미리보기.py가 적어 둔 상자 자리(컷NN.npz)를 읽어 그림자 있는 장면으로 그린다. 직접 돌리지 않는다
import sys
import bpy
import numpy as np
from mathutils import Vector
from pathlib import Path

W, H = 1280, 720; 면 = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]
펴기 = lambda c: tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c)          # 화면 색을 블렌더가 쓰는 색으로 바꾼다

def 칠(c, 재질):                              # 색마다 무광 재질 하나
    if c not in 재질: m = bpy.data.materials.new("색"); m.use_nodes = True; q = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); q.inputs["Base Color"].default_value = (*펴기(c), 1); q.inputs["Roughness"].default_value = 1; 재질[c] = m
    return 재질[c]

def 한컷(p):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; d = np.load(p); 점, 색, 자리, 봄, 화각 = d["점"], d["색"], d["자리"], d["봄"], d["화각"]
    S.render.engine = "BLENDER_EEVEE"; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = W, H, 100; S.render.image_settings.file_format = "PNG"; S.render.image_settings.compression = 10; S.view_settings.view_transform = "Standard"; S.eevee.taa_render_samples = 5
    S.world = bpy.data.worlds.new("하늘"); S.world.use_nodes = True; B = S.world.node_tree.nodes; 빛길, 하늘, 은은, 섞기, 나감표 = (B.new(f"ShaderNode{k}") for k in ("LightPath", "Background", "Background", "MixShader", "OutputWorld")); L = S.world.node_tree.links
    하늘.inputs[0].default_value = (*펴기(d["하늘"]), 1); 은은.inputs[0].default_value = (1, 1, 1, 1); 은은.inputs[1].default_value = .75      # 보이는 하늘색과 물건을 비추는 은은한 빛을 따로 둔다
    L.new(빛길.outputs["Is Camera Ray"], 섞기.inputs[0]); L.new(은은.outputs[0], 섞기.inputs[1]); L.new(하늘.outputs[0], 섞기.inputs[2]); L.new(섞기.outputs[0], 나감표.inputs[0]); 나감표.is_active_output = True
    해 = bpy.data.lights.new("해", "SUN"); 해.energy, 해.angle = 1.6, .15; O = bpy.data.objects.new("해", 해); O.rotation_euler = Vector((.3, .55, -.8)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(O); 재질 = {}
    상자들 = []
    for i, c in enumerate(색):
        m = bpy.data.meshes.new(f"상자{i}"); m.from_pydata(점[0, i].tolist(), [], 면); o = bpy.data.objects.new(f"상자{i}", m); m.materials.append(칠(tuple(c), 재질)); S.collection.objects.link(o); 상자들.append(m)
    cam = bpy.data.cameras.new("카메라"); cam.sensor_fit, cam.clip_start, cam.clip_end = "HORIZONTAL", .05, 300; C = bpy.data.objects.new("카메라", cam); S.collection.objects.link(C); S.camera = C
    나감 = p.with_suffix(""); 나감.mkdir(exist_ok=True)
    for f in range(len(점)):
        for m, v in zip(상자들, 점[f]): m.vertices.foreach_set("co", v.ravel().astype(np.float32)); m.update()
        C.location = 자리[f]; C.rotation_euler = (Vector(봄[f]) - Vector(자리[f])).to_track_quat("-Z", "Y").to_euler(); cam.angle = float(np.radians(화각[f]))
        S.render.filepath = str(나감 / f"{f:04d}.png"); bpy.ops.render.render(write_still=True)

for p in sys.argv[sys.argv.index("--") + 1:]: 한컷(Path(p))
