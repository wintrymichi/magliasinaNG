"""The SUV of the police: the plain one with what police.py adds."""
import police
from suv import Suv


class PoliceSuv(Suv):
    name = "police_suv"

    def more(self, m, k, level):
        police.light_bar(m, k, level, z=-.02, half=.54)
        if level == 0:
            police.rails(m, k, -.30, 1.55)
            police.aerial(m, k, 1.35)


make = PoliceSuv
