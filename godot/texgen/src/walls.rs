//! Walls along the roads: masonry of the region and cast concrete. A layer is 4 m wide and high and holds normal x, y, tone and stone:
//! the tone is a factor of the colour (0.5 changes nothing), the stone a number of each block's own (0.3 to 1), 0 in the joints.
//! Masonry comes in two layers that are the same along their sides and differ inside: the game throws a dice for every 4 m, so no
//! pattern comes back at equal steps. The order of `ALL` is that of the lists in godot/game/shaders/roadwall.gdshaderinc.

use crate::field::Field;
use crate::noise::*;

pub const SIZE_M: f32 = 4.0;

pub struct Wall {
    pub height: Field,
    pub shade: Field,
    pub stone: Field,
}

pub struct Kind {
    pub name: &'static str,
    pub deep: f32,
    pub draw: fn(usize, u32) -> Wall,
    pub variant: u32,
}

pub const ALL: [Kind; 12] = [
    Kind { name: "blocks_a", deep: 0.030, draw: blocks, variant: 1 },
    Kind { name: "blocks_b", deep: 0.030, draw: blocks, variant: 2 },
    Kind { name: "rubble_a", deep: 0.035, draw: rubble, variant: 1 },
    Kind { name: "rubble_b", deep: 0.035, draw: rubble, variant: 2 },
    Kind { name: "dry_a", deep: 0.030, draw: dry, variant: 1 },
    Kind { name: "dry_b", deep: 0.030, draw: dry, variant: 2 },
    Kind { name: "boulders_a", deep: 0.090, draw: boulders, variant: 1 },
    Kind { name: "boulders_b", deep: 0.090, draw: boulders, variant: 2 },
    Kind { name: "boards", deep: 0.006, draw: boards, variant: 1 },
    Kind { name: "panels", deep: 0.008, draw: panels, variant: 1 },
    Kind { name: "ribs", deep: 0.030, draw: ribs, variant: 1 },
    Kind { name: "worn", deep: 0.008, draw: worn, variant: 1 },
];

/// Where a point lies in its stone: metres to the joint, a number of the stone's own, place from its middle (-1..1)
#[derive(Clone, Copy)]
struct Stone {
    edge: f32,
    id: u32,
    from: (f32, f32),
}

/// Rows of stones. The rows are the same in every variant, and so is the stone over the side of the tile.
struct Courses {
    rows: Vec<(f32, f32, Vec<(f32, f32, u32)>)>,          // from, to, stones (from, to, number); metres
    round: f32,
    split: f32,
}

impl Courses {
    fn new(low: f32, high: f32, long: (f32, f32), round: f32, split: f32, seed: u32, variant: u32) -> Self {
        let mut r = Rng::new(seed);
        let mut hs = vec![];
        while hs.iter().sum::<f32>() < SIZE_M - 0.5 * low {
            hs.push(r.range(low, high));
        }
        let k = SIZE_M / hs.iter().sum::<f32>();
        let (mut y, mut rows) = (0.0, vec![]);
        for (j, h) in hs.iter().enumerate() {
            let h = h * k;
            let mut same = Rng::new(seed + 1000 + j as u32);
            let mut own = Rng::new(seed + 5000 + j as u32 + 977 * variant);
            let over = same.range(long.0, long.1);
            let first = over * same.range(0.25, 0.75);                         // the stone over the side: from first - over to first
            let room = SIZE_M - over;
            let mut ls = vec![];
            while ls.iter().sum::<f32>() < room - 0.5 * long.0 {
                ls.push(own.range(long.0, long.1));
            }
            let s = room / ls.iter().sum::<f32>();
            let mut x = first;
            let mut stones = vec![(first - over, first, hash(j as i32, 1, seed))];
            for (i, l) in ls.iter().enumerate() {
                stones.push((x, x + l * s, hash(j as i32, 10 + i as i32, seed + 31 * variant)));
                x += l * s;
            }
            stones.push((x, x + over, hash(j as i32, 1, seed)));
            rows.push((y, y + h, stones));
            y += h;
        }
        Courses { rows, round, split }
    }

