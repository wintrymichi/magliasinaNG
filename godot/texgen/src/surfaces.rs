//! The surfaces. Each gives a relief in metres, a roughness offset and a shade (both round 0, + is rougher / lighter).
//! The order of `ALL` is the order of the layers in the game: godot/game/world/surfaces.gd, KINDS.

use crate::field::Field;
use crate::noise::*;

pub struct Surface {
    pub height: Field,
    pub rough: Field,
    pub shade: Field,
}

pub struct Kind {
    pub name: &'static str,
    /// side of a tile in metres; a whole number of them must fit in 384 m (a tile of the map), so that no seam shows
    pub size_m: f32,
    /// depth in metres that makes a hollow dark
    pub deep: f32,
    pub draw: fn(usize, f32) -> Surface,
}

pub const ALL: [Kind; 8] = [
    Kind { name: "asphalt", size_m: 2.0, deep: 0.0016, draw: asphalt },
    Kind { name: "concrete", size_m: 3.0, deep: 0.002, draw: concrete },
    Kind { name: "plaster", size_m: 2.0, deep: 0.002, draw: plaster },
    Kind { name: "grass", size_m: 3.0, deep: 0.022, draw: grass },
    Kind { name: "litter", size_m: 3.0, deep: 0.012, draw: litter },
    Kind { name: "gravel", size_m: 2.0, deep: 0.010, draw: gravel },
    Kind { name: "rock", size_m: 6.0, deep: 0.04, draw: rock },
    Kind { name: "soil", size_m: 3.0, deep: 0.010, draw: soil },
];

/// Stones of two sizes in dark binder, the tops worn smooth.
fn asphalt(n: usize, _px: f32) -> Surface {
    let stone = |u: f32, v: f32| {
        let (wu, wv) = (u + 0.0012 * grad2(u, v, 160, 160, 3), v + 0.0012 * grad2(u, v, 160, 160, 4));
        let big = cells(wu, wv, 120, 0.95, 1);
        let small = cells(wu, wv, 230, 0.95, 2);
        let there = unit(hash(big.id as i32, 1, 9)) < 0.62;
        let a = if there { smooth(0.03, 0.26, big.edge) } else { 0.0 };
        let b = smooth(0.03, 0.30, small.edge) * 0.72;
        if a >= b { (a, big.id) } else { (b, small.id) }
    };
    let worn = |u, v| 0.5 + 0.5 * fbm(u, v, 5, 4, 0.55, 21);
    Surface {
        height: Field::from(n, |u, v| {
            let (h, id) = stone(u, v);
            h * (0.0011 + 0.0007 * unit(hash(id as i32, 2, 9))) + 0.0005 * fbm(u, v, 12, 5, 0.6, 11)
        }),
        rough: Field::from(n, |u, v| {
            let (h, id) = stone(u, v);
            0.10 - h * (0.12 + 0.16 * unit(hash(id as i32, 3, 9))) - 0.05 * worn(u, v)
        }),
        shade: Field::from(n, |u, v| {
            let (h, id) = stone(u, v);
            let t = unit(hash(id as i32, 4, 9));
            let tone = if t > 0.93 { 0.42 } else { (t - 0.5) * 0.42 };
            mix(-0.30, tone, h) + 0.07 * worn(u, v)
        }),
    }
}

/// Cast concrete: air holes, faint joints between the boards, hair cracks.
fn concrete(n: usize, _px: f32) -> Surface {
    let hole = |u: f32, v: f32| {
        let mut deep = 0.0f32;
        for (k, m) in [(0, 60), (1, 130)] {
            let c = cells(u, v, m, 0.8, 31 + k);
            if unit(hash(c.id as i32, 1, 33)) < 0.06 {
                let r = 0.10 + 0.20 * unit(hash(c.id as i32, 2, 33));
                deep = deep.max(1.0 - smooth(r * 0.55, r, c.f1));
            }
        }
        deep
    };
    let crack = |u: f32, v: f32| {
        let w = 0.035;
        let c = cells(u + w * fbm(u, v, 6, 5, 0.6, 41), v + w * fbm(u, v, 6, 5, 0.6, 42), 4, 0.9, 43);
        (1.0 - smooth(0.0, 0.0065, c.edge)) * smooth(0.05, 0.35, fbm(u, v, 3, 2, 0.5, 44))
    };
    let board = |v: f32| {
        let y = v * 12.0;
        let d = (y - y.round()).abs();
        (1.0 - smooth(0.0, 0.03, d), hash(y.floor() as i32, 7, 45))
    };
    Surface {
        height: Field::from(n, |u, v| {
            0.0008 * fbm(u, v, 6, 7, 0.6, 46) - 0.0022 * hole(u, v) - 0.0016 * crack(u, v) + 0.0006 * board(v).0
        }),
        rough: Field::from(n, |u, v| 0.10 * fbm(u, v, 10, 6, 0.65, 47) + 0.08 * hole(u, v)),
        shade: Field::from(n, |u, v| {
            0.10 * fbm(u, v, 4, 6, 0.6, 48) + 0.07 * fbm(u, v, 64, 3, 0.7, 49) + 0.05 * (unit(board(v).1) - 0.5) - 0.09 * hole(u, v) - 0.38 * crack(u, v)
        }),
    }
}

