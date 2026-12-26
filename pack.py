from pathlib import Path
import json
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def components(i, roads):
    return {
        "minecraft:material_instances": {
            "*": {"texture": f"ldy_{i}", "render_method": "opaque"}
        },
        "minecraft:transformation": {
            "rotation": [0, -90 if roads[i][2].endswith("n") else 0, 0]
        },
    }


def build(output=None):
    src = ROOT / "assets"
    files = {p.relative_to(src).as_posix(): p.read_bytes()
             for p in src.rglob("*") if p.is_file() and not p.name.startswith("page")}
    roads = read(ROOT / "order.json")
    locked=read(ROOT/'original-order.json')
    if roads[:len(locked)]!=locked:raise ValueError('Historical slot mapping changed')
    atlas = read(src / "RP/textures/terrain_texture.json")
    textures = atlas["texture_data"]
    from custom import inject
    inject(files, textures, ROOT)
    from bus_pack import inject_bus
    inject_bus(files,textures)
    from gb_pack import inject as guides
    guides(files,textures)
    for key in ("nanshuncheng", "qingniannan"):
        files[f"BP/functions/ldsy_{key}.mcfunction"]
        files[f"BP/functions/ldsy_parts/{key}.mcfunction"]
    for i,row in enumerate(roads):
        name,py,axis=row[:3]
        if len(row)!=3 and (len(row)!=4 or row[3] not in (('s','n') if axis.endswith('n') else ('w','e'))):raise ValueError(i)
        if axis not in ("e", "n", "be", "bn") or not name or not py:
            raise ValueError(i)
        textures[f"ldy_{i}"] = {"textures": f"textures/blocks/ldy_{i}"}
    for item in textures.values():
        files["RP/" + item["textures"] + ".png"]
    files["RP/textures/terrain_texture.json"] = json.dumps(atlas, indent=1).encode()
    for start in range(0, len(roads), 8):
        data = read(src / "BP/blocks/nanshuncheng.json")
        block = data["minecraft:block"]
        slots = list(range(min(8, len(roads) - start)))
        block["description"] = {
            "identifier": f"ldsy:road{start // 8}", "menu_category":{"category":"none"}, "states": {"ldsy:slot": slots if len(slots)>1 else [0,1]}
        }
        block["components"].update(components(start, roads))
        block["permutations"] = [
            {"condition": f"q.block_state('ldsy:slot') == {j}",
             "components": components(start + j, roads)} for j in slots[1:]
        ]
        files[f"BP/blocks/road{start // 8}.json"] = json.dumps(data, indent=1).encode()
    files["BP/scripts/index.js"] = ("export const roads=" + json.dumps(roads, ensure_ascii=False)).encode()
    files["BP/scripts/main.js"] = (ROOT / "main.js").read_bytes() + b'\nimport "./bus.js"\nimport "./gb.js"\n'
    out = output or ROOT / "dist"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = Path(tmp) / "LDSign-Glyphs.mcaddon"
        with zipfile.ZipFile(path, "w") as z:
            for key, value in sorted(files.items()):
                if key.endswith(".json"):
                    json.loads(value)
                z.writestr(zipfile.ZipInfo(key), value, zipfile.ZIP_DEFLATED,compresslevel=9)
        with zipfile.ZipFile(path) as z:
            if z.testzip() or set(z.namelist()) != set(files):
                raise ValueError("Archive validation failed")
        path.replace(out / path.name)
    print(len(set(r[0] for r in roads)), len(roads), len(files))


if __name__ == "__main__":
    build()

