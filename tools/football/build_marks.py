"""The football event's marks, white so the client can tint them: mark.png, the ring round the feet of who gets the
ball, aim.png, where a shot goes, and glow.png, the trail of a ball on fire (modules/game_minigame/images; football.lua, drawMark and drawAim)."""
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../modules/game_minigame/images")
K = 8  # drawn this many times bigger, then made small
INK, WHITE = (0, 0, 0, 160), (255, 255, 255, 255)


def save(big, name):
    big.resize((big.width // K, big.height // K), Image.LANCZOS).save(os.path.join(OUT, name), optimize=True)


ring = Image.new("RGBA", (52 * K, 34 * K))
draw = ImageDraw.Draw(ring)
for inset, width, colour in ((0, 5, INK), (1, 3, WHITE)):
    box = (inset * K, inset * K, (52 - inset) * K - 1, (34 - inset) * K - 1)
    for start in (20, 110, 200, 290):
        draw.arc(box, start, start + 50, fill=colour, width=width * K)
save(ring, "mark.png")

aim = Image.new("RGBA", (32 * K, 32 * K))
draw = ImageDraw.Draw(aim)
for grow, colour in ((1, INK), (0, WHITE)):
    draw.ellipse([(6 - grow) * K, (6 - grow) * K, (26 + grow) * K, (26 + grow) * K], outline=colour, width=(3 + 2 * grow) * K)
    for (x1, y1), (x2, y2) in (((14.5, 0), (17.5, 9)), ((14.5, 23), (17.5, 32)), ((0, 14.5), (9, 17.5)), ((23, 14.5), (32, 17.5))):
        draw.rectangle([(x1 - grow) * K, (y1 - grow) * K, (x2 + grow) * K, (y2 + grow) * K], fill=colour)
save(aim, "aim.png")

glow = Image.new("RGBA", (32, 32), (255, 255, 255, 0))
for y in range(32):
    for x in range(32):
        far = min(1, ((x - 15.5) ** 2 + (y - 15.5) ** 2) ** 0.5 / 15)
        glow.putpixel((x, y), (255, 255, 255, int(255 * (1 - far * far) ** 1.5)))
glow.save(os.path.join(OUT, "glow.png"), optimize=True)
