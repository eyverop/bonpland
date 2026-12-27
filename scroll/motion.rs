//! Chromium's dead zone and acceleration curve, in high-resolution wheel units.
const FAR: f64 = 500.;
const DEAD: f64 = 15.;
const FIRST: f64 = 64.; // libinput holds back the first half notch.
pub const TICK_MS: i32 = 8;

fn speed(distance: f64) -> f64 {
    if distance.abs() <= DEAD {
        return 0.;
    }
    distance.signum() * distance.abs().powf(2.2) * 0.000008 * 1000. * 2.
}

pub struct Motion {
    factor: f64,
    offset: [f64; 2],
    way: Option<(usize, bool)>,
    rest: f64,
}
impl Motion {
    pub fn new(factor: f64) -> Self {
        Self {
            factor,
            offset: [0.; 2],
            way: None,
            rest: 0.,
        }
    }
    pub fn move_by(&mut self, axis: usize, value: i32) {
        self.offset[axis] =
            (self.offset[axis] + f64::from(value) * self.factor.abs()).clamp(-FAR, FAR);
    }
    pub fn step(&mut self, elapsed: f64) -> (usize, i32) {
        // Only one axis at a time. Down is negative. Natural scrolling flips both.
        let axis = usize::from(self.offset[1].abs() >= self.offset[0].abs());
        let turn =
            speed(self.offset[axis]) * self.factor.signum() * if axis == 1 { -1. } else { 1. };
        let way = (turn != 0.).then_some((axis, turn > 0.));
        if way != self.way {
            self.way = way;
            self.rest = if way.is_some() {
                FIRST.copysign(turn)
            } else {
                0.
            };
        }
        self.rest += turn * elapsed.min(0.05);
        let units = self.rest as i32;
        self.rest -= f64::from(units);
        (axis, units)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn threshold_and_direction() {
        let mut m = Motion::new(1.);
        m.move_by(1, 15);
        assert_eq!(m.step(0.008), (1, 0));
        m.move_by(1, 1);
        assert_eq!(m.step(0.008), (1, -64));
        assert_eq!(m.step(0.008), (1, 0));
        m.move_by(0, 16);
        assert_eq!(m.step(0.008), (1, 0));
        m.move_by(0, 1);
        assert_eq!(m.step(0.008), (0, 64));
        m.move_by(0, -34);
        assert_eq!(m.step(0.008), (0, -64));
    }
    #[test]
    fn natural_and_fractional() {
        let mut m = Motion::new(-0.5);
        m.move_by(1, 200);
        let total: i32 = (0..125).map(|_| m.step(0.008).1).sum();
        assert_eq!(total, 465);
        m.move_by(1, 2000);
        assert_eq!(
            m.step(1.).1,
            (speed(500.) * 0.05 + (speed(100.) % 1.)) as i32
        );
    }
}
