"""Draw the ReelRinse coastal test clip. All artwork is generated from primitives."""

import math
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import cv2 as cv
import numpy as np

W, H = 1152, 720
FPS = 24
SECONDS = 8
TAU = math.tau
rng = np.random.default_rng(57)
cv.setNumThreads(1)


def color(h):
    return tuple(bytes.fromhex(h)[::-1])


def pts(p):
    return np.int32(np.round(p))


def poly(f, p, c):
    cv.fillPoly(f, [pts(p)], color(c), lineType=cv.LINE_AA)


def line(f, p, c, w=1):
    cv.polylines(f, [pts(p)], False, color(c), w, cv.LINE_AA)


def circle(f, x, y, r, c):
    cv.circle(f, (round(x), round(y)), r, color(c), -1, cv.LINE_AA)


def grad(f, start, end, stops):
    for a, b in pairwise(stops):
        x, y = (round(start + (end - start) * v[0]) for v in (a, b))
        f[x:y] = np.linspace(color(a[1]), color(b[1]), y - x, endpoint=False)[:, None]


def ridge(f, points, shade, rough):
    a = np.array(points)
    x = np.arange(a[0, 0], a[-1, 0] + 1, 2)
    y = np.interp(x, a[:, 0], a[:, 1])
    r = rng.normal(0, 1, len(x))
    y += rough * (r * 0.45 + np.convolve(r, np.ones(9) / 4, "same"))
    poly(f, [*zip(x, y), (x[-1], 444), (x[0], 444)], shade)


def tree(f, x, y, h, c):
    s = h / 76
    poly(f, [(x - 2 * s, y), (x, y - h), (x + 2 * s, y)], c)
    for j in range(7):
        v = y - h + h * 0.102 * j
        w = s * (4 + j * 1.6)
        poly(
            f,
            [
                (x, v),
                (x + w * 0.65, v + 11 * s),
                (x + w * 0.46, v + 10 * s),
                (x + w, v + 22 * s),
                (x + w * 0.3, v + 20 * s),
                (x + w * 0.75, v + 24 * s),
                (x - 1, v + 21 * s),
                (x - w * 0.94, v + 24 * s),
                (x - w * 0.65, v + 19 * s),
                (x - w, v + 19 * s),
            ],
            c,
        )


def lighthouse(f):
    dark, red, cream = "15334a", "e9593c", "fff3c8"
    # Tower, sunlit face and two cooler facets.
    poly(f, [(790, 393), (809, 186), (862, 186), (883, 395)], cream)
    poly(f, [(850, 190), (862, 190), (883, 395), (858, 392)], "728898")
    poly(f, [(837, 190), (850, 190), (858, 394), (835, 394)], "dec7a3")
    for y in [212, 304]:

        def x(y):
            return 808 - (y - 186) * 0.095

        def z(y):
            return 862 + (y - 186) * 0.098

        poly(f, [(x(y), y), (z(y), y), (z(y + 43), y + 43), (x(y + 43), y + 43)], red)
        poly(f, [(836, y), (z(y), y), (z(y + 43), y + 43), (836, y + 43)], "c43d31")
        poly(
            f,
            [
                (850 + (y - 186) * 0.045, y),
                (z(y), y),
                (z(y + 43), y + 43),
                (852 + (y - 186) * 0.045, y + 43),
            ],
            "852e35",
        )
    for y in (221, 266, 313, 361):
        poly(f, [(819, y), (827, y), (827, y + 18), (819, y + 18)], dark)
        line(f, [(818, y + 18), (827, y + 18)], cream, 2)
    poly(f, [(793, 181), (875, 181), (862, 196), (807, 196)], dark)
    poly(f, [(807, 196), (863, 196), (864, 205), (806, 199)], "836057")
    poly(f, [(814, 173), (814, 134), (855, 134), (855, 174)], "fa933e")
    for x in (814, 827, 840, 853):
        line(f, [(x, 134), (x, 173)], dark, 3)
    circle(f, 834, 151, 5, "fff5bd")
    poly(f, [(811, 166), (858, 166), (858, 181), (811, 181)], dark)
    poly(f, [(804, 137), (811, 130), (834, 113), (858, 130), (864, 137)], "b4382a")
    poly(f, [(804, 137), (811, 130), (834, 113), (825, 135)], red)
    line(f, [(834, 113), (834, 94)], dark, 2)
    circle(f, 834, 107, 4, dark)
    line(f, [(804, 137), (864, 137)], dark, 4)
    for x in range(793, 879, 9):
        line(f, [(x, 165), (x, 182)], dark, 1)
    for y in (164, 171, 181):
        line(f, [(792, y), (876, y)], dark, 2 if y < 180 else 5)
    # Keeper's cottage
    poly(f, [(869, 377), (869, 335), (896, 308), (972, 327), (972, 383)], "f8e1ae")
    poly(f, [(896, 310), (950, 310), (981, 341), (921, 341)], "ae392a")
    poly(f, [(920, 342), (972, 342), (972, 383), (920, 383)], "977870")
    poly(
        f,
        [(864, 338), (894, 305), (951, 305), (962, 316), (894, 313), (868, 342)],
        "ec5936",
    )
    poly(f, [(930, 310), (930, 291), (939, 291), (939, 310)], dark)
    for x in (883, 902, 935, 955):
        poly(f, [(x, 349), (x + 8, 349), (x + 8, 365), (x, 365)], dark)
    for x in range(694, 795, 13):
        line(f, [(x, 385), (x, 403)], dark, 2)
    line(f, [(693, 389), (797, 389)], dark, 2)


