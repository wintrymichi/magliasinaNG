//! Draws the surface textures of the game out of noise and rules: no picture is read.

pub mod field;
pub mod noise;
pub mod surfaces;
pub mod walls;

use field::Field;
use surfaces::Kind;

/// Pixels, four channels, rows from the top.
pub struct Picture {
    pub w: usize,
    pub h: usize,
    pub rgba: Vec<u8>,
}

fn byte(x: f32) -> u8 {
    (x.clamp(0.0, 1.0) * 255.0 + 0.5) as u8
}

/// Moves the middle of a field to 0, so that far away, where a pixel is the mean of all, nothing is left of it. What `byte`
/// cuts off at the ends is part of the mean, so it takes some rounds.
fn centred(f: &Field) -> Field {
    let mut off = f.mean();
    for _ in 0..6 {
        off += f.map(|x| (x - off).clamp(-0.5, 0.5)).mean();
    }
    f.map(|x| (x - off).clamp(-0.5, 0.5))
}

/// One layer: R, G the normal (east, up the picture, OpenGL), B roughness and A shade, both 0.5 where they change nothing.
/// The shade is a factor of the colour, twice A, and has the hollows in it.
pub fn layer(k: &Kind, n: usize) -> Picture {
    let px = k.size_m / n as f32;
    let s = (k.draw)(n, px);
    let (sx, sy) = s.height.slope(px);
    let hollow = s.height.hollows(5, k.deep);
    let shade = centred(&s.shade.zip(&hollow, |t, d| 0.5 * (1.0 + t) * (0.35 + 0.65 * d)));
    let rough = centred(&s.rough);
    let mut rgba = vec![0; n * n * 4];
    for i in 0..n * n {
        let (x, y) = (-sx.v[i], sy.v[i]);
        let l = (x * x + y * y + 1.0).sqrt();
        rgba[i * 4] = byte(0.5 + 0.5 * x / l);
        rgba[i * 4 + 1] = byte(0.5 + 0.5 * y / l);
        rgba[i * 4 + 2] = byte(0.5 + rough.v[i]);
        rgba[i * 4 + 3] = byte(0.5 + shade.v[i]);
    }
    Picture { w: n, h: n, rgba }
}

/// A layer of a wall: R, G the normal, B the tone (0.5 changes nothing, the hollows in it), A the stone's number, 0 in a joint.
pub fn wall(k: &walls::Kind, n: usize) -> Picture {
    let px = walls::SIZE_M / n as f32;
    let s = (k.draw)(n, k.variant);
    let (sx, sy) = s.height.slope(px);
    let hollow = s.height.hollows((n as i64 / 170).max(1), k.deep);
    let shade = centred(&s.shade.zip(&hollow, |t, d| 0.5 * (1.0 + t) * (0.30 + 0.70 * d)));
    let mut rgba = vec![0; n * n * 4];
    for i in 0..n * n {
        let (x, y) = (-sx.v[i], sy.v[i]);
        let l = (x * x + y * y + 1.0).sqrt();
        rgba[i * 4] = byte(0.5 + 0.5 * x / l);
        rgba[i * 4 + 1] = byte(0.5 + 0.5 * y / l);
        rgba[i * 4 + 2] = byte(0.5 + shade.v[i]);
        rgba[i * 4 + 3] = byte(s.stone.v[i]);
    }
    Picture { w: n, h: n, rgba }
}

pub fn weather(n: usize) -> Picture {
    let f = surfaces::weather(n);
    let f = [centred(&f[0]).map(|x| x + 0.5), f[1].clone(), centred(&f[2]).map(|x| x + 0.5), f[3].clone()];
    let rgba = (0..n * n * 4).map(|i| byte(f[i % 4].v[i / 4])).collect();
    Picture { w: n, h: n, rgba }
}

/// One picture under the other, as Godot's importer of texture arrays wants them.
pub fn stack(p: &[Picture]) -> Picture {
    Picture { w: p[0].w, h: p.iter().map(|p| p.h).sum(), rgba: p.iter().flat_map(|p| p.rgba.iter().copied()).collect() }
}

/// A layer as it looks in low sun from the upper left, in the colour given (sRGB 0..1), for the eye only.
pub fn lit(p: &Picture, colour: [f32; 3]) -> Picture {
    lit_by(p, |c| (colour, c[3]))
}

