# The sprites colours.js measures the shaders on, as one picture a list, in cells of 32:
#   python3 samples.py <client folder> <work folder> <out.json>
# reads work/lists.json { name: { "outfits": [ids] } or { "items": [ids] } } and
# writes { name: { width, height, pixels (base64, RGBA) } }.
import base64
import json
import os
import subprocess
import sys

from PIL import Image

root, work, out = sys.argv[1:4]
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(root, "tools", "spriter"))
from tibia_sprites import TibiaSprites  # noqa: E402

subprocess.run(["protoc", "-I", os.path.join(root, "src", "protobuf"), "--python_out=" + work, "appearances.proto"], check=True)
sprites = TibiaSprites(os.path.join(root, "data", "things", "1525"), work)


def outfit(look):
    return sprites.outfit_frame(look, 2)


def item(thing):
    info = sprites.objects[thing].frame_group[0].sprite_info
    return sprites.sprite(info.sprite_id[0])


pictures = {}
for name, wanted in json.load(open(os.path.join(work, "lists.json"))).items():
    cells = [outfit(look) for look in wanted.get("outfits", [])] + [item(thing) for thing in wanted.get("items", [])]
    cells = [cell for cell in cells if cell]
    side = max(max(cell.size) for cell in cells)
    sheet = Image.new("RGBA", (side * len(cells), side), (0, 0, 0, 0))
    for i, cell in enumerate(cells):
        sheet.paste(cell, (i * side, 0))
    pictures[name] = {"width": sheet.width, "height": sheet.height, "pixels": base64.b64encode(sheet.tobytes()).decode()}
json.dump(pictures, open(out, "w"))
