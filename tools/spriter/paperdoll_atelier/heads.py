"""Helmets, hats, crowns and masks: the drawing, moved whole with the head."""

import numpy as np

from paperdoll_atelier.item import empty, moved
from paperdoll_atelier.mould import Y, mould, shift


def head(item, pose):
    m, (dx, dy) = mould(pose), shift(pose)
    way = pose[0]
    out = moved(item.grid.get("south" if way == 2 else "north", empty()), dx, dy)
    drawn = out != "."
    hair = item.opt.get("hair", "hide")
    if hair == "under":  # a brim: hair only below it
        out[m["hair"] & ~drawn & (np.cumsum(drawn[::-1], 0)[::-1] > 0)] = item.mat("base", 2)
    if hair == "hide":
        hidden = m["hair"] & ~drawn
        if way == 0:  # from behind the ear goes in too
            hidden |= m["face"] & (Y <= np.nonzero(m["hair"].any(1))[0].max() + 1) & ~drawn
            # the back of a helmet is as big as its drawing; what is left of the hair is ink
            between = (np.cumsum(drawn, 1) > 0) & (np.cumsum(drawn[:, ::-1], 1)[:, ::-1] > 0)
            hidden &= (Y - dy <= 42) & between
        out[hidden] = item.mat("base", 2)
    return out
