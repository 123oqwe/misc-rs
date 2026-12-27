//! 投递捣乱器空壳（红提交）。

#[derive(Debug, Clone)]
pub struct Chaos {
    pub seed: u64,
    pub drop_pct: u32,
    pub dup_pct: u32,
}

impl Chaos {
    pub fn new(seed: u64) -> Self {
        Chaos {
            seed,
            drop_pct: 0,
            dup_pct: 0,
        }
    }

    pub fn drop_percent(mut self, pct: u32) -> Self {
        self.drop_pct = pct;
        self
    }

    pub fn dup_percent(mut self, pct: u32) -> Self {
        self.dup_pct = pct;
        self
    }

    pub fn mix<T: Clone>(&self, items: &[T]) -> Vec<T> {
        items.to_vec()
    }
}

pub fn first_duplicate<T: Eq>(_delivered: &[T]) -> Option<usize> {
    None
}

pub fn diagnose<T: Eq + std::fmt::Debug>(_original: &[T], _delivered: &[T]) -> Result<(), String> {
    Err("not built yet".to_string())
}
