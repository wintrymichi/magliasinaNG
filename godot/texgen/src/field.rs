//! A square of numbers that wraps at its sides, and what is derived from a relief.

use rayon::prelude::*;

#[derive(Clone)]
pub struct Field {
    pub n: usize,
    pub v: Vec<f32>,
}

impl Field {
    pub fn new(n: usize, value: f32) -> Self {
        Field { n, v: vec![value; n * n] }
    }

    /// `f(u, v)` at the middle of every pixel, 0..1.
    pub fn from(n: usize, f: impl Fn(f32, f32) -> f32 + Sync) -> Self {
        let v = (0..n * n).into_par_iter().map(|i| f(((i % n) as f32 + 0.5) / n as f32, ((i / n) as f32 + 0.5) / n as f32)).collect();
        Field { n, v }
    }

    pub fn at(&self, x: i64, y: i64) -> f32 {
        let n = self.n as i64;
        self.v[(y.rem_euclid(n) * n + x.rem_euclid(n)) as usize]
    }

    pub fn mean(&self) -> f32 {
        (self.v.iter().map(|&x| x as f64).sum::<f64>() / self.v.len() as f64) as f32
    }

    pub fn zip(&self, o: &Field, f: impl Fn(f32, f32) -> f32 + Sync) -> Field {
        Field { n: self.n, v: self.v.par_iter().zip(&o.v).map(|(&a, &b)| f(a, b)).collect() }
    }

    pub fn map(&self, f: impl Fn(f32) -> f32 + Sync) -> Field {
        Field { n: self.n, v: self.v.par_iter().map(|&a| f(a)).collect() }
    }

    /// Box blur of radius `r` pixels, twice, over the sides.
    pub fn blur(&self, r: i64) -> Field {
        let mut f = self.clone();
        for _ in 0..2 {
            for across in [true, false] {
                let n = f.n;
                let v = (0..n * n)
                    .into_par_iter()
                    .map(|i| {
                        let (x, y) = ((i % n) as i64, (i / n) as i64);
                        (-r..=r).map(|d| if across { f.at(x + d, y) } else { f.at(x, y + d) }).sum::<f32>() / (2 * r + 1) as f32
                    })
                    .collect();
                f = Field { n, v };
            }
        }
        f
    }

    /// Slope east and south of a relief in metres; a pixel is `px` metres wide.
    pub fn slope(&self, px: f32) -> (Field, Field) {
        let n = self.n;
        let d = |dx: i64, dy: i64| Field {
            n,
            v: (0..n * n)
                .into_par_iter()
                .map(|i| {
                    let (x, y) = ((i % n) as i64, (i / n) as i64);
                    (self.at(x + dx, y + dy) - self.at(x - dx, y - dy)) / (2.0 * px)
                })
                .collect(),
        };
        (d(1, 0), d(0, 1))
    }

    /// How dark a hollow is: 1 in the open, less where the surroundings (`r` pixels) are `deep` metres higher.
    pub fn hollows(&self, r: i64, deep: f32) -> Field {
        self.zip(&self.blur(r), |h, round| (-(round - h).max(0.0) / deep).exp())
    }

    /// Lays a small thing on the field, over the sides: `f(along, across)` in -1..1 gives its height or None beside it.
    /// Where it lies higher than what is there, `mark` gets `tone`.
    #[allow(clippy::too_many_arguments)]
    pub fn lay(&mut self, mark: &mut Field, x: f32, y: f32, angle: f32, long: f32, wide: f32, tone: f32, f: impl Fn(f32, f32) -> Option<f32>) {
        let n = self.n as i64;
        let (cx, cy, r) = (x * n as f32, y * n as f32, long.max(wide).ceil() as i64 + 1);
        let (c, s) = (angle.cos(), angle.sin());
        for j in cy as i64 - r..=cy as i64 + r {
            for i in cx as i64 - r..=cx as i64 + r {
                let (dx, dy) = (i as f32 + 0.5 - cx, j as f32 + 0.5 - cy);
                let (a, b) = ((dx * c + dy * s) / long, (dy * c - dx * s) / wide);
                if a.abs() > 1.0 || b.abs() > 1.0 {
                    continue;
                }
                if let Some(h) = f(a, b) {
                    let k = (j.rem_euclid(n) * n + i.rem_euclid(n)) as usize;
                    if h > self.v[k] {
                        self.v[k] = h;
                        mark.v[k] = tone;
                    }
                }
            }
        }
    }
}
