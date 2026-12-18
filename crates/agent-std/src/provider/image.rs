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
    let _ = bytes;
    todo!()
}

/// 一次请求里挑哪几张发：`sizes` 是候选图片按消息顺序排的字节数，返回同样长的表，`true` 表示发。
pub fn pick_images(sizes: &[u64]) -> Vec<bool> {
    let _ = sizes;
    todo!()
}
