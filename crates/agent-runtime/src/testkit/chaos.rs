//! 投递捣乱器（P1-X47）：同一个种子，同样的重复、丢失、乱序。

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
        self.drop_pct = pct.min(100);
        self
    }

    pub fn dup_percent(mut self, pct: u32) -> Self {
        self.dup_pct = pct.min(100);
        self
    }

    pub fn mix<T: Clone>(&self, items: &[T]) -> Vec<T> {
        let mut rng = Rng(self.seed ^ 0x9e37_79b9_7f4a_7c15);
        let mut pool: Vec<T> = items.to_vec();
        for index in (1..pool.len()).rev() {
            let swap = rng.below(index + 1);
            pool.swap(index, swap);
        }
        let drop_pct = self.drop_pct.min(100) as usize;
        let dup_pct = self.dup_pct.min(100) as usize;
        let drop_count = pool.len() * drop_pct / 100;
        pool.drain(..drop_count).for_each(drop);
        let dup_count = (items.len() * dup_pct / 100).min(pool.len());
        let mut sources = pool.clone();
        for index in (1..sources.len()).rev() {
            let swap = rng.below(index + 1);
            sources.swap(index, swap);
        }
        sources.truncate(dup_count);
        let mut out = pool;
        for item in sources {
            let at = if out.is_empty() {
                0
            } else {
                rng.below(out.len() + 1)
            };
            out.insert(at, item);
        }
        out
    }
}

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut value = self.0;
        value = (value ^ (value >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        value = (value ^ (value >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        value ^ (value >> 31)
    }

    fn below(&mut self, bound: usize) -> usize {
        if bound == 0 {
            0
        } else {
            (self.next() % bound as u64) as usize
        }
    }
}

pub fn first_duplicate<T: Eq>(delivered: &[T]) -> Option<usize> {
    for (index, item) in delivered.iter().enumerate() {
        if delivered[..index].iter().any(|earlier| earlier == item) {
            return Some(index);
        }
    }
    None
}

pub fn diagnose<T: Eq + std::fmt::Debug>(original: &[T], delivered: &[T]) -> Result<(), String> {
    for (index, item) in delivered.iter().enumerate() {
        let seen = delivered[..=index]
            .iter()
            .filter(|other| *other == item)
            .count();
        let expected = original.iter().filter(|other| *other == item).count();
        if seen > expected {
            return Err(format!(
                "duplicate at index {index}: {item:?} (original had {expected} copies)"
            ));
        }
    }
    for (index, item) in original.iter().enumerate() {
        let seen = delivered.iter().filter(|other| *other == item).count();
        let expected = original[..=index]
            .iter()
            .filter(|other| *other == item)
            .count();
        if seen < expected {
            return Err(format!("missing original index {index}: {item:?}"));
        }
    }
    Ok(())
}
