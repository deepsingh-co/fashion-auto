"""Suggest a fresh look (board colours, caption accents, glow) from the user's images for THIS video.

    python3 palette.py images_dir [--seed N]

Prints JSON you can adapt into plan["look"] and board colours. It is only a starting point: adjust to the topic.
"""
import sys, os, glob, json, random, colorsys
import numpy as np
import cv2


def dominant(paths, k=6):
    px = []
    for p in paths[:40]:
        im = cv2.imread(p)
        if im is None:
            continue
        im = cv2.resize(im, (64, 64))
        rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB).reshape(-1, 3).astype(np.float32)
        g = rgb[:, 1] - np.maximum(rgb[:, 0], rgb[:, 2])
        b = rgb[:, 2] - np.maximum(rgb[:, 0], rgb[:, 1])
        px.append(rgb[(g < 60) & (b < 60)])  # ignore green/blue screens
    px = np.concatenate(px) if px else np.random.rand(100, 3) * 255
    _, lab, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=k)
    return [c for _, c in sorted(zip(-cnt, cen.tolist()))]


def hx(rgb):
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, v))) for v in rgb)


def hsv(h, s, v):
    return hx([c * 255 for c in colorsys.hsv_to_rgb(h % 1, s, v)])


def main():
    d = sys.argv[1]
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else random.SystemRandom().randrange(10 ** 6)
    rng = random.Random(seed)
    paths = [p for p in glob.glob(os.path.join(d, "**", "*"), recursive=True) if p.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    dom = dominant(paths)
    hs = [colorsys.rgb_to_hsv(*(np.array(c) / 255)) for c in dom]
    main_h = max(hs, key=lambda x: x[1] * x[2])[0]
    board_h = (main_h + rng.choice([0, 0.5, 0.08, -0.08])) % 1
    s = rng.uniform(0.6, 0.85)
    look = {
        "board": [hsv(board_h, 0.75, 0.16), hsv(board_h, s, rng.uniform(0.62, 0.75)), hsv(board_h + 0.02, s * 0.9, rng.uniform(0.82, 0.9))],
        "text": hsv(board_h + 0.05, 0.12, 1.0),
        "glow": hsv(board_h + 0.03, 0.6, 1.0),
        "accents": {
            "a": [hsv(main_h + 0.08, 0.35, 1.0), hsv(main_h + 0.05, 0.8, 0.95)],
            "b": [hsv(0.97 + rng.uniform(-0.02, 0.02), 0.45, 1.0), hsv(0.96, 0.85, 0.9)],
            "c": [hsv(0.53 + rng.uniform(-0.03, 0.03), 0.3, 1.0), hsv(0.56, 0.75, 0.95)],
        },
        "image_colours": [hx(c) for c in dom],
        "font": rng.choice(["anton", "bebas", "oswald"]),
        "seed": seed,
    }
    print(json.dumps(look, indent=1))


if __name__ == "__main__":
    main()
