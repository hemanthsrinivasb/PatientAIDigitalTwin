"""
Builds the people shown on the digital twin: public/avatars/*.glb, textures and manifest.json.
The results are committed, so this runs only to change them.

    python build_avatars.py <mhbase> <mhpack>

Everything comes from MakeHuman and is CC0 (public domain):
  mhbase  base.obj, default.mhskel, default_weights.mhw, high-poly eyes, the macrodetails targets
          (caucasian-female-old.target, universal-....target) and the eye and mouth expression targets,
          from github.com/makehumancommunity/makehuman, folder makehuman/data
  mhpack  the unpacked "makehuman_system_assets_cc0.zip" from files.makehumancommunity.org

Every figure is dressed. Skin under the clothes is removed from the mesh and blanked in the textures.
"""
import json
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE, PACK = Path(sys.argv[1]), Path(sys.argv[2])
OUT = Path(__file__).resolve().parents[1] / "public" / "avatars"
YEARS = {"toddler": 4, "child": 9, "teen": 15, "adult": 30, "middle": 50, "senior": 74}
FEMALE = {"female": 1.0, "male": 0.0, "neutral": 0.5}
SKIN = {"toddler": "young", "child": "young", "teen": "young", "adult": "young", "middle": "middleage", "senior": "old"}
TEE, SHIRT, JACKET, FITTED = "male_casualsuit06", "male_casualsuit03", "male_casualsuit05", "female_casualsuit01"
# outfit, colour of the top (None keeps the original pattern), shoes, hair, hair colour, eyebrows
LOOKS = {
    ("toddler", "female"): (TEE, "#f2a33c", "shoes05", "short03", "#3a2519", "eyebrow007"),
    ("toddler", "male"): (TEE, "#2fa98c", "shoes06", "short02", "#2f2018", "eyebrow007"),
    ("toddler", "neutral"): (TEE, "#6f66e8", "shoes05", "short03", "#33221a", "eyebrow007"),
    ("child", "female"): (TEE, "#e0528a", "shoes05", "bob02", "#3a2519", "eyebrow007"),
    ("child", "male"): (TEE, "#4f7df0", "shoes06", "short02", "#261a14", "eyebrow010"),
    ("child", "neutral"): (TEE, "#2fa98c", "shoes05", "short03", "#33221a", "eyebrow010"),
    ("teen", "female"): (TEE, "#7a6cf0", "shoes05", "long01", "#33201a", "eyebrow010"),
    ("teen", "male"): (TEE, "#e5733f", "shoes06", "short01", "#1f1713", "eyebrow001"),
    ("teen", "neutral"): (TEE, "#3aa6b9", "shoes06", "short03", "#2b1d18", "eyebrow010"),
    ("adult", "female"): (FITTED, "#d6467c", "shoes05", "long01", "#5a3423", "eyebrow010"),
    ("adult", "male"): (TEE, "#5a52d0", "shoes06", "short02", "#231813", "eyebrow001"),
    ("adult", "neutral"): (TEE, "#2f8f9d", "shoes05", "short03", "#2b1d18", "eyebrow010"),
    ("middle", "female"): (FITTED, "#3f8f7a", "shoes05", "bob02", "#4a3126", "eyebrow010"),
    ("middle", "male"): (SHIRT, None, "shoes01", "short04", "#3b3230", "eyebrow001"),
    ("middle", "neutral"): (SHIRT, None, "shoes01", "short03", "#46352e", "eyebrow010"),
    ("senior", "female"): (SHIRT, "#a26bb5", "shoes01", "bob02", "#d9d6d8", "eyebrow007"),
    ("senior", "male"): (JACKET, None, "shoes01", "short04", "#cfcdd0", "eyebrow001"),
    ("senior", "neutral"): (JACKET, None, "shoes01", "short02", "#cfcdd0", "eyebrow010"),
}
FINGERS = [f"finger{f}-{j}.{s}" for f in range(1, 6) for j in (1, 2, 3) for s in "LR"]
KEEP = ["root", "spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "neck02", "neck03", "head", "eye.L", "eye.R",
        *(f"{b}.{s}" for s in "LR" for b in ("clavicle", "shoulder01", "upperarm01", "upperarm02", "lowerarm01", "lowerarm02",
                                            "wrist", "upperleg01", "upperleg02", "lowerleg01", "lowerleg02", "foot")), *FINGERS]
