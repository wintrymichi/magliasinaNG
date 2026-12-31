//! Noise that repeats without a seam: every lattice wraps after a whole number of cells. Coordinates go from 0 to 1 over the tile.

/// A number from integers, the same on every machine.
pub fn hash(x: i32, y: i32, seed: u32) -> u32 {
    let mut h = (x as u32).wrapping_mul(0x9E37_79B1) ^ (y as u32).wrapping_mul(0x85EB_CA77) ^ seed.wrapping_mul(0xC2B2_AE3D);
    h = (h ^ (h >> 15)).wrapping_mul(0x2C1B_3C6D);
    h = (h ^ (h >> 12)).wrapping_mul(0x297A_2D39);
    h ^ (h >> 15)
}

/// 0..1
pub fn unit(h: u32) -> f32 {
    (h >> 8) as f32 / 16_777_216.0
}

/// A stream of numbers 0..1 for things that are strewn about.
pub struct Rng(u32, i32);

impl Rng {
    pub fn new(seed: u32) -> Self {
        Rng(seed, 0)
    }
    pub fn next(&mut self) -> f32 {
        self.1 += 1;
        unit(hash(self.1, 77, self.0))
    }
    pub fn range(&mut self, a: f32, b: f32) -> f32 {
        a + (b - a) * self.next()
    }
}

pub fn smooth(a: f32, b: f32, x: f32) -> f32 {
    let t = ((x - a) / (b - a)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

pub fn mix(a: f32, b: f32, t: f32) -> f32 {
    a + (b - a) * t
}

/// Gradient noise, about -1..1, `nx` by `ny` cells a tile.
pub fn grad2(u: f32, v: f32, nx: i32, ny: i32, seed: u32) -> f32 {
    let (x, y) = (u * nx as f32, v * ny as f32);
    let (x0, y0) = (x.floor(), y.floor());
    let (fx, fy) = (x - x0, y - y0);
    let corner = |i: i32, j: i32| {
        let a = unit(hash((x0 as i32 + i).rem_euclid(nx), (y0 as i32 + j).rem_euclid(ny), seed)) * std::f32::consts::TAU;
        a.cos() * (fx - i as f32) + a.sin() * (fy - j as f32)
    };
    let q = |t: f32| t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
    let (sx, sy) = (q(fx), q(fy));
    1.5 * mix(mix(corner(0, 0), corner(1, 0), sx), mix(corner(0, 1), corner(1, 1), sx), sy)
}

/// Octaves of it, each twice as fine and `gain` as strong; about -1..1.
pub fn fbm2(u: f32, v: f32, nx: i32, ny: i32, octaves: u32, gain: f32, seed: u32) -> f32 {
    let (mut sum, mut amp, mut all) = (0.0, 1.0, 0.0);
    for o in 0..octaves {
        sum += amp * grad2(u, v, nx << o, ny << o, seed.wrapping_add(o * 101));
        all += amp;
        amp *= gain;
    }
    sum / all
}

pub fn fbm(u: f32, v: f32, n: i32, octaves: u32, gain: f32, seed: u32) -> f32 {
    fbm2(u, v, n, n, octaves, gain, seed)
}

/// Sharp crests, 0..1.
pub fn ridged(u: f32, v: f32, n: i32, octaves: u32, gain: f32, seed: u32) -> f32 {
    let (mut sum, mut amp, mut all) = (0.0, 1.0, 0.0);
    for o in 0..octaves {
        let r = 1.0 - grad2(u, v, n << o, n << o, seed.wrapping_add(o * 131)).abs();
        sum += amp * r * r;
        all += amp;
        amp *= gain;
    }
    sum / all
}

pub struct Cell {
    /// distance to the nearest point, in cells
    pub f1: f32,
    /// distance to the border between the two nearest points, in cells: 0 on it
    pub edge: f32,
    /// a number of the nearest point's own
    pub id: u32,
    /// from the nearest point to here, in cells
    pub from: (f32, f32),
}

/// Cells round scattered points, `n` by `n` a tile.
pub fn cells(u: f32, v: f32, n: i32, jitter: f32, seed: u32) -> Cell {
    let (x, y) = (u * n as f32, v * n as f32);
    let (cx, cy) = (x.floor() as i32, y.floor() as i32);
    let point = |i: i32, j: i32| {
        let h = hash(i.rem_euclid(n), j.rem_euclid(n), seed);
        let (a, b) = (unit(h), unit(hash(h as i32, 5, seed)));
        (i as f32 + 0.5 + (a - 0.5) * jitter - x, j as f32 + 0.5 + (b - 0.5) * jitter - y, h)
    };
    let mut best = (f32::MAX, 0.0, 0.0, 0);
    for j in cy - 1..=cy + 1 {
        for i in cx - 1..=cx + 1 {
            let (dx, dy, h) = point(i, j);
            let d = dx * dx + dy * dy;
            if d < best.0 {
                best = (d, dx, dy, h);
            }
        }
    }
    let mut edge = f32::MAX;
    for j in cy - 2..=cy + 2 {
        for i in cx - 2..=cx + 2 {
            let (dx, dy, _) = point(i, j);
            let (ex, ey) = (dx - best.1, dy - best.2);
            let l = (ex * ex + ey * ey).sqrt();
            if l > 1e-5 {
                edge = edge.min(((dx + best.1) * ex + (dy + best.2) * ey) * 0.5 / l);
            }
        }
    }
    Cell { f1: best.0.sqrt(), edge: edge.max(0.0), id: best.3, from: (-best.1, -best.2) }
}