    /// `x`, `y` in metres, a little outside the tile is allowed
    fn at(&self, x: f32, y: f32) -> Stone {
        let y = y.rem_euclid(SIZE_M);
        let x = if x < 0.0 { x + SIZE_M } else { x };
        let (a, b, stones) = self.rows.iter().find(|r| y < r.1).unwrap_or(self.rows.last().unwrap());
        let x = if x >= stones.last().unwrap().1 { x - SIZE_M } else { x };
        let (c, d, id) = *stones.iter().find(|s| x < s.1).unwrap_or(stones.last().unwrap());
        let (mut a, mut b, mut c, mut d, mut id) = (*a, *b, c, d, id);
        let own = |k: i32| unit(hash(id as i32, k, 7));
        let cut = own(1);
        if cut < self.split && d - c > 1.1 * (b - a) {
            // two or three small ones where the mason had no big one
            let m = mix(a, b, 0.38 + 0.24 * own(2));
            let (up, n) = (y < m, if own(3) < 0.5 { 1.0 } else { 2.0 });
            if up { b = m } else { a = m }
            let n = if up { n } else { 3.0 - n };
            let w = (d - c) / n;
            let i = ((x - c) / w).floor().clamp(0.0, n - 1.0);
            c += i * w;
            d = c + w;
            id = hash(id as i32, 20 + i as i32 + if up { 0 } else { 5 }, 9);
        }
        let (mx, my, hx, hy) = ((c + d) * 0.5, (a + b) * 0.5, (d - c) * 0.5, (b - a) * 0.5);
        let (dx, dy) = ((x - mx).abs(), (y - my).abs());
        let r = self.round * hy.min(hx);
        let (ox, oy) = ((dx - hx + r).max(0.0), (dy - hy + r).max(0.0));
        let out = (ox * ox + oy * oy).sqrt() + (dx - hx + r).max(dy - hy + r).min(0.0) - r;
        Stone { edge: (-out).max(0.0), id, from: ((x - mx) / hx, (y - my) / hy) }
    }
}

fn own(s: &Stone, k: i32) -> f32 {
    unit(hash(s.id as i32, k, 11))
}

/// Stones round scattered points, those near the sides the same in every variant; metres
fn scattered(u: f32, v: f32, nx: i32, ny: i32, jitter: f32, seed: u32, variant: u32) -> Stone {
    let (x, y) = (u * nx as f32, v * ny as f32);
    let (cx, cy) = (x.floor() as i32, y.floor() as i32);
    let (w, h) = (SIZE_M / nx as f32, SIZE_M / ny as f32);
    let point = |i: i32, j: i32| {
        let (a, b) = (i.rem_euclid(nx), j.rem_euclid(ny));
        let side = a < 2 || b < 2 || a >= nx - 2 || b >= ny - 2;
        let id = hash(a, b, if side { seed } else { seed + 131 * variant });
        let (p, q) = (unit(id), unit(hash(id as i32, 5, seed)));
        ((i as f32 + 0.5 + (p - 0.5) * jitter - x) * w, (j as f32 + 0.5 + (q - 0.5) * jitter - y) * h, id)
    };
    // far points are far for big stones: each has a weight
    let pull = |id: u32| 0.035 * w * h * 20.0 * (unit(hash(id as i32, 8, 3)) - 0.5);
    let mut best = (f32::MAX, 0.0, 0.0, 0);
    for j in cy - 2..=cy + 2 {
        for i in cx - 2..=cx + 2 {
            let (dx, dy, id) = point(i, j);
            let d = dx * dx + dy * dy - pull(id);
            if d < best.0 {
                best = (d, dx, dy, id);
            }
        }
    }
    let mut edge = f32::MAX;
    for j in cy - 3..=cy + 3 {
        for i in cx - 3..=cx + 3 {
            let (dx, dy, id) = point(i, j);
            let (ex, ey) = (dx - best.1, dy - best.2);
            let l = (ex * ex + ey * ey).sqrt();
            if l > 1e-4 {
                edge = edge.min((dx * dx + dy * dy - pull(id) - best.0) * 0.5 / l);
            }
        }
    }
    Stone { edge: edge.max(0.0), id: best.3, from: (-best.1 / w, -best.2 / h) }
}

