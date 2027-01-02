"""The estate car of the police: the plain one with what police.py adds."""
import numpy as np

import police
from estate import Estate


class PoliceEstate(Estate):
    name = "police_estate"

    def set(self):
        super().set()
        ring = lambda P: np.minimum(*[np.hypot(P[:, 1] - self.hub - self.arch_dy, P[:, 2] - a) - self.arch - .040 for a in self.axles])
        self.cuts += (("trim.a", ring, "body"),)

    def more(self, m, k, level):
        police.light_bar(m, k, level)
        if level == 0:
            police.rails(m, k, -.42, 1.72)
            police.aerial(m, k, 1.45)


make = PoliceEstate