/// Rubbed plaster: grains of sand and the sweep of the board that rubbed it.
fn plaster(n: usize, _px: f32) -> Surface {
    let grain = |u: f32, v: f32| {
        let c = cells(u, v, 260, 0.9, 51);
        (1.0 - smooth(0.12, 0.62, c.f1)) * (0.4 + 0.6 * unit(c.id))
    };
    let sweep = |u: f32, v: f32| {
        let (a, b) = (u + 0.05 * grad2(u, v, 5, 5, 52), v + 0.05 * grad2(u, v, 5, 5, 53));
        fbm2(a, b, 9, 34, 4, 0.55, 54)
    };
    Surface {
        height: Field::from(n, |u, v| 0.0011 * grain(u, v) + 0.0011 * sweep(u, v) + 0.0012 * fbm(u, v, 4, 3, 0.5, 55)),
        rough: Field::from(n, |u, v| 0.05 * sweep(u, v) + 0.04 * grain(u, v)),
        shade: Field::from(n, |u, v| 0.06 * grain(u, v) + 0.05 * sweep(u, v) + 0.05 * fbm(u, v, 5, 5, 0.55, 56)),
    }
}

/// Blades that lean this way and that, in tufts.
fn grass(n: usize, px: f32) -> Surface {
    let base = |u: f32, v: f32| 0.012 * fbm(u, v, 9, 4, 0.55, 61);
    let mut h = Field::from(n, base);
    let mut tone = Field::new(n, -0.42);
    let mut r = Rng::new(62);
    for _ in 0..34_000 {
        let (x, y) = (r.next(), r.next());
        let lean = 2.4 * std::f32::consts::PI * grad2(x, y, 7, 7, 63) + r.range(-0.9, 0.9);
        let (long, wide) = (r.range(0.018, 0.045) / px, r.range(0.0022, 0.0042) / px);
        let (foot, up) = (base(x, y), r.range(0.006, 0.030) * (0.75 + 0.5 * grad2(x, y, 12, 12, 64)));
        let dry = r.next();
        let t = if dry > 0.94 { 0.42 } else { r.range(-0.20, 0.24) };
        h.lay(&mut tone, x, y, lean, long, wide.max(0.75), t, |a, b| {
            let w = 1.0 - ((a + 1.0) * 0.5).powi(3);
            (b.abs() <= w.max(0.2)).then(|| foot + up * (0.35 + 0.65 * (a + 1.0) * 0.5) * (1.0 - 0.3 * b * b))
        });
    }
    Surface { rough: tone.map(|t| 0.03 - 0.12 * t), shade: tone, height: h }
}