def foreground():
    f = np.zeros((H, W, 3), np.uint8)
    for x in range(946, 1170, 10):
        y = 400 - int(0.26 * (x - 947))
        tree(f, x, y, int(rng.uniform(25, 87)), "426366")
    lighthouse(f)
    for x in range(1000, 1170, 14):
        tree(f, x, 394, rng.integers(77, 160), "16394a")
    poly(
        f,
        [
            (555, 503),
            (612, 478),
            (611, 452),
            (651, 441),
            (668, 416),
            (720, 401),
            (766, 383),
            (888, 372),
            (926, 381),
            (978, 363),
            (1029, 356),
            (1160, 317),
            (1160, 540),
            (742, 544),
        ],
        "243c50",
    )
    poly(
        f,
        [
            (560, 501),
            (603, 483),
            (637, 453),
            (630, 445),
            (674, 424),
            (698, 407),
            (763, 388),
            (887, 376),
            (927, 381),
            (972, 365),
            (952, 388),
            (859, 410),
            (825, 434),
            (712, 448),
            (687, 475),
            (630, 500),
        ],
        "ae6250",
    )
    for p, c in [
        (
            [(620, 480), (659, 428), (734, 397), (711, 425), (674, 435), (644, 479)],
            "f4a05c",
        ),
        ([(703, 470), (737, 423), (777, 401), (725, 475)], "dd7d4c"),
        ([(651, 497), (693, 450), (719, 433), (711, 464), (680, 497)], "574351"),
        (
            [(715, 506), (790, 412), (870, 392), (829, 425), (805, 430), (782, 484)],
            "754253",
        ),
        ([(746, 489), (819, 426), (790, 471)], "db7550"),
        ([(868, 424), (926, 391), (894, 447), (826, 505)], "ae5a47"),
        ([(837, 509), (950, 398), (996, 389), (906, 506)], "112b42"),
        (
            [
                (621, 513),
                (775, 476),
                (764, 493),
                (821, 504),
                (970, 424),
                (1160, 370),
                (1160, 556),
                (886, 559),
            ],
            "10283e",
        ),
        (
            [
                (634, 449),
                (656, 428),
                (703, 403),
                (798, 375),
                (869, 367),
                (914, 373),
                (1006, 354),
                (1098, 329),
                (1043, 376),
                (965, 373),
                (894, 390),
                (862, 386),
                (812, 404),
                (759, 399),
                (720, 411),
                (704, 422),
            ],
            "495645",
        ),
        (
            [
                (676, 416),
                (719, 394),
                (759, 385),
                (792, 374),
                (868, 367),
                (909, 373),
                (862, 376),
                (783, 391),
                (735, 401),
            ],
            "e8af57",
        ),
        (
            [(504, 508), (535, 491), (573, 496), (595, 484), (654, 494), (684, 512)],
            "233b50",
        ),
        ([(485, 514), (533, 507), (597, 497), (628, 509), (656, 513)], "16354a"),
        (
            [
                (805, 555),
                (871, 535),
                (915, 539),
                (952, 510),
                (997, 502),
                (1036, 474),
                (1134, 446),
                (1156, 444),
                (1156, 575),
            ],
            "2c4254",
        ),
        (
            [
                (937, 546),
                (967, 516),
                (999, 509),
                (1028, 479),
                (1095, 449),
                (1142, 456),
                (1080, 469),
                (1021, 514),
            ],
            "c56d49",
        ),
        (
            [
                (670, 725),
                (742, 695),
                (771, 682),
                (812, 687),
                (838, 654),
                (905, 641),
                (949, 603),
                (1010, 589),
                (1055, 536),
                (1155, 486),
                (1155, 725),
            ],
            "102b40",
        ),
        (
            [
                (792, 698),
                (840, 650),
                (910, 629),
                (932, 607),
                (1025, 562),
                (976, 615),
                (913, 652),
                (856, 657),
            ],
            "bb5a3f",
        ),
        (
            [(877, 690), (936, 651), (964, 617), (1023, 601), (981, 636), (969, 664)],
            "68404a",
        ),
        (
            [
                (976, 611),
                (1041, 550),
                (1088, 534),
                (1139, 492),
                (1155, 500),
                (1155, 592),
                (1070, 596),
            ],
            "36554a",
        ),
    ]:
        poly(f, p, c)
    for x in range(1042, 1170, 20):
        tree(f, x, 570 - int((x - 1042) * 0.25), rng.integers(100, 222), "0a2639")
    for _ in range(140):
        x = rng.integers(716, 1158)
        y = 698 - (x - 765) * 0.43 + rng.normal(0, 14)
        if 0 <= x < W and 0 <= y < H and f[int(y), x, 0] > 0:
            circle(
                f,
                x,
                y,
                int(rng.integers(1, 5)),
                rng.choice(["ffa444", "d75531", "f68044", "ffce64"]),
            )
    return f


