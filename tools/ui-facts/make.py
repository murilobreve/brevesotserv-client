#!/usr/bin/env python3
"""The small icons a fact of a window is drawn with (gamelib/facts.lua): one
icon for one meaning in every window, so a number needs no words beside it
(the owner, 2026-12-22: "a interface tem que falar por si so").

Drawn here pixel by pixel, 13x13 with a dark outline, as the game's own
experience, gold and charm icons they stand beside.

    python3 -I tools/ui-facts/make.py     # writes data/images/ui/facts/*.png
"""
import os
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'images', 'ui', 'facts')
PAL = {
    '#': '#141210', 'w': '#f0ece0', 'g': '#c4bca8', 'd': '#857c6a',
    'b': '#b9793c', 'B': '#7d4a22', 'y': '#f3c25a', 'Y': '#b98528',
    'r': '#f0604f', 'R': '#a8322b', 'o': '#f7a55f', 'O': '#b3642a',
    'e': '#60e060', 'E': '#2f8f3c', 'c': '#68d8d0', 'C': '#2b8b90',
    'p': '#b79bf5', 'P': '#6d4fc0', 's': '#d2d6da', 'S': '#8a9198',
}
ICONS = {
    # kills
    'kills': '''
.............
...#######...
..#wwwwwgg#..
.#wwwwwwwgg#.
.#w##ww##wg#.
.#w##ww##wg#.
.#wwww#wwgg#.
..#gww#wgg#..
...#wwwwg#...
...#w#w#g#...
...#g#g#d#...
....#####....
.............''',
    # a clock that runs
    'time': '''
....#####....
..##wwwww##..
.#www#wwwwg#.
.#www#wwwwg#.
#wwww#wwwwgg#
#wwww#wwwwgg#
#wwww####wgg#
#wwwwwwwwwgg#
.#wwwwwwwgg#.
.#wwwwwwggg#.
..##ggggg##..
....#####....
.............''',
    # a task's boxes
    'box': '''
.............
.###########.
#bbbbb#bbbbB#
#b###b#b###B#
#bbbbb#bbbbB#
#############
#Bbbb#y#bbBB#
#bbbb###bbbB#
#bBbbbbbbBbB#
#bbbbbbbbbbB#
#BBBBBBBBBBB#
.###########.
.............''',
    # experience counted in levels
    'level': '''
......#......
.....#e#.....
....#eee#....
...#eeeeE#...
..#eee#eeE#..
.#eee#e#eeE#.
.#ee#eee#eE#.
..##eeeeE##..
..#eee#eeE#..
.#eee#.#eeE#.
.#eE#...#eE#.
..##.....##..
.............''',
    # what can go wrong
    'risk': '''
......#......
.....#o#.....
.....#o#.....
....#ooo#....
....#o#o#....
...#oo#oo#...
...#oo#oo#...
..#ooo#ooO#..
..#ooooooO#..
.#oooo#oooO#.
.#ooooooooO#.
.###########.
.............''',
    'lock': '''
....#####....
...#SSSSS#...
..#S#####S#..
..#S#...#S#..
..#S#...#S#..
.###########.
.#yyyyyyyyY#.
.#yyyy#yyyY#.
.#yyyy#yyyY#.
.#yyyy#yyyY#.
.#yYYYYYYYY#.
.###########.
.............''',
    'done': '''
.............
..........##.
.........#e#.
........#eE#.
.##....#ee#..
#ee#..#eE#...
#eee##ee#....
.#eeeeeE#....
..#eeeE#.....
...#eE#......
....##.......
.............
.............''',
    # a task's relic
    'relic': '''
.............
...#######...
..#cccwwcc#..
.#ccccwwccC#.
#ccccccccccC#
#############
.#ccc#cc#CC#.
..#cc#cc#C#..
...#c#cc##...
....#cc#C#...
.....#cC#....
......#......
.............''',
    # nothing waits: the player's turn
    'boss': '''
.............
.#.........#.
#w#.......#w#
#ww#######wg#
.#wrrrrrrrg#.
..#r##r##r#..
..#r##r##R#..
..#rrrrrrR#..
..#rr#r#rR#..
...#rrrrR#...
...#w#w#w#...
....#.#.#....
.............''',
    'online': '''
.............
.....###.....
....#yyy#....
...#yyyyY#...
...#yyyyY#...
...#yyyyY#...
....#yYY#....
..###yyY###..
.#yyyyyyyyY#.
#yyyyyyyyyyY#
#yyyyyyyyYYY#
.###########.
.............''',
    'party': '''
.............
...###.###...
..#yy###ss#..
..#yy#s#ss#..
...###s###...
.###yy#sss##.
#yyyyy#sssSS#
#yyyyy#sssSS#
#yyyyY#sssSS#
#yyyYY#sSSSS#
.###########.
.............
.............''',
    'health': '''
.............
..###...###..
.#rrr#.#rrR#.
#rwrrr#rrrrR#
#rwrrrrrrrrR#
#rrrrrrrrrrR#
.#rrrrrrrrR#.
..#rrrrrrR#..
...#rrrrR#...
....#rrR#....
.....#R#.....
......#......
.............''',
    # loot
    'loot': '''
.............
....#####....
.....#b#.....
....#bbb#....
...#bbybB#...
..#bbyyybB#..
.#bbbybbbbB#.
.#bbbyyybbB#.
.#bbbbbybbB#.
.#bbbyyybbB#.
.#BbbbybBBB#.
..#########..
.............''',
    'star': '''
......#......
.....#y#.....
.....#y#.....
.####yyY####.
#yyyyyyyyyyY#
.#yyyyyyyyY#.
..#yyyyyyY#..
...#yyyyY#...
..#yyyyyyY#..
..#yyY#yyY#..
.#yY##.##yY#.
.##.......##.
.............''',
}


def rgba(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), 255)


os.makedirs(OUT, exist_ok=True)
for name, drawing in ICONS.items():
    rows = drawing.strip('\n').split('\n')
    assert len(rows) == 13 and all(len(r) == 13 for r in rows), (name, [len(r) for r in rows])
    im = Image.new('RGBA', (13, 13), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != '.':
                im.putpixel((x, y), rgba(PAL[c]))
    im.save(os.path.join(OUT, name + '.png'))