/// Broken faces across a stone; each stone has others, for its number shifts them by whole cells
fn broken(u: f32, v: f32, n: i32, s: &Stone) -> f32 {
    let (du, dv) = ((s.id % 7) as f32 / n as f32 * 3.0, (s.id / 7 % 11) as f32 / n as f32 * 2.0);
    let (a, b) = (u + du, v + dv);
    let bend = 0.35 / n as f32;
    let c = cells(a + bend * fbm(a, b, n, 4, 0.6, 301), b + bend * fbm(a, b, n, 4, 0.6, 302), n, 1.0, 303);
    let k = |i| unit(hash(c.id as i32, i, 304)) - 0.5;
    k(1) + 1.3 * (k(2) * c.from.0 + k(3) * c.from.1)
}

struct Mason {
    joint: f32,       // half a joint, m
    lip: f32,         // the rounding of a stone's rim, m
    stands: (f32, f32),         // how far a stone stands out of the joint, m
    face: f32,        // the roughness of its face, m
    chips: i32,       // broken faces a tile
    tilt: f32,
    fill: f32,        // tone of the joint
    spread: f32,      // how different the stones are
}

fn masonry(n: usize, m: &Mason, at: impl Fn(f32, f32) -> Stone + Sync) -> Wall {
    let on = |s: &Stone| smooth(m.joint, m.joint + 0.006, s.edge);
    let grain = |u: f32, v: f32| fbm(u, v, 48, 5, 0.65, 311);
    // bands of the gneiss run along the stone, steeper in some
    let band = |u: f32, v: f32, s: &Stone| {
        let k = (own(s, 7) * 5.0).floor();
        let vv = v + k * 0.0 + (own(s, 6) * 8.0).floor() / 8.0;
        fbm2(u + 0.02 * fbm(u, v, 6, 3, 0.5, 312), vv, 6, if k < 1.0 { 14 } else { 56 }, 4, 0.6, 313)
    };
    Wall {
        height: Field::from(n, |u, v| {
            let s = at(u, v);
            let body = smooth(m.joint, m.joint + m.lip, s.edge).sqrt();
            let out = mix(m.stands.0, m.stands.1, own(&s, 1));
            let lean = m.tilt * ((own(&s, 2) - 0.5) * s.from.0 + (own(&s, 3) - 0.5) * s.from.1);
            let face = m.face * (1.2 * broken(u, v, m.chips, &s) + 0.5 * broken(u, v, m.chips * 3, &s) + 0.5 * grain(u, v));
            body * (out + lean + face * body) + 0.0025 * fbm(u, v, 90, 4, 0.7, 314)
        }),
        shade: Field::from(n, |u, v| {
            let s = at(u, v);
            let t = own(&s, 4);
            let tone = m.spread * (t - 0.5) + if own(&s, 5) > 0.93 { 0.30 } else { 0.0 } + if own(&s, 5) < 0.08 { -0.25 } else { 0.0 };
            let face = 0.30 * band(u, v, &s) + 0.20 * broken(u, v, m.chips, &s) + 0.22 * grain(u, v);
            mix(m.fill + 0.14 * grain(u, v), tone + face, on(&s))
        }),
        stone: Field::from(n, |u, v| {
            let s = at(u, v);
            on(&s) * (0.35 + 0.65 * own(&s, 8))
        }),
    }
}

fn warp(u: f32, v: f32, by: f32, n: i32, seed: u32) -> (f32, f32) {
    (u * SIZE_M + by * fbm(u, v, n, 4, 0.55, seed), v * SIZE_M + by * fbm(u, v, n, 4, 0.55, seed + 1))
}

/// Squared gneiss in courses, pointed with mortar: the walls of the cantonal roads.
fn blocks(n: usize, variant: u32) -> Wall {
    let c = Courses::new(0.20, 0.40, (0.28, 0.85), 0.16, 0.22, 401, variant);
    let m = Mason { joint: 0.008, lip: 0.030, stands: (0.010, 0.034), face: 0.020, chips: 14, tilt: 0.010, fill: 0.10, spread: 0.62 };
    masonry(n, &m, |u, v| {
        let (x, y) = warp(u, v, 0.030, 10, 411);
        c.at(x, y)
    })
}

