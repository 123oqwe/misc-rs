//! 只许用 `core` 的计数探针（P1-X47）。
//!
//! 只数数、不写文件、不看时间；记录由调它的那一层用 `seen!` 写。

use core::sync::atomic::{AtomicU32, Ordering};

const SLOTS: usize = 1024;

static HITS: [AtomicU32; SLOTS] = [const { AtomicU32::new(0) }; SLOTS];
static STUB_SERIAL: AtomicU32 = AtomicU32::new(0);
static STUB_LAST: AtomicU32 = AtomicU32::new(0);

fn slot(name: &str) -> usize {
    let mut hash: u64 = 0xcbf29ce484222325;
    for byte in name.as_bytes() {
        hash ^= *byte as u64;
        hash = hash.wrapping_mul(0x100000001b3);
    }
    (hash as usize) % SLOTS
}

pub fn record_hit(name: &str) {
    HITS[slot(name)].fetch_add(1, Ordering::Relaxed);
}

pub fn hits(name: &str) -> u32 {
    HITS[slot(name)].load(Ordering::Relaxed)
}

fn parse_id(id: &str) -> (char, u32) {
    let Some(dash) = id.rfind('-') else {
        return ('P', 0);
    };
    let bytes = id.as_bytes();
    let family = bytes.get(dash + 1).copied().unwrap_or(b'P') as char;
    let mut number: u32 = 0;
    for byte in bytes.iter().skip(dash + 2) {
        if byte.is_ascii_digit() {
            number = number
                .saturating_mul(10)
                .saturating_add((byte - b'0') as u32);
        } else {
            break;
        }
    }
    (family, number)
}

pub fn record_stub(id: &str) -> u32 {
    let (family, number) = parse_id(id);
    let encoded = 0x8000_0000u32 | ((family as u32) << 20) | (number & 0x000f_ffff);
    STUB_LAST.store(encoded, Ordering::Relaxed);
    STUB_SERIAL
        .fetch_add(1, Ordering::Relaxed)
        .saturating_add(1)
}

pub fn stub_serial() -> u32 {
    STUB_SERIAL.load(Ordering::Relaxed)
}

pub fn last_stub() -> Option<(char, u32)> {
    let encoded = STUB_LAST.load(Ordering::Relaxed);
    if encoded & 0x8000_0000 == 0 {
        return None;
    }
    let family = ((encoded >> 20) & 0x7f) as u8 as char;
    let number = encoded & 0x000f_ffff;
    Some((family, number))
}

#[allow(unused_macros)]
macro_rules! hit {
    ($name:literal) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::probe::record_hit($name);
        }
    }};
}

#[allow(unused_macros)]
macro_rules! stub {
    ($id:literal) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::probe::record_stub($id);
            panic!("not built yet: {}", $id)
        }
        #[cfg(not(feature = "testkit"))]
        {
            panic!("not built yet")
        }
    }};
    ($id:literal, $value:expr) => {{
        #[cfg(feature = "testkit")]
        {
            $crate::probe::record_stub($id);
        }
        $value
    }};
}

#[allow(unused_imports)]
pub(crate) use hit;
#[allow(unused_imports)]
pub(crate) use stub;
