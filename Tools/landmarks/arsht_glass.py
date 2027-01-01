"""The Arsht Center's see-through glass and its big screens (arsht.py): a mesh of its own without
Nanite, which does not draw translucent surfaces and drops the posters' thin letters. It stands
on the same spot, with no lights or props."""
import numpy as np

from arsht import GEOMETRY, LOT, SITE, D, W, surfaces  # noqa: F401
from kit import Mesh

FOOTPRINT = None
PREVIEWS = {}


def build():
    m = Mesh()
    for kind, arrays in surfaces(np.load(GEOMETRY)):
        into = {"Clear": "Clear", "Screen": "Lobby"}.get(kind)
        if into:
            for held, new in zip(m.parts[into], arrays):
                held.extend(new)
    return m