# Always under clothes, whatever the outfit.
COVERED = ("spine02", "spine03", "spine04", "spine05", "root", "pelvis", "breast", "upperleg", "foot", "toe")


def read_obj(path):
    points, uvs, faces, group = [], [], [], ""
    for line in open(path, encoding="utf-8"):
        part = line.split()
        if not part:
            continue
        if part[0] == "v":
            points.append([float(x) for x in part[1:4]])
        elif part[0] == "vt":
            uvs.append([float(x) for x in part[1:3]])
        elif part[0] == "g":
            group = part[1]
        elif part[0] == "f":
            corners = [[int(x) - 1 for x in c.split("/")[:2]] for c in part[1:]]
            faces.append((group, corners))
    return np.array(points), np.array(uvs), faces


@lru_cache(None)
def target(name):
    move = np.zeros_like(POINTS)
    for line in open(BASE / name, encoding="utf-8"):
        part = line.split()
        if part and part[0].isdigit():
            move[int(part[0])] = [float(x) for x in part[1:4]]
    return move


POINTS, UVS, FACES = read_obj(BASE / "base.obj")
SKELETON = json.load(open(BASE / "default.mhskel", encoding="utf-8"))
BONES, JOINTS = SKELETON["bones"], SKELETON["joints"]


def kept(bone):
    while bone not in KEEP:
        bone = BONES[bone]["parent"]
        if bone is None:
            return "root"
    return bone


def _weights():
    raw = json.load(open(BASE / "default_weights.mhw", encoding="utf-8"))["weights"]
    table, covered = np.zeros((len(POINTS), len(KEEP))), np.zeros(len(POINTS))
    for bone, pairs in raw.items():
        for i, w in pairs:
            table[i, KEEP.index(kept(bone))] += w
            if bone.startswith(COVERED):
                covered[i] += w
    total = np.maximum(table.sum(1, keepdims=True), 1e-9)
    return table / total, covered / total[:, 0]


WEIGHTS, HIDDEN = _weights()


def body(stage, gender):
    """The age and gender shape. Ancestry is an even mix, so the figure suggests none in particular."""
    age, f = (YEARS[stage] - 1) / 48 if YEARS[stage] < 25 else 0.5 + (YEARS[stage] - 25) / 130, FEMALE[gender]
    ages = {"baby": max(0, 1 - age / 0.1875), "child": age / 0.1875 if age < 0.1875 else max(0, (0.5 - age) / 0.3125),
            "young": max(0, (age - 0.1875) / 0.3125) if age <= 0.5 else (1 - age) * 2, "old": max(0, age * 2 - 1)}
    shape = POINTS.copy()
    for sex, share in (("female", f), ("male", 1 - f)):
        for name, w in ages.items():
            if share * w == 0:
                continue
            for people in ("caucasian", "asian", "african"):
                shape += share * w / 3 * target(f"{people}-{sex}-{name}.target")
            shape += share * w * target(f"universal-{sex}-{name}-averagemuscle-averageweight.target")
    # A hint of a smile and lifted brows: the neutral MakeHuman face looks stern.
    return shape + 0.22 * target("mouth-corner-puller.target") * (0.6 + ages["young"] * 0.4)


@lru_cache(None)
def clothing(folder, name):
    where = BASE if folder == "eyes" else PACK / folder / name
    points, uvs, faces = read_obj(where / f"{name}.obj")
    refs, scales, removed, mode = [], {}, [], None
    for line in open(where / f"{name}.mhclo", encoding="utf-8"):
        part = line.split()
        if not part or part[0].startswith("#"):
            continue
        if part[0] in ("x_scale", "y_scale", "z_scale"):
            scales["xyz".index(part[0][0])] = (int(part[1]), int(part[2]), float(part[3]))
        elif part[0] in ("verts", "delete_verts"):
            mode = part[0]
        elif mode == "verts" and part[0].isdigit():
            refs.append([float(x) for x in part] if len(part) > 1 else [int(part[0])] * 3 + [1, 0, 0, 0, 0, 0])
        elif mode == "delete_verts" and part[0].isdigit():
            i = 0
            while i < len(part):
                if i + 2 < len(part) and part[i + 1] == "-":
                    removed += range(int(part[i]), int(part[i + 2]) + 1)
                    i += 3
                else:
                    removed.append(int(part[i]))
                    i += 1
    refs = np.array(refs)
    assert len(refs) == len(points), (name, len(refs), len(points))
    return refs[:, :3].astype(int), refs[:, 3:6], refs[:, 6:9], scales, uvs, faces, set(removed)


