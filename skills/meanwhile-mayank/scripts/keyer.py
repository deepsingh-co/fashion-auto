"""Green / blue screen remover for AI-generated element images.

Usage (CLI, for checking cut-outs):
    python3 keyer.py input.png out.png            # writes a transparent PNG
    python3 keyer.py --sheet images_dir sheet.jpg  # cut-outs of every *_EL_* image on a checkerboard

In code: key_image(path) -> RGBA uint8 array, tightly cropped to the object.
"""
import sys, os, glob
import numpy as np
import cv2


def _border_color(img):
    h, w = img.shape[:2]
    b = max(4, int(min(h, w) * 0.03))
    ring = np.concatenate([img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3),
                           img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)])
    return np.median(ring, axis=0)


def is_screen(img_rgb):
    """True if the border of the image is a flat green or blue screen."""
    k = _border_color(img_rgb.astype(np.float32) / 255.0)
    g = k[1] - max(k[0], k[2])
    bl = k[2] - max(k[0], k[1])
    return g > 0.25 or bl > 0.25


def key_array(rgb, crop=True, margin=0.02):
    """rgb uint8 HxWx3 -> RGBA uint8 (premultiplied=False)."""
    img = rgb.astype(np.float32) / 255.0
    k = _border_color(img)
    green = (k[1] - max(k[0], k[2])) >= (k[2] - max(k[0], k[1]))
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    if green:
        spill = G - np.maximum(R, B)
        kspill = k[1] - max(k[0], k[2])
    else:
        spill = B - np.maximum(R, G)
        kspill = k[2] - max(k[0], k[1])
    kspill = max(kspill, 0.2)
    # chroma distance in YCrCb
    ycc = cv2.cvtColor(rgb, cv2.COLOR_RGB2YCrCb).astype(np.float32) / 255.0
    kycc = cv2.cvtColor(np.uint8([[k * 255]]), cv2.COLOR_RGB2YCrCb)[0, 0].astype(np.float32) / 255.0
    dist = np.sqrt((ycc[..., 1] - kycc[1]) ** 2 + (ycc[..., 2] - kycc[2]) ** 2)
    a1 = np.clip((dist - 0.07) / (0.20 - 0.07), 0, 1)
    a2 = np.clip(1 - (spill - 0.10 * kspill) / (0.55 * kspill), 0, 1)
    alpha = np.maximum(a1, a2 * (a1 > 0.02))
    alpha = np.where(spill > 0.75 * kspill, 0, alpha)
    # clean: remove specks, soften edge by ~1px
    a8 = (alpha * 255).astype(np.uint8)
    a8 = cv2.morphologyEx(a8, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # keep only big components (drop stray islands)
    n, lab, stats, _ = cv2.connectedComponentsWithStats((a8 > 40).astype(np.uint8), 8)
    if n > 2:
        areas = stats[1:, cv2.CC_STAT_AREA]
        keep = np.zeros(n, bool)
        keep[1:] = areas >= max(200, areas.max() * 0.01)
        a8 = np.where(keep[lab], a8, 0).astype(np.uint8)
    a8 = cv2.erode(a8, np.ones((2, 2), np.uint8))
    a8 = cv2.GaussianBlur(a8, (3, 3), 0.8)
    alpha = a8.astype(np.float32) / 255.0
    # despill: strong near edges, gentle inside
    edge = cv2.dilate((alpha < 0.98).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
    out = img.copy()
    if green:
        lim = np.maximum(R, B)
        tgt = np.minimum(G, lim + 0.02)
        w = np.clip(edge + 0.35 * (spill > 0.12 * kspill), 0, 1)
        out[..., 1] = G * (1 - w) + tgt * w
    else:
        lim = np.maximum(R, G)
        tgt = np.minimum(B, lim + 0.02)
        w = np.clip(edge + 0.35 * (spill > 0.12 * kspill), 0, 1)
        out[..., 2] = B * (1 - w) + tgt * w
    rgba = np.dstack([np.clip(out, 0, 1), alpha])
    rgba = (rgba * 255).astype(np.uint8)
    if crop:
        ys, xs = np.where(a8 > 20)
        if len(ys):
            h, w = a8.shape
            m = int(max(h, w) * margin)
            y0, y1 = max(0, ys.min() - m), min(h, ys.max() + m + 1)
            x0, x1 = max(0, xs.min() - m), min(w, xs.max() + m + 1)
            rgba = rgba[y0:y1, x0:x1]
    return rgba


def load_rgb(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None:
        raise FileNotFoundError(path)
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    if im.shape[2] == 4:
        return cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def key_image(path, cache_dir=None, crop=True):
    """Return RGBA uint8. PNGs that already have transparency are used as they are."""
    if not crop:
        im = load_rgb(path)
        if im.shape[2] == 4 and im[..., 3].min() < 250:
            return im
        rgb = im[..., :3]
        return key_array(rgb, crop=False) if is_screen(rgb) else np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)])
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        cp = os.path.join(cache_dir, os.path.splitext(os.path.basename(path))[0] + "_cut.png")
        if os.path.exists(cp) and os.path.getmtime(cp) >= os.path.getmtime(path):
            return load_rgb(cp)
    im = load_rgb(path)
    if im.shape[2] == 4 and im[..., 3].min() < 250:
        rgba = im
    else:
        rgb = im[..., :3]
        if is_screen(rgb):
            rgba = key_array(rgb)
        else:
            rgba = np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)])
    if cache_dir:
        cv2.imwrite(cp, cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
    return rgba


def checker(h, w, s=24):
    yy, xx = np.mgrid[0:h, 0:w]
    c = (((yy // s) + (xx // s)) % 2).astype(np.float32)
    return (np.dstack([c, c, c]) * 60 + 150).astype(np.float32)


def sheet(folder, out):
    files = sorted([f for f in glob.glob(os.path.join(folder, "*")) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))])
    tiles = []
    for f in files:
        rgba = key_image(f)
        h, w = rgba.shape[:2]
        s = 360 / max(h, w)
        rgba = cv2.resize(rgba, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
        h, w = rgba.shape[:2]
        bg = checker(380, 380)
        a = rgba[..., 3:4].astype(np.float32) / 255
        y0, x0 = (380 - h) // 2, (380 - w) // 2
        bg[y0:y0 + h, x0:x0 + w] = bg[y0:y0 + h, x0:x0 + w] * (1 - a) + rgba[..., :3] * a
        bg = bg.astype(np.uint8)
        cv2.putText(bg, os.path.basename(f)[:28], (6, 372), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
        cv2.putText(bg, os.path.basename(f)[:28], (6, 372), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        tiles.append(bg)
    if not tiles:
        print("no images")
        return
    cols = 5
    while len(tiles) % cols:
        tiles.append(np.full((380, 380, 3), 30, np.uint8))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    cv2.imwrite(out, cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print("wrote", out)


def grid(path, out):
    """Cut-out on grey with a 0.1 grid, for reading rig pivots (fractions of the cut-out)."""
    rgba = key_image(path)
    h, w = rgba.shape[:2]
    s = 900 / max(h, w)
    rgba = cv2.resize(rgba, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    h, w = rgba.shape[:2]
    a = rgba[..., 3:4].astype(np.float32) / 255
    img = (np.full((h, w, 3), 70, np.float32) * (1 - a) + rgba[..., :3] * a).astype(np.uint8)
    for k in range(1, 10):
        y, x = int(h * k / 10), int(w * k / 10)
        cv2.line(img, (0, y), (w, y), (255, 255, 0), 1)
        cv2.putText(img, f".{k}", (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)
        cv2.line(img, (x, 0), (x, h), (0, 255, 255), 1)
        cv2.putText(img, f".{k}", (x + 2, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
    cv2.imwrite(out, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    print("wrote", out, "(x = cyan lines, y = yellow lines)")


if __name__ == "__main__":
    if sys.argv[1] == "--sheet":
        sheet(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "--grid":
        grid(sys.argv[2], sys.argv[3])
    else:
        rgba = key_image(sys.argv[1])
        cv2.imwrite(sys.argv[2], cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
        print("wrote", sys.argv[2], rgba.shape)
