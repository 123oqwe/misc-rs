use agent_std::provider::image::{
    image_info, pick_images, ImageInfo, IMAGE_MAX_COUNT, IMAGE_MAX_SIDE_PX, IMAGE_TOTAL_MAX_BYTES,
};

fn hex(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

#[test]
fn constants() {
    assert_eq!(IMAGE_MAX_COUNT, 20);
    assert_eq!(IMAGE_TOTAL_MAX_BYTES, 15000000);
    assert_eq!(IMAGE_MAX_SIDE_PX, 8000);
}

#[test]
fn png() {
    let one = hex("89504e470d0a1a0a0000000d494844520000000100000001");
    let big = hex("89504e470d0a1a0a0000000d4948445200000280000001e0");
    let wide = hex("89504e470d0a1a0a0000000d4948445200001f4100000001");
    let truncated = hex("89504e470d0a1a0a0000000d4948445200000001000000");
    assert_eq!(
        image_info(&one),
        Some(ImageInfo {
            media_type: "image/png",
            width: 1,
            height: 1
        })
    );
    assert_eq!(
        image_info(&big),
        Some(ImageInfo {
            media_type: "image/png",
            width: 640,
            height: 480
        })
    );
    assert_eq!(
        image_info(&wide),
        Some(ImageInfo {
            media_type: "image/png",
            width: 8001,
            height: 1
        })
    );
    assert_eq!(image_info(&truncated), None);
}

#[test]
fn jpeg() {
    let baseline =
        hex("ffd8ffe000104a46494600010100000100010000ffc000110801e0028003012200021101031101");
    let exif = hex(
        "ffd8ffe1002d4578696600004d4d002a00000008000000000000ffd8ffc0001108007800a003012200021101031101ffd9ffffc00011080300040003012200021101031101",
    );
    let progressive = hex(
        "ffd8ffe000104a46494600010100000100010000fffe00046869ffc200110800c8012c03012200021101031101",
    );
    let truncated = hex("ffd8ffe000104a46494600010100000100010000ffc000110801e002");
    let sos_before_sof = hex("ffd8ffda000c03010002110311003f00");
    assert_eq!(
        image_info(&baseline),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 640,
            height: 480
        })
    );
    assert_eq!(
        image_info(&exif),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 1024,
            height: 768
        })
    );
    assert_eq!(
        image_info(&progressive),
        Some(ImageInfo {
            media_type: "image/jpeg",
            width: 300,
            height: 200
        })
    );
    assert_eq!(image_info(&truncated), None);
    assert_eq!(image_info(&sos_before_sof), None);
}

#[test]
fn gif() {
    let gif89 = hex("47494638396101000100f71f31");
    let gif87 = hex("474946383761f4012c01f71f31");
    let zero = hex("474946383961000000000000");
    assert_eq!(
        image_info(&gif89),
        Some(ImageInfo {
            media_type: "image/gif",
            width: 1,
            height: 1
        })
    );
    assert_eq!(
        image_info(&gif87),
        Some(ImageInfo {
            media_type: "image/gif",
            width: 500,
            height: 300
        })
    );
    assert_eq!(
        image_info(&zero),
        Some(ImageInfo {
            media_type: "image/gif",
            width: 0,
            height: 0
        })
    );
}

#[test]
fn webp() {
    let vp8 = hex("524946467611000057454250565038206a110000d070009d012a90012c01");
    let vp8l = hex("524946465c000000574542505650384c500000002f06000100");
    let vp8x = hex("52494646de15000057454250565038580a00000010000000cf0700db0500");
    assert_eq!(
        image_info(&vp8),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 400,
            height: 300
        })
    );
    assert_eq!(
        image_info(&vp8l),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 7,
            height: 5
        })
    );
    assert_eq!(
        image_info(&vp8x),
        Some(ImageInfo {
            media_type: "image/webp",
            width: 2000,
            height: 1500
        })
    );
}

#[test]
fn not_recognized() {
    let bmp = hex("424d4600000000000000360000002800");
    let wave = hex("524946462400000057415645666d7420");
    let three = hex("010203");
    assert_eq!(image_info(&bmp), None);
    assert_eq!(image_info(&wave), None);
    assert_eq!(image_info(&three), None);
    assert_eq!(image_info(&[]), None);
}

#[test]
fn pick_window() {
    let cases = [
        (0usize, 0usize),
        (5, 0),
        (20, 0),
        (21, 10),
        (25, 10),
        (30, 10),
        (31, 20),
        (40, 20),
        (41, 30),
    ];
    for (n, start) in cases {
        let sizes = vec![1u64; n];
        let keep = pick_images(&sizes);
        assert_eq!(keep.len(), n);
        for (i, kept) in keep.iter().enumerate() {
            assert_eq!(*kept, i >= start, "n {n} index {i}");
        }
    }
}

#[test]
fn pick_budget() {
    assert_eq!(
        pick_images(&[4000000, 4000000, 4000000, 4000000, 4000000]),
        vec![false, false, true, true, true]
    );
    assert_eq!(
        pick_images(&[5000000, 5000000, 5000000]),
        vec![true, true, true]
    );
    assert_eq!(pick_images(&[1000, 15000001]), vec![false, false]);
    assert_eq!(
        pick_images(&[100, 100, 14999950, 100]),
        vec![false, false, false, true]
    );
    assert_eq!(pick_images(&[]), Vec::<bool>::new());
    assert_eq!(pick_images(&[u64::MAX, 1]), vec![false, true]);
}

#[test]
fn pick_window_and_budget() {
    let sizes25 = vec![1000000u64; 25];
    let keep25 = pick_images(&sizes25);
    for (i, kept) in keep25.iter().enumerate() {
        assert_eq!(*kept, (10..=24).contains(&i), "25 index {i}");
    }
    let sizes30 = vec![1000000u64; 30];
    let keep30 = pick_images(&sizes30);
    for (i, kept) in keep30.iter().enumerate() {
        assert_eq!(*kept, (15..=29).contains(&i), "30 index {i}");
    }
}