def scene():
    f = np.empty((H, W, 3), np.uint8)
    grad(f, 0, 444, [(0, "2689a0"), (0.38, "88c4c6"), (0.69, "ffd5a4"), (1, "ff9471")])
    circle(f, 364, 301, 103, "fff0ac")
    for x, y, s in [
        (0, 156, 1),
        (164, 199, 0.45),
        (615, 126, 0.5),
        (1066, 225, 1.4),
        (462, 259, 0.36),
    ]:
        p = [
            (-196, 0),
            (-151, -5),
            (-120, -25),
            (-99, -24),
            (-72, -36),
            (-55, -58),
            (-30, -65),
            (-7, -55),
            (14, -24),
            (41, -26),
            (68, -9),
            (120, -3),
            (157, 0),
        ]
        poly(f, [(x + u * s, y + v * s) for u, v in p], "fff0c7")
        line(f, [(x - 88 * s, y + 7), (x + 77 * s, y + 7)], "ffe4b9", 2)
    for y, x, l in [
        (215, 210, 110),
        (253, 194, 185),
        (276, 396, 210),
        (312, 311, 88),
        (336, 170, 326),
    ]:
        line(f, [(x, y), (x + l, y)], "ffe8b2", 3)
    ridge(
        f,
        [
            (0, 297),
            (105, 322),
            (178, 359),
            (258, 370),
            (292, 390),
            (411, 405),
            (520, 374),
            (608, 316),
            (695, 286),
            (760, 308),
            (861, 351),
            (1013, 242),
            (1152, 266),
        ],
        "ae7a76",
        3,
    )
    ridge(
        f,
        [
            (0, 285),
            (105, 352),
            (205, 376),
            (250, 400),
            (328, 416),
            (371, 430),
            (433, 412),
            (560, 389),
            (713, 318),
            (741, 329),
            (767, 355),
            (908, 375),
            (1072, 279),
            (1152, 270),
        ],
        "697081",
        3,
    )
    ridge(
        f,
        [
            (0, 349),
            (93, 390),
            (145, 401),
            (188, 426),
            (283, 440),
            (390, 442),
            (515, 415),
            (591, 414),
            (622, 385),
            (672, 383),
            (790, 346),
            (890, 410),
            (1152, 296),
        ],
        "346074",
        2,
    )
    for x in range(0, 147, 4):
        tree(f, x, int(366 + x * 0.41), rng.integers(12, 54), "234d61")
    ridge(f, [(0, 347), (65, 370), (158, 415), (268, 443), (1152, 443)], "234d61", 1.7)
    grad(
        f, 444, 720, [(0, "70c6c3"), (0.22, "329da9"), (0.60, "117e96"), (1, "115572")]
    )
    return f