def fit(item, shape):
    corners, share, offset, scales = item[:4]
    size = np.array([abs(shape[a, k] - shape[b, k]) / d for k, (a, b, d) in sorted(scales.items())])
    return np.einsum("ij,ijk->ik", share, shape[corners]) + offset * size


def sink(shape, faces, cloth):
    """Pull skin a little inwards where cloth lies on it, so it never shows through."""
    used = np.array(sorted({v for f in faces for v, _ in f}))
    quads = np.array([[v for v, _ in f] for f in faces])
    normals = np.zeros_like(shape)
    across = np.cross(shape[quads[:, 1]] - shape[quads[:, 0]], shape[quads[:, 2]] - shape[quads[:, 0]])
    for k in range(quads.shape[1]):
        np.add.at(normals, quads[:, k], across)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    gap = np.concatenate([np.sqrt(((part[:, None] - cloth[None]) ** 2).sum(-1).min(1)) for part in np.array_split(shape[used], 40)])
    depth = np.zeros((len(shape), 1))
    depth[used, 0] = np.clip(1 - gap / 0.22, 0, 1) ** 0.5 * 0.1
    return -normals * depth


def tuck(points, joints):
    """Comb a fringe aside: these styles hang over one eye, which hides the face."""
    points = points.copy()
    eye = (joints["eye.L"] + joints["eye.R"]) / 2
    half = abs(joints["eye.L"][0] - joints["eye.R"][0]) / 2
    x, y, z = points.T
    front = np.clip((z - eye[2] + half * 0.9) / (half * 0.9), 0, 1)
    low = np.clip((eye[1] + half * 2.3 - y) / (half * 1.6), 0, 1)
    share = front * low * low * (3 - 2 * low) * (np.abs(x) < half * 2.7)
    side = np.where(x > half * 0.9, 1, -1)
    points[:, 0] += share * (side * half * (2.35 + 0.1 * np.abs(x) / half) - x)
    points[:, 2] += share * (eye[2] - half * 0.75 - z)
    return points


def mesh(points, uvs, faces, weights, morphs=()):
    """Split corners by (vertex, uv), triangulate, and give smooth normals."""
    index, corners, triangles = {}, [], []
    for face in faces:
        ids = []
        for v, t in face:
            if (v, t) not in index:
                index[v, t] = len(corners)
                corners.append((v, t))
            ids.append(index[v, t])
        triangles += [(ids[0], ids[k], ids[k + 1]) for k in range(1, len(ids) - 1)]
    corners, triangles = np.array(corners), np.array(triangles)
    v = corners[:, 0]
    # Normals per point, not per corner, so a texture seam stays invisible.
    normals, flat = np.zeros_like(points), v[triangles]
    across = np.cross(points[flat[:, 1]] - points[flat[:, 0]], points[flat[:, 2]] - points[flat[:, 0]])
    for k in range(3):
        np.add.at(normals, flat[:, k], across)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    w = weights[v]
    top = np.argsort(-w, axis=1)[:, :4]
    strength = np.take_along_axis(w, top, 1)
    strength = np.round(strength / strength.sum(1, keepdims=True) * 255)
    strength[:, 0] += 255 - strength.sum(1)
    return {"position": points[v], "normal": normals[v], "uv": uvs[corners[:, 1]] * [1, -1] + [0, 1], "joints": top,
            "weights": strength, "index": triangles, "morphs": [m[v] for m in morphs]}


