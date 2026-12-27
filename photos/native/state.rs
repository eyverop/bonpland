//! What the page has asked for. It is the whole edit: the file is not touched until it is saved.
use serde::Deserialize;

#[derive(Clone, Debug, Default, Deserialize, PartialEq)]
#[serde(default, rename_all = "camelCase")]
pub struct State {
    /// Start from the picture as it was before it was ever saved here.
    pub original: bool,
    /// Removed objects, by the number that `erase` gave them.
    pub erased: Vec<usize>,
    pub flip: bool,
    /// Quarter turns, clockwise, after the flip.
    pub turn: i32,
    /// Degrees, clockwise.
    pub angle: f32,
    /// Fractions of the turned picture.
    pub crop: Option<Rect>,
    /// 0 to 100: how much of the automatic correction.
    pub auto: f32,
    pub light: Light,
    pub color: Color,
    pub lamps: Vec<Lamp>,
    /// 0 to 100: how dark the picture gets around the lamps.
    pub dim: f32,
    pub background: Background,
    pub filter: Filter,
    pub strokes: Vec<Stroke>,
}

impl State {
    /// Nothing to draw, whatever the page keeps ready for a blur or a filter that is off.
    pub fn untouched(&self) -> bool {
        let filter = Filter {
            name: String::new(),
            ..self.filter
        };
        *self
            == State {
                original: self.original,
                background: Background {
                    kind: Kind::Keep,
                    ..self.background
                },
                filter,
                ..State::default()
            }
    }
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq)]
pub struct Rect {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

/// Every one from -100 to 100.
#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq)]
#[serde(default)]
pub struct Light {
    pub brightness: f32,
    pub exposure: f32,
    pub contrast: f32,
    pub highlights: f32,
    pub shadows: f32,
    pub vignette: f32,
}

#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq)]
#[serde(default)]
pub struct Color {
    pub saturation: f32,
    pub warmth: f32,
    pub tint: f32,
}

/// Its place is a fraction of the picture as it is in the file.
#[derive(Clone, Copy, Debug, Deserialize, PartialEq)]
pub struct Lamp {
    pub x: f32,
    pub y: f32,
    pub color: [u8; 3],
    pub intensity: f32,
    pub softness: f32,
}

#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq)]
#[serde(default)]
pub struct Background {
    pub kind: Kind,
    pub blur: f32,
    pub color: [u8; 3],
}

#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum Kind {
    #[default]
    Keep,
    Blur,
    Remove,
    Color,
}

#[derive(Clone, Debug, Default, Deserialize, PartialEq)]
#[serde(default)]
pub struct Filter {
    pub name: String,
    pub amount: f32,
}

/// Points and width in pixels of the picture as it is in the file.
#[derive(Clone, Debug, Default, Deserialize, PartialEq)]
pub struct Stroke {
    #[serde(default)]
    pub marker: bool,
    #[serde(default)]
    pub color: [u8; 3],
    pub width: f32,
    pub points: Vec<[f32; 2]>,
}
