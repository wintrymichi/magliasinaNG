"""The openings atlas of the generated houses (windows, shutters, doors, garages, railings) modelled in Blender and baked.

bld_textures.py drew the modules of the atlas flat, with numpy. Here every module is a small model of its own: casements with
glazing beads, slats that lean, sills with a slope, panels, curtains with folds in a dark room. The cells, the sizes in metres and the
uv stay those of bld_textures.modules() and pack(), so nothing in the levels has to change (facade_relief.py takes its
pixels from the same places).

    pip install bpy OpenEXR           # Python 3.13, no window needed
    python openings.py OUT_DIR [--only win_verde door_green] [--scale 1] [--keep DIR]

Writes openings_b.png (colour with the shade of corners in it, alpha the cut-out), openings_n.png (normal, OpenGL) and
openings_s.png (R shade of corners, G roughness, B depth: 0 is 8 cm in front of the wall, 1 is 24 cm behind it). Glass has a
roughness under 0.1, and its colour is what lies behind the pane.
"""
import argparse, math, os, random, sys, tempfile

import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", tempfile.gettempdir())
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pipeline"))
import bld_textures as bt                                                    # noqa: E402

FRONT, BACK = 0.08, 0.24            # m in front of and behind the wall that the depth covers
PANE = -0.085                       # m: what lies farther back than this, inside a window, is seen through glass
SAMPLES = 32


# ------------------------------------------------------------------ materials
def lin(c):
    c = np.asarray(c, float)
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