/// `look`: the colour of a pixel and its shade byte
pub fn lit_by(p: &Picture, look: impl Fn(&[u8]) -> ([f32; 3], u8)) -> Picture {
    let sun = [-0.55f32, 0.55, 0.63];
    let mut rgba = vec![255; p.rgba.len()];
    for (o, c) in rgba.chunks_mut(4).zip(p.rgba.chunks(4)) {
        let (x, y) = (c[0] as f32 / 127.5 - 1.0, c[1] as f32 / 127.5 - 1.0);
        let z = (1.0 - x * x - y * y).max(0.0).sqrt();
        let (colour, shade) = look(c);
        let l = 0.30 + 1.10 * (x * sun[0] + y * sun[1] + z * sun[2]).max(0.0);
        for k in 0..3 {
            o[k] = byte((colour[k].powf(2.2) * l * 2.0 * shade as f32 / 255.0).max(0.0).powf(1.0 / 2.2));
        }
    }
    Picture { w: p.w, h: p.h, rgba }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rayon::prelude::*;
    const N: usize = 256;

    /// The step over the side is no bigger than the steps inside.
    #[test]
    fn no_seams() {
        let mut all: Vec<(String, Picture)> = surfaces::ALL.par_iter().map(|k| (k.name.to_string(), layer(k, N))).collect();
        all.push(("weather".into(), weather(N)));
        for (name, p) in &all {
            for c in 0..4 {
                let at = |x: usize, y: usize| p.rgba[(y * N + x) * 4 + c] as f64;
                let across = |x: usize| (0..N).map(|y| (at(x, y) - at((x + 1) % N, y)).abs()).sum::<f64>() / N as f64;
                let down = |y: usize| (0..N).map(|x| (at(x, y) - at(x, (y + 1) % N)).abs()).sum::<f64>() / N as f64;
                for f in [&across as &dyn Fn(usize) -> f64, &down] {
                    let worst = (0..N - 1).map(f).fold(0.0, f64::max);
                    assert!(f(N - 1) <= worst * 1.15 + 0.5, "{name} channel {c}: {} at the side, {worst} inside", f(N - 1));
                }
            }
        }
    }

    /// From afar a layer is its mean, and that must change nothing: flat normal, roughness and shade 0.5.
    #[test]
    fn neutral_from_afar() {
        surfaces::ALL.par_iter().for_each(|k| {
            let p = layer(k, N);
            for c in 0..4 {
                let m = p.rgba.iter().skip(c).step_by(4).map(|&x| x as f64).sum::<f64>() / (N * N) as f64;
                assert!((m - 127.5).abs() < 2.0, "{} channel {c}: mean {m}", k.name);
            }
        });
    }

    #[test]
    fn same_every_time() {
        surfaces::ALL.par_iter().for_each(|k| assert!(layer(k, 128).rgba == layer(k, 128).rgba, "{}", k.name));
    }

    /// The game lays them by the place on the map, whose origin moves by tiles of 384 m.
    #[test]
    fn whole_number_in_a_map_tile() {
        for k in &surfaces::ALL {
            assert_eq!(384.0 % k.size_m, 0.0, "{}", k.name);
        }
    }

    /// Every wall goes on where its layer ends, and where its other variant lies beside it.
    #[test]
    fn walls_fit_beside_each_other() {
        let all: Vec<Picture> = walls::ALL.par_iter().map(|k| wall(k, N)).collect();
        let step = |p: &Picture, q: &Picture, x: usize, u: usize| (0..N).map(|y| (p.rgba[(y * N + x) * 4 + 3] as f64 - q.rgba[(y * N + u) * 4 + 3] as f64).abs()).sum::<f64>() / N as f64;
        for (i, k) in walls::ALL.iter().enumerate() {
            let p = &all[i];
            let worst = (0..N - 1).map(|x| step(p, p, x, x + 1)).fold(0.0, f64::max);
            for (j, q) in walls::ALL.iter().zip(&all).enumerate().filter(|(_, (o, _))| o.draw as usize == k.draw as usize).map(|(j, (_, q))| (j, q)) {
                let s = step(p, q, N - 1, 0);
                assert!(s <= worst * 1.25 + 1.0, "{} beside layer {j}: {s} at the side, {worst} inside", k.name);
            }
        }
    }

    #[test]
    fn walls_same_every_time() {
        walls::ALL.par_iter().for_each(|k| assert!(wall(k, 128).rgba == wall(k, 128).rgba, "{}", k.name));
    }
}