/// Fallen leaves, some twigs, crumbs of earth.
fn litter(n: usize, px: f32) -> Surface {
    let mut h = Field::from(n, |u, v| 0.007 * fbm(u, v, 10, 6, 0.62, 71));
    let mut tone = Field::from(n, |u, v| -0.34 + 0.10 * fbm(u, v, 40, 3, 0.6, 72));
    let mut r = Rng::new(73);
    for k in 0..5_200 {
        let (x, y, ang) = (r.next(), r.next(), r.range(0.0, std::f32::consts::TAU));
        let long = r.range(0.022, 0.048);
        let (lift, curl, side) = (0.002 + 0.007 * (k as f32 / 5_200.0) + r.range(0.0, 0.004), r.range(-0.006, 0.010), r.range(-0.004, 0.004));
        let t = r.range(-0.26, 0.34);
        h.lay(&mut tone, x, y, ang, long / px, long * r.range(0.42, 0.62) / px, t, |a, b| {
            let w = (1.0 - a * a).powf(0.8) * (1.0 - 0.18 * a);
            let vein = (1.0 - smooth(0.0, 0.10, b.abs())) * 0.0009;
            (b.abs() < w).then(|| lift + curl * b * b + side * a - vein)
        });
    }
    for _ in 0..150 {
        let (x, y, ang, t) = (r.next(), r.next(), r.range(0.0, std::f32::consts::TAU), r.range(-0.30, 0.05));
        let (long, wide) = (r.range(0.04, 0.16) / px, r.range(0.003, 0.006) / px);
        h.lay(&mut tone, x, y, ang, long, wide, t, |_, b| Some(0.010 + 0.006 * (1.0 - b * b).sqrt()));
    }
    Surface { rough: tone.map(|t| 0.02 - 0.14 * t), shade: tone, height: h }
}

/// Broken stone of two sizes, every stone with a height, a tilt and a tone of its own.
fn gravel(n: usize, _px: f32) -> Surface {
    let stone = |u: f32, v: f32| {
        let (wu, wv) = (u + 0.004 * grad2(u, v, 70, 70, 81), v + 0.004 * grad2(u, v, 70, 70, 82));
        let one = |m: i32, seed: u32, size: f32| {
            let c = cells(wu, wv, m, 0.95, seed);
            let own = |k| unit(hash(c.id as i32, k, 83));
            let dome = smooth(0.0, 0.36, c.edge).sqrt();
            let tilt = 0.35 * (c.f1 * (own(1) * 40.0 + u * m as f32 * 3.0).sin());
            (size * dome * (0.45 + 0.75 * own(2) + 0.3 * tilt), c.id)
        };
        let (a, b) = (one(52, 84, 0.017), one(105, 85, 0.010));
        if a.0 >= b.0 { a } else { b }
    };
    Surface {
        height: Field::from(n, |u, v| stone(u, v).0 + 0.0008 * fbm(u, v, 60, 4, 0.6, 86)),
        rough: Field::from(n, |u, v| 0.10 * (unit(hash(stone(u, v).1 as i32, 5, 83)) - 0.5)),
        shade: Field::from(n, |u, v| {
            let id = stone(u, v).1 as i32;
            0.62 * (unit(hash(id, 6, 83)) - 0.5) + 0.10 * fbm(u, v, 90, 3, 0.6, 87)
        }),
    }
}

/// Gneiss: broken faces of three sizes, each tilted its own way, with bands across them and lichen on top.
fn rock(n: usize, _px: f32) -> Surface {
    let face = |u: f32, v: f32, m: i32, bend: f32, seed: u32| {
        let (a, b) = (u + bend * fbm(u, v, m, 5, 0.6, seed), v + bend * fbm(u, v, m, 5, 0.6, seed + 1));
        let c = cells(a, b, m, 1.0, seed + 2);
        let own = |k| unit(hash(c.id as i32, k, seed)) - 0.5;
        (own(1) + 1.5 * (own(2) * c.from.0 + own(3) * c.from.1), own(4))
    };
    let faces = |u: f32, v: f32| {
        let (a, b, c) = (face(u, v, 5, 0.09, 91), face(u, v, 13, 0.035, 94), face(u, v, 34, 0.013, 97));
        (0.085 * a.0 + 0.040 * b.0 + 0.016 * c.0, 0.45 * a.1 + 0.35 * b.1 + 0.35 * c.1)
    };
    let band = |u: f32, v: f32| fbm2(u + 0.05 * fbm(u, v, 3, 4, 0.5, 100), v + 0.05 * fbm(u, v, 3, 4, 0.5, 110), 4, 30, 5, 0.6, 111);
    let lichen = |u: f32, v: f32| smooth(0.20, 0.44, fbm(u, v, 11, 6, 0.65, 112)) * smooth(-0.1, 0.3, fbm(u, v, 2, 2, 0.5, 113));
    Surface {
        height: Field::from(n, |u, v| faces(u, v).0 + 0.012 * band(u, v) + 0.022 * fbm(u, v, 12, 7, 0.62, 114)),
        rough: Field::from(n, |u, v| 0.08 * lichen(u, v) + 0.05 * band(u, v)),
        shade: Field::from(n, |u, v| 0.18 * faces(u, v).1 + 0.20 * band(u, v) + 0.18 * lichen(u, v) + 0.14 * fbm(u, v, 60, 4, 0.65, 115)),
    }
}

