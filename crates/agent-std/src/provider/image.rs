//! 图片能不能发（第 4.5 节第 5 步、STD1）：从文件头认类型和宽高、一次请求里挑哪几张发。纯函数，不碰网络。
//! 步骤见 spec `07-std-providers.md#images`。

/// 一次请求最多发几张图，取最新的。
pub const IMAGE_MAX_COUNT: usize = 20;
/// 一次请求里发出去的图片加起来最多多少字节（编码前）。
pub const IMAGE_TOTAL_MAX_BYTES: u64 = 15_000_000;
/// 图片每条边最多多少像素。
pub const IMAGE_MAX_SIDE_PX: u32 = 8000;

/// 从文件头认出来的图片信息。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ImageInfo {
    /// 认出来的类型：`image/png`、`image/jpeg`、`image/gif`、`image/webp` 之一。
    pub media_type: &'static str,
    /// 宽（像素）。
    pub width: u32,
    /// 高（像素）。
    pub height: u32,
}

/// 从文件头认类型和宽高；不是这四种、或文件头不完整是 `None`。
pub fn image_info(bytes: &[u8]) -> Option<ImageInfo> {
    let n = bytes.len();
    if n >= 8 && &bytes[0..8] == b"\x89PNG\r\n\x1a\n" {
        if n < 24 || &bytes[12..16] != b"IHDR" {
            return None;
        }
        return Some(ImageInfo {
            media_type: "image/png",
            width: be32(bytes, 16),
            height: be32(bytes, 20),
        });
    }
    if n >= 6 && (&bytes[0..6] == b"GIF87a" || &bytes[0..6] == b"GIF89a") {
        if n < 10 {
            return None;
        }
        return Some(ImageInfo {
            media_type: "image/gif",
            width: le16(bytes, 6),
            height: le16(bytes, 8),
        });
    }
    if n >= 12 && &bytes[0..4] == b"RIFF" && &bytes[8..12] == b"WEBP" {
        if n < 16 {
            return None;
        }
        let kind = &bytes[12..16];
        if kind == b"VP8 " {
            if n < 30 || &bytes[23..26] != b"\x9d\x01\x2a" {
                return None;
            }
            return Some(ImageInfo {
                media_type: "image/webp",
                width: le16(bytes, 26) & 0x3FFF,
                height: le16(bytes, 28) & 0x3FFF,
            });
        }
        if kind == b"VP8L" {
            if n < 25 || bytes[20] != 0x2F {
                return None;
            }
            let packed = le32(bytes, 21);
            return Some(ImageInfo {
                media_type: "image/webp",
                width: (packed & 0x3FFF) + 1,
                height: ((packed >> 14) & 0x3FFF) + 1,
            });
        }
        if kind == b"VP8X" {
            if n < 30 {
                return None;
            }
            return Some(ImageInfo {
                media_type: "image/webp",
                width: le24(bytes, 24) + 1,
                height: le24(bytes, 27) + 1,
            });
        }
        return None;
    }
    if n >= 2 && &bytes[0..2] == b"\xff\xd8" {
        let mut p: usize = 2;
        loop {
            if p >= n || bytes[p] != 0xFF {
                return None;
            }
            while p < n && bytes[p] == 0xFF {
                p += 1;
            }
            if p >= n {
                return None;
            }
            let marker = bytes[p];
            p += 1;
            if marker == 0x01 || (0xD0..=0xD7).contains(&marker) {
                continue;
            }
            if marker == 0x00 || marker == 0xD8 || marker == 0xD9 || marker == 0xDA {
                return None;
            }
            if p + 2 > n {
                return None;
            }
            let len = be16(bytes, p) as usize;
            if len < 2 {
                return None;
            }
            let is_sof = matches!(
                marker,
                0xC0 | 0xC1
                    | 0xC2
                    | 0xC3
                    | 0xC5
                    | 0xC6
                    | 0xC7
                    | 0xC9
                    | 0xCA
                    | 0xCB
                    | 0xCD
                    | 0xCE
                    | 0xCF
            );
            if is_sof {
                if p + 7 > n {
                    return None;
                }
                return Some(ImageInfo {
                    media_type: "image/jpeg",
                    width: be16(bytes, p + 5),
                    height: be16(bytes, p + 3),
                });
            }
            p += len;
        }
    }
    None
}

fn be16(bytes: &[u8], i: usize) -> u32 {
    (u32::from(bytes[i]) << 8) | u32::from(bytes[i + 1])
}

fn be32(bytes: &[u8], i: usize) -> u32 {
    (u32::from(bytes[i]) << 24)
        | (u32::from(bytes[i + 1]) << 16)
        | (u32::from(bytes[i + 2]) << 8)
        | u32::from(bytes[i + 3])
}

fn le16(bytes: &[u8], i: usize) -> u32 {
    u32::from(bytes[i]) | (u32::from(bytes[i + 1]) << 8)
}

fn le24(bytes: &[u8], i: usize) -> u32 {
    u32::from(bytes[i]) | (u32::from(bytes[i + 1]) << 8) | (u32::from(bytes[i + 2]) << 16)
}

fn le32(bytes: &[u8], i: usize) -> u32 {
    u32::from(bytes[i])
        | (u32::from(bytes[i + 1]) << 8)
        | (u32::from(bytes[i + 2]) << 16)
        | (u32::from(bytes[i + 3]) << 24)
}

/// 一次请求里挑哪几张发：`sizes` 是候选图片按消息顺序排的字节数，返回同样长的表，`true` 表示发。
pub fn pick_images(sizes: &[u64]) -> Vec<bool> {
    let n = sizes.len();
    let mut keep = vec![false; n];
    if n == 0 {
        return keep;
    }
    let start = if n <= IMAGE_MAX_COUNT {
        0
    } else {
        ((n - 1) / 10 - 1) * 10
    };
    let mut total: u64 = 0;
    for i in (start..n).rev() {
        let next = match total.checked_add(sizes[i]) {
            Some(value) => value,
            None => break,
        };
        if next > IMAGE_TOTAL_MAX_BYTES {
            break;
        }
        keep[i] = true;
        total = next;
    }
    keep
}
