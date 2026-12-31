//! texgen OUT [--size=1024] [--preview=FOLDER]
//! Writes OUT/surfaces.png (all layers, one under the other) and OUT/weather.png.

use rayon::prelude::*;
use std::{fs::File, io::BufWriter, path::Path, time::Instant};
use texgen::{layer, lit, stack, surfaces::ALL, weather, Picture};

fn save(path: &Path, p: &Picture) -> Result<(), Box<dyn std::error::Error>> {
    let mut e = png::Encoder::new(BufWriter::new(File::create(path)?), p.w as u32, p.h as u32);
    e.set_color(png::ColorType::Rgba);
    e.set_depth(png::BitDepth::Eight);
    e.set_compression(png::Compression::Best);
    e.write_header()?.write_image_data(&p.rgba)?;
    Ok(())
}

/// Colours for the preview, about those of the game's own textures.
const COLOURS: [[f32; 3]; 8] = [
    [0.50, 0.50, 0.50], [0.62, 0.61, 0.58], [0.86, 0.78, 0.62], [0.38, 0.42, 0.20],
    [0.42, 0.33, 0.22], [0.50, 0.48, 0.44], [0.48, 0.46, 0.42], [0.42, 0.35, 0.26],
];

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let option = |k: &str| args.iter().find_map(|a| a.strip_prefix(&format!("--{k}=")).map(str::to_string));
    let out = args.iter().find(|a| !a.starts_with("--")).ok_or("usage: texgen OUT [--size=1024] [--preview=FOLDER]")?;
    let n: usize = option("size").map_or(Ok(1024), |s| s.parse())?;
    let t = Instant::now();
    std::fs::create_dir_all(out)?;
    let layers: Vec<Picture> = ALL.par_iter().map(|k| layer(k, n)).collect();
    save(&Path::new(out).join("surfaces.png"), &stack(&layers))?;
    save(&Path::new(out).join("weather.png"), &weather(n))?;
    if let Some(d) = option("preview") {
        std::fs::create_dir_all(&d)?;
        for ((k, p), c) in ALL.iter().zip(&layers).zip(COLOURS) {
            save(&Path::new(&d).join(format!("{}.png", k.name)), &lit(p, c))?;
        }
    }
    println!("{} layers of {n} x {n} and the weather in {:.1} s", ALL.len(), t.elapsed().as_secs_f32());
    Ok(())
}