/// Earth: clods, small stones, dry cracks here and there.
fn soil(n: usize, _px: f32) -> Surface {
    let pebble = |u: f32, v: f32| {
        let c = cells(u, v, 90, 0.9, 101);
        let there = unit(hash(c.id as i32, 1, 102)) < 0.13;
        let r = 0.16 + 0.22 * unit(hash(c.id as i32, 2, 102));
        (if there { (1.0 - (c.f1 / r).powi(2)).max(0.0).sqrt() } else { 0.0 }, c.id)
    };
    let dry = |u: f32, v: f32| {
        let c = cells(u + 0.02 * fbm(u, v, 12, 4, 0.6, 103), v + 0.02 * fbm(u, v, 12, 4, 0.6, 104), 17, 0.9, 105);
        (1.0 - smooth(0.0, 0.06, c.edge)) * smooth(0.0, 0.35, fbm(u, v, 3, 3, 0.5, 106))
    };
    Surface {
        height: Field::from(n, |u, v| 0.016 * fbm(u, v, 8, 8, 0.62, 107) + 0.007 * pebble(u, v).0 - 0.006 * dry(u, v)),
        rough: Field::from(n, |u, v| 0.05 * fbm(u, v, 12, 4, 0.6, 108) - 0.10 * pebble(u, v).0),
        shade: Field::from(n, |u, v| {
            let p = pebble(u, v);
            mix(0.20 * fbm(u, v, 14, 6, 0.65, 109) - 0.24 * dry(u, v), 0.30 * unit(hash(p.1 as i32, 3, 102)), smooth(0.0, 0.25, p.0))
        }),
    }
}

/// What the weather does over many metres: one picture, a number a channel, 0.5 = nothing.
/// R clouds of light and dark, G stains (0 none, 1 full), B streaks that run down a wall, A moss (0 none, 1 full).
pub fn weather(n: usize) -> [Field; 4] {
    let clouds = Field::from(n, |u, v| {
        let (a, b) = (u + 0.05 * fbm(u, v, 4, 3, 0.5, 201), v + 0.05 * fbm(u, v, 4, 3, 0.5, 202));
        0.5 + 0.62 * fbm(a, b, 4, 7, 0.58, 203)
    });
    let stains = Field::from(n, |u, v| {
        let mut s = 0.0f32;
        for (k, m) in [(0u32, 9), (1, 21)] {
            let w = 0.35 / m as f32;
            let c = cells(u + w * fbm(u, v, m * 2, 4, 0.6, 211 + k), v + w * fbm(u, v, m * 2, 4, 0.6, 213 + k), m, 0.9, 215 + k);
            if unit(hash(c.id as i32, 1, 217)) < 0.22 {
                let r = 0.12 + 0.26 * unit(hash(c.id as i32, 2, 217));
                // darker at the rim, as a puddle leaves it when it dries
                let rim = 1.0 - smooth(0.0, 0.05, (c.f1 - r * 0.9).abs());
                s = s.max((1.0 - smooth(r * 0.75, r, c.f1)) * 0.65 + 0.35 * rim);
            }
        }
        s * (0.6 + 0.4 * fbm(u, v, 40, 4, 0.6, 218))
    });
    let streaks = Field::from(n, |u, v| {
        let (a, w) = (u + 0.004 * grad2(u, v, 6, 9, 221), fbm2(u, v, 5, 3, 3, 0.5, 222));
        let run = fbm2(a, v, 70, 2, 4, 0.7, 223);
        0.5 - 0.85 * smooth(0.02, 0.42, run) * smooth(-0.25, 0.35, w) + 0.10 * fbm2(a, v, 160, 5, 2, 0.6, 224)
    });
    let moss = Field::from(n, |u, v| {
        let big = fbm(u, v, 3, 3, 0.5, 231);
        smooth(0.05, 0.30, 0.55 * big + 0.75 * fbm(u, v, 18, 6, 0.68, 232) - 0.06)
    });
    [clouds, stains, streaks, moss]
}