def render(destination):
    base = scene()
    front = foreground()
    fg = front[:, :, 0] > 0
    grain = rng.normal(0, 3.4, (H, W)).astype(np.int16)[:, :, None]
    ripples = [
        (
            rng.integers(-30, W),
            rng.integers(445, H),
            rng.random() * TAU,
            rng.uniform(0.3, 1.3),
            rng.choice(["89d5cc", "2f93a2", "165d78", "085974", "73c8c0"]),
        )
        for _ in range(640)
    ]
    glints = [
        (rng.normal(364, 30 + i * 0.34), 445 + i, rng.random() * TAU)
        for i in range(0, 262, 2)
    ]
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(destination),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        with enc.stdin:
            for i in range(FPS * SECONDS):
                t = TAU * i / (FPS * SECONDS)
                f = base.copy()
                for x, y, a, s, c in ripples:
                    z = (y - 444) / 276
                    d = (4 + z * 34) * s * (1 + 0.38 * math.cos(t * 2 + a))
                    x = x + (3 + z * 10) * math.sin(t + a)
                    line(f, [(x, y), (x + d, y)], c, 1 + int(z > 0.6))
                for x, y, a in glints:
                    d = 5 + (16 + (y - 444) * 0.07) * (1 + math.cos(3 * t + a))
                    x = x + 7 * math.sin(t * 2 + a)
                    line(
                        f,
                        [(x - d, y), (x + d, y)],
                        "ffe396" if y < 556 else "f5be79",
                        2,
                    )
                f[fg] = front[fg]
                for x, y, s in [
                    (567, 164, 1.12),
                    (590, 198, 0.78),
                    (640, 162, 0.57),
                    (688, 220, 0.43),
                    (495, 223, 0.57),
                ]:
                    x += 34 * math.sin(t + s)
                    y += 11 * math.cos(t + s * 4)
                    wing = (10 + 4 * math.sin(5 * t + 12 * s)) * s
                    poly(
                        f,
                        [
                            (x - 24 * s, y - wing),
                            (x - 10 * s, y - wing * 0.81),
                            (x, y),
                            (x + 13 * s, y - wing * 0.83),
                            (x + 23 * s, y - wing * 0.9),
                            (x + 11 * s, y - wing * 0.4),
                            (x, y + 6 * s),
                            (x - 12 * s, y - wing * 0.42),
                        ],
                        "193449",
                    )
                x, y = 218 + 12 * math.sin(t), 522 + 2 * math.sin(3 * t)
                line(f, [(x - 52, y + 9), (x + 38, y + 9)], "9ed9c6", 2)
                poly(
                    f,
                    [
                        (x - 40, y - 3),
                        (x + 38, y - 3),
                        (x + 27, y + 6),
                        (x - 30, y + 6),
                    ],
                    "17304a",
                )
                line(f, [(x, y), (x, y - 95)], "163449", 2)
                poly(f, [(x - 4, y - 90), (x - 37, y - 9), (x - 4, y - 9)], "fff4d2")
                poly(f, [(x + 3, y - 78), (x + 33, y - 10), (x + 3, y - 10)], "ff8353")
                f = np.clip(f.astype(np.int16) + grain, 0, 255).astype(np.uint8)
                # Opaque demo overlay. The player uses actual processed frames on the right.
                for offset, ink in [(2, "457b89"), (0, "ffffff")]:
                    x, y = 278, 131 + offset
                    poly(f, [(x, y + 19), (x + 13, y), (x + 26, y + 19)], ink)
                    poly(
                        f,
                        [
                            (x + 17, y + 7),
                            (x + 26, y - 6),
                            (x + 43, y + 19),
                            (x + 30, y + 19),
                        ],
                        ink,
                    )
                    cv.putText(
                        f,
                        "SAMPLE",
                        (x + 53, y + 20),
                        cv.FONT_HERSHEY_DUPLEX,
                        1.22,
                        color(ink),
                        2,
                        cv.LINE_AA,
                    )
                enc.stdin.write(f.tobytes())
        if enc.wait():
            raise RuntimeError("Encoding failed")


if __name__ == "__main__":
    render(Path(sys.argv[1]))