class Mats:
    """Materials by kind and colour, each with grain, wear on the edges and dirt in the corners."""

    def __init__(self):
        self.made = {}

    def get(self, kind, color=(0.5, 0.5, 0.5), rough=0.6):
        key = (kind, tuple(color), rough)
        if key not in self.made:
            self.made[key] = self._make(kind, color, rough)
        return self.made[key]

    def _make(self, kind, color, rough):
        m = bpy.data.materials.new(kind)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        new, link = t.nodes.new, t.links.new
        out = new("ShaderNodeOutputMaterial")
        dif = new("ShaderNodeBsdfDiffuse")
        link(dif.outputs[0], out.inputs[0])
        geo = new("ShaderNodeNewGeometry")

        def noise(scale, detail=6, stretch=(1, 1, 1), rough_=0.6):
            mp = new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = stretch
            link(geo.outputs["Position"], mp.inputs[0])
            n = new("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = rough_
            link(mp.outputs[0], n.inputs["Vector"])
            return n.outputs[0]

        def ramp(v, a, b, lo=0.0, hi=1.0):
            r = new("ShaderNodeMapRange")
            for k, x in (("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)):
                r.inputs[k].default_value = x
            link(v, r.inputs["Value"])
            return r.outputs[0]

        def times(col, v):
            """a colour times a grey"""
            x = new("ShaderNodeVectorMath")
            x.operation = "SCALE"
            link(col, x.inputs[0])
            link(v, x.inputs["Scale"])
            return x.outputs[0]

        def blend(a, b, f):
            x = new("ShaderNodeMix")
            x.data_type = "RGBA"
            link(f, x.inputs[0])
            link(a, x.inputs[6])
            link(b, x.inputs[7])
            return x.outputs[2]

        def rgb(c):
            r = new("ShaderNodeRGB")
            r.outputs[0].default_value = lin(c)
            return r.outputs[0]

        def bump(v, d):
            b = new("ShaderNodeBump")
            b.inputs["Distance"].default_value = d
            link(v, b.inputs["Height"])
            link(b.outputs[0], dif.inputs["Normal"])

        base = rgb(color)
        c = base
        if kind in ("wood", "painted_wood"):
            grain = noise(9, 8, (9, 9, 0.55), 0.7)
            fine = noise(40, 4, (6, 6, 0.25), 0.7)
            if kind == "wood":
                c = times(times(base, ramp(grain, 0.3, 0.7, 0.62, 1.32)), ramp(fine, 0.3, 0.7, 0.80, 1.18))
                c = blend(c, rgb((0.55, 0.54, 0.51)), ramp(noise(2.5, 5), 0.52, 0.72, 0.0, 0.45))      # greyed by the sun
            else:
                c = times(base, ramp(noise(5, 6), 0.3, 0.7, 0.88, 1.10))
                c = times(c, ramp(fine, 0.3, 0.7, 0.93, 1.06))
                # paint gone here and there, the grey wood shows
                gone = new("ShaderNodeMath")
                gone.operation = "MULTIPLY"
                link(ramp(noise(26, 7, (1.6, 1.6, 0.5), 0.72), 0.60, 0.64), gone.inputs[0])
                link(ramp(noise(3.1, 3), 0.50, 0.62), gone.inputs[1])
                c = blend(c, times(rgb((0.56, 0.50, 0.43)), ramp(grain, 0.3, 0.7, 0.7, 1.2)), gone.outputs[0])
            bump(grain, 0.0012 if kind == "wood" else 0.0004)
        elif kind == "granite":
            speck, mid = noise(420, 2), noise(170, 3)
            c = times(base, ramp(speck, 0.36, 0.64, 0.62, 1.34))
            c = blend(c, rgb((0.30, 0.30, 0.31)), ramp(mid, 0.60, 0.68, 0.0, 0.8))
            c = times(c, ramp(noise(4, 5), 0.3, 0.7, 0.84, 1.12))
            bump(speck, 0.0010)
        elif kind == "plaster":
            c = times(base, ramp(noise(6, 6), 0.3, 0.7, 0.91, 1.06))
            bump(noise(230, 4), 0.0012)
        elif kind == "metal":
            c = times(base, ramp(noise(7, 5), 0.3, 0.7, 0.92, 1.07))
        elif kind == "iron":
            c = blend(base, rgb((0.30, 0.17, 0.10)), ramp(noise(30, 6), 0.60, 0.70, 0.0, 0.7))
            bump(noise(160, 3), 0.0008)
        elif kind == "cloth":
            c = times(base, ramp(noise(300, 2, (1, 1, 1)), 0.3, 0.7, 0.92, 1.06))
        # dirt gathers where little light comes, and rain leaves it on what looks up
        ao = new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 0.035
        ao.samples = 16
        if kind not in ("cloth", "room"):
            dirt = ramp(ao.outputs["AO"], 0.25, 0.85, 0.55, 0.0)
            c = blend(c, times(c, ramp(noise(12, 5), 0.3, 0.7, 0.25, 0.60)), dirt)
        link(c, dif.inputs["Color"])
        # the roughness travels in an output of its own
        aov = new("ShaderNodeOutputAOV")
        aov.aov_name = "rough"
        val = ramp(noise(14, 4), 0.3, 0.7, max(0.12, rough - 0.07), min(1.0, rough + 0.07))
        link(val, aov.inputs["Value"])
        return m


# ------------------------------------------------------------------ shapes. x right, y up the wall, z out of it
class Build:
    def __init__(self, mats, seed):
        self.m, self.rng = mats, random.Random(seed)

    def box(self, x0, y0, x1, y1, front, back, mat, bevel=0.003, tilt=0.0):
        """a box; `tilt`: degrees its front leans down (a slat)"""
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.scale = (x1 - x0, front - back, y1 - y0)
        o.location = ((x0 + x1) / 2, -(front + back) / 2, (y0 + y1) / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.rotation_euler = (math.radians(tilt), 0, 0)
        if bevel:
            b = o.modifiers.new("b", "BEVEL")
            b.width = min(bevel, 0.45 * min(x1 - x0, y1 - y0, front - back))
            b.segments = 3
        o.data.materials.append(mat)
        return o

    def prism(self, pts, x0, x1, mat):
        """an outline (z out, y up) drawn from x0 to x1"""
        n = len(pts)
        v = [(x, -z, y) for x in (x0, x1) for z, y in pts]
        f = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, i + n, (i + 1) % n + n, (i + 1) % n] for i in range(n)]
        me = bpy.data.meshes.new("p")
        me.from_pydata(v, [], f)
        me.validate()
        o = bpy.data.objects.new("p", me)
        bpy.context.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        me.materials.append(mat)
        return o

    def rod(self, x0, y0, x1, y1, z, r, mat):
        """a round bar in the plane of the wall"""
        d = math.hypot(x1 - x0, y1 - y0)
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, vertices=16, location=((x0 + x1) / 2, -z, (y0 + y1) / 2))
        o = bpy.context.object
        o.rotation_euler = (0, math.atan2(x1 - x0, y1 - y0), 0)
        bpy.ops.object.shade_smooth()
        o.data.materials.append(mat)
        return o

    # ---------------------------------------------- parts
    def frame(self, x0, y0, x1, y1, w, front, back, mat, bevel=0.004, bottom=True, top=None):
        top = top or w
        self.box(x0, y0, x0 + w, y1, front, back, mat, bevel)
        self.box(x1 - w, y0, x1, y1, front, back, mat, bevel)
        self.box(x0 + w, y1 - top, x1 - w, y1, front - 0.0005, back, mat, bevel)
        if bottom:
            self.box(x0 + w, y0, x1 - w, y0 + w, front - 0.0005, back, mat, bevel)

    def surround(self, x0, y0, x1, y1, w, kind, top=None):
        top = top or w
        mat = self.m.get("granite", bt.GRANITE, 0.75) if kind == "granite" else self.m.get("plaster", bt.SURROUND, 0.88)
        out, bev = (0.030, 0.006) if kind == "granite" else (0.014, 0.004)
        # reveals go back to the window
        self.box(x0 - w, y0, x0, y1, out, -0.12, mat, bev)
        self.box(x1, y0, x1 + w, y1, out, -0.12, mat, bev)
        self.box(x0 - w, y1, x1 + w, y1 + top, out + (0.004 if kind == "granite" else 0), -0.12, mat, bev)

    def sill(self, x0, x1, y0, h, kind, over):
        mat = self.m.get("granite", bt.GRANITE if kind == "granite" else (0.74, 0.73, 0.70), 0.7)
        self.prism([(-0.11, y0), (0.045, y0), (0.050, y0 + 0.004), (0.050, y0 + h - 0.016), (0.044, y0 + h - 0.010), (-0.11, y0 + h + 0.006)],
                   x0 - over, x1 + over, mat)

    def room(self, x0, y0, x1, y1, curtain):
        """What is behind the panes: a dark room, curtains with folds at both sides or across."""
        r = self.rng
        self.box(x0 - 0.05, y0 - 0.05, x1 + 0.05, y1 + 0.05, -0.235, -0.24, self.m.get("room", (0.13, 0.13, 0.14)), 0)
        if curtain <= 0:
            return
        cloth = self.m.get("cloth", r.choice([(0.62, 0.60, 0.55), (0.56, 0.56, 0.55), (0.60, 0.55, 0.47)]))
        w = x1 - x0
        style = r.random()
        if style < 0.6:                                      # two halves drawn aside
            a, b = r.uniform(0.20, 0.36) * w, r.uniform(0.20, 0.36) * w
            pieces = [(x0, x0 + a, 0.0), (x1 - b, x1, 0.0)]
        elif style < 0.85:                                   # across the lower part or all of it
            pieces = [(x0, x1, 0.0)]
        else:
            pieces = [(x0, x0 + r.uniform(0.35, 0.6) * w, 0.0)]
        for a, b, _ in pieces:
            n, ph, k = max(16, int((b - a) * 220)), r.uniform(0, 6), r.uniform(75, 105)
            rows = 12
            v, f = [], []
            for j in range(rows + 1):
                t = j / rows
                for i in range(n + 1):
                    x = a + (b - a) * i / n
                    z = -0.165 + 0.020 * math.sin(k * x + ph + 0.5 * math.sin(5 * t)) + 0.008 * math.sin(2.3 * k * x + ph)
                    v.append((x, -z, y0 + (y1 - y0) * t))
            for j in range(rows):
                for i in range(n):
                    q = j * (n + 1) + i
                    f.append((q, q + 1, q + n + 2, q + n + 1))
            me = bpy.data.meshes.new("c")
            me.from_pydata(v, [], f)
            me.materials.append(cloth)
            o = bpy.data.objects.new("c", me)
            bpy.context.collection.objects.link(o)
            for p in me.polygons:
                p.use_smooth = True

    def casement(self, x0, y0, x1, y1, color, leaves=2, panes=3, curtain=0.4, bar=0.055, muntin=0.022, wood=False, metal=False):
        mat = self.m.get("wood", color, 0.55) if wood else self.m.get("metal", color, 0.38 if metal else 0.45)
        self.room(x0, y0, x1, y1, curtain)
        self.frame(x0, y0, x1, y1, bar * 0.55, -0.050, -0.12, mat, 0.004)
        i0, i1, j0, j1 = x0 + bar * 0.5, x1 - bar * 0.5, y0 + bar * 0.5, y1 - bar * 0.5
        lw = (i1 - i0) / leaves
        for k in range(leaves):
            a, b = i0 + k * lw + 0.0015, i0 + (k + 1) * lw - 0.0015
            self.frame(a, j0, b, j1, bar * 0.72, -0.040, -0.10, mat, 0.006)
            s = bar * 0.72
            self.frame(a + s, j0 + s, b - s, j1 - s, 0.008, -0.052, -0.09, mat, 0.003)         # glazing bead
            for p in range(1, panes):
                y = j0 + s + p * (j1 - j0 - 2 * s) / panes
                self.box(a + s, y - muntin / 2, b - s, y + muntin / 2, -0.050, -0.088, mat, 0.005)
        if leaves == 2:
            m = (x0 + x1) / 2
            self.box(m - 0.016, j0, m + 0.016, j1, -0.034, -0.06, mat, 0.005)                 # the strip over the joint
        # water bar at the foot
        self.prism([(-0.045, y0 + 0.012), (-0.022, y0 + 0.010), (-0.026, y0 + 0.022), (-0.045, y0 + 0.034)], x0 + 0.02, x1 - 0.02, mat)

    def leaf(self, x0, y0, x1, y1, color, board=False, natural=False, front=0.034, hinge=None):
        """A shutter of wood: stiles, rails and leaning slats, or boards with two battens."""
        kind = "wood" if natural else "painted_wood"
        mat, iron = self.m.get(kind, color, 0.62), self.m.get("iron", (0.13, 0.13, 0.13), 0.55)
        back = front - 0.034
        if board:
            n = max(2, round((x1 - x0) / 0.115))
            for i in range(n):
                a = x0 + (x1 - x0) * i / n
                j = self.rng.uniform(-0.0015, 0.0015)
                self.box(a + 0.0012, y0, a + (x1 - x0) / n - 0.0012, y1, front - 0.008 + j, back, mat, 0.004)
            for y in (y0 + 0.16 * (y1 - y0), y0 + 0.80 * (y1 - y0)):
                self.box(x0 + 0.01, y - 0.035, x1 - 0.01, y + 0.035, front + 0.006, back, mat, 0.004)
        else:
            s = 0.050
            self.frame(x0, y0, x1, y1, s, front, back, mat, 0.004)
            parts = [(y0 + s, y1 - s)]
            if y1 - y0 > 1.2:
                m = (y0 + y1) / 2
                self.box(x0 + s, m - 0.032, x1 - s, m + 0.032, front - 0.0005, back, mat, 0.004)
                parts = [(y0 + s, m - 0.032), (m + 0.032, y1 - s)]
            for a, b in parts:
                n = round((b - a) / 0.045)
                for i in range(n):
                    y = a + (i + 0.5) * (b - a) / n
                    self.box(x0 + s - 0.004, y - 0.0275, x1 - s + 0.004, y + 0.0275, front - 0.014, front - 0.022, mat, 0.003,
                             tilt=-36 + self.rng.uniform(-2.0, 2.0))
            self.box(x0 + s, y0 + s, x1 - s, y1 - s, back - 0.001, back - 0.003, self.m.get("room", (0.10, 0.10, 0.10)), 0)
        if hinge is not None:                                # strap hinges towards the window
            d = 1 if hinge > 0 else -1
            e = x1 if hinge > 0 else x0
            for y in (y0 + 0.14 * (y1 - y0), y0 + 0.86 * (y1 - y0)):
                self.box(min(e, e - d * 0.17), y - 0.013, max(e, e - d * 0.17), y + 0.013, front + 0.005, back, iron, 0.002)
                self.rod(e, y - 0.03, e, y + 0.03, front - 0.006, 0.009, iron)

    def rolled(self, x0, y0, x1, y1, color, pitch=0.05, z=-0.012, metal=False):
        """a roller shutter's curtain: slats with a round belly"""
        mat = self.m.get("metal", color, 0.42 if metal else 0.50)
        n = max(1, round((y1 - y0) / pitch))
        p = (y1 - y0) / n
        for i in range(n):
            y = y0 + i * p
            j = self.rng.uniform(-0.0008, 0.0008)
            pts = [(z - 0.014, y)] + [(z + j - 0.011 + 0.011 * math.sin(math.pi * (0.10 + 0.90 * k / 8)) ** 0.7, y + 0.004 + (p - 0.006) * k / 8)
                                      for k in range(9)] + [(z - 0.014, y + p)]
            self.prism(pts, x0, x1, mat)
        self.box(x0, y0 - 0.028, x1, y0 + 0.012, z + 0.004, z - 0.016, mat, 0.003)

    # ---------------------------------------------- modules (measures as in bld_textures)
    def m_shutters(self, W, H, color, open_=True, frame="plaster", ww=1.0, wh=1.4, board=False, curtain=0.4, frame_col=bt.FRAME_WHITE,
                   panes=3, natural=False):
        sw = 0.16 if frame == "granite" else 0.12
        leaf = ww / 2 + 0.02
        ox, y0 = (W - ww) / 2, 0.07
        self.surround(ox, y0, ox + ww, y0 + wh, sw, frame)
        self.sill(ox - sw, ox + ww + sw, 0.0, 0.07, "granite" if frame == "granite" else "stone", 0.04)
        if open_:
            self.casement(ox, y0, ox + ww, y0 + wh, frame_col, 2, panes, curtain, wood=frame_col == bt.FRAME_WOOD)
            self.leaf(ox - sw - leaf - 0.01, y0, ox - sw - 0.01, y0 + wh, color, board, natural, hinge=1)
            self.leaf(ox + ww + sw + 0.01, y0, ox + ww + sw + leaf + 0.01, y0 + wh, color, board, natural, hinge=-1)
        else:
            self.box(ox, y0, ox + ww, y0 + wh, -0.09, -0.12, self.m.get("room", (0.1, 0.1, 0.1)), 0)
            self.leaf(ox + 0.008, y0 + 0.006, ox + ww / 2 - 0.002, y0 + wh - 0.006, color, board, natural, front=-0.012, hinge=-1)
            self.leaf(ox + ww / 2 + 0.002, y0 + 0.006, ox + ww - 0.008, y0 + wh - 0.006, color, board, natural, front=-0.012, hinge=1)

    def m_french(self, W, H, color, natural=False):
        ww = 1.0
        self.m_shutters(W, H, color, True, "plaster", ww, 2.25, curtain=0.3, panes=4, natural=natural)
        ox, top = (W - ww) / 2, 0.07 + 0.95
        iron = self.m.get("iron", (0.13, 0.13, 0.14), 0.5)
        self.box(ox - 0.02, top - 0.022, ox + ww + 0.02, top, 0.070, 0.035, iron, 0.004)
        self.box(ox - 0.02, 0.105, ox + ww + 0.02, 0.125, 0.062, 0.042, iron, 0.003)
        for x in np.arange(ox + 0.06, ox + ww - 0.03, 0.11):
            self.rod(x, 0.11, x, top - 0.01, 0.052, 0.0075, iron)

    def m_roller(self, W, H, color, down, ww=1.2, wh=1.45):
        sw = 0.10
        ox, y0 = (W - ww) / 2, 0.07
        self.surround(ox, y0, ox + ww, y0 + wh, sw, "plaster")
        self.sill(ox - sw, ox + ww + sw, 0.0, 0.07, "stone", 0.03)
        self.casement(ox, y0, ox + ww, y0 + wh, bt.FRAME_WHITE, 2, 1, 0.35)
        rail = self.m.get("metal", tuple(0.85 * c for c in color), 0.4)
        for a in (ox, ox + ww - 0.028):
            self.box(a, y0, a + 0.028, y0 + wh, -0.004, -0.04, rail, 0.003)
        self.rolled(ox + 0.024, y0 + wh * (1 - down), ox + ww - 0.024, y0 + wh, color)

    def m_modern(self, W, H, blind, ww=1.6, wh=1.5):
        ox, y0 = 0.07, 0.05
        grey = self.m.get("metal", (0.56, 0.57, 0.58), 0.35)
        self.prism([(-0.10, 0.0), (0.055, 0.0), (0.055, 0.022), (-0.10, 0.050)], ox - 0.04, ox + ww + 0.04, grey)
        dark = self.m.get("metal", bt.ALU, 0.38)
        self.frame(ox - 0.035, y0, ox + ww + 0.035, H, 0.035, 0.012, -0.10, dark, 0.002, bottom=False, top=H - y0 - wh + 0.002)
        self.casement(ox, y0, ox + ww, y0 + wh, bt.ALU, 2, 1, 0.2, bar=0.07, metal=True)
        if blind > 0:                                        # slats of a raffstore: they lean
            mat = self.m.get("metal", (0.70, 0.71, 0.72), 0.35)
            yb = y0 + wh * (1 - blind)
            n = round((y0 + wh - yb) / 0.08)
            for i in range(n):
                y = yb + (i + 0.5) * (y0 + wh - yb) / n
                self.box(ox + 0.02, y - 0.044, ox + ww - 0.02, y + 0.044, -0.006, -0.010, mat, 0.0015, tilt=-28 + self.rng.uniform(-1.5, 1.5))
            self.box(ox + 0.02, yb - 0.03, ox + ww - 0.02, yb, 0.0, -0.022, mat, 0.004)

    def m_door(self, W, H, color, kind, frame, ww=1.05, wh=2.15):
        sw = 0.18 if frame == "granite" else 0.12
        ox, y0 = (W - ww) / 2, 0.15
        self.surround(ox, y0, ox + ww, y0 + wh, sw, frame, top=sw + (0.08 if frame == "granite" else 0.0))
        self.box(ox - sw - 0.05, 0.0, ox + ww + sw + 0.05, 0.15, 0.07, -0.12, self.m.get("granite", bt.GRANITE, 0.7), 0.010)
        brass, iron = self.m.get("metal", (0.60, 0.50, 0.30), 0.3), self.m.get("iron", (0.13, 0.13, 0.13), 0.5)
        steel = self.m.get("metal", (0.74, 0.74, 0.75), 0.28)
        if kind == "modern":
            alu = self.m.get("metal", bt.ALU, 0.36)
            self.room(ox + 0.1, y0 + 0.2, ox + ww - 0.1, y0 + wh - 0.1, 0.0)
            self.frame(ox, y0, ox + ww, y0 + wh, 0.05, -0.045, -0.12, alu, 0.003)
            self.box(ox + 0.052, y0 + 0.052, ox + 0.12, y0 + wh - 0.052, -0.035, -0.10, alu, 0.004)
            self.box(ox + ww - 0.12, y0 + 0.052, ox + ww - 0.052, y0 + wh - 0.052, -0.035, -0.10, alu, 0.004)
            self.box(ox + 0.12, y0 + 0.052, ox + ww - 0.12, y0 + 0.25, -0.0355, -0.10, alu, 0.004)
            self.box(ox + 0.12, y0 + wh - 0.15, ox + ww - 0.12, y0 + wh - 0.052, -0.0355, -0.10, alu, 0.004)
            self.rod(ox + ww - 0.185, y0 + 0.75, ox + ww - 0.185, y0 + 1.45, 0.02, 0.013, steel)
            return
        natural = "green" not in kind and color not in (bt.SHUTTER["verde_scuro"], (0.52, 0.53, 0.53))
        wood = self.m.get("wood" if natural else "painted_wood", color, 0.55)
        if kind == "boards":
            n = round(ww / 0.13)
            for i in range(n):
                a = ox + ww * i / n
                self.box(a + 0.0015, y0, a + ww / n - 0.0015, y0 + wh, -0.045 + self.rng.uniform(-0.002, 0.002), -0.10, wood, 0.005)
            for y in (y0 + 0.37, y0 + wh - 0.38):
                self.box(ox + 0.02, y - 0.022, ox + ww * 0.74, y + 0.022, -0.036, -0.06, iron, 0.003)
                for x in np.arange(ox + 0.08, ox + ww * 0.72, 0.13):
                    self.rod(x, y - 0.007, x, y + 0.007, -0.036, 0.008, iron)
            self.box(ox + ww - 0.16, y0 + 0.95, ox + ww - 0.10, y0 + 1.13, -0.036, -0.06, iron, 0.003)
            self.rod(ox + ww - 0.19, y0 + 1.06, ox + ww - 0.11, y0 + 1.06, -0.012, 0.009, iron)
            return
        self.frame(ox, y0, ox + ww, y0 + wh, 0.035, -0.055, -0.12, wood, 0.004, bottom=False)
        for a, b in ((ox + 0.037, ox + ww / 2 - 0.0015), (ox + ww / 2 + 0.0015, ox + ww - 0.037)):
            s = 0.085
            ys = [y0 + 0.004, y0 + 0.16, y0 + 0.86, y0 + 1.02, y0 + wh - 0.15, y0 + wh - 0.037]
            self.box(a, ys[0], a + s, ys[5], -0.045, -0.095, wood, 0.004)
            self.box(b - s, ys[0], b, ys[5], -0.045, -0.095, wood, 0.004)
            for p, q in ((ys[0], ys[1]), (ys[2], ys[3]), (ys[4], ys[5])):
                self.box(a + s, p, b - s, q, -0.0455, -0.095, wood, 0.003)
            for p, q in ((ys[1], ys[2]), (ys[3], ys[4])):
                self.frame(a + s, p, b - s, q, 0.016, -0.050, -0.09, wood, 0.007)
                self.box(a + s, p, b - s, q, -0.070, -0.09, wood, 0)
                self.box(a + s + 0.036, p + 0.036, b - s - 0.036, q - 0.036, -0.052, -0.09, wood, 0.016)
        m = ox + ww / 2
        self.box(m - 0.018, y0 + 0.01, m + 0.018, y0 + wh - 0.05, -0.036, -0.06, wood, 0.006)
        self.box(m - 0.13, y0 + 0.92, m - 0.09, y0 + 1.12, -0.038, -0.06, brass, 0.004)
        self.rod(m - 0.19, y0 + 1.05, m - 0.10, y0 + 1.05, -0.006, 0.009, brass)

    def m_garage(self, W, H, color, kind, ww=2.5, wh=2.15):
        ox = 0.1
        self.frame(ox - 0.08, 0, ox + ww + 0.08, wh + 0.08, 0.08, 0.018, -0.12, self.m.get("plaster", (0.62, 0.61, 0.59), 0.85), 0.005, bottom=False)
        if kind == "sectional":
            mat = self.m.get("metal", color, 0.42)
            h = wh / 4
            for i in range(4):
                self.box(ox, i * h + 0.002, ox + ww, (i + 1) * h - 0.002, -0.060, -0.10, mat, 0.006)
                for k in range(1, 4):
                    y = i * h + k * h / 4
                    self.box(ox, y - 0.012, ox + ww, y + 0.012, -0.0565, -0.10, mat, 0.004)
            self.box(ox, 0, ox + ww, 0.022, -0.052, -0.10, self.m.get("metal", (0.08, 0.08, 0.08), 0.8), 0.003)
            self.box(ox + ww / 2 - 0.07, 0.62, ox + ww / 2 + 0.07, 0.65, -0.03, -0.07, self.m.get("metal", (0.12, 0.12, 0.12), 0.5), 0.006)
            return
        wood, iron = self.m.get("wood", color, 0.65), self.m.get("iron", (0.13, 0.13, 0.13), 0.5)
        for a, b in ((ox + 0.004, ox + ww / 2 - 0.003), (ox + ww / 2 + 0.003, ox + ww - 0.004)):
            n = round((b - a) / 0.12)
            for i in range(n):
                p = a + (b - a) * i / n
                self.box(p + 0.0015, 0.012, p + (b - a) / n - 0.0015, wh - 0.005, -0.055 + self.rng.uniform(-0.002, 0.002), -0.10, wood, 0.005)
        for y in (0.35, wh - 0.35):
            self.box(ox + 0.02, y - 0.025, ox + 0.95, y + 0.025, -0.046, -0.07, iron, 0.003)
            self.box(ox + ww - 0.95, y - 0.025, ox + ww - 0.02, y + 0.025, -0.046, -0.07, iron, 0.003)
        self.rod(ox + ww / 2 + 0.07, 0.95, ox + ww / 2 + 0.07, 1.15, -0.02, 0.011, iron)

    def m_shop(self, W, H, fascia, ww=3.0, wh=2.6):
        r, ox = self.rng, 0.05
        self.box(0.0, wh, W, wh + 0.5, 0.045, -0.12, self.m.get("metal", fascia, 0.45), 0.006)
        self.box(0.0, wh + 0.5, W, H, 0.055, -0.12, self.m.get("metal", (0.5, 0.51, 0.52), 0.35), 0.004)
        door = ox + ww - 1.0
        self.box(ox, 0.0, door, 0.25, 0.02, -0.12, self.m.get("granite", bt.GRANITE, 0.7), 0.006)
        alu = self.m.get("metal", bt.ALU, 0.36)
        self.frame(ox, 0.25, door, wh, 0.055, -0.035, -0.12, alu, 0.003)
        self.frame(door, 0.0, ox + ww, wh, 0.055, -0.035, -0.12, alu, 0.003, bottom=False)
        self.frame(door + 0.057, 0.012, ox + ww - 0.057, wh - 0.40, 0.045, -0.040, -0.10, alu, 0.003)
        self.box(door + 0.055, wh - 0.40, ox + ww - 0.055, wh - 0.355, -0.036, -0.10, alu, 0.003)
        self.box(ox, 0.02, ox + ww, wh, -0.235, -0.24, self.m.get("room", (0.20, 0.19, 0.17)), 0)
        self.rod(door + 0.135, 0.95, door + 0.135, 1.65, 0.015, 0.013, self.m.get("metal", (0.75, 0.75, 0.76), 0.28))
        # the window's goods, dim behind the pane
        tones = [(0.46, 0.38, 0.28), (0.30, 0.36, 0.42), (0.50, 0.47, 0.42), (0.40, 0.22, 0.20), (0.28, 0.36, 0.28), (0.52, 0.45, 0.25)]
        for y in (0.34, 0.95, 1.50):
            self.box(ox + 0.06, y - 0.015, door - 0.06, y, -0.15, -0.23, self.m.get("room", (0.33, 0.30, 0.26)), 0)
            x = ox + 0.12
            while x < door - 0.30:
                w, h = r.uniform(0.07, 0.26), r.uniform(0.10, 0.42)
                if r.random() < 0.8:
                    self.box(x, y, x + w, y + h, -0.16 - r.uniform(0, 0.02), -0.225, self.m.get("room", r.choice(tones)), 0.004)
                x += w + r.uniform(0.02, 0.14)

    def m_ribbon(self, W, H, color):
        alu = self.m.get("metal", color, 0.36)
        self.room(0.02, 0.05, W - 0.02, H - 0.02, 0.25)
        self.frame(0, 0, W, H, 0.05, 0.0, -0.12, alu, 0.003)
        for k in range(1, 3):
            self.box(k * W / 3 - 0.03, 0.05, k * W / 3 + 0.03, H - 0.05, -0.002, -0.10, alu, 0.003)
        for k in range(3):
            a, b = k * W / 3 + (0.05 if k == 0 else 0.03), (k + 1) * W / 3 - (0.05 if k == 2 else 0.03)
            self.box(a, 0.43, b, 0.48, -0.004, -0.10, alu, 0.003)
            self.frame(a, 0.48, b, H - 0.05, 0.028, -0.016, -0.09, alu, 0.003)
        self.prism([(-0.02, 0.0), (0.05, 0.0), (0.05, 0.014), (-0.02, 0.032)], 0, W, alu)

    def m_small(self, W, H, ww, wh, grille):
        sw, y0 = 0.08, 0.05
        ox = (W - ww) / 2
        self.surround(ox, y0, ox + ww, y0 + wh, sw, "plaster")
        self.sill(ox - sw, ox + ww + sw, 0.0, 0.05, "stone", 0.02)
        self.casement(ox, y0, ox + ww, y0 + wh, bt.FRAME_WHITE, 1, 1, 0.0 if grille else 0.3)
        if grille:
            iron = self.m.get("iron", (0.13, 0.13, 0.14), 0.55)
            for x in np.arange(ox + 0.08, ox + ww - 0.04, 0.1):
                self.rod(x, y0, x, y0 + wh, 0.0, 0.007, iron)
            for y in (y0 + 0.12, y0 + wh - 0.12):
                self.box(ox, y - 0.010, ox + ww, y + 0.010, 0.006, -0.004, iron, 0.002)

    def m_vent(self, W, H, ww=0.55, wh=0.4):
        ox, y0 = 0.08, 0.08
        self.surround(ox, y0, ox + ww, y0 + wh, 0.07, "plaster")
        self.sill(ox - 0.07, ox + ww + 0.07, 0.03, 0.05, "stone", 0.0)
        self.box(ox, y0, ox + ww, y0 + wh, -0.09, -0.12, self.m.get("room", (0.05, 0.05, 0.05)), 0)
        mat = self.m.get("painted_wood", (0.30, 0.27, 0.23), 0.7)
        self.frame(ox, y0, ox + ww, y0 + wh, 0.03, -0.03, -0.09, mat, 0.003)
        for i in range(7):
            y = y0 + 0.03 + (i + 0.5) * (wh - 0.06) / 7
            self.box(ox + 0.03, y - 0.03, ox + ww - 0.03, y + 0.03, -0.044, -0.050, mat, 0.002, tilt=-36)

    def m_church(self, W, H, ww=1.1, wh=2.9):
        sw, r, y0 = 0.18, ww / 2, 0.08
        ox = (W - ww) / 2
        cx, cy = ox + r, y0 + wh - r
        stone, lead = self.m.get("granite", bt.GRANITE, 0.75), self.m.get("iron", (0.10, 0.10, 0.10), 0.6)
        self.box(ox - sw, 0.0, ox + ww + sw, y0, 0.045, -0.12, stone, 0.006)
        ys = np.linspace(y0, cy, 5)
        for a, b in zip(ys[:-1], ys[1:]):
            self.box(ox - sw, a + 0.002, ox, b - 0.002, 0.03, -0.12, stone, 0.006)
            self.box(ox + ww, a + 0.002, ox + ww + sw, b - 0.002, 0.03, -0.12, stone, 0.006)
        n = 9                                                # the arch, stone by stone
        for i in range(n):
            a0, a1 = math.pi * i / n + 0.004, math.pi * (i + 1) / n - 0.004
            pts = [(cx + R * math.cos(t), cy + R * math.sin(t)) for R, ts in ((r, np.linspace(a0, a1, 5)), (r + sw, np.linspace(a1, a0, 5))) for t in ts]
            v = [(x, -z, y) for z in (0.03, -0.12) for x, y in pts]
            k = len(pts)
            f = [list(range(k)), list(range(2 * k - 1, k - 1, -1))] + [[j, j + k, (j + 1) % k + k, (j + 1) % k] for j in range(k)]
            me = bpy.data.meshes.new("a")
            me.from_pydata(v, [], f)
            me.materials.append(stone)
            o = bpy.data.objects.new("a", me)
            bpy.context.collection.objects.link(o)
            b = o.modifiers.new("b", "BEVEL")
            b.width, b.segments = 0.006, 2
        # panes of old glass, each a little different, in lead
        glass = [self.m.get("room", c) for c in ((0.26, 0.31, 0.31), (0.30, 0.34, 0.31), (0.23, 0.28, 0.31), (0.33, 0.33, 0.28))]
        d = 0.14
        for i in range(-12, 34):
            for j in range(-12, 34):
                x, y = ox + (i - j) * d * 0.5, y0 + (i + j) * d * 0.7
                if y > y0 + wh or y < y0 - d or x < ox - d or x > ox + ww + d:
                    continue
                me = bpy.data.meshes.new("g")
                z = 0.088 + self.rng.uniform(0, 0.004)
                me.from_pydata([(x - d / 2, z, y), (x, z + self.rng.uniform(-0.004, 0.004), y - d * 0.7), (x + d / 2, z, y), (x, z, y + d * 0.7)], [], [(0, 1, 2, 3)])
                me.materials.append(self.rng.choice(glass))
                bpy.context.collection.objects.link(bpy.data.objects.new("g", me))
        for i in range(-24, 34):
            for s in (1, -1):
                xm = ox + i * d
                self.rod(xm, y0, xm + s * wh * 0.5 / 0.7, y0 + wh, -0.083, 0.004, lead)
        self.mask = lambda X, Y: ((X > ox - sw) & (X < ox + ww + sw) & (Y < cy)) | ((X - cx) ** 2 + (Y - cy) ** 2 < (r + sw) ** 2)

    def m_barn(self, W, H, color=(0.36, 0.27, 0.19)):
        wood = self.m.get("wood", color, 0.85)
        self.frame(0, 0, W, H, 0.08, 0.03, -0.12, wood, 0.006)
        self.box(0.08, 0.08, W - 0.08, H - 0.08, -0.115, -0.12, self.m.get("room", (0.05, 0.045, 0.04)), 0)
        n = round((W - 0.16) / 0.13)
        for i in range(n):
            a = 0.08 + (W - 0.16) * i / n
            self.box(a + 0.028, 0.08, a + (W - 0.16) / n, H - 0.08, self.rng.uniform(0.012, 0.022), -0.02, wood, 0.004)
        for y in (0.45, H - 0.45):
            self.box(0.08, y - 0.05, W - 0.08, y + 0.05, -0.02, -0.06, wood, 0.004)

    def m_railing(self, W, H, kind):
        c = {"dark": (0.17, 0.18, 0.19), "light": (0.80, 0.80, 0.78), "green": (0.15, 0.25, 0.18), "glass": (0.62, 0.63, 0.64)}[kind]
        mat = self.m.get("metal", c, 0.42)
        if kind == "glass":
            self.box(0.03, 0.06, W - 0.03, H - 0.06, 0.006, -0.004, self.m.get("room", (0.70, 0.74, 0.75)), 0.002)
        else:
            for x in np.arange(0.06, W - 0.03, 0.11):
                self.rod(x, 0.055, x, H - 0.03, 0.0, 0.009, mat)
        self.box(0, H - 0.045, W, H, 0.022, -0.022, mat, 0.010)
        self.box(0, 0.040, W, 0.068, 0.012, -0.012, mat, 0.004)
        for x in (0.0, W - 0.04):
            self.box(x, 0, x + 0.04, H - 0.04, 0.020, -0.020, mat, 0.004)


def model(b, name, W, H):
    """Builds one module by its name in the atlas."""
    S = bt.SHUTTER
    for col in sorted(S, key=len, reverse=True):
        nat = col == "legno"
        if name == f"win_{col}":
            return b.m_shutters(W, H, S[col], natural=nat)
        if name == f"win_{col}_granite":
            return b.m_shutters(W, H, S[col], frame="granite", ww=0.9, wh=1.3, frame_col=bt.FRAME_WOOD, natural=nat)
        if name == f"win_{col}_closed":
            return b.m_shutters(W, H, S[col], open_=False, natural=nat)
        if name == f"french_{col}":
            return b.m_french(W, H, S[col], natural=nat)
        if name == f"bal_{col}":
            return b.m_shutters(W, H, S[col], ww=0.95, wh=2.2, curtain=0.3, panes=4, natural=nat)
    if name == "win_legno_boards_granite":
        return b.m_shutters(W, H, S["legno"], frame="granite", ww=0.8, wh=1.1, board=True, frame_col=bt.FRAME_WOOD, panes=2, natural=True)
    if name == "win_verde_scuro_boards_closed":
        return b.m_shutters(W, H, S["verde_scuro"], open_=False, ww=0.8, wh=1.1, board=True)
    roll = {"white": (0.88, 0.88, 0.86), "grey": (0.60, 0.61, 0.62), "brown": (0.40, 0.30, 0.22)}
    for n, c, d in (("roller_white", "white", 0.45), ("roller_grey", "grey", 0.6), ("roller_brown", "brown", 0.35), ("roller_white_down", "white", 0.95)):
        if name == n:
            return b.m_roller(W, H, roll[c], d)
    for n, c, d in (("bal_roller_white", "white", 0.3), ("bal_roller_grey", "grey", 0.4), ("bal_roller_brown", "brown", 0.25)):
        if name == n:
            return b.m_roller(W, H, roll[c], d, wh=2.2)
    for n, d, ww, wh in (("modern_blind", 0.35, 1.6, 1.5), ("modern_open", 0.0, 1.6, 1.5), ("modern_blind_down", 0.85, 1.6, 1.5), ("modern_tall", 0.2, 1.4, 2.3)):
        if name == n:
            return b.m_modern(W, H, d, ww, wh)
    doors = {"door_wood_granite": ((0.40, 0.27, 0.17), "panel", "granite"), "door_green": (S["verde_scuro"], "panel", "plaster"),
             "door_brown": ((0.33, 0.22, 0.15), "panel", "plaster"), "door_boards_granite": ((0.38, 0.30, 0.22), "boards", "granite"),
             "door_modern": (bt.ALU, "modern", "plaster"), "door_grey": ((0.52, 0.53, 0.53), "panel", "plaster")}
    if name in doors:
        return b.m_door(W, H, *doors[name])
    if name == "barn_door":
        return b.m_door(W, H, (0.34, 0.26, 0.19), "boards", "granite", ww=1.4, wh=2.0)
    gar = {"garage_white": (0.86, 0.86, 0.84), "garage_grey": (0.55, 0.56, 0.57), "garage_brown": (0.38, 0.28, 0.20), "garage_wood": (0.40, 0.30, 0.21)}
    if name in gar:
        return b.m_garage(W, H, gar[name], "wood" if name == "garage_wood" else "sectional")
    if name in ("shop", "shop_light"):
        return b.m_shop(W, H, (0.30, 0.32, 0.33) if name == "shop" else (0.78, 0.76, 0.70))
    if name in ("ribbon", "ribbon_dark"):
        return b.m_ribbon(W, H, (0.55, 0.57, 0.58) if name == "ribbon" else (0.25, 0.26, 0.27))
    if name == "small":
        return b.m_small(W, H, 0.5, 0.7, False)
    if name == "small_grille":
        return b.m_small(W, H, 0.6, 0.55, True)
    if name.startswith("railing_"):
        return b.m_railing(W, H, name[8:])
    return {"vent": b.m_vent, "church": b.m_church, "barn": b.m_barn}[name](W, H)


# ------------------------------------------------------------------ baking
def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 0
    s.render.film_transparent = True
    s.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    s.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    s.render.image_settings.color_depth = "32"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.light_settings.distance = 0.16
    v = s.view_layers[0]
    v.use_pass_diffuse_color = v.use_pass_normal = v.use_pass_ambient_occlusion = v.use_pass_z = True
    v.aovs.add().name = "rough"
    v.aovs["rough"].type = "VALUE"
    c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(c)
    c.data.type = "ORTHO"
    c.rotation_euler = (math.pi / 2, 0, 0)
    s.camera = c
    return s


def bake(name, W, H, pw, ph, scale, tmp):
    import OpenEXR
    s = scene()
    b = Build(Mats(), name)
    b.mask = None
    model(b, name, W, H)
    k = 2 * scale
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = pw * k, ph * k, 100
    c = s.camera
    c.location = (W / 2, -5, H / 2)
    c.data.sensor_fit = "HORIZONTAL"
    c.data.ortho_scale = W
    path = os.path.join(tmp, name + ".exr")
    s.render.filepath = path
    if not os.path.exists(path):                            # rendered before and kept (--keep)
        bpy.ops.render.render(write_still=True)
    ch = {}
    for p in OpenEXR.File(path, separate_channels=True).parts:             # a pass is a part of the file
        for n, v in p.channels.items():
            n = n.replace("ViewLayer.", "")
            ch[n if "." in n else p.name().replace("ViewLayer.", "") + "." + n] = np.nan_to_num(np.asarray(v.pixels, np.float32))
    a = ch["Combined.A"]
    col = np.stack([ch["Diffuse Color." + x] for x in "RGB"], -1)
    nrm = np.stack([ch["Normal." + x] for x in "XYZ"], -1)
    ao = ch["Ambient Occlusion.R"]
    z = ch["Depth.V"] if "Depth.V" in ch else ch["Depth.Z"]
    rough = next(v for n, v in ch.items() if n.startswith("rough"))
    out = 5.0 - z                                           # m out of the wall (the camera is 5 m away)
    if b.mask is not None:
        X, Y = np.meshgrid((np.arange(pw * k) + 0.5) * W / (pw * k), H - (np.arange(ph * k) + 0.5) * H / (ph * k))
        a = a * b.mask(X, Y)
    glazed = name.startswith(("win", "french", "bal_", "roller", "modern", "small", "ribbon", "shop", "door_modern")) and "closed" not in name
    glass = (out < PANE - 0.05) & glazed & (a > 0.5)
    if name == "church":
        glass = (out < -0.084) & (out > -0.1) & (a > 0.5)
    n = np.stack([nrm[..., 0], nrm[..., 2], np.clip(-nrm[..., 1], 0.05, 1)], -1)      # right, up, out
    n[glass] = (0, 0, 1)
    ao = np.clip(ao, 0, 1)
    shade = 0.30 + 0.70 * ao ** 0.9
    # daylight falls off behind the pane: the farther from the sill and the reveals the darker
    shade = np.where(glass, 0.18 + 0.50 * ao, shade)
    col = col * shade[..., None]
    rough = np.where(glass, 0.05, np.maximum(rough, 0.13))
    depth = np.clip((FRONT - out) / (FRONT + BACK), 0, 1)
    depth = np.where(a > 0.5, depth, FRONT / (FRONT + BACK))
    w = np.maximum(a, 1e-4)[..., None]

    def small(x, wt=None):
        x = x if x.ndim == 3 else x[..., None]
        q = (x * wt if wt is not None else x).reshape(ph * scale, 2, pw * scale, 2, -1).mean((1, 3))
        return q / wt.reshape(ph * scale, 2, pw * scale, 2, 1).mean((1, 3)) if wt is not None else q
    n = small(n, w)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    return {"col": small(col, w), "a": small(a)[..., 0], "n": n, "ao": small(ao, w)[..., 0], "rough": small(rough, w)[..., 0],
            "depth": small(depth, w)[..., 0]}


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def main():
    from PIL import Image
    from scipy.ndimage import distance_transform_edt
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--scale", type=int, default=1)
    ap.add_argument("--keep", help="folder for the rendered modules; those already in it are not rendered again (after a stop)")
    q = ap.parse_args()
    os.makedirs(q.out, exist_ok=True)
    mods = bt.modules(np.random.default_rng(bt.SEED))
    rects = bt.pack(mods)
    k = q.scale
    AW, AH = bt.ATLAS[0] * k, bt.ATLAS[1] * k
    col, nrm = np.full((AH, AW, 3), 0.5, np.float32), np.zeros((AH, AW, 3), np.float32)
    nrm[..., 2] = 1
    srd = np.zeros((AH, AW, 3), np.float32)
    srd[:] = (1.0, 0.85, FRONT / (FRONT + BACK))
    alpha = np.zeros((AH, AW), np.float32)
    with tempfile.TemporaryDirectory() as tmp:
        if q.keep:
            os.makedirs(q.keep, exist_ok=True)
            tmp = q.keep
        for name, (x, y, w, h) in rects.items():
            if q.only and name not in q.only:
                continue
            p = bake(name, mods[name].w, mods[name].h, w, h, k, tmp)
            s = np.s_[y * k:(y + h) * k, x * k:(x + w) * k]
            col[s], nrm[s], alpha[s] = p["col"], p["n"], p["a"]
            srd[s] = np.stack([p["ao"], p["rough"], p["depth"]], -1)
            print("baked", name, flush=True)
    hole = alpha < 0.5                                       # colour goes on a little outside the cut-out, for the mipmaps
    idx = distance_transform_edt(hole, return_distances=False, return_indices=True)
    col, nrm, srd = (v[idx[0], idx[1]] for v in (col, nrm, srd))
    b8 = lambda v: (np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)                                   # noqa: E731
    Image.fromarray(np.dstack([b8(srgb(col)), b8(alpha)])).save(os.path.join(q.out, "openings_b.png"))
    Image.fromarray(b8(nrm * 0.5 + 0.5)).save(os.path.join(q.out, "openings_n.png"))
    Image.fromarray(b8(srd)).save(os.path.join(q.out, "openings_s.png"))


if __name__ == "__main__":
    main()
