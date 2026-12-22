"""Paper doll: which layers are drawn behind the body, and in which ways.

The held pieces are drawn for one order (paperdoll_behind.txt, a line "look: ways", or "look: ways / ways on a mount");
this writes it into the client's table. The worn pieces and the looks the list does
not name keep what the table says.

    python3 tools/spriter/paperdoll_behind.py modules/game_paperdolls/equipment_layers.lua [--check]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROW = re.compile(r"^(    \{ look = (\d+), .*?priority = -?\d+)(?:, behind = \{[^}]*\})?(?:, behindMounted = \{[^}]*\})?( \},)\s*$")


def lists():
    out = {}
    for line in open(os.path.join(HERE, "paperdoll_behind.txt"), encoding="ascii"):
        if line.strip() and not line.startswith("#"):
            look, ways = line.split(":")
            out[int(look)] = [sorted(int(way) for way in part.split()) for part in ways.split("/")]
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    wanted, seen, rows = lists(), set(), []
    old = open(args[0], encoding="latin-1", newline="").read()
    for line in old.split("\n"):
        row = ROW.match(line)
        if row and int(row[2]) in wanted:
            ways = wanted[int(row[2])]
            seen.add(int(row[2]))
            line = row[1]
            for name, part in zip(("behind", "behindMounted"), ways):
                line += ", %s = { %s }" % (name, ", ".join(map(str, part))) if part else ""
            line += row[3]
        rows.append(line)
    new = "\n".join(rows)
    if set(wanted) - seen:
        sys.exit("looks the table does not have: %s" % sorted(set(wanted) - seen))
    if "--check" in sys.argv:
        sys.exit(0 if new == old else "the table does not follow paperdoll_behind.txt")
    open(args[0], "w", encoding="latin-1", newline="").write(new)
    print("%d looks, %d lines changed" % (len(seen), sum(a != b for a, b in zip(old.split("\n"), rows))))


main()
