"""The tone picture over the dirt roads' materials. Without imports: the base of the Ticino mends the merged materials with it (region_base.py), where the
pipeline's config is not set."""
# the slow changes of tone over the ground: the game's own picture, as on the asphalt (roads.py). A picture drawn here, with a contrast that
# looked mild in numbers, came out as white and black stains in the game (michi's picture, 2026-12-28)
TONE = {"detailMap": "/assets/materials/tileable/concrete/italy_asphalt/t_macro_asphalt_detail.data.png", "detailScale": [0.1, 0.1]}
OLD_TONE = "t_sterrata_macro.data.png"


def mend_tone(mats):
    """How many materials of {name: material} still had the picture of the first version (OLD_TONE) and now have TONE: for a
    level, or a Ticino base, that was made before 2026-12-28 evening."""
    n = 0
    for m in mats.values():
        for st in m.get("Stages") or [] if isinstance(m, dict) else []:
            if str(st.get("detailMap", "")).endswith(OLD_TONE):
                st.pop("detailBaseColorMapStrength", None)
                st.update(TONE)
                n += 1
    return n