def write_glb(path, meshes, joints):
    data, views, accessors = bytearray(), [], []

    def add(array, kind, component, usage=None, bounds=False, normalized=False):
        while len(data) % 4:
            data.append(0)
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": array.nbytes, **({"target": usage} if usage else {})})
        data.extend(array.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": component, "count": len(array.reshape(-1, {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[kind])), "type": kind,
                          **({"normalized": True} if normalized else {}), **({"min": array.min(0).tolist(), "max": array.max(0).tolist()} if bounds else {})})
        return len(accessors) - 1

    def signed(vectors):
        return np.pad(np.clip(np.round(vectors * 127), -127, 127).astype(np.int8), ((0, 0), (0, 1)))

    nodes, order = [], {b: i for i, b in enumerate(KEEP)}
    for bone in KEEP:
        up = BONES[bone]["parent"]
        up = kept(up) if up else None
        # Names without dots: three.js removes them. No rotation, so every bone turns around the world axes.
        nodes.append({"name": bone.replace(".", "_"), "translation": (joints[bone] - (joints[up] if up else 0)).tolist()})
        if up:
            nodes[order[up]].setdefault("children", []).append(order[bone])
    inverse = np.tile(np.eye(4), (len(KEEP), 1, 1))
    for i, bone in enumerate(KEEP):
        inverse[i, 3, :3] = -joints[bone]
    skin = {"joints": list(range(len(KEEP))), "skeleton": 0, "inverseBindMatrices": add(inverse.astype("<f4"), "MAT4", 5126)}
    out, materials = [], []
    for name, m in meshes.items():
        attributes = {"POSITION": add(m["position"].astype("<f4"), "VEC3", 5126, 34962, True)}
        attributes["TEXCOORD_0"] = add(m["uv"].astype("<f4"), "VEC2", 5126, 34962)
        attributes["JOINTS_0"] = add(m["joints"].astype(np.uint8), "VEC4", 5121, 34962)
        attributes["WEIGHTS_0"] = add(m["weights"].astype(np.uint8), "VEC4", 5121, 34962, normalized=True)
        attributes["NORMAL"] = add(m["normal"].astype("<f4"), "VEC3", 5126, 34962)
        part = {"attributes": attributes, "indices": add(m["index"].astype("<u2").reshape(-1), "SCALAR", 5123, 34963), "material": len(materials)}
        entry = {"name": name, "primitives": [part]}
        if m["morphs"]:
            part["targets"] = [{"POSITION": add(t.astype("<f4"), "VEC3", 5126, 34962, True)} for t in m["morphs"]]
            entry.update(weights=[0] * len(m["morphs"]), extras={"targetNames": ["blink", "smile"]})
        materials.append({"name": name})
        out.append(entry)
        nodes.append({"name": f"mesh_{name}", "mesh": len(out) - 1, "skin": 0})
    while len(data) % 4:
        data.append(0)
    scene = [0, *range(len(KEEP), len(nodes))]
    header = json.dumps({"asset": {"version": "2.0", "generator": "build_avatars.py", "copyright": "CC0, from MakeHuman assets"}, "scene": 0, "scenes": [{"nodes": scene}], "nodes": nodes, "meshes": out,
                         "materials": materials, "skins": [skin], "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(data)}]}, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data)) + struct.pack("<II", len(header), 0x4E4F534A) + header + struct.pack("<II", len(data), 0x004E4942) + data)


def landmarks(meshes, joints):
    """Where findings are pinned: a point on the visible surface and the bone it moves with."""
    cloud = np.concatenate([m["position"] for n, m in meshes.items() if n in ("skin", "outfit")])
    j = joints
    tall = j["head"][1] - j["foot.L"][1]
    chest, waist, hip = j["spine01"][1], j["spine03"][1], j["upperleg01.L"][1]
    wide = abs(j["upperarm01.L"][0])
    places = {
        "head": ("head", wide * 0.3, j["eye.L"][1] + 0.034 * tall), "throat": ("neck02", 0, j["neck02"][1]),
        "lungs": ("spine01", -wide * 0.5, chest - 0.02 * tall), "heart": ("spine01", wide * 0.33, chest - 0.045 * tall),
        "liver": ("spine03", -wide * 0.38, waist), "kidney": ("spine04", wide * 0.5, waist - 0.05 * tall),
        "abdomen": ("spine04", 0, (waist + hip) / 2 - 0.01 * tall), "blood": ("lowerarm01.L", *j["lowerarm01.L"][:2]),
        "joints": ("lowerleg01.L", *j["lowerleg01.L"][:2]), "skin": ("lowerarm02.R", *j["lowerarm02.R"][:2]),
    }
    result = {}
    for site, (bone, x, y) in places.items():
        near = np.hypot(cloud[:, 0] - x, cloud[:, 1] - y)
        close = cloud[near < max(0.02 * tall, np.partition(near, 6)[6])]
        spot = np.array([x, y, close[:, 2].max() + 0.006 * tall])
        result[site] = {"bone": bone.replace(".", "_"), "at": np.round((spot - joints[bone]) * 0.1, 4).tolist()}
    return result


def raster(uvs, faces, size, grow):
    """The part of a texture that is actually seen."""
    mask = Image.new("L", (size, size))
    draw = ImageDraw.Draw(mask)
    for face in faces:
        draw.polygon([(uvs[t][0] * size, (1 - uvs[t][1]) * size) for _, t in face], fill=255)
    return mask.filter(ImageFilter.MaxFilter(grow)) if grow else mask


def save(image, name, quality=82):
    path = OUT / "textures" / f"{name}.webp"
    if not path.exists():
        image.save(path, quality=quality, method=4)


def colour(text):
    return np.array([int(text[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def skins(seen, age, sex):
    def load(people):
        return np.asarray(Image.open(next((PACK / "skins" / f"{age}_{people}_{sex}").glob("*.png"))).convert("RGB").resize((1024, 1024), Image.LANCZOS)).astype(float)
    light, warm, dark, mask = load("caucasian"), load("asian"), load("african"), seen > 0
    for tone, mix in {"light": light * 0.5 + warm * 0.36 + dark * 0.14, "medium": (light + warm) * 0.29 + dark * 0.42, "deep": dark * 0.88 + warm * 0.12}.items():
        flat = np.median(mix[mask], axis=0)
        save(Image.fromarray(np.where(mask[..., None], mix, flat).clip(0, 255).astype(np.uint8)), f"skin-{age}-{sex}-{tone}")


def outfit_texture(name, tint):
    item, stem = clothing("clothes", name), f"{name}-{tint[1:]}" if tint else name
    folder = PACK / "clothes" / name
    image = Image.open(folder / f"{name}_diffuse.png").convert("RGB").resize((1024, 1024), Image.LANCZOS)
    if tint:
        # The top becomes one plain colour with the folds of the original (this also removes a printed logo).
        refs, share, uvs, faces = item[0], item[1], item[4], item[5]
        # Above the hip bones on the unshaped body: everything there belongs to the top.
        height = np.einsum("ij,ij->i", share, POINTS[refs][..., 1])
        waist = height.min() + 0.62 * np.ptp(height)
        top = [f for piece in pieces([f for _, f in faces]) if np.mean([height[v] for g in piece for v, _ in g]) > waist for f in piece]
        mask = np.asarray(raster(uvs, top, 1024, 13))[..., None] / 255
        shade = np.asarray(Image.open(folder / f"{name}_ao.png").convert("L").resize((1024, 1024), Image.LANCZOS))[..., None] / 255
        cloth = colour(tint) * 255 * (0.35 + 0.65 * shade)
        image = Image.fromarray((np.asarray(image) * (1 - mask) + cloth * mask).clip(0, 255).astype(np.uint8))
    save(image, stem)
    normal = folder / f"{name}_normal.png"
    if normal.exists():
        save(Image.open(normal).convert("RGB").resize((1024, 1024), Image.LANCZOS), f"{name}-normal", 88)


def pieces(faces):
    """Connected parts of a mesh, such as a shirt and the trousers below it."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for face in faces:
        for v, _ in face[1:]:
            parent[find(v)] = find(face[0][0])
    groups = {}
    for face in faces:
        groups.setdefault(find(face[0][0]), []).append(face)
    return list(groups.values())


def cutout(path, name, size, grey=False):
    image = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    if grey:
        # Strands without a colour of their own: the page multiplies in the hair colour.
        pixels = np.asarray(image).astype(float)
        tone, alpha = pixels[..., :3].mean(-1), pixels[..., 3]
        tone = tone / max(np.percentile(tone[alpha > 128], 92), 1) * 235
        image = Image.fromarray(np.dstack([np.repeat(tone.clip(0, 255)[..., None], 3, 2), alpha]).astype(np.uint8), "RGBA")
    save(image, name, 86)


def plain(path, name):
    save(Image.open(path).convert("RGB").resize((512, 512), Image.LANCZOS), name)


def person(key):
    """One figure: its .glb, its manifest entry and the skin it leaves visible."""
    stage, gender = key
    wear, tint, shoe, hair, hair_colour, brow = LOOKS[key]
    shape = body(stage, gender)
    joints = {b: shape[JOINTS[BONES[b]["head"]]].mean(0) for b in KEEP}
    blink = target("eye-left-closure.target") + target("eye-right-closure.target")
    poses = [shape + blink, shape + 0.55 * target("mouth-corner-puller.target")]
    items = {"outfit": clothing("clothes", wear), "shoes": clothing("clothes", shoe), "hair": clothing("hair", hair),
             "eyes": clothing("eyes", "high-poly"), "brows": clothing("eyebrows", brow), "lashes": clothing("eyelashes", "eyelashes02")}
    gone = items["outfit"][6] | items["shoes"][6]
    faces = [f for g, f in FACES if g == "body" and not all(v in gone for v, _ in f) and max(HIDDEN[v] for v, _ in f) < 0.55]
    meshes = {"skin": mesh(shape + sink(shape, faces, fit(items["outfit"], shape)), UVS, faces, WEIGHTS, [p - shape for p in poses])}
    for name, item in items.items():
        points = fit(item, shape)
        if hair in ("bob02", "short03") and name == "hair":
            points = tuck(points, joints)
        if name in ("hair", "brows", "lashes"):   # rigid with the head
            weights = np.eye(len(KEEP))[np.full(len(points), KEEP.index("head"))]
        else:
            weights = np.einsum("ij,ijk->ik", item[1].clip(0, 1), WEIGHTS[item[0]])
            weights /= np.maximum(weights.sum(1, keepdims=True), 1e-9)
        morphs = [fit(item, p) - points for p in poses] if name == "lashes" else ()
        meshes[name] = mesh(points, item[4], [f for _, f in item[5]], weights, morphs)
    ground = np.array([0, min(m["position"][:, 1].min() for m in meshes.values()), 0])
    joints = {b: p - ground for b, p in joints.items()}
    for m in meshes.values():
        m["position"] = m["position"] - ground
    places = landmarks(meshes, joints)
    for m in meshes.values():   # decimetres to metres
        m["position"], m["morphs"] = m["position"] * 0.1, [t * 0.1 for t in m["morphs"]]
    write_glb(OUT / f"{stage}-{gender}.glb", meshes, {b: p * 0.1 for b, p in joints.items()})
    entry = {
        "height": round(float(max(m["position"][:, 1].max() for m in meshes.values())), 3), "outfit": f"{wear}-{tint[1:]}" if tint else wear,
        "normal": f"{wear}-normal", "shoes": shoe, "hair": hair, "hairColour": hair_colour, "brows": brow,
        "skin": f"skin-{SKIN[stage]}-{'male' if gender == 'male' else 'female'}", "sites": places}
    print(stage, gender, entry["height"], {n: len(m["position"]) for n, m in meshes.items()}, flush=True)
    return entry, np.asarray(raster(UVS, faces, 1024, 5))


def main():
    (OUT / "textures").mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        built = list(pool.map(person, LOOKS))
        seen = np.maximum.reduce([mask for _, mask in built])
        jobs = [pool.submit(skins, seen, age, sex) for age in ("young", "middleage", "old") for sex in ("female", "male")]
        jobs += [pool.submit(outfit_texture, *x) for x in sorted({(look[0], look[1]) for look in LOOKS.values()}, key=str)]
        jobs += [pool.submit(cutout, PACK / "hair" / h / f"{h}_diffuse.png", h, 1024, True) for h in {look[3] for look in LOOKS.values()}]
        jobs += [pool.submit(cutout, PACK / "eyebrows" / b / f"{b}.png", b, 256, True) for b in {look[5] for look in LOOKS.values()}]
        jobs += [pool.submit(plain, PACK / "clothes" / x / f"{x}_diffuse.png", x) for x in {look[2] for look in LOOKS.values()}]
        jobs += [pool.submit(cutout, PACK / "eyes" / "materials" / "brown_eye.png", "eyes", 512), pool.submit(cutout, PACK / "eyelashes" / "eyelashes02" / "eyelashes02.png", "lashes", 256)]
        for job in jobs:
            job.result()
    manifest = {f"{stage}-{gender}": entry for (stage, gender), (entry, _) in zip(LOOKS, built)}
    (OUT / "manifest.json").write_text(json.dumps(manifest, separators=(",", ":")))


if __name__ == "__main__":
    main()