/// Field stones of every shape in mortar.
fn rubble(n: usize, variant: u32) -> Wall {
    let m = Mason { joint: 0.010, lip: 0.045, stands: (0.014, 0.044), face: 0.020, chips: 12, tilt: 0.014, fill: 0.16, spread: 0.70 };
    masonry(n, &m, |u, v| {
        let (x, y) = warp(u, v, 0.035, 12, 421);
        scattered(x / SIZE_M, y / SIZE_M, 12, 18, 0.95, 423, variant)
    })
}

/// Flat slabs laid dry, dark gaps between them: terraces and vineyards.
fn dry(n: usize, variant: u32) -> Wall {
    let c = Courses::new(0.07, 0.21, (0.18, 0.80), 0.28, 0.15, 431, variant);
    let m = Mason { joint: 0.006, lip: 0.022, stands: (0.012, 0.055), face: 0.014, chips: 16, tilt: 0.014, fill: -0.62, spread: 0.72 };
    masonry(n, &m, |u, v| {
        let (x, y) = warp(u, v, 0.040, 8, 441);
        c.at(x, y)
    })
}

/// Granite blocks of a cubic metre piled by a digger.
fn boulders(n: usize, variant: u32) -> Wall {
    let c = Courses::new(0.55, 0.95, (0.70, 1.75), 0.30, 0.18, 451, variant);
    let m = Mason { joint: 0.018, lip: 0.090, stands: (0.05, 0.16), face: 0.060, chips: 7, tilt: 0.060, fill: -0.66, spread: 0.46 };
    masonry(n, &m, |u, v| {
        let (x, y) = warp(u, v, 0.11, 5, 461);
        c.at(x, y)
    })
}

fn pores(u: f32, v: f32, many: f32) -> f32 {
    let mut deep = 0.0f32;
    for (k, m) in [(0, 70), (1, 160)] {
        let c = cells(u, v, m, 0.8, 471 + k);
        if unit(hash(c.id as i32, 1, 473)) < many {
            let r = 0.12 + 0.22 * unit(hash(c.id as i32, 2, 473));
            deep = deep.max(1.0 - smooth(r * 0.5, r, c.f1));
        }
    }
    deep
}

fn cement(u: f32, v: f32) -> f32 {
    0.10 * fbm(u, v, 5, 6, 0.6, 481) + 0.07 * fbm(u, v, 80, 3, 0.7, 482)
}

/// Concrete cast against rough boards: their grain, their edges, each took the water its own way.
fn boards(n: usize, _: u32) -> Wall {
    let rows = 28.0;
    let board = |u: f32, v: f32| {
        let y = v * rows;
        let j = y.floor() as i32;
        let shift = unit(hash(j, 1, 491));
        let x = (u + shift).fract() * 2.0;                     // a board is 2 m long
        let d = (y.fract().min(1.0 - y.fract()) * SIZE_M / rows).min(x.fract().min(1.0 - x.fract()) * 2.0 * 1.5);
        (d, hash(j, x.floor() as i32, 492))
    };
    let grain = |u: f32, v: f32, id: u32| fbm2(u + unit(id) * 3.0_f32.floor(), v, 5, 190, 3, 0.6, 493 + id % 5);
    Wall {
        height: Field::from(n, |u, v| {
            let (d, id) = board(u, v);
            0.0035 * (unit(hash(id as i32, 2, 494)) - 0.5) + 0.0045 * (1.0 - smooth(0.0, 0.007, d)) + 0.0011 * grain(u, v, id) - 0.004 * pores(u, v, 0.05)
        }),
        shade: Field::from(n, |u, v| {
            let (d, id) = board(u, v);
            0.34 * (unit(hash(id as i32, 3, 494)) - 0.5) + 0.16 * grain(u, v, id) - 0.20 * (1.0 - smooth(0.0, 0.006, d)) + cement(u, v) - 0.25 * pores(u, v, 0.05)
        }),
        stone: Field::new(n, 0.65),
    }
}

