#!/usr/bin/env python3
"""The Truco row's picture in the Eventos window: three cards of the table's
own deck (modules/game_truco/images/cards) in a fan, at 36 and 72 px."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / 'modules/game_truco/images/cards'
K = 8  # drawn this many times larger, then reduced


def fan(size, cards):
    big = Image.new('RGBA', (size * K, size * K))
    high = int(size * K * 0.7)
    wide = high * 50 // 70
    edge = max(K, size * K // 48)
    for number, angle in cards:
        card = Image.open(CARDS / f'{number}.png').convert('RGBA').resize((wide, high), Image.LANCZOS)
        framed = Image.new('RGBA', (wide + 2 * edge, high + 2 * edge), (24, 18, 14, 255))
        framed.paste(card, (edge, edge), card)
        layer = Image.new('RGBA', big.size)
        layer.paste(framed, ((big.width - framed.width) // 2, (big.height - framed.height) // 2))
        big.alpha_composite(layer.rotate(angle, Image.BICUBIC, center=(big.width / 2, big.height * 0.95)))
    return big.resize((size, size), Image.LANCZOS)


for size in (36, 72):
    fan(size, [(13, 24), (30, 0), (4, -24)]).save(ROOT / f'modules/game_minigame/images/truco{size}.png')