/// Concrete of big smooth forms: joints every 2 m and 1 m, the holes of the ties, pores.
fn panels(n: usize, _: u32) -> Wall {
    let form = |u: f32, v: f32| {
        let (x, y) = (u * 2.0, v * 4.0);
        let (fx, fy) = (x.fract(), y.fract());
        let d = (fx.min(1.0 - fx) * 2.0).min(fy.min(1.0 - fy));
        let (tx, ty) = (((fx - 0.5).abs() - 0.30) * 2.0, (fy - 0.5).abs() - 0.28);
        (d, (tx * tx + ty * ty).sqrt(), hash(x.floor() as i32, y.floor() as i32, 501))
    };
    Wall {
        height: Field::from(n, |u, v| {
            let (d, t, id) = form(u, v);
            0.003 * (unit(id) - 0.5) - 0.006 * (1.0 - smooth(0.002, 0.008, d)) - 0.018 * (1.0 - smooth(0.014, 0.020, t)) - 0.004 * pores(u, v, 0.10) + 0.0008 * fbm(u, v, 6, 6, 0.6, 502)
        }),
        shade: Field::from(n, |u, v| {
            let (d, t, id) = form(u, v);
            0.20 * (unit(hash(id as i32, 3, 503)) - 0.5) - 0.34 * (1.0 - smooth(0.001, 0.008, d)) - 0.50 * (1.0 - smooth(0.014, 0.020, t)) + 1.3 * cement(u, v) - 0.25 * pores(u, v, 0.10)
        }),
        stone: Field::new(n, 0.65),
    }
}

/// Upright ribs with broken crests, as on the walls of motorways and ramps.
fn ribs(n: usize, _: u32) -> Wall {
    let rib = |u: f32| {
        let x = u * 40.0;
        ((x.fract() - 0.5).abs() * 2.0, x.floor() as i32)
    };
    let broke = |u: f32, v: f32| {
        let i = rib(u).1;
        fbm2(i as f32 / 40.0 + 0.0125, v, 40, 30, 4, 0.6, 511) + 0.5 * fbm(u, v, 60, 3, 0.6, 512)
    };
    Wall {
        height: Field::from(n, |u, v| {
            let (d, _) = rib(u);
            let up = 1.0 - smooth(0.42, 0.66, d);
            up * (0.026 + 0.014 * broke(u, v)) + 0.002 * fbm(u, v, 70, 4, 0.6, 513)
        }),
        shade: Field::from(n, |u, v| {
            let up = 1.0 - smooth(0.42, 0.66, rib(u).0);
            mix(-0.18, 0.10 + 0.34 * broke(u, v), up) + cement(u, v)
        }),
        stone: Field::new(n, 0.65),
    }
}

/// Old concrete: the skin has gone in places and the gravel shows, cracks run through it, each pour ends in a line.
fn worn(n: usize, _: u32) -> Wall {
    let gone = |u: f32, v: f32| smooth(0.06, 0.26, fbm(u, v, 5, 6, 0.62, 521));
    let gravel = |u: f32, v: f32| {
        let c = cells(u, v, 130, 0.95, 522);
        (smooth(0.02, 0.30, c.edge), unit(hash(c.id as i32, 1, 523)))
    };
    let crack = |u: f32, v: f32| {
        let w = 0.05;
        let c = cells(u + w * fbm(u, v, 5, 5, 0.6, 524), v + w * fbm(u, v, 5, 5, 0.6, 525), 3, 0.9, 526);
        (1.0 - smooth(0.0, 0.0045, c.edge)) * smooth(-0.05, 0.25, fbm(u, v, 3, 2, 0.5, 527))
    };
    let pour = |u: f32, v: f32| {
        let y = v * 4.0 + 0.10 * fbm(u, v, 3, 4, 0.55, 528);
        let d = (y - y.round()).abs();
        1.0 - smooth(0.0, 0.022, d)
    };
    Wall {
        height: Field::from(n, |u, v| {
            let (g, k) = gravel(u, v);
            let a = gone(u, v);
            a * (0.007 * g * (0.5 + 0.7 * k) - 0.008) - 0.006 * crack(u, v) - 0.004 * pour(u, v) + 0.002 * fbm(u, v, 8, 6, 0.6, 529)
        }),
        shade: Field::from(n, |u, v| {
            let (g, k) = gravel(u, v);
            let a = gone(u, v);
            mix(1.6 * cement(u, v), mix(-0.30, 0.55 * (k - 0.5), g), 0.8 * a) - 0.42 * crack(u, v) - 0.20 * pour(u, v)
        }),
        stone: Field::new(n, 0.65),
    }
}
