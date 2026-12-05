"""
Confidence Intervals Calculator (GUI)  -  Advanced Probability project
======================================================================
Input  : n, alpha, sample mean, sample std, number of successes
         (optional: known population sigma)
Output : (1 - alpha) confidence intervals for  p , mu , sigma^2
         + a plot of each sampling distribution with the
           Lowest / Highest limit lines
Tables : the T table and the Chi-square table are stored INSIDE this
         file (no scipy / no statistics library is used to get the
         critical values) and can be browsed from the program tabs.

Run    : python confidence_intervals_gui.py
Needs  : numpy, matplotlib   (pip install numpy matplotlib)
         tkinter (comes with the normal Python installer)
"""

import ctypes
import math
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox, filedialog

import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, PathPatch
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ======================================================================
#  T TABLE   -  critical value t(area, df),  area = upper-tail area
# ======================================================================
T_AREAS = [0.10, 0.05, 0.025, 0.01, 0.005]

T_TABLE = {
    1:   [3.078, 6.314, 12.706, 31.821, 63.657],
    2:   [1.886, 2.920,  4.303,  6.965,  9.925],
    3:   [1.638, 2.353,  3.182,  4.541,  5.841],
    4:   [1.533, 2.132,  2.776,  3.747,  4.604],
    5:   [1.476, 2.015,  2.571,  3.365,  4.032],
    6:   [1.440, 1.943,  2.447,  3.143,  3.707],
    7:   [1.415, 1.895,  2.365,  2.998,  3.499],
    8:   [1.397, 1.860,  2.306,  2.896,  3.355],
    9:   [1.383, 1.833,  2.262,  2.821,  3.250],
    10:  [1.372, 1.812,  2.228,  2.764,  3.169],
    11:  [1.363, 1.796,  2.201,  2.718,  3.106],
    12:  [1.356, 1.782,  2.179,  2.681,  3.055],
    13:  [1.350, 1.771,  2.160,  2.650,  3.012],
    14:  [1.345, 1.761,  2.145,  2.624,  2.977],
    15:  [1.341, 1.753,  2.131,  2.602,  2.947],
    16:  [1.337, 1.746,  2.120,  2.583,  2.921],
    17:  [1.333, 1.740,  2.110,  2.567,  2.898],
    18:  [1.330, 1.734,  2.101,  2.552,  2.878],
    19:  [1.328, 1.729,  2.093,  2.539,  2.861],
    20:  [1.325, 1.725,  2.086,  2.528,  2.845],
    21:  [1.323, 1.721,  2.080,  2.518,  2.831],
    22:  [1.321, 1.717,  2.074,  2.508,  2.819],
    23:  [1.319, 1.714,  2.069,  2.500,  2.807],
    24:  [1.318, 1.711,  2.064,  2.492,  2.797],
    25:  [1.316, 1.708,  2.060,  2.485,  2.787],
    26:  [1.315, 1.706,  2.056,  2.479,  2.779],
    27:  [1.314, 1.703,  2.052,  2.473,  2.771],
    28:  [1.313, 1.701,  2.048,  2.467,  2.763],
    29:  [1.311, 1.699,  2.045,  2.462,  2.756],
    30:  [1.310, 1.697,  2.042,  2.457,  2.750],
    40:  [1.303, 1.684,  2.021,  2.423,  2.704],
    60:  [1.296, 1.671,  2.000,  2.390,  2.660],
    120: [1.289, 1.658,  1.980,  2.358,  2.617],
}
# df = infinity row  (this row is also the standard normal table: z values)
T_INF = [1.282, 1.645, 1.960, 2.326, 2.576]

# ======================================================================
#  CHI-SQUARE TABLE  -  critical value chi2(area, df),  area = upper-tail area
# ======================================================================
CHI_AREAS = [0.995, 0.99, 0.975, 0.95, 0.90, 0.10, 0.05, 0.025, 0.01, 0.005]

CHI_TABLE = {
    1:   [0.000039, 0.000157, 0.000982, 0.00393, 0.0158, 2.706, 3.841, 5.024, 6.635, 7.879],
    2:   [0.0100, 0.0201, 0.0506, 0.103, 0.211, 4.605, 5.991, 7.378, 9.210, 10.597],
    3:   [0.0717, 0.115, 0.216, 0.352, 0.584, 6.251, 7.815, 9.348, 11.345, 12.838],
    4:   [0.207, 0.297, 0.484, 0.711, 1.064, 7.779, 9.488, 11.143, 13.277, 14.860],
    5:   [0.412, 0.554, 0.831, 1.145, 1.610, 9.236, 11.070, 12.833, 15.086, 16.750],
    6:   [0.676, 0.872, 1.237, 1.635, 2.204, 10.645, 12.592, 14.449, 16.812, 18.548],
    7:   [0.989, 1.239, 1.690, 2.167, 2.833, 12.017, 14.067, 16.013, 18.475, 20.278],
    8:   [1.344, 1.646, 2.180, 2.733, 3.490, 13.362, 15.507, 17.535, 20.090, 21.955],
    9:   [1.735, 2.088, 2.700, 3.325, 4.168, 14.684, 16.919, 19.023, 21.666, 23.589],
    10:  [2.156, 2.558, 3.247, 3.940, 4.865, 15.987, 18.307, 20.483, 23.209, 25.188],
    11:  [2.603, 3.053, 3.816, 4.575, 5.578, 17.275, 19.675, 21.920, 24.725, 26.757],
    12:  [3.074, 3.571, 4.404, 5.226, 6.304, 18.549, 21.026, 23.337, 26.217, 28.300],
    13:  [3.565, 4.107, 5.009, 5.892, 7.042, 19.812, 22.362, 24.736, 27.688, 29.819],
    14:  [4.075, 4.660, 5.629, 6.571, 7.790, 21.064, 23.685, 26.119, 29.141, 31.319],
    15:  [4.601, 5.229, 6.262, 7.261, 8.547, 22.307, 24.996, 27.488, 30.578, 32.801],
    16:  [5.142, 5.812, 6.908, 7.962, 9.312, 23.542, 26.296, 28.845, 32.000, 34.267],
    17:  [5.697, 6.408, 7.564, 8.672, 10.085, 24.769, 27.587, 30.191, 33.409, 35.718],
    18:  [6.265, 7.015, 8.231, 9.390, 10.865, 25.989, 28.869, 31.526, 34.805, 37.156],
    19:  [6.844, 7.633, 8.907, 10.117, 11.651, 27.204, 30.144, 32.852, 36.191, 38.582],
    20:  [7.434, 8.260, 9.591, 10.851, 12.443, 28.412, 31.410, 34.170, 37.566, 39.997],
    21:  [8.034, 8.897, 10.283, 11.591, 13.240, 29.615, 32.671, 35.479, 38.932, 41.401],
    22:  [8.643, 9.542, 10.982, 12.338, 14.041, 30.813, 33.924, 36.781, 40.289, 42.796],
    23:  [9.260, 10.196, 11.689, 13.091, 14.848, 32.007, 35.172, 38.076, 41.638, 44.181],
    24:  [9.886, 10.856, 12.401, 13.848, 15.659, 33.196, 36.415, 39.364, 42.980, 45.559],
    25:  [10.520, 11.524, 13.120, 14.611, 16.473, 34.382, 37.652, 40.646, 44.314, 46.928],
    26:  [11.160, 12.198, 13.844, 15.379, 17.292, 35.563, 38.885, 41.923, 45.642, 48.290],
    27:  [11.808, 12.879, 14.573, 16.151, 18.114, 36.741, 40.113, 43.195, 46.963, 49.645],
    28:  [12.461, 13.565, 15.308, 16.928, 18.939, 37.916, 41.337, 44.461, 48.278, 50.993],
    29:  [13.121, 14.256, 16.047, 17.708, 19.768, 39.087, 42.557, 45.722, 49.588, 52.336],
    30:  [13.787, 14.953, 16.791, 18.493, 20.599, 40.256, 43.773, 46.979, 50.892, 53.672],
    40:  [20.707, 22.164, 24.433, 26.509, 29.051, 51.805, 55.758, 59.342, 63.691, 66.766],
    50:  [27.991, 29.707, 32.357, 34.764, 37.689, 63.167, 67.505, 71.420, 76.154, 79.490],
    60:  [35.534, 37.485, 40.482, 43.188, 46.459, 74.397, 79.082, 83.298, 88.379, 91.952],
    70:  [43.275, 45.442, 48.758, 51.739, 55.329, 85.527, 90.531, 95.023, 100.425, 104.215],
    80:  [51.172, 53.540, 57.153, 60.391, 64.278, 96.578, 101.879, 106.629, 112.329, 116.321],
    90:  [59.196, 61.754, 65.647, 69.126, 73.291, 107.565, 113.145, 118.136, 124.116, 128.299],
    100: [67.328, 70.065, 74.222, 77.929, 82.358, 118.498, 124.342, 129.561, 135.807, 140.169],
}
# z value that goes with every chi-square column (used only when df > 100)
CHI_Z = [-2.576, -2.326, -1.960, -1.645, -1.282, 1.282, 1.645, 1.960, 2.326, 2.576]

ALLOWED_ALPHA = [0.20, 0.10, 0.05, 0.02, 0.01]


# ======================================================================
#  TABLE LOOK-UP FUNCTIONS
# ======================================================================
def _col(areas, area):
    """Index of the column that matches the tail area."""
    for i, a in enumerate(areas):
        if abs(a - area) < 1e-9:
            return i
    raise ValueError(f"area {area} is not in the table")


def get_z(area):
    """z critical value (taken from the df = infinity row of the T table)."""
    return T_INF[_col(T_AREAS, area)]


def get_t(df, area):
    """t critical value from the T table (interpolates in 1/df between rows)."""
    c = _col(T_AREAS, area)
    if df in T_TABLE:
        return T_TABLE[df][c]
    keys = sorted(T_TABLE)
    if df > keys[-1]:                      # df > 120  -> between 120 and infinity
        x1, v1 = 1 / keys[-1], T_TABLE[keys[-1]][c]
        x2, v2 = 0.0, T_INF[c]
    else:
        d1 = max(k for k in keys if k < df)
        d2 = min(k for k in keys if k > df)
        x1, v1 = 1 / d1, T_TABLE[d1][c]
        x2, v2 = 1 / d2, T_TABLE[d2][c]
    return v1 + (v2 - v1) * (1 / df - x1) / (x2 - x1)


def get_chi(df, area):
    """Chi-square critical value from the table (linear interpolation in df)."""
    c = _col(CHI_AREAS, area)
    if df in CHI_TABLE:
        return CHI_TABLE[df][c]
    keys = sorted(CHI_TABLE)
    if df > keys[-1]:                      # df > 100 -> Wilson-Hilferty approximation
        z = CHI_Z[c]
        k = 2 / (9 * df)
        return df * (1 - k + z * math.sqrt(k)) ** 3
    d1 = max(k for k in keys if k < df)
    d2 = min(k for k in keys if k > df)
    v1, v2 = CHI_TABLE[d1][c], CHI_TABLE[d2][c]
    return v1 + (v2 - v1) * (df - d1) / (d2 - d1)


# ======================================================================
#  DENSITY FUNCTIONS (for the plots)
# ======================================================================
def norm_pdf(x):
    return np.exp(-x ** 2 / 2) / math.sqrt(2 * math.pi)


def t_pdf(x, v):
    c = math.exp(math.lgamma((v + 1) / 2) - math.lgamma(v / 2)) / math.sqrt(v * math.pi)
    return c * (1 + x ** 2 / v) ** (-(v + 1) / 2)


def chi2_pdf(x, k):
    x = np.asarray(x, dtype=float)
    out = np.zeros_like(x)
    pos = x > 0
    out[pos] = np.exp((k / 2 - 1) * np.log(x[pos]) - x[pos] / 2
                      - (k / 2) * math.log(2) - math.lgamma(k / 2))
    return out



# ======================================================================
#  CALCULATION
# ======================================================================
def compute(n, alpha, xbar, s, x, sigma=None):
    """Return every number we need for the three confidence intervals."""
    area = round(alpha / 2, 4)          # alpha / 2
    df = n - 1
    z = get_z(area)

    # ---------------- proportion p ----------------
    p_hat = x / n
    se_p = math.sqrt(p_hat * (1 - p_hat) / n)
    p_lo = max(0.0, p_hat - z * se_p)
    p_hi = min(1.0, p_hat + z * se_p)

    # ---------------- mean mu ---------------------
    if sigma is not None:                           # sigma known  -> z
        crit, se_mu, uses_t = z, sigma / math.sqrt(n), False
    else:                                           # sigma unknown -> t
        crit, se_mu, uses_t = get_t(df, area), s / math.sqrt(n), True
    mu_lo = xbar - crit * se_mu
    mu_hi = xbar + crit * se_mu

    # ---------------- variance sigma^2 ------------
    chi_right = get_chi(df, area)                   # chi2 (alpha/2)
    chi_left = get_chi(df, round(1 - area, 4))      # chi2 (1 - alpha/2)
    s2 = s * s
    var_lo = df * s2 / chi_right
    var_hi = df * s2 / chi_left

    return dict(n=n, alpha=alpha, area=area, df=df, z=z,
                p_hat=p_hat, se_p=se_p, p_lo=p_lo, p_hi=p_hi,
                xbar=xbar, crit=crit, se_mu=se_mu, uses_t=uses_t,
                mu_lo=mu_lo, mu_hi=mu_hi,
                s2=s2, chi_right=chi_right, chi_left=chi_left,
                var_lo=var_lo, var_hi=var_hi)


# ======================================================================
#  THEME & PALETTE  ("Smoky Silver Frosted Glass")
# ======================================================================
THEME = {
    "bg_app": "#D5DAE3",
    "glass_inner": "#F4F5F7",
    "glass_sub": "#FAFBFD",
    "bg_subtle": "#ECEEF2",
    "bg_input": "#FFFFFF",
    "bg_input_dis": "#EAECEF",
    "border": "#D4D8E0",
    "border_strong": "#BFC5D0",
    "header_top": "#2F343D",
    "header_bot": "#1C1F25",
    "header_fg": "#FAFAFA",
    "header_muted": "#B4BBC6",
    "nav_active_fg": "#18181B",
    "nav_idle_fg": "#4B5563",
    "ink": "#18181B",
    "ink_sec": "#3F3F46",
    "ink_muted": "#6B7280",
    "accent": "#52525B",
    "accent_hover": "#3F3F46",
    "limit_lo": "#E11D48",
    "limit_hi": "#059669",
    "estimate": "#18181B",
    "warn_bg": "#FFFBEB",
    "warn_border": "#FCD34D",
    "warn_fg": "#B45309",
    "table_head_bg": "#27272A",
    "table_head_fg": "#FAFAFA",
    "table_even": "#F7F8FA",
    "table_odd": "#EEF0F4",
    "table_used_bg": "#FEF3C7",
    "table_used_fg": "#92400E",
}

SERIES = {
    "p":   {"accent": "#6B7280", "tint": "#EAECEF", "border": "#CFD4DC", "ink": "#3F3F46"},
    "mu":  {"accent": "#0D9488", "tint": "#E6F5F3", "border": "#99E2D8", "ink": "#115E59"},
    "var": {"accent": "#7C3AED", "tint": "#EFEAFB", "border": "#CFC0FA", "ink": "#5B21B6"},
}


# ======================================================================
#  GLASSMORPHISM RENDERING ENGINE (NumPy -> Tk PhotoImage)
# ======================================================================
def _hex_rgb(hex_color):
    s = hex_color.lstrip("#")
    return np.array([int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)], dtype=np.float32)


def _to_ppm_photo(arr_float):
    u8 = np.clip(arr_float, 0, 255).astype(np.uint8)
    h, w, _ = u8.shape
    return tk.PhotoImage(data=f"P6\n{w} {h}\n255\n".encode("ascii") + u8.tobytes())


def _bilinear_upscale(small, w, h):
    qh, qw, _ = small.shape
    ys = np.linspace(0.0, qh - 1.0, h, dtype=np.float32)
    xs = np.linspace(0.0, qw - 1.0, w, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, qh - 1)
    x1 = np.minimum(x0 + 1, qw - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]
    top = small[y0[:, None], x0[None, :]] * (1.0 - wx) + small[y0[:, None], x1[None, :]] * wx
    bot = small[y1[:, None], x0[None, :]] * (1.0 - wx) + small[y1[:, None], x1[None, :]] * wx
    return top * (1.0 - wy) + bot * wy


def _box_blur(arr, radius=7):
    if radius <= 0 or arr.shape[0] < 2 or arr.shape[1] < 2:
        return arr
    k = 2 * radius + 1
    p_x = np.pad(arr, ((0, 0), (radius, radius), (0, 0)), mode="edge")
    z_x = np.pad(p_x, ((0, 0), (1, 0), (0, 0)), mode="constant")
    cs_x = np.cumsum(z_x, axis=1, dtype=np.float32)
    blur_x = (cs_x[:, k:, :] - cs_x[:, :-k, :]) / k

    p_y = np.pad(blur_x, ((radius, radius), (0, 0), (0, 0)), mode="edge")
    z_y = np.pad(p_y, ((1, 0), (0, 0), (0, 0)), mode="constant")
    cs_y = np.cumsum(z_y, axis=0, dtype=np.float32)
    return (cs_y[k:, :, :] - cs_y[:-k, :, :]) / k


def _rounded_sdf(xx, yy, x0, y0, x1, y1, r):
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    hx = max(1.0, (x1 - x0) * 0.5 - r)
    hy = max(1.0, (y1 - y0) * 0.5 - r)
    dx = np.maximum(np.abs(xx - cx) - hx, 0.0)
    dy = np.maximum(np.abs(yy - cy) - hy, 0.0)
    return np.sqrt(dx * dx + dy * dy) + np.minimum(
        np.maximum(np.abs(xx - cx) - hx, np.abs(yy - cy) - hy), 0.0
    ) - r


def render_ambient_mesh(w, h, y_offset=0.0):
    """Smooth smoky-silver ambient studio backdrop with soft frosted light blooms."""
    qw, qh = max(8, w // 4), max(8, h // 4)
    qy, qx = np.mgrid[0:qh, 0:qw].astype(np.float32)
    nx = qx / max(1, qw - 1)
    ny = (qy / max(1, qh - 1)) + y_offset

    # Base smoky silver diagonal gradient
    t = 0.55 * nx + 0.45 * ny
    c0 = np.array([223.0, 227.0, 234.0], dtype=np.float32)
    c1 = np.array([196.0, 202.0, 213.0], dtype=np.float32)
    small = c0 + (c1 - c0) * t[..., None]

    # Soft diffused light blooms (pearl top-left, subtle teal & violet echoes)
    b_pearl = np.exp(-((nx - 0.14) ** 2 / 0.10 + (ny - 0.14) ** 2 / 0.14))
    b_mid = np.exp(-((nx - 0.52) ** 2 / 0.18 + (ny - 0.80) ** 2 / 0.16))
    b_right = np.exp(-((nx - 0.86) ** 2 / 0.14 + (ny - 0.22) ** 2 / 0.16))
    b_band = np.exp(-((ny - 0.36) ** 2 / 0.05))

    small += b_pearl[..., None] * np.array([26.0, 26.0, 26.0], dtype=np.float32)
    small += b_mid[..., None] * np.array([6.0, 14.0, 14.0], dtype=np.float32)
    small += b_right[..., None] * np.array([10.0, 7.0, 17.0], dtype=np.float32)
    small += b_band[..., None] * np.array([9.0, 9.0, 10.0], dtype=np.float32)

    full = _bilinear_upscale(small, w, h)
    # Ultra-subtle frosted grain eliminates gradient banding
    rng = np.random.default_rng(17)
    grain = rng.uniform(-1.1, 1.1, size=(h, w, 1)).astype(np.float32)
    return np.clip(full + grain, 0.0, 255.0)


def composite_glass_card(bg, x0, y0, x1, y1, radius=16,
                         fill_hex=THEME["glass_inner"], blur_r=7):
    """Draw a rounded frosted glass panel with soft drop shadow & specular rim onto bg."""
    h, w, _ = bg.shape
    rx0, ry0 = max(0, int(x0) - 14), max(0, int(y0) - 10)
    rx1, ry1 = min(w, int(x1) + 14), min(h, int(y1) + 18)
    if rx1 - rx0 < 4 or ry1 - ry0 < 4:
        return

    yy = np.arange(ry0, ry1, dtype=np.float32)[:, None]
    xx = np.arange(rx0, rx1, dtype=np.float32)[None, :]
    dist = _rounded_sdf(xx, yy, x0, y0, x1, y1, radius)
    dist_sh = _rounded_sdf(xx, yy - 5.0, x0, y0, x1, y1, radius)

    roi = bg[ry0:ry1, rx0:rx1]
    blurred = _box_blur(_box_blur(roi, blur_r), max(3, blur_r // 2))

    # Soft graphite drop shadow outside card
    sh_alpha = np.exp(-np.maximum(dist_sh, 0.0) / 7.0) * 0.17 * (dist > 0)
    shadow_col = np.array([30.0, 33.0, 40.0], dtype=np.float32)
    out = roi * (1.0 - sh_alpha[..., None]) + shadow_col * sh_alpha[..., None]

    # Frosted translucent glass fill seamlessly blending into fill_hex inside the bezel
    fill_rgb = _hex_rgb(fill_hex)
    alpha_in = np.clip(0.5 - dist, 0.0, 1.0)
    bezel_t = np.clip(-dist / 12.0, 0.0, 1.0)
    edge_frost = 0.72 * fill_rgb + 0.28 * blurred
    glass_fill = edge_frost * (1.0 - bezel_t[..., None]) + fill_rgb * bezel_t[..., None]

    # Subtle specular sheen across top edge
    top_sheen = np.clip(1.0 - (yy - y0) / max(1.0, (y1 - y0) * 0.45), 0.0, 1.0) * (1.0 - bezel_t) * 8.0
    glass_fill = np.clip(glass_fill + top_sheen[..., None], 0.0, 255.0)
    out = out * (1.0 - alpha_in[..., None]) + glass_fill * alpha_in[..., None]

    # Directional liquid-glass specular rim (bright white top-left -> soft silver bottom-right)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    light = np.clip(
        0.66 - 0.38 * ((yy - cy) / max(1.0, (y1 - y0) * 0.5))
             - 0.22 * ((xx - cx) / max(1.0, (x1 - x0) * 0.5)),
        0.10, 1.0,
    )
    rim_mask = np.clip(1.0 - np.abs(dist + 0.3) / 1.35, 0.0, 1.0)
    rim_col = light[..., None] * np.array([255.0, 255.0, 255.0], dtype=np.float32) + \
              (1.0 - light[..., None]) * np.array([182.0, 189.0, 200.0], dtype=np.float32)
    rim_alpha = rim_mask * (0.45 + 0.48 * light)
    bg[ry0:ry1, rx0:rx1] = out * (1.0 - rim_alpha[..., None]) + rim_col * rim_alpha[..., None]


def render_glass_pill(w, h, top_hex, bot_hex, border_hex, bg_hex, shine=0.32, radius=10):
    """Render a glossy rounded glass pill button as a Tk PhotoImage."""
    w, h = max(12, int(w)), max(12, int(h))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x0, y0, x1, y1 = 1.0, 1.0, w - 2.0, h - 3.0
    dist = _rounded_sdf(xx, yy, x0, y0, x1, y1, radius)
    dist_sh = _rounded_sdf(xx, yy - 1.5, x0, y0, x1, y1, radius)

    bg_rgb = _hex_rgb(bg_hex)
    out = np.broadcast_to(bg_rgb, (h, w, 3)).copy()

    # Subtle bottom shadow
    sh = np.exp(-np.maximum(dist_sh, 0.0) / 1.8) * 0.14 * (dist > 0)
    out = out * (1.0 - sh[..., None]) + np.array([24.0, 24.0, 27.0], dtype=np.float32) * sh[..., None]

    # Vertical glossy gradient
    vy = np.clip((yy - y0) / max(1.0, y1 - y0), 0.0, 1.0)[..., None]
    fill = _hex_rgb(top_hex) * (1.0 - vy) + _hex_rgb(bot_hex) * vy

    # Upper half glass sheen
    gloss = np.clip(1.0 - (yy - y0) / max(1.0, (y1 - y0) * 0.48), 0.0, 1.0) * shine
    fill = fill * (1.0 - gloss[..., None]) + 255.0 * gloss[..., None]

    alpha = np.clip(0.5 - dist, 0.0, 1.0)[..., None]
    out = out * (1.0 - alpha) + fill * alpha

    # Inner top white highlight + outer border
    top_hl = np.clip(1.0 - np.abs(dist + 1.0) / 0.9, 0.0, 1.0) * np.clip(1.0 - vy[..., 0] * 2.2, 0.0, 1.0) * 0.55
    out = out * (1.0 - top_hl[..., None]) + 255.0 * top_hl[..., None]

    rim = np.clip(1.0 - np.abs(dist) / 1.0, 0.0, 1.0)[..., None] * 0.85
    out = out * (1.0 - rim) + _hex_rgb(border_hex) * rim
    return _to_ppm_photo(out)


class GlassHeader(tk.Canvas):
    """Smoky dark-glass header with frosted floating confidence-level badge."""

    def __init__(self, parent, ui_font):
        super().__init__(parent, height=62, highlightthickness=0, bd=0, bg=THEME["header_bot"])
        self.ui_font = ui_font
        self.badge_text = "Confidence Level: 95%  (\u03b1 = 0.05)"
        self._photo = None
        self._after_id = None
        self.bind("<Configure>", lambda _: self._schedule())

    def set_badge(self, text):
        self.badge_text = text
        self._draw()

    def _schedule(self):
        if self._after_id:
            self.after_cancel(self._after_id)
        self._after_id = self.after(15, self._draw)

    def _draw(self):
        self._after_id = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 40 or h < 20:
            return
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        vy = (yy / max(1, h - 1))[..., None]
        bg = _hex_rgb(THEME["header_top"]) * (1.0 - vy) + _hex_rgb(THEME["header_bot"]) * vy

        # Diagonal smoky studio sheen
        nx = xx / max(1, w - 1)
        ny = yy / max(1, h - 1)
        gleam = np.exp(-((nx - 0.16) ** 2 / 0.06 + (ny - 0.25) ** 2 / 0.55)) * 18.0
        bg = np.clip(bg + gleam[..., None], 0.0, 255.0)
        bg[0, :] = np.clip(bg[0, :] + 36.0, 0.0, 255.0)
        bg[-1, :] = np.array([20.0, 22.0, 26.0], dtype=np.float32)

        # Frosted translucent pill badge on right
        bw, bh = 248, 32
        bx0, by0 = w - bw - 20, (h - bh) // 2
        bx1, by1 = bx0 + bw, by0 + bh
        dist = _rounded_sdf(xx, yy, bx0, by0, bx1, by1, 16)
        b_in = np.clip(0.5 - dist, 0.0, 1.0)[..., None]
        pill_bg = bg * 0.86 + 255.0 * 0.14
        bg = bg * (1.0 - b_in) + pill_bg * b_in
        rim = np.clip(1.0 - np.abs(dist) / 1.1, 0.0, 1.0)[..., None] * 0.35
        bg = bg * (1.0 - rim) + 255.0 * rim

        self._photo = _to_ppm_photo(bg)
        self.delete("all")
        self.create_image(0, 0, image=self._photo, anchor="nw")
        self.create_text(
            20, 21, text="Confidence Intervals Calculator",
            anchor="w", fill=THEME["header_fg"], font=(self.ui_font, 14, "bold"),
        )
        self.create_text(
            20, 44,
            text="Advanced Probability  \u2022  Proportion (p), Mean (\u03bc) & Variance (\u03c3\u00b2)",
            anchor="w", fill=THEME["header_muted"], font=(self.ui_font, 9),
        )
        self.create_text(
            (bx0 + bx1) * 0.5, (by0 + by1) * 0.5,
            text=self.badge_text, anchor="center",
            fill="#F4F4F5", font=(self.ui_font, 9, "bold"),
        )


class GlassNavBar(tk.Canvas):
    """Floating frosted glass segmented pill tab bar."""

    def __init__(self, parent, tabs, ui_font, on_select):
        super().__init__(parent, height=52, highlightthickness=0, bd=0, bg=THEME["bg_app"], cursor="hand2")
        self.tabs = tabs
        self.ui_font = ui_font
        self.on_select = on_select
        self.active = tabs[0][0]
        self.hovered = None
        self.segments = []
        self._photo = None
        self._after_id = None
        self.bind("<Configure>", lambda _: self._schedule())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_active(self, key):
        self.active = key
        self._draw()

    def _schedule(self):
        if self._after_id:
            self.after_cancel(self._after_id)
        self._after_id = self.after(15, self._draw)

    def _hit(self, x, y):
        for key, x0, y0, x1, y1 in self.segments:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return key
        return None

    def _on_motion(self, e):
        hit = self._hit(e.x, e.y)
        if hit != self.hovered:
            self.hovered = hit
            self._draw()

    def _on_leave(self, _):
        if self.hovered is not None:
            self.hovered = None
            self._draw()

    def _on_click(self, e):
        hit = self._hit(e.x, e.y)
        if hit:
            self.on_select(hit)

    def _draw(self):
        self._after_id = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 40 or h < 20:
            return
        bg = render_ambient_mesh(w, h, y_offset=-0.06)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

        # Outer recessed frosted track
        tx0, ty0, tx1, ty1 = 20.0, 7.0, min(w - 20.0, 760.0), h - 7.0
        dist_t = _rounded_sdf(xx, yy, tx0, ty0, tx1, ty1, 19.0)
        t_in = np.clip(0.5 - dist_t, 0.0, 1.0)[..., None]
        track_col = bg * 0.65 + np.array([204.0, 210.0, 220.0], dtype=np.float32) * 0.35
        bg = bg * (1.0 - t_in) + track_col * t_in
        rim_t = np.clip(1.0 - np.abs(dist_t) / 1.1, 0.0, 1.0)[..., None] * 0.55
        bg = bg * (1.0 - rim_t) + np.array([255.0, 255.0, 255.0], dtype=np.float32) * rim_t

        # Compute segments & draw active/hover frosted glass pill
        seg_w = (tx1 - tx0 - 8.0) / len(self.tabs)
        self.segments = []
        for idx, (key, label) in enumerate(self.tabs):
            sx0 = tx0 + 4.0 + idx * seg_w
            sx1 = sx0 + seg_w
            sy0, sy1 = ty0 + 3.0, ty1 - 3.0
            self.segments.append((key, sx0, sy0, sx1, sy1))
            if key == self.active:
                composite_glass_card(bg, sx0, sy0, sx1, sy1, radius=15, fill_hex="#FFFFFF", blur_r=3)
            elif key == self.hovered:
                d_h = _rounded_sdf(xx, yy, sx0, sy0, sx1, sy1, 15.0)
                h_in = np.clip(0.5 - d_h, 0.0, 1.0)[..., None] * 0.35
                bg = bg * (1.0 - h_in) + 255.0 * h_in

        self._photo = _to_ppm_photo(bg)
        self.delete("all")
        self.create_image(0, 0, image=self._photo, anchor="nw")
        for key, sx0, sy0, sx1, sy1 in self.segments:
            active = key == self.active
            self.create_text(
                (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5,
                text=dict(self.tabs)[key],
                fill=THEME["nav_active_fg"] if active else THEME["nav_idle_fg"],
                font=(self.ui_font, 9, "bold"),
            )


class GlassButton(tk.Canvas):
    """Rounded glossy glass pill button rendered via NumPy."""

    def __init__(self, parent, text, command, ui_font, top_hex, bot_hex,
                 border_hex, fg="#18181B", hover_fg=None,
                 hover_top=None, hover_bot=None, height=32, bold=True, shine=0.34):
        super().__init__(
            parent, height=height, width=90,
            highlightthickness=0, bd=0, bg=THEME["glass_inner"], cursor="hand2",
        )
        self.text = text
        self.command = command
        self.ui_font = ui_font
        self.fg = fg
        self.hover_fg = hover_fg or fg
        self.top_hex = top_hex
        self.bot_hex = bot_hex
        self.hover_top = hover_top or top_hex
        self.hover_bot = hover_bot or bot_hex
        self.border_hex = border_hex
        self.shine = shine
        self.bold = bold
        self._state = "normal"
        self._cache = {}
        self._cur_size = (0, 0)

        self.bind("<Configure>", lambda _: self._draw())
        self.bind("<Enter>", lambda _: self._set_state("hover"))
        self.bind("<Leave>", lambda _: self._set_state("normal"))
        self.bind("<ButtonPress-1>", lambda _: self._set_state("press"))
        self.bind("<ButtonRelease-1>", self._on_release)

    def _set_state(self, state):
        if self._state != state:
            self._state = state
            self._draw()

    def _on_release(self, e):
        inside = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        self._set_state("hover" if inside else "normal")
        if inside and self.command:
            self.command()

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 16 or h < 16:
            return
        if (w, h) != self._cur_size:
            self._cache.clear()
            self._cur_size = (w, h)

        key = (w, h, self._state)
        if key not in self._cache:
            if self._state == "hover":
                t_hex, b_hex, sh = self.hover_top, self.hover_bot, min(0.5, self.shine + 0.12)
            elif self._state == "press":
                t_hex, b_hex, sh = self.bot_hex, self.top_hex, self.shine * 0.5
            else:
                t_hex, b_hex, sh = self.top_hex, self.bot_hex, self.shine
            self._cache[key] = render_glass_pill(
                w, h, t_hex, b_hex, self.border_hex, THEME["glass_inner"], shine=sh, radius=10
            )

        self.delete("all")
        self.create_image(0, 0, image=self._cache[key], anchor="nw")
        self.create_text(
            w * 0.5, h * 0.5 - 0.5, text=self.text,
            fill=self.hover_fg if self._state == "hover" else self.fg,
            font=(self.ui_font, 9, "bold" if self.bold else "normal"),
        )


class GlassPage(tk.Canvas):
    """Canvas page that renders the unified ambient mesh and frosted rounded glass cards."""

    def __init__(self, parent):
        super().__init__(parent, highlightthickness=0, bd=0, bg=THEME["bg_app"])
        self._cards = []
        self._photo = None
        self._bg_item = self.create_image(0, 0, anchor="nw")
        self._after_id = None
        self.bind("<Configure>", lambda _: self.schedule_render())

    def register_card(self, frame, pad=11, radius=18):
        self._cards.append((frame, pad, radius))

    def schedule_render(self, delay=20):
        if self._after_id:
            self.after_cancel(self._after_id)
        self._after_id = self.after(delay, self._render)

    def _render(self):
        self._after_id = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 32 or h < 32:
            return
        bg = render_ambient_mesh(w, h)
        for frame, pad, radius in self._cards:
            fw, fh = frame.winfo_width(), frame.winfo_height()
            if fw <= 1 or fh <= 1:
                continue
            fx, fy = frame.winfo_x(), frame.winfo_y()
            composite_glass_card(
                bg, fx - pad, fy - pad, fx + fw + pad, fy + fh + pad, radius=radius
            )
        self._photo = _to_ppm_photo(bg)
        self.itemconfigure(self._bg_item, image=self._photo)
        self.tag_lower(self._bg_item)


# ======================================================================
#  PLOTTING
# ======================================================================
def draw_panel(ax, xs, ys, lo, hi, point, title, xlabel, color):
    ax.set_facecolor(THEME["glass_sub"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(THEME["border_strong"])
    ax.spines["bottom"].set_color(THEME["border_strong"])
    ax.spines["left"].set_linewidth(0.9)
    ax.spines["bottom"].set_linewidth(0.9)

    ax.set_title(title, fontsize=10.5, fontweight="bold", color=THEME["ink"], pad=10)
    if hi - lo <= 0:
        ax.text(0.5, 0.5, "Degenerate interval\n(no variation in the sample)",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=9.5, color=THEME["ink_muted"],
                bbox=dict(boxstyle="round,pad=0.6", facecolor=THEME["bg_subtle"],
                          edgecolor=THEME["border"], linewidth=1))
        ax.set_xticks([])
        ax.set_yticks([])
        return

    max_y = float(np.max(ys)) if len(ys) else 0.0
    inside = (xs >= lo) & (xs <= hi)
    if np.any(inside) and np.ptp(xs[inside]) > 0 and max_y > 0:
        poly = ax.fill_between(xs[inside], ys[inside], color="none", edgecolor="none")
        grad = np.zeros((64, 1, 4), dtype=float)
        grad[:, 0, :3] = _hex_rgb(color) / 255.0
        grad[:, 0, 3] = np.linspace(0.05, 0.36, 64)
        im = ax.imshow(
            grad,
            extent=[float(xs[inside][0]), float(xs[inside][-1]), 0.0, max_y],
            origin="lower", aspect="auto", zorder=2,
        )
        im.set_clip_path(PathPatch(poly.get_paths()[0], transform=ax.transData))

    ax.plot(xs, ys, color=color, lw=2.3, zorder=3)
    ax.axvline(lo, color=THEME["limit_lo"], ls="--", lw=1.7, zorder=4,
               label=f"Low  = {lo:.4f}")
    ax.axvline(hi, color=THEME["limit_hi"], ls="--", lw=1.7, zorder=4,
               label=f"High = {hi:.4f}")
    ax.axvline(point, color=THEME["estimate"], ls=":", lw=1.5, zorder=4,
               label=f"Est. = {point:.4f}")

    ax.set_xlim(float(xs[0]), float(xs[-1]))
    if max_y > 0:
        ax.set_ylim(bottom=0.0, top=max_y * 1.15)

    ax.set_ylabel("Density", fontsize=8.5, color=THEME["ink_muted"])
    ax.legend(
        fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.20),
        ncol=2, frameon=True, facecolor="#FFFFFF",
        edgecolor=THEME["border"], framealpha=0.92,
        handlelength=1.8, columnspacing=1.0,
    )
    ax.grid(True, linestyle="--", alpha=0.45, color=THEME["border_strong"])
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=8, colors=THEME["ink_sec"])


def draw_plots(fig, r):
    fig.clear()
    fig.patch.set_facecolor(THEME["glass_inner"])
    ax_p, ax_mu, ax_var = fig.subplots(1, 3)
    df = r["df"]
    fig.suptitle(
        f"{(1 - r['alpha']) * 100:.0f}% Confidence Intervals   \u2022   "
        f"n = {r['n']},  \u03b1 = {r['alpha']},  df = {df}",
        fontsize=11.5, fontweight="bold", color=THEME["ink"], y=0.97,
    )

    # ---- p : normal curve around p-hat -------------------------------
    if r["se_p"] > 0 and r["p_hi"] > r["p_lo"]:
        half = 1.8 * (r["p_hi"] - r["p_lo"]) / 2
        xs = np.linspace(r["p_hat"] - half, r["p_hat"] + half, 800)
        ys = norm_pdf((xs - r["p_hat"]) / r["se_p"]) / r["se_p"]
    else:
        xs = ys = np.array([0.0])
    draw_panel(ax_p, xs, ys, r["p_lo"], r["p_hi"], r["p_hat"],
               "Proportion  p", "p", SERIES["p"]["accent"])

    # ---- mu : t (or normal) curve around x-bar -----------------------
    half = 1.8 * (r["mu_hi"] - r["mu_lo"]) / 2
    if half > 0:
        xs = np.linspace(r["xbar"] - half, r["xbar"] + half, 800)
        z = (xs - r["xbar"]) / r["se_mu"]
        ys = (t_pdf(z, df) if r["uses_t"] else norm_pdf(z)) / r["se_mu"]
    else:
        xs = ys = np.array([0.0])
    dist = "t" if r["uses_t"] else "z"
    draw_panel(ax_mu, xs, ys, r["mu_lo"], r["mu_hi"], r["xbar"],
               rf"Mean  $\mu$  ({dist} distribution)", r"$\mu$", SERIES["mu"]["accent"])

    # ---- sigma^2 : density of sigma^2 coming from the chi-square pivot
    if r["s2"] > 0:
        xs = np.linspace(r["var_lo"] * 0.3, r["var_hi"] * 1.8, 1000)
        q = df * r["s2"] / xs
        ys = chi2_pdf(q, df) * df * r["s2"] / xs ** 2
    else:
        xs = ys = np.array([0.0])
    draw_panel(ax_var, xs, ys, r["var_lo"], r["var_hi"], r["s2"],
               r"Variance  $\sigma^2$  ($\chi^2$ pivot)", r"$\sigma^2$", SERIES["var"]["accent"])

    fig.tight_layout(rect=[0.01, 0.06, 0.99, 0.91], w_pad=2.4)


# ======================================================================
#  INPUT PARSING
# ======================================================================
def parse_num(text, name, as_int=False, lo=None, hi=None):
    """Read a number from an Entry (accepts ',' and Arabic decimal mark)."""
    raw = text.strip().replace(",", ".").replace("\u066b", ".")
    if raw == "":
        raise ValueError(f"{name} is empty")
    try:
        v = int(raw) if as_int else float(raw)
    except ValueError:
        raise ValueError(f"{name} must be {'a whole number' if as_int else 'a number'}")
    if lo is not None and v < lo:
        raise ValueError(f"{name} must be at least {lo}")
    if hi is not None and v > hi:
        raise ValueError(f"{name} must be at most {hi}")
    return v


def rows_to_highlight(keys, df):
    """Table rows used for this df (one row, or the two rows we interpolate between)."""
    keys = sorted(keys)
    if df in keys:
        return [str(df)]
    lower = [k for k in keys if k < df]
    upper = [k for k in keys if k > df]
    if lower and upper:
        return [str(lower[-1]), str(upper[0])]
    return [str(keys[-1])]


# ======================================================================
#  HYPOTHESIS TESTING  (Lectures 6 & 7  -  traditional / critical-value method)
#     mean  mu      : Z (sigma known, or sigma unknown & n >= 30)  /  T (sigma unknown, n < 30)
#     proportion p  : Z
#     variance s^2  : chi-square
# ======================================================================
HYP_TESTS = {
    "mean": "Mean (\u03bc)",
    "prop": "Proportion (p)",
    "var":  "Variance (\u03c3\u00b2)",
}
HYP_TAILS = {
    "two":   "\u2260   Two-tailed",
    "right": ">   Right-tailed",
    "left":  "<   Left-tailed",
}
HYP_TAIL_NAME = {"two": "two-tailed", "right": "right-tailed", "left": "left-tailed"}
HYP_ALPHAS = ["0.20", "0.10", "0.05", "0.025", "0.02", "0.01", "0.005"]
HYP_SYM = {"mean": "\u03bc", "prop": "p", "var": "\u03c3\u00b2"}
HYP_SYM0 = {"mean": "\u03bc\u2080", "prop": "p\u2080", "var": "\u03c3\u2080\u00b2"}
HYP_OP = {"two": "\u2260", "right": ">", "left": "<"}
HYP_SERIES = {"mean": "mu", "prop": "p", "var": "var"}
HYP_STAT_NAME = {"z": "Z", "t": "T", "chi": "\u03c7\u00b2"}
HYP_TEST_NAME = {"z": "Z-test", "t": "t-test", "chi": "\u03c7\u00b2-test"}


def hyp_test(kind, tail, alpha, n, h0, xbar=None, spread=None,
             sigma_known=False, p_hat=None, s2=None):
    """Traditional method: critical value(s) + test value + decision."""
    area = round(alpha / 2, 4) if tail == "two" else round(alpha, 4)
    df = n - 1
    lo = hi = None

    # ---------------- test value ----------------
    if kind == "mean":
        se = spread / math.sqrt(n)
        stat = (xbar - h0) / se
        dist = "z" if (sigma_known or n >= 30) else "t"
    elif kind == "prop":
        se = math.sqrt(h0 * (1 - h0) / n)
        stat = (p_hat - h0) / se
        dist = "z"
    else:
        se = None
        stat = df * s2 / h0
        dist = "chi"

    # ---------------- critical value(s) ----------------
    if dist in ("z", "t"):
        crit = get_z(area) if dist == "z" else get_t(df, area)
        if tail in ("two", "right"):
            hi = crit
        if tail in ("two", "left"):
            lo = -crit
    else:
        if tail in ("two", "right"):
            hi = get_chi(df, area)                    # chi2(alpha) or chi2(alpha/2)
        if tail in ("two", "left"):
            lo = get_chi(df, round(1 - area, 4))      # chi2(1-alpha) or chi2(1-alpha/2)

    reject = (hi is not None and stat > hi) or (lo is not None and stat < lo)
    return dict(kind=kind, tail=tail, alpha=alpha, area=area, n=n, df=df, h0=h0,
                xbar=xbar, spread=spread, sigma_known=sigma_known,
                p_hat=p_hat, s2=s2, se=se, dist=dist,
                stat=stat, lo=lo, hi=hi, reject=reject)


def hyp_steps(r):
    """The written solution (Step 1 .. Step 4) exactly like the lecture slides."""
    kind, tail, dist = r["kind"], r["tail"], r["dist"]
    sym, op = HYP_SYM[kind], HYP_OP[tail]
    a, area, df, n, h0 = r["alpha"], r["area"], r["df"], r["n"], r["h0"]
    A, HALF = "\u03b1", "\u03b1/2"
    out = []

    out.append(("h", "Step 1  Hypotheses"))
    out.append(("", f"   H\u2080: {sym} = {h0:g}"))
    out.append(("", f"   H\u2081: {sym} {op} {h0:g}"))

    out.append(("h", "Step 2  Critical value"))
    if dist in ("z", "t"):
        f = dist
        arg = "" if dist == "z" else f", {df}"
        argn = "" if dist == "z" else ", n\u22121"
        if tail == "two":
            out.append(("", f"   {A} = {a:g} \u2192 {HALF} = {area:g} \u2192 "
                            f"{f}({HALF}{argn}) = {f}({area:g}{arg}) = \u00b1{r['hi']:.3f}"))
        else:
            sgn = "" if tail == "right" else "\u2212"
            val = r["hi"] if tail == "right" else abs(r["lo"])
            out.append(("", f"   {A} = {a:g} \u2192 {sgn}{f}({A}{argn}) = "
                            f"{sgn}{f}({area:g}{arg}) = {sgn}{val:.3f}"))
    else:
        if tail in ("right", "two"):
            nm = HALF if tail == "two" else A
            out.append(("", f"   \u03c7\u00b2({nm}, n\u22121) = \u03c7\u00b2({area:g}, {df}) = {r['hi']:.3f}"))
        if tail in ("left", "two"):
            nm = "1\u2212" + (HALF if tail == "two" else A)
            out.append(("", f"   \u03c7\u00b2({nm}, n\u22121) = \u03c7\u00b2({round(1 - area, 4):g}, {df}) = {r['lo']:.3f}"))

    out.append(("h", "Step 3  Test value"))
    if kind == "mean":
        nm = "Z" if dist == "z" else "T"
        sd = "\u03c3" if r["sigma_known"] else "s"
        out.append(("", f"   {nm} = (x\u0304 \u2212 \u03bc\u2080)/({sd}/\u221an) = "
                        f"({r['xbar']:g} \u2212 {h0:g})/({r['spread']:g}/\u221a{n}) = {r['stat']:.3f}"))
    elif kind == "prop":
        out.append(("", f"   Z = (p\u0302 \u2212 p\u2080)/\u221a(p\u2080(1\u2212p\u2080)/n) = "
                        f"({r['p_hat']:.4f} \u2212 {h0:g})/\u221a({h0:g}(1\u2212{h0:g})/{n}) = {r['stat']:.3f}"))
    else:
        out.append(("", f"   \u03c7\u00b2 = (n\u22121)s\u00b2/\u03c3\u2080\u00b2 = {df} \u00d7 {r['s2']:g} / {h0:g} = {r['stat']:.3f}"))

    out.append(("h", "Step 4  Decision"))
    nm = HYP_STAT_NAME[dist]
    if r["reject"]:
        out.append(("bad", f"   {nm} = {r['stat']:.3f} falls in the REJECT region \u2192 reject H\u2080 "
                           f"\u2192 the test is significant."))
    else:
        out.append(("ok", f"   {nm} = {r['stat']:.3f} falls in the ACCEPT region \u2192 do not reject H\u2080 "
                          f"\u2192 the test is not significant."))
    return out


def hyp_formula_texts(kind, tail):
    """Formula boxes shown on the left of the Hypothesis Testing tab."""
    if kind == "mean":
        cv = {"two": "\u00b1z(\u03b1/2)   or   \u00b1t(\u03b1/2, n\u22121)",
              "right": "z(\u03b1)   or   t(\u03b1, n\u22121)",
              "left": "\u2212z(\u03b1)   or   \u2212t(\u03b1, n\u22121)"}[tail]
        tv = ("Z = (x\u0304\u2212\u03bc\u2080)/(\u03c3/\u221an)   \u03c3 known\n"
              "Z = (x\u0304\u2212\u03bc\u2080)/(s/\u221an)   \u03c3 unknown, n \u2265 30\n"
              "T = (x\u0304\u2212\u03bc\u2080)/(s/\u221an)   \u03c3 unknown, n < 30")
    elif kind == "prop":
        cv = {"two": "\u00b1z(\u03b1/2)", "right": "z(\u03b1)", "left": "\u2212z(\u03b1)"}[tail]
        tv = "Z = (p\u0302\u2212p\u2080) / \u221a(p\u2080(1\u2212p\u2080)/n)"
    else:
        cv = {"two": "\u03c7\u00b2(1\u2212\u03b1/2, n\u22121)  &  \u03c7\u00b2(\u03b1/2, n\u22121)",
              "right": "\u03c7\u00b2(\u03b1, n\u22121)",
              "left": "\u03c7\u00b2(1\u2212\u03b1, n\u22121)"}[tail]
        tv = "\u03c7\u00b2 = (n\u22121)s\u00b2 / \u03c3\u2080\u00b2"
    rule = {"two": "Reject H\u2080 if value < lower or > upper C.V.",
            "right": "Reject H\u2080 if value > C.V.",
            "left": "Reject H\u2080 if value < C.V."}[tail]
    return cv + "\n" + rule, tv


def draw_hyp_plot(fig, r):
    """Distribution curve with the rejection region(s), critical value(s) and the test value."""
    fig.clear()
    fig.patch.set_facecolor(THEME["glass_inner"])
    ax = fig.add_subplot(111)
    ax.set_facecolor(THEME["glass_sub"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(THEME["border_strong"])
        ax.spines[side].set_linewidth(0.9)

    kind, dist, df, tail = r["kind"], r["dist"], r["df"], r["tail"]
    color = SERIES[HYP_SERIES[kind]]["accent"]
    stat, lo, hi = r["stat"], r["lo"], r["hi"]

    if dist == "chi":
        top = max(df + 4.5 * math.sqrt(2 * df), stat * 1.15, (hi or 0.0) * 1.3)
        xs = np.linspace(top / 1500.0, top, 1200)
        ys = chi2_pdf(xs, df)
        shown = ys[xs > top * 0.03]
        ymax = float(np.max(shown)) if len(shown) else float(np.max(ys))
        name = f"Chi-square distribution  (df = {df})"
    else:
        cmax = max(abs(hi) if hi is not None else 0.0, abs(lo) if lo is not None else 0.0)
        lim = max(4.0, abs(stat) * 1.15, cmax * 1.35)
        xs = np.linspace(-lim, lim, 1200)
        if dist == "t":
            ys = t_pdf(xs, df)
            name = f"Student t distribution  (df = {df})"
        else:
            ys = norm_pdf(xs)
            name = "Standard normal distribution  (z)"
        ymax = float(np.max(ys))

    rej = np.zeros(xs.shape, dtype=bool)
    if hi is not None:
        rej |= xs >= hi
    if lo is not None:
        rej |= xs <= lo

    ax.fill_between(xs, ys, where=~rej, interpolate=True, color=color,
                    alpha=0.16, zorder=2, label="Non-rejection (accept) region")
    ax.fill_between(xs, ys, where=rej, interpolate=True, color=THEME["limit_lo"],
                    alpha=0.42, zorder=2, label=f"Rejection region  (\u03b1 = {r['alpha']:g})")
    ax.plot(xs, ys, color=color, lw=2.3, zorder=3)

    if hi is not None:
        ax.axvline(hi, color=THEME["limit_lo"], ls="--", lw=1.7, zorder=4,
                   label=f"C.V. = {hi:.3f}")
    if lo is not None:
        ax.axvline(lo, color=THEME["limit_lo"], ls="--", lw=1.7, zorder=4,
                   label=f"C.V. = {lo:.3f}")
    ax.axvline(stat, color=THEME["estimate"], ls=":", lw=2.0, zorder=5,
               label=f"Test value = {stat:.3f}")
    y_at = float(np.interp(stat, xs, ys))
    ax.plot([stat], [y_at], "o", color=THEME["estimate"], markeredgecolor="#FFFFFF",
            markersize=7, zorder=6)

    ax.set_xlim(float(xs[0]), float(xs[-1]))
    ax.set_ylim(0.0, ymax * 1.28)
    verdict = "REJECT H\u2080  (significant)" if r["reject"] else "DO NOT REJECT H\u2080  (not significant)"
    ax.set_title(f"{name}   \u2022   {HYP_TAIL_NAME[tail]}   \u2022   {verdict}",
                 fontsize=10.5, fontweight="bold", color=THEME["ink"], pad=10)
    ax.set_xlabel({"z": "z", "t": "t", "chi": "\u03c7\u00b2"}[dist],
                  fontsize=9, color=THEME["ink_muted"])
    ax.set_ylabel("Density", fontsize=8.5, color=THEME["ink_muted"])
    ax.legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.20), ncol=5,
              frameon=True, facecolor="#FFFFFF", edgecolor=THEME["border"],
              framealpha=0.92, handlelength=1.8, columnspacing=1.2)
    ax.grid(True, linestyle="--", alpha=0.45, color=THEME["border_strong"])
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=8, colors=THEME["ink_sec"])
    fig.tight_layout(pad=1.2)


# ======================================================================
#  THE APPLICATION WINDOW
# ======================================================================
class CIApp:
    def __init__(self, root):
        self.root = root
        root.title("Confidence Intervals Calculator  \u2014  Advanced Probability")
        root.geometry("1280x850")
        root.minsize(1100, 740)
        root.configure(bg=THEME["bg_app"])
        try:
            root.attributes("-alpha", 0.97)
        except Exception:
            pass
        self.last = None

        families = set(tkfont.families())
        self.ui_font = next((f for f in ("Segoe UI", "Calibri", "Arial") if f in families), "TkDefaultFont")
        self.mono_font = next((f for f in ("Cascadia Mono", "Consolas", "Courier New") if f in families), "TkFixedFont")

        self.configure_styles()

        # ---------------- state variables ----------------
        self.var_n = tk.StringVar()
        self.var_alpha = tk.StringVar(value="0.05")
        self.var_xbar = tk.StringVar()
        self.var_s = tk.StringVar()
        self.var_x = tk.StringVar()
        self.var_known = tk.BooleanVar(value=False)
        self.var_sigma = tk.StringVar()
        self.var_ci_hint = tk.StringVar()
        self.var_status = tk.StringVar(value="Ready \u2014 Enter sample inputs or click Example")

        # ---------------- top glass header & floating pill nav ----------------
        self.header = GlassHeader(root, self.ui_font)
        self.header.pack(fill="x")

        tabs = [
            ("calc", "Calculator & Plots"),
            ("hyp", "Hypothesis Testing"),
            ("t", "T-Distribution Table"),
            ("chi", "Chi-Square (\u03c7\u00b2) Table"),
        ]
        self.nav = GlassNavBar(root, tabs, self.ui_font, self.switch_tab)
        self.nav.pack(fill="x")

        # ---------------- stacked frosted glass pages ----------------
        self.page_container = tk.Frame(root, bg=THEME["bg_app"])
        self.page_container.pack(fill="both", expand=True)
        self.page_container.rowconfigure(0, weight=1)
        self.page_container.columnconfigure(0, weight=1)

        self.pages = {}
        for key in ("calc", "hyp", "t", "chi"):
            page = GlassPage(self.page_container)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = page

        self.build_calc_tab(self.pages["calc"])
        self.build_hyp_tab(self.pages["hyp"])
        self.t_tree, self.t_badge_var = self.build_table_tab(
            self.pages["t"], T_AREAS, T_TABLE, T_INF, lambda v: f"{v:.3f}",
            "Student's t-Distribution Table",
            "Critical value t(area, df) where columns represent upper-tail area (\u03b1/2).")
        self.chi_tree, self.chi_badge_var = self.build_table_tab(
            self.pages["chi"], CHI_AREAS, CHI_TABLE, None,
            lambda v: f"{v:.4f}" if v < 1 else f"{v:.3f}",
            "Chi-Square (\u03c7\u00b2) Distribution Table",
            "Critical value \u03c7\u00b2(area, df) where columns represent upper-tail area.")

        self.build_status_bar(root)
        self.switch_tab("calc")
        self.update_alpha_badges()
        self.show_placeholder()
        self.show_hyp_placeholder()
        root.bind("<Return>", self.on_return)

    # ------------------------------------------------------------------
    def configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        self.root.option_add("*TCombobox*Listbox.font", (self.ui_font, 10))
        self.root.option_add("*TCombobox*Listbox.background", THEME["glass_sub"])
        self.root.option_add("*TCombobox*Listbox.foreground", THEME["ink"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", THEME["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

        style.configure(
            "App.TCombobox",
            fieldbackground=THEME["bg_input"],
            background=THEME["bg_subtle"],
            foreground=THEME["ink"],
            bordercolor=THEME["border_strong"],
            lightcolor="#FFFFFF",
            darkcolor=THEME["border"],
            arrowcolor=THEME["ink_sec"],
            padding=(8, 5),
            font=(self.mono_font, 10),
        )
        style.map(
            "App.TCombobox",
            fieldbackground=[("readonly", THEME["bg_input"])],
            foreground=[("readonly", THEME["ink"])],
            bordercolor=[("focus", THEME["accent"]), ("hover", THEME["ink_muted"])],
            background=[("active", THEME["border"])],
        )

        style.configure(
            "App.TCheckbutton",
            background=THEME["glass_inner"],
            foreground=THEME["ink"],
            focuscolor=THEME["glass_inner"],
            indicatorbackground=THEME["bg_input"],
            indicatorcolor=THEME["accent"],
            font=(self.ui_font, 9, "bold"),
            padding=(0, 2),
        )
        style.map(
            "App.TCheckbutton",
            background=[("active", THEME["glass_inner"])],
            indicatorcolor=[("selected", THEME["accent"]), ("!selected", THEME["bg_input"])],
        )

        for orient in ("Vertical", "Horizontal"):
            style.configure(
                f"App.{orient}.TScrollbar",
                troughcolor=THEME["bg_subtle"],
                background=THEME["border_strong"],
                bordercolor=THEME["bg_subtle"],
                arrowcolor=THEME["ink_sec"],
                relief="flat",
                gripcount=0,
            )
            style.map(
                f"App.{orient}.TScrollbar",
                background=[("active", THEME["ink_muted"])],
            )

        style.configure(
            "Table.Treeview",
            background=THEME["table_even"],
            fieldbackground=THEME["table_even"],
            foreground=THEME["ink"],
            rowheight=28,
            bordercolor=THEME["border"],
            lightcolor=THEME["border"],
            darkcolor=THEME["border"],
            font=(self.mono_font, 9),
        )
        style.configure(
            "Table.Treeview.Heading",
            background=THEME["table_head_bg"],
            foreground=THEME["table_head_fg"],
            relief="flat",
            bordercolor="#3F3F46",
            padding=(6, 8),
            font=(self.ui_font, 9, "bold"),
        )
        style.map(
            "Table.Treeview.Heading",
            background=[("active", "#3F3F46")],
        )

    # ------------------------------------------------------------------
    def make_card(self, page, title=None, subtitle=None, accent=None):
        card = tk.Frame(page, bg=THEME["glass_inner"])
        page.register_card(card, pad=11, radius=18)

        if accent:
            tk.Frame(card, bg=accent, height=3).pack(fill="x", side="top")
            tk.Frame(card, bg="#FFFFFF", height=1).pack(fill="x", side="top")

        header_right = None
        if title:
            hdr = tk.Frame(card, bg=THEME["glass_inner"])
            hdr.pack(fill="x", padx=6, pady=(4, 6))
            left = tk.Frame(hdr, bg=THEME["glass_inner"])
            left.pack(side="left", fill="x", expand=True)
            tk.Label(
                left, text=title, bg=THEME["glass_inner"], fg=THEME["ink"],
                font=(self.ui_font, 10, "bold"), anchor="w",
            ).pack(anchor="w")
            if subtitle:
                tk.Label(
                    left, text=subtitle, bg=THEME["glass_inner"], fg=THEME["ink_muted"],
                    font=(self.ui_font, 8), anchor="w",
                ).pack(anchor="w")
            header_right = tk.Frame(hdr, bg=THEME["glass_inner"])
            header_right.pack(side="right", anchor="ne")
            tk.Frame(card, bg=THEME["border"], height=1).pack(fill="x", padx=4)
            tk.Frame(card, bg="#FFFFFF", height=1).pack(fill="x", padx=4)

        body = tk.Frame(card, bg=THEME["glass_inner"])
        body.pack(fill="both", expand=True)
        return card, body, header_right

    def make_entry(self, parent, textvariable, state="normal"):
        outer = tk.Frame(parent, bg=THEME["border_strong"], padx=1, pady=1)
        bg = THEME["bg_input"] if state == "normal" else THEME["bg_input_dis"]
        inner = tk.Frame(outer, bg=bg, padx=7, pady=4)
        inner.pack(fill="both", expand=True)
        ent = tk.Entry(
            inner, textvariable=textvariable, state=state,
            bd=0, relief="flat", width=15,
            font=(self.mono_font, 10),
            bg=bg, fg=THEME["ink"],
            insertbackground=THEME["accent"],
            disabledbackground=THEME["bg_input_dis"],
            disabledforeground=THEME["ink_muted"],
        )
        ent.pack(fill="x")
        ent.bind("<FocusIn>", lambda _: outer.configure(bg=THEME["accent"]))
        ent.bind("<FocusOut>", lambda _: outer.configure(bg=THEME["border_strong"]))
        return outer, inner, ent

    def switch_tab(self, key):
        self.nav.set_active(key)
        page = self.pages[key]
        tk.Misc.tkraise(page)
        page.schedule_render(delay=10)

    def build_status_bar(self, root):
        tk.Frame(root, bg=THEME["border_strong"], height=1).pack(fill="x", side="bottom")
        tk.Frame(root, bg="#FFFFFF", height=1).pack(fill="x", side="bottom")
        bar = tk.Frame(root, bg=THEME["bg_subtle"])
        bar.pack(fill="x", side="bottom")
        tk.Label(
            bar, textvariable=self.var_status, bg=THEME["bg_subtle"],
            fg=THEME["ink_sec"], font=(self.ui_font, 8),
        ).pack(side="left", padx=18, pady=5)
        tk.Label(
            bar, text="Enter: Calculate   \u2022   Built-in T & \u03c7\u00b2 lookup tables",
            bg=THEME["bg_subtle"], fg=THEME["ink_muted"], font=(self.ui_font, 8),
        ).pack(side="right", padx=18, pady=5)

    # ------------------------------------------------------------------
    def build_calc_tab(self, page):
        page.columnconfigure(0, weight=0, minsize=318)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=0)
        page.rowconfigure(1, weight=0)
        page.rowconfigure(2, weight=1)

        # ---------------- input card (col 0, rows 0..1) ----------------
        inp_card, inp_body, _ = self.make_card(
            page, title="Sample Parameters",
            subtitle="Enter observed statistics",
        )
        inp_card.grid(row=0, column=0, rowspan=2, sticky="new", padx=(24, 14), pady=(16, 8))

        form = tk.Frame(inp_body, bg=THEME["glass_inner"])
        form.pack(fill="both", expand=True, padx=6, pady=(8, 4))
        form.columnconfigure(1, weight=1)

        def add_row(r, label, widget):
            tk.Label(
                form, text=label, bg=THEME["glass_inner"], fg=THEME["ink_sec"],
                font=(self.ui_font, 9, "bold"), anchor="w",
            ).grid(row=r, column=0, sticky="w", pady=4, padx=(0, 12))
            widget.grid(row=r, column=1, sticky="ew", pady=4)

        ent_n, _, _ = self.make_entry(form, self.var_n)
        add_row(0, "Sample size (n)", ent_n)

        alpha_wrap = tk.Frame(form, bg=THEME["glass_inner"])
        cb_alpha = ttk.Combobox(
            alpha_wrap, textvariable=self.var_alpha, width=7,
            values=[f"{a:.2f}" for a in ALLOWED_ALPHA],
            state="readonly", style="App.TCombobox",
        )
        cb_alpha.pack(side="left", fill="x", expand=True)
        cb_alpha.bind("<<ComboboxSelected>>", self.update_alpha_badges)
        tk.Label(
            alpha_wrap, textvariable=self.var_ci_hint,
            bg=THEME["glass_inner"], fg=THEME["accent"],
            font=(self.ui_font, 8, "bold"), padx=6,
        ).pack(side="right")
        add_row(1, "Significance (\u03b1)", alpha_wrap)

        ent_xbar, _, _ = self.make_entry(form, self.var_xbar)
        add_row(2, "Sample mean (x\u0304)", ent_xbar)

        ent_s, _, _ = self.make_entry(form, self.var_s)
        add_row(3, "Sample std (s)", ent_s)

        ent_x, _, _ = self.make_entry(form, self.var_x)
        add_row(4, "Successes (x for p)", ent_x)

        tk.Frame(form, bg=THEME["border"], height=1).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(8, 6)
        )

        ttk.Checkbutton(
            form, text="Population \u03c3 is known",
            variable=self.var_known, command=self.toggle_sigma,
            style="App.TCheckbutton", cursor="hand2",
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 2))

        self.sigma_entry = self.make_entry(form, self.var_sigma, state="disabled")
        add_row(7, "    Population \u03c3", self.sigma_entry[0])

        btns = tk.Frame(form, bg=THEME["glass_inner"])
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        btns.columnconfigure((0, 1, 2), weight=1, uniform="act")

        GlassButton(
            btns, "Calculate Intervals", self.on_calculate, self.ui_font,
            top_hex="#5A606D", bot_hex="#363A43", border_hex="#2E323A",
            hover_top="#676E7D", hover_bot="#414651",
            fg="#FFFFFF", height=36, bold=True, shine=0.28,
        ).grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 7))

        GlassButton(
            btns, "Example", self.on_example, self.ui_font,
            top_hex="#FAFAFC", bot_hex="#E5E8EE", border_hex="#C6CCD6",
            hover_top="#FFFFFF", hover_bot="#ECEFF4",
            fg="#27272A", height=31, bold=True, shine=0.45,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 4))

        GlassButton(
            btns, "Clear", self.on_clear, self.ui_font,
            top_hex="#FAFAFC", bot_hex="#E7EAEF", border_hex="#C8CED8",
            hover_top="#FFF5F5", hover_bot="#FEE2E2",
            fg="#52525B", hover_fg="#B91C1C", height=31, bold=False, shine=0.45,
        ).grid(row=1, column=1, sticky="ew", padx=3)

        GlassButton(
            btns, "Save Plot", self.on_save, self.ui_font,
            top_hex="#F4FBF8", bot_hex="#DFF3EA", border_hex="#A7DFC8",
            hover_top="#FFFFFF", hover_bot="#D1FAE5",
            fg="#065F46", height=31, bold=True, shine=0.42,
        ).grid(row=1, column=2, sticky="ew", padx=(4, 0))

        # ---------------- reference card (col 0, row 2) ----------------
        ref_card, ref_body, _ = self.make_card(
            page, title="Formulas & Reference",
            subtitle="Two-sided (1 \u2212 \u03b1) confidence intervals",
        )
        ref_card.grid(row=2, column=0, sticky="nsew", padx=(24, 14), pady=(8, 18))

        ref_inner = tk.Frame(ref_body, bg=THEME["glass_inner"])
        ref_inner.pack(fill="both", expand=True, padx=6, pady=(6, 2))

        formulas = [
            ("p", "Proportion (p)", "p\u0302 \u00b1 z(\u03b1/2) \u00b7 \u221a(p\u0302(1\u2212p\u0302)/n)"),
            ("mu", "Mean (\u03bc)", "x\u0304 \u00b1 t(\u03b1/2, df) \u00b7 s/\u221an  [or z]"),
            ("var", "Variance (\u03c3\u00b2)", "[(n\u22121)s\u00b2/\u03c7\u00b2_R , (n\u22121)s\u00b2/\u03c7\u00b2_L]"),
        ]
        for key, label, expr in formulas:
            pal = SERIES[key]
            box = tk.Frame(
                ref_inner, bg=pal["tint"],
                highlightbackground=pal["border"], highlightthickness=1,
                padx=9, pady=4,
            )
            box.pack(fill="x", pady=(0, 5))
            tk.Label(
                box, text=label, bg=pal["tint"], fg=pal["ink"],
                font=(self.ui_font, 8, "bold"), anchor="w",
            ).pack(anchor="w")
            tk.Label(
                box, text=expr, bg=pal["tint"], fg=THEME["ink_sec"],
                font=(self.mono_font, 8), anchor="w",
            ).pack(anchor="w", pady=(1, 0))

        tk.Label(
            ref_inner,
            text="Values interpolated from built-in T & \u03c7\u00b2 tables.",
            bg=THEME["glass_inner"], fg=THEME["ink_muted"],
            font=(self.ui_font, 8), anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        # ---------------- results card (col 1, row 0) ----------------
        res_card, res_body, res_hdr_right = self.make_card(
            page, title="Confidence Interval Results",
            subtitle="Color-coded to match each distribution plot below",
        )
        res_card.grid(row=0, column=1, sticky="new", padx=(14, 24), pady=(16, 8))

        self.res_hdr_meta = tk.StringVar(value="Awaiting calculation")
        tk.Label(
            res_hdr_right, textvariable=self.res_hdr_meta,
            bg=THEME["bg_subtle"], fg=THEME["ink_sec"],
            font=(self.mono_font, 8), padx=8, pady=3,
            highlightbackground=THEME["border"], highlightthickness=1,
        ).pack(anchor="e")

        self.build_results_views(res_body)

        # ---------------- plot card (col 1, rows 1..2) ----------------
        plot_card, plot_body, plot_hdr_right = self.make_card(
            page, title="Sampling Distributions & Confidence Bounds",
            subtitle="Stained-glass fill marks the (1 \u2212 \u03b1) confidence interval",
        )
        plot_card.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=(14, 24), pady=(8, 18))

        legend_hint = tk.Frame(plot_hdr_right, bg=THEME["glass_inner"])
        legend_hint.pack(anchor="e")
        for color, text in (
            (THEME["limit_lo"], "\u2500\u2500 Lowest"),
            (THEME["limit_hi"], "\u2500\u2500 Highest"),
            (THEME["estimate"], "\u00b7\u00b7\u00b7 Estimate"),
        ):
            tk.Label(
                legend_hint, text=text, bg=THEME["glass_inner"], fg=color,
                font=(self.ui_font, 8, "bold"), padx=6,
            ).pack(side="left")

        self.fig = Figure(figsize=(9.0, 4.0), dpi=100, facecolor=THEME["glass_inner"])
        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_body)
        self.canvas.get_tk_widget().configure(bg=THEME["glass_inner"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=(4, 2))

    # ------------------------------------------------------------------
    def build_results_views(self, parent):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        # ---- empty state ----
        self.res_empty = tk.Frame(parent, bg=THEME["glass_inner"])
        self.res_empty.grid(row=0, column=0, sticky="nsew")
        center = tk.Frame(self.res_empty, bg=THEME["glass_inner"])
        center.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            center, text="Ready to Compute Confidence Intervals",
            bg=THEME["glass_inner"], fg=THEME["ink"],
            font=(self.ui_font, 12, "bold"),
        ).pack()
        tk.Label(
            center,
            text="Fill in sample size, \u03b1, mean, standard deviation, and successes on the left,\n"
                 "or click Example to preview a complete statistical calculation.",
            bg=THEME["glass_inner"], fg=THEME["ink_muted"],
            font=(self.ui_font, 9), justify="center",
        ).pack(pady=(6, 14))

        chips = tk.Frame(center, bg=THEME["glass_inner"])
        chips.pack()
        for key, label in (("p", "Proportion p"), ("mu", "Mean \u03bc"), ("var", "Variance \u03c3\u00b2 & \u03c3")):
            pal = SERIES[key]
            tk.Label(
                chips, text=label, bg=pal["tint"], fg=pal["ink"],
                font=(self.ui_font, 8, "bold"), padx=10, pady=4,
                highlightbackground=pal["border"], highlightthickness=1,
            ).pack(side="left", padx=5)

        # ---- populated results state ----
        self.res_data = tk.Frame(parent, bg=THEME["glass_inner"])
        self.res_data.grid(row=0, column=0, sticky="nsew", padx=4, pady=(6, 2))
        self.res_data.rowconfigure(1, weight=1)
        self.res_data.columnconfigure((0, 1, 2), weight=1, uniform="rcard")

        self.res_summary_var = tk.StringVar()
        self.res_meta_var = tk.StringVar()
        summary = tk.Frame(
            self.res_data, bg=THEME["glass_sub"],
            highlightbackground=THEME["border"], highlightthickness=1,
        )
        summary.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(
            summary, textvariable=self.res_summary_var,
            bg=THEME["accent"], fg="#FFFFFF",
            font=(self.ui_font, 8, "bold"), padx=10, pady=4,
        ).pack(side="left")
        tk.Label(
            summary, textvariable=self.res_meta_var,
            bg=THEME["glass_sub"], fg=THEME["ink_sec"],
            font=(self.mono_font, 9), padx=12, pady=4,
        ).pack(side="left")

        self.res_fields = {}

        def make_stat_card(col, key, title, pill_text, metric_specs, two_intervals=False):
            pal = SERIES[key]
            card = tk.Frame(
                self.res_data, bg=THEME["glass_sub"],
                highlightbackground=THEME["border"], highlightthickness=1,
            )
            card.grid(row=1, column=col, sticky="nsew",
                      padx=(0 if col == 0 else 5, 0 if col == 2 else 5))
            tk.Frame(card, bg=pal["accent"], height=3).pack(fill="x")
            tk.Frame(card, bg="#FFFFFF", height=1).pack(fill="x")

            head = tk.Frame(card, bg=THEME["glass_sub"])
            head.pack(fill="x", padx=10, pady=(7, 5))
            tk.Label(
                head, text=title, bg=THEME["glass_sub"], fg=THEME["ink"],
                font=(self.ui_font, 10, "bold"),
            ).pack(side="left")

            pill_var = tk.StringVar(value=pill_text)
            tk.Label(
                head, textvariable=pill_var, bg=pal["tint"], fg=pal["ink"],
                font=(self.ui_font, 8, "bold"), padx=7, pady=2,
                highlightbackground=pal["border"], highlightthickness=1,
            ).pack(side="right")

            ibox = tk.Frame(
                card, bg=pal["tint"],
                highlightbackground=pal["border"], highlightthickness=1,
                padx=8, pady=6,
            )
            ibox.pack(fill="x", padx=10, pady=(0, 7))
            iv1 = tk.StringVar()
            tk.Label(
                ibox, textvariable=iv1, bg=pal["tint"], fg=pal["ink"],
                font=(self.mono_font, 9, "bold"),
            ).pack(anchor="center")
            iv2 = None
            if two_intervals:
                iv2 = tk.StringVar()
                tk.Label(
                    ibox, textvariable=iv2, bg=pal["tint"], fg=pal["ink"],
                    font=(self.mono_font, 9, "bold"),
                ).pack(anchor="center", pady=(3, 0))

            grid = tk.Frame(card, bg=THEME["glass_sub"])
            grid.pack(fill="x", padx=10, pady=(0, 6))
            grid.columnconfigure(1, weight=1)

            metric_vars = []
            for r_idx, m_label in enumerate(metric_specs):
                lbl_var = tk.StringVar(value=m_label)
                val_var = tk.StringVar()
                tk.Label(
                    grid, textvariable=lbl_var, bg=THEME["glass_sub"],
                    fg=THEME["ink_muted"], font=(self.ui_font, 8), anchor="w",
                ).grid(row=r_idx, column=0, sticky="w", pady=2)
                tk.Label(
                    grid, textvariable=val_var, bg=THEME["glass_sub"],
                    fg=THEME["ink"], font=(self.mono_font, 9, "bold"), anchor="e",
                ).grid(row=r_idx, column=1, sticky="e", pady=2)
                metric_vars.append((lbl_var, val_var))

            self.res_fields[key] = {
                "card": card, "pill": pill_var,
                "iv1": iv1, "iv2": iv2, "metrics": metric_vars,
            }
            return card

        p_card = make_stat_card(
            0, "p", "Proportion  p", "Z-interval",
            ["Estimate (p\u0302)", "Critical (z)", "Std error (SE)"],
        )
        self.p_warn = tk.Frame(
            p_card, bg=THEME["warn_bg"],
            highlightbackground=THEME["warn_border"], highlightthickness=1,
            padx=8, pady=4,
        )
        tk.Label(
            self.p_warn,
            text="\u26a0 n\u00b7p\u0302 or n(1\u2212p\u0302) < 5: normal approx. is weak",
            bg=THEME["warn_bg"], fg=THEME["warn_fg"],
            font=(self.ui_font, 8, "bold"), wraplength=235, justify="left",
        ).pack(anchor="w")

        make_stat_card(
            1, "mu", "Mean  \u03bc", "t-interval",
            ["Sample mean (x\u0304)", "Critical value", "Std error (SE)"],
        )
        make_stat_card(
            2, "var", "Variance  \u03c3\u00b2 & \u03c3", "\u03c7\u00b2-interval",
            ["Sample var (s\u00b2)", "\u03c7\u00b2(\u03b1/2, df)", "\u03c7\u00b2(1\u2212\u03b1/2, df)"],
            two_intervals=True,
        )

        self.res_empty.tkraise()

    # ------------------------------------------------------------------
    def build_table_tab(self, page, areas, table, inf_row, fmt, title, note):
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        card, body, hdr_right = self.make_card(page, title=title, subtitle=note)
        card.grid(row=0, column=0, sticky="nsew", padx=24, pady=20)

        badge_var = tk.StringVar(value="Highlighted = active row(s)")
        tk.Label(
            hdr_right, textvariable=badge_var,
            bg=THEME["table_used_bg"], fg=THEME["table_used_fg"],
            font=(self.ui_font, 8, "bold"), padx=10, pady=4,
            highlightbackground=THEME["warn_border"], highlightthickness=1,
        ).pack(anchor="e")

        wrap = tk.Frame(body, bg=THEME["glass_inner"])
        wrap.pack(fill="both", expand=True, padx=4, pady=(8, 4))
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)

        cols = ["df"] + [str(a) for a in areas]
        tree = ttk.Treeview(
            wrap, columns=cols, show="headings", selectmode="none",
            style="Table.Treeview",
        )
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=88, minwidth=70, anchor="center")

        for idx, df in enumerate(sorted(table)):
            stripe = "even" if idx % 2 == 0 else "odd"
            tree.insert("", "end", iid=str(df),
                        values=[df] + [fmt(v) for v in table[df]], tags=(stripe,))
        if inf_row is not None:
            stripe = "even" if len(table) % 2 == 0 else "odd"
            tree.insert("", "end", iid="inf",
                        values=["inf (z)"] + [fmt(v) for v in inf_row], tags=(stripe,))

        tree.tag_configure("even", background=THEME["table_even"], foreground=THEME["ink"])
        tree.tag_configure("odd", background=THEME["table_odd"], foreground=THEME["ink"])
        tree.tag_configure("used", background=THEME["table_used_bg"],
                           foreground=THEME["table_used_fg"],
                           font=(self.mono_font, 9, "bold"))

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview, style="App.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview, style="App.Horizontal.TScrollbar")
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        return tree, badge_var

    # ------------------------------------------------------------------
    def update_alpha_badges(self, event=None):
        try:
            alpha = float(self.var_alpha.get())
        except ValueError:
            return
        pct = (1.0 - alpha) * 100
        self.header.set_badge(f"Confidence Level: {pct:.0f}%  (\u03b1 = {alpha:.2f})")
        self.var_ci_hint.set(f"{pct:.0f}% CI")

    def toggle_sigma(self):
        enabled = self.var_known.get()
        _, inner, ent = self.sigma_entry
        bg = THEME["bg_input"] if enabled else THEME["bg_input_dis"]
        ent.configure(state="normal" if enabled else "disabled", bg=bg)
        inner.configure(bg=bg)

    def show_placeholder(self):
        self.fig.clear()
        self.fig.patch.set_facecolor(THEME["glass_inner"])
        ax = self.fig.add_axes([0.08, 0.14, 0.84, 0.72])
        ax.set_facecolor(THEME["glass_inner"])
        ax.axis("off")
        ax.add_patch(FancyBboxPatch(
            (0.05, 0.10), 0.90, 0.80,
            boxstyle="round,pad=0.02,rounding_size=0.04",
            facecolor=THEME["glass_sub"], edgecolor=THEME["border_strong"],
            linestyle="--", linewidth=1.2, transform=ax.transAxes,
        ))
        ax.text(0.5, 0.57, "No Distributions Plotted Yet",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=12.5, fontweight="bold", color=THEME["ink_sec"])
        ax.text(0.5, 0.40,
                "Enter sample parameters and click Calculate Intervals (or Example) to plot p, \u03bc, and \u03c3\u00b2",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=9.5, color=THEME["ink_muted"])
        self.canvas.draw()

    def clear_table_marks(self):
        for tree in (self.t_tree, self.chi_tree):
            for idx, iid in enumerate(tree.get_children()):
                tree.item(iid, tags=("even" if idx % 2 == 0 else "odd",))
        self.t_badge_var.set("Highlighted = active row(s)")
        self.chi_badge_var.set("Highlighted = active row(s)")

    def mark_rows(self, tree, badge_var, rows):
        for idx, iid in enumerate(tree.get_children()):
            tree.item(iid, tags=("even" if idx % 2 == 0 else "odd",))
        for iid in rows:
            tree.item(iid, tags=("used",))
        tree.see(rows[0])
        if len(rows) == 1:
            lbl = "inf (z)" if rows[0] == "inf" else f"df = {rows[0]}"
            badge_var.set(f"Active row: {lbl}")
        else:
            r_disp = ["inf (z)" if r == "inf" else r for r in rows]
            badge_var.set(f"Interpolated rows: df = {r_disp[0]} \u2194 {r_disp[1]}")

    # ------------------------------------------------------------------
    def on_example(self):
        self.on_clear()
        self.var_n.set("30")
        self.var_alpha.set("0.05")
        self.var_xbar.set("50")
        self.var_s.set("5")
        self.var_x.set("18")
        self.update_alpha_badges()
        self.on_calculate()

    def on_clear(self):
        for v in (self.var_n, self.var_xbar, self.var_s, self.var_x, self.var_sigma):
            v.set("")
        self.var_alpha.set("0.05")
        self.var_known.set(False)
        self.toggle_sigma()
        self.update_alpha_badges()
        self.last = None
        self.res_hdr_meta.set("Awaiting calculation")
        self.p_warn.pack_forget()
        self.res_empty.tkraise()
        self.root.update_idletasks()
        self.pages["calc"].schedule_render(delay=10)
        self.show_placeholder()
        self.clear_table_marks()
        self.var_status.set("Cleared \u2014 Enter sample inputs or click Example")

    def on_save(self):
        if self.last is None:
            messagebox.showinfo("Save plot", "Calculate first, then save the plot.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG image", "*.png")],
                                            initialfile="confidence_intervals.png")
        if path:
            self.fig.savefig(path, dpi=150, facecolor="#FFFFFF")
            self.var_status.set(f"Saved plot to {path}")

    def on_calculate(self, event=None):
        try:
            n = parse_num(self.var_n.get(), "n", as_int=True, lo=2)
            alpha = float(self.var_alpha.get())
            xbar = parse_num(self.var_xbar.get(), "Sample mean")
            s = parse_num(self.var_s.get(), "Sample std s", lo=0)
            x = parse_num(self.var_x.get(), "Successes x", as_int=True, lo=0, hi=n)
            sigma = None
            if self.var_known.get():
                sigma = parse_num(self.var_sigma.get(), "sigma", lo=0)
                if sigma == 0:
                    raise ValueError("sigma must be greater than 0")
        except ValueError as e:
            self.var_status.set(f"Input error: {e}")
            messagebox.showerror("Invalid input", str(e))
            return

        r = compute(n, alpha, xbar, s, x, sigma)
        self.last = r
        self.update_alpha_badges()
        self.show_results(r)
        self.root.update_idletasks()
        self.pages["calc"].schedule_render(delay=10)
        draw_plots(self.fig, r)
        self.canvas.draw()

        df = r["df"]
        if r["uses_t"]:
            rows_t = rows_to_highlight(T_TABLE.keys(), df) if df <= 120 else ["120", "inf"]
        else:
            rows_t = ["inf"]
        self.mark_rows(self.t_tree, self.t_badge_var, rows_t)
        self.mark_rows(self.chi_tree, self.chi_badge_var, rows_to_highlight(CHI_TABLE.keys(), df))
        self.var_status.set(
            f"Calculated {(1 - alpha) * 100:.0f}% confidence intervals  (n = {n}, df = {df}, \u03b1 = {alpha})"
        )

    def show_results(self, r):
        a, df = r["area"], r["df"]
        pct = (1 - r["alpha"]) * 100
        fc = lambda v: f"{v:.4f}" if v >= 1 else f"{v:.6f}"

        self.res_summary_var.set(f"{pct:.0f}% CONFIDENCE INTERVALS")
        self.res_meta_var.set(
            f"n = {r['n']}   \u2022   \u03b1 = {r['alpha']}   \u2022   \u03b1/2 = {a}   \u2022   df = {df}"
        )
        self.res_hdr_meta.set(f"n = {r['n']}  |  df = {df}  |  {pct:.0f}% CI")

        # ---- Proportion p ----
        fp = self.res_fields["p"]
        fp["iv1"].set(f"{r['p_lo']:.4f} < p < {r['p_hi']:.4f}")
        fp["metrics"][0][1].set(f"{r['p_hat']:.4f}")
        fp["metrics"][1][1].set(f"{r['z']:.3f}")
        fp["metrics"][2][1].set(f"{r['se_p']:.4f}")
        if r["n"] * r["p_hat"] < 5 or r["n"] * (1 - r["p_hat"]) < 5:
            self.p_warn.pack(fill="x", padx=10, pady=(2, 8))
        else:
            self.p_warn.pack_forget()

        # ---- Mean mu ----
        fm = self.res_fields["mu"]
        fm["pill"].set("t-interval" if r["uses_t"] else "z (\u03c3 known)")
        fm["iv1"].set(f"{r['mu_lo']:.4f} < \u03bc < {r['mu_hi']:.4f}")
        fm["metrics"][0][1].set(f"{r['xbar']:g}")
        if r["uses_t"]:
            fm["metrics"][1][0].set(f"t({a}, {df})")
            fm["metrics"][1][1].set(f"{r['crit']:.4f}")
        else:
            fm["metrics"][1][0].set("Critical (z)")
            fm["metrics"][1][1].set(f"{r['crit']:.3f}")
        fm["metrics"][2][1].set(f"{r['se_mu']:.4f}")

        # ---- Variance sigma^2 & sigma ----
        fv = self.res_fields["var"]
        fv["iv1"].set(f"{r['var_lo']:.4f} < \u03c3\u00b2 < {r['var_hi']:.4f}")
        fv["iv2"].set(f"{math.sqrt(r['var_lo']):.4f} < \u03c3  < {math.sqrt(r['var_hi']):.4f}")
        fv["metrics"][0][1].set(f"{r['s2']:.4f}")
        fv["metrics"][1][0].set(f"\u03c7\u00b2({a}, {df})")
        fv["metrics"][1][1].set(fc(r["chi_right"]))
        fv["metrics"][2][0].set(f"\u03c7\u00b2({round(1 - a, 4)}, {df})")
        fv["metrics"][2][1].set(fc(r["chi_left"]))

        self.res_data.tkraise()


    # ==================================================================
    #  HYPOTHESIS TESTING TAB  (Lectures 6 & 7)
    # ==================================================================
    def hyp_kind(self):
        v = self.hv_test.get()
        return next((k for k, t in HYP_TESTS.items() if t == v), "mean")

    def hyp_tail(self):
        v = self.hv_tail.get()
        return next((k for k, t in HYP_TAILS.items() if t == v), "two")

    def on_return(self, event=None):
        if self.nav.active == "hyp":
            self.on_hyp_calculate()
        else:
            self.on_calculate()

    def build_hyp_tab(self, page):
        self.hv_test = tk.StringVar(value=HYP_TESTS["mean"])
        self.hv_tail = tk.StringVar(value=HYP_TAILS["two"])
        self.hv_alpha = tk.StringVar(value="0.05")
        self.hv_h0 = tk.StringVar()
        self.hv_n = tk.StringVar()
        self.hv_f1 = tk.StringVar()
        self.hv_f2 = tk.StringVar()
        self.hv_f3 = tk.StringVar()
        self.hlast = None

        page.columnconfigure(0, weight=0, minsize=318)
        page.columnconfigure(1, weight=1)
        page.rowconfigure(0, weight=0)
        page.rowconfigure(1, weight=0)
        page.rowconfigure(2, weight=1)

        # ---------------- input card (col 0, rows 0..1) ----------------
        inp_card, inp_body, _ = self.make_card(
            page, title="Test Parameters",
            subtitle="Traditional (critical-value) method",
        )
        inp_card.grid(row=0, column=0, rowspan=2, sticky="new", padx=(24, 14), pady=(16, 8))

        form = tk.Frame(inp_body, bg=THEME["glass_inner"])
        form.pack(fill="both", expand=True, padx=6, pady=(8, 4))
        form.columnconfigure(1, weight=1)

        self.h_rows = {}

        def add_row(r, key, label, widget):
            lbl = tk.Label(
                form, text=label, bg=THEME["glass_inner"], fg=THEME["ink_sec"],
                font=(self.ui_font, 9, "bold"), anchor="w",
            )
            lbl.grid(row=r, column=0, sticky="w", pady=4, padx=(0, 12))
            widget.grid(row=r, column=1, sticky="ew", pady=4)
            self.h_rows[key] = (lbl, widget)

        cb_test = ttk.Combobox(
            form, textvariable=self.hv_test, width=14, values=list(HYP_TESTS.values()),
            state="readonly", style="App.TCombobox",
        )
        cb_test.bind("<<ComboboxSelected>>", self.on_hyp_test_changed)
        add_row(0, "test", "Parameter", cb_test)

        cb_tail = ttk.Combobox(
            form, textvariable=self.hv_tail, width=14, values=list(HYP_TAILS.values()),
            state="readonly", style="App.TCombobox",
        )
        cb_tail.bind("<<ComboboxSelected>>", self.on_hyp_tail_changed)
        add_row(1, "tail", "Alternative (H\u2081)", cb_tail)

        cb_alpha = ttk.Combobox(
            form, textvariable=self.hv_alpha, width=14, values=HYP_ALPHAS,
            state="readonly", style="App.TCombobox",
        )
        add_row(2, "alpha", "Significance (\u03b1)", cb_alpha)

        ent_h0, _, _ = self.make_entry(form, self.hv_h0)
        add_row(3, "h0", "Hypothesized (\u03bc\u2080)", ent_h0)
        ent_n, _, _ = self.make_entry(form, self.hv_n)
        add_row(4, "n", "Sample size (n)", ent_n)
        ent_f1, _, _ = self.make_entry(form, self.hv_f1)
        add_row(5, "f1", "Sample mean (x\u0304)", ent_f1)
        ent_f2, _, _ = self.make_entry(form, self.hv_f2)
        add_row(6, "f2", "Population \u03c3", ent_f2)
        ent_f3, _, _ = self.make_entry(form, self.hv_f3)
        add_row(7, "f3", "Sample std (s)", ent_f3)

        btns = tk.Frame(form, bg=THEME["glass_inner"])
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        btns.columnconfigure((0, 1, 2), weight=1, uniform="hact")

        GlassButton(
            btns, "Run Hypothesis Test", self.on_hyp_calculate, self.ui_font,
            top_hex="#5A606D", bot_hex="#363A43", border_hex="#2E323A",
            hover_top="#676E7D", hover_bot="#414651",
            fg="#FFFFFF", height=36, bold=True, shine=0.28,
        ).grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 7))

        GlassButton(
            btns, "Example", self.on_hyp_example, self.ui_font,
            top_hex="#FAFAFC", bot_hex="#E5E8EE", border_hex="#C6CCD6",
            hover_top="#FFFFFF", hover_bot="#ECEFF4",
            fg="#27272A", height=31, bold=True, shine=0.45,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 4))

        GlassButton(
            btns, "Clear", self.on_hyp_clear, self.ui_font,
            top_hex="#FAFAFC", bot_hex="#E7EAEF", border_hex="#C8CED8",
            hover_top="#FFF5F5", hover_bot="#FEE2E2",
            fg="#52525B", hover_fg="#B91C1C", height=31, bold=False, shine=0.45,
        ).grid(row=1, column=1, sticky="ew", padx=3)

        GlassButton(
            btns, "Save Plot", self.on_hyp_save, self.ui_font,
            top_hex="#F4FBF8", bot_hex="#DFF3EA", border_hex="#A7DFC8",
            hover_top="#FFFFFF", hover_bot="#D1FAE5",
            fg="#065F46", height=31, bold=True, shine=0.42,
        ).grid(row=1, column=2, sticky="ew", padx=(4, 0))

        # ---------------- formulas card (col 0, row 2) ----------------
        ref_card, ref_body, _ = self.make_card(
            page, title="Formulas & Reference",
            subtitle="Critical value and test value of the selected test",
        )
        ref_card.grid(row=2, column=0, sticky="nsew", padx=(24, 14), pady=(8, 18))
        ref_inner = tk.Frame(ref_body, bg=THEME["glass_inner"])
        ref_inner.pack(fill="both", expand=True, padx=6, pady=(6, 2))

        self.h_formula_boxes = []
        for _ in range(2):
            box = tk.Frame(
                ref_inner, bg=THEME["bg_subtle"],
                highlightbackground=THEME["border"], highlightthickness=1,
                padx=9, pady=4,
            )
            box.pack(fill="x", pady=(0, 5))
            ttl = tk.Label(box, text="", bg=THEME["bg_subtle"], fg=THEME["ink"],
                           font=(self.ui_font, 8, "bold"), anchor="w")
            ttl.pack(anchor="w")
            expr = tk.Label(box, text="", bg=THEME["bg_subtle"], fg=THEME["ink_sec"],
                            font=(self.mono_font, 8), anchor="w", justify="left", wraplength=270)
            expr.pack(anchor="w", pady=(1, 0))
            self.h_formula_boxes.append((box, ttl, expr))

        # ---------------- results card (col 1, row 0) ----------------
        res_card, res_body, res_hdr_right = self.make_card(
            page, title="Hypothesis Test Results",
            subtitle="Steps of the traditional method, as in the lectures",
        )
        res_card.grid(row=0, column=1, sticky="new", padx=(14, 24), pady=(16, 8))

        self.hres_hdr_meta = tk.StringVar(value="Awaiting test")
        tk.Label(
            res_hdr_right, textvariable=self.hres_hdr_meta,
            bg=THEME["bg_subtle"], fg=THEME["ink_sec"],
            font=(self.mono_font, 8), padx=8, pady=3,
            highlightbackground=THEME["border"], highlightthickness=1,
        ).pack(anchor="e")
        self.build_hyp_results(res_body)

        # ---------------- plot card (col 1, rows 1..2) ----------------
        plot_card, plot_body, plot_hdr_right = self.make_card(
            page, title="Distribution, Rejection Region & Test Value",
            subtitle="Red area = rejection region \u2022 dotted line = computed test value",
        )
        plot_card.grid(row=1, column=1, rowspan=2, sticky="nsew", padx=(14, 24), pady=(8, 18))

        legend_hint = tk.Frame(plot_hdr_right, bg=THEME["glass_inner"])
        legend_hint.pack(anchor="e")
        for color, text in (
            (THEME["limit_lo"], "\u2500\u2500 Critical value"),
            (THEME["estimate"], "\u00b7\u00b7\u00b7 Test value"),
        ):
            tk.Label(
                legend_hint, text=text, bg=THEME["glass_inner"], fg=color,
                font=(self.ui_font, 8, "bold"), padx=6,
            ).pack(side="left")

        self.hfig = Figure(figsize=(9.0, 3.6), dpi=100, facecolor=THEME["glass_inner"])
        self.hcanvas = FigureCanvasTkAgg(self.hfig, master=plot_body)
        self.hcanvas.get_tk_widget().configure(bg=THEME["glass_inner"], highlightthickness=0)
        self.hcanvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=(4, 2))

        self.hyp_refresh_fields()
        self.hyp_update_formulas()

    # ------------------------------------------------------------------
    def build_hyp_results(self, parent):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        # ---- empty state ----
        self.hres_empty = tk.Frame(parent, bg=THEME["glass_inner"])
        self.hres_empty.grid(row=0, column=0, sticky="nsew")
        center = tk.Frame(self.hres_empty, bg=THEME["glass_inner"])
        center.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(
            center, text="Ready to Test a Hypothesis",
            bg=THEME["glass_inner"], fg=THEME["ink"], font=(self.ui_font, 12, "bold"),
        ).pack()
        tk.Label(
            center,
            text="Choose the parameter and H\u2081, enter the sample data on the left,\n"
                 "or click Example to load a problem from the lectures.",
            bg=THEME["glass_inner"], fg=THEME["ink_muted"],
            font=(self.ui_font, 9), justify="center",
        ).pack(pady=(6, 14))
        chips = tk.Frame(center, bg=THEME["glass_inner"])
        chips.pack()
        for key, label in (("mu", "Mean \u03bc  (Z / T)"), ("p", "Proportion p  (Z)"),
                           ("var", "Variance \u03c3\u00b2  (\u03c7\u00b2)")):
            pal = SERIES[key]
            tk.Label(
                chips, text=label, bg=pal["tint"], fg=pal["ink"],
                font=(self.ui_font, 8, "bold"), padx=10, pady=4,
                highlightbackground=pal["border"], highlightthickness=1,
            ).pack(side="left", padx=5)

        # ---- populated state ----
        self.hres_data = tk.Frame(parent, bg=THEME["glass_inner"])
        self.hres_data.grid(row=0, column=0, sticky="nsew", padx=4, pady=(6, 2))
        self.hres_data.rowconfigure(2, weight=1)
        self.hres_data.columnconfigure((0, 1, 2), weight=1, uniform="htile")

        self.hres_summary_var = tk.StringVar()
        self.hres_meta_var = tk.StringVar()
        summary = tk.Frame(
            self.hres_data, bg=THEME["glass_sub"],
            highlightbackground=THEME["border"], highlightthickness=1,
        )
        summary.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(
            summary, textvariable=self.hres_summary_var,
            bg=THEME["accent"], fg="#FFFFFF",
            font=(self.ui_font, 8, "bold"), padx=10, pady=4,
        ).pack(side="left")
        tk.Label(
            summary, textvariable=self.hres_meta_var,
            bg=THEME["glass_sub"], fg=THEME["ink_sec"],
            font=(self.mono_font, 9), padx=12, pady=4,
        ).pack(side="left")

        self.h_tiles = {}

        def make_tile(col, key):
            tile = tk.Frame(
                self.hres_data, bg=THEME["glass_sub"],
                highlightbackground=THEME["border"], highlightthickness=1,
            )
            tile.grid(row=1, column=col, sticky="nsew",
                      padx=(0 if col == 0 else 5, 0 if col == 2 else 5), pady=(0, 8))
            title_v, value_v, sub_v = tk.StringVar(), tk.StringVar(), tk.StringVar()
            tk.Label(tile, textvariable=title_v, bg=THEME["glass_sub"], fg=THEME["ink_muted"],
                     font=(self.ui_font, 8, "bold")).pack(pady=(6, 0))
            val = tk.Label(tile, textvariable=value_v, bg=THEME["glass_sub"], fg=THEME["ink"],
                           font=(self.mono_font, 13, "bold"))
            val.pack(pady=(2, 0))
            sub = tk.Label(tile, textvariable=sub_v, bg=THEME["glass_sub"], fg=THEME["ink_muted"],
                           font=(self.ui_font, 8))
            sub.pack(pady=(0, 6))
            self.h_tiles[key] = dict(frame=tile, title=title_v, value=value_v, sub=sub_v,
                                     val_lbl=val, sub_lbl=sub)

        make_tile(0, "cv")
        make_tile(1, "tv")
        make_tile(2, "dec")

        self.h_steps = tk.Text(
            self.hres_data, height=10, wrap="word", bd=0, relief="flat",
            bg=THEME["glass_sub"], fg=THEME["ink"], font=(self.mono_font, 9),
            padx=10, pady=6, state="disabled", cursor="arrow",
            highlightbackground=THEME["border"], highlightthickness=1,
        )
        self.h_steps.grid(row=2, column=0, columnspan=3, sticky="nsew")
        self.h_steps.tag_configure("h", font=(self.mono_font, 9, "bold"),
                                   foreground=THEME["accent"], spacing1=3)
        self.h_steps.tag_configure("ok", font=(self.mono_font, 9, "bold"), foreground="#047857")
        self.h_steps.tag_configure("bad", font=(self.mono_font, 9, "bold"), foreground="#BE123C")

        self.hres_empty.tkraise()

    # ------------------------------------------------------------------
    def hyp_refresh_fields(self):
        """Change the labels / visible rows of the input form for the selected parameter."""
        kind = self.hyp_kind()
        cfg = {
            "mean": ("Hypothesized (\u03bc\u2080)", "Sample mean (x\u0304)",
                     "Population \u03c3 (if known)", "Sample std (s)"),
            "prop": ("Hypothesized (p\u2080)", "Successes (x)",
                     "or Sample prop. (p\u0302)", None),
            "var":  ("Hypothesized (\u03c3\u2080\u00b2)", "Sample variance (s\u00b2)",
                     "or Sample std (s)", None),
        }[kind]
        for key, text in zip(("h0", "f1", "f2", "f3"), cfg):
            lbl, widget = self.h_rows[key]
            if text is None:
                lbl.grid_remove()
                widget.grid_remove()
            else:
                lbl.configure(text=text)
                lbl.grid()
                widget.grid()

    def hyp_update_formulas(self):
        kind, tail = self.hyp_kind(), self.hyp_tail()
        pal = SERIES[HYP_SERIES[kind]]
        cv_text, tv_text = hyp_formula_texts(kind, tail)
        items = [("Critical value (C.V.)  &  decision rule", cv_text),
                 ("Test value", tv_text)]
        for (box, ttl, expr), (title, text) in zip(self.h_formula_boxes, items):
            box.configure(bg=pal["tint"], highlightbackground=pal["border"])
            ttl.configure(text=title, bg=pal["tint"], fg=pal["ink"])
            expr.configure(text=text, bg=pal["tint"])

    def on_hyp_test_changed(self, event=None):
        self.on_hyp_clear()

    def on_hyp_tail_changed(self, event=None):
        self.hyp_update_formulas()

    def show_hyp_placeholder(self):
        self.hfig.clear()
        self.hfig.patch.set_facecolor(THEME["glass_inner"])
        ax = self.hfig.add_axes([0.08, 0.14, 0.84, 0.72])
        ax.set_facecolor(THEME["glass_inner"])
        ax.axis("off")
        ax.add_patch(FancyBboxPatch(
            (0.05, 0.10), 0.90, 0.80,
            boxstyle="round,pad=0.02,rounding_size=0.04",
            facecolor=THEME["glass_sub"], edgecolor=THEME["border_strong"],
            linestyle="--", linewidth=1.2, transform=ax.transAxes,
        ))
        ax.text(0.5, 0.57, "No Test Plotted Yet",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=12.5, fontweight="bold", color=THEME["ink_sec"])
        ax.text(0.5, 0.40,
                "Enter the sample data and click Run Hypothesis Test (or Example) "
                "to draw the rejection region",
                ha="center", va="center", transform=ax.transAxes,
                fontsize=9.5, color=THEME["ink_muted"])
        self.hcanvas.draw()

    # ------------------------------------------------------------------
    def on_hyp_example(self):
        self.on_hyp_clear()
        kind = self.hyp_kind()
        if kind == "mean":      # Lecture 7: wind speed (sigma known, two-tailed)
            vals = dict(h0="8", n="32", f1="8.2", f2="0.6", f3="", tail="two", alpha="0.05")
        elif kind == "prop":    # Lecture 7: proportion of females at a clinic
            vals = dict(h0="0.7", n="45", f1="24", f2="", f3="", tail="two", alpha="0.05")
        else:                   # Lecture 7: variance of the class scores (left-tailed)
            vals = dict(h0="225", n="23", f1="198", f2="", f3="", tail="left", alpha="0.05")
        self.hv_h0.set(vals["h0"])
        self.hv_n.set(vals["n"])
        self.hv_f1.set(vals["f1"])
        self.hv_f2.set(vals["f2"])
        self.hv_f3.set(vals["f3"])
        self.hv_alpha.set(vals["alpha"])
        self.hv_tail.set(HYP_TAILS[vals["tail"]])
        self.hyp_update_formulas()
        self.on_hyp_calculate()

    def on_hyp_clear(self):
        for v in (self.hv_h0, self.hv_n, self.hv_f1, self.hv_f2, self.hv_f3):
            v.set("")
        self.hv_alpha.set("0.05")
        self.hv_tail.set(HYP_TAILS["two"])
        self.hyp_refresh_fields()
        self.hyp_update_formulas()
        self.hlast = None
        self.hres_hdr_meta.set("Awaiting test")
        self.hres_empty.tkraise()
        self.root.update_idletasks()
        self.pages["hyp"].schedule_render(delay=10)
        self.show_hyp_placeholder()
        self.clear_table_marks()
        self.var_status.set("Cleared \u2014 Enter the sample data or click Example")

    def on_hyp_save(self):
        if self.hlast is None:
            messagebox.showinfo("Save plot", "Run the test first, then save the plot.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG image", "*.png")],
                                            initialfile="hypothesis_test.png")
        if path:
            self.hfig.savefig(path, dpi=150, facecolor="#FFFFFF")
            self.var_status.set(f"Saved plot to {path}")

    def on_hyp_calculate(self, event=None):
        kind, tail = self.hyp_kind(), self.hyp_tail()
        kw = {}
        try:
            alpha = float(self.hv_alpha.get())
            n = parse_num(self.hv_n.get(), "n", as_int=True, lo=2)
            if kind == "mean":
                h0 = parse_num(self.hv_h0.get(), "\u03bc\u2080")
                kw["xbar"] = parse_num(self.hv_f1.get(), "Sample mean")
                if self.hv_f2.get().strip() != "":
                    kw["spread"] = parse_num(self.hv_f2.get(), "Population \u03c3", lo=0)
                    kw["sigma_known"] = True
                else:
                    kw["spread"] = parse_num(self.hv_f3.get(), "Sample std s", lo=0)
                if kw["spread"] == 0:
                    raise ValueError("The standard deviation must be greater than 0")
            elif kind == "prop":
                h0 = parse_num(self.hv_h0.get(), "p\u2080", lo=0, hi=1)
                if not 0 < h0 < 1:
                    raise ValueError("p\u2080 must be strictly between 0 and 1")
                if self.hv_f1.get().strip() != "":
                    x = parse_num(self.hv_f1.get(), "Successes x", as_int=True, lo=0, hi=n)
                    kw["p_hat"] = x / n
                elif self.hv_f2.get().strip() != "":
                    ph = parse_num(self.hv_f2.get(), "Sample proportion", lo=0)
                    if ph > 1:                      # 37  ->  0.37  (percentage)
                        ph /= 100.0
                    if ph > 1:
                        raise ValueError("Sample proportion must be at most 1 (or 100%)")
                    kw["p_hat"] = ph
                else:
                    raise ValueError("Enter the successes (x) or the sample proportion (p\u0302)")
            else:
                h0 = parse_num(self.hv_h0.get(), "\u03c3\u2080\u00b2", lo=0)
                if h0 == 0:
                    raise ValueError("\u03c3\u2080\u00b2 must be greater than 0")
                if self.hv_f1.get().strip() != "":
                    kw["s2"] = parse_num(self.hv_f1.get(), "Sample variance s\u00b2", lo=0)
                elif self.hv_f2.get().strip() != "":
                    sd = parse_num(self.hv_f2.get(), "Sample std s", lo=0)
                    kw["s2"] = sd * sd
                else:
                    raise ValueError("Enter the sample variance (s\u00b2) or the sample std (s)")

            try:
                r = hyp_test(kind, tail, alpha, n, h0, **kw)
            except ValueError:
                area = round(alpha / 2, 4) if tail == "two" else round(alpha, 4)
                raise ValueError(
                    f"\u03b1 = {alpha:g} with a {HYP_TAIL_NAME[tail]} test needs the table "
                    f"area {area:g}, which is not in the built-in table. Choose another \u03b1."
                )
        except ValueError as e:
            self.var_status.set(f"Input error: {e}")
            messagebox.showerror("Invalid input", str(e))
            return

        self.hlast = r
        self.show_hyp_results(r)
        self.root.update_idletasks()
        self.pages["hyp"].schedule_render(delay=10)
        draw_hyp_plot(self.hfig, r)
        self.hcanvas.draw()

        # highlight the table row(s) that were used
        self.clear_table_marks()
        df = r["df"]
        if r["dist"] == "t":
            rows = rows_to_highlight(T_TABLE.keys(), df) if df <= 120 else ["120", "inf"]
            self.mark_rows(self.t_tree, self.t_badge_var, rows)
        elif r["dist"] == "z":
            self.mark_rows(self.t_tree, self.t_badge_var, ["inf"])
        else:
            self.mark_rows(self.chi_tree, self.chi_badge_var, rows_to_highlight(CHI_TABLE.keys(), df))

        self.var_status.set(
            f"{HYP_TEST_NAME[r['dist']]} on {HYP_TESTS[kind]}: "
            f"{'reject H0 (significant)' if r['reject'] else 'do not reject H0 (not significant)'}"
            f"  (n = {n}, \u03b1 = {alpha:g}, {HYP_TAIL_NAME[tail]})"
        )

    def show_hyp_results(self, r):
        kind, tail, dist = r["kind"], r["tail"], r["dist"]
        sn, tn = HYP_STAT_NAME[dist], HYP_TEST_NAME[dist]
        meta = f"{tn}  \u2022  n = {r['n']}  \u2022  \u03b1 = {r['alpha']:g}"
        if dist != "z":
            meta += f"  \u2022  df = {r['df']}"
        self.hres_summary_var.set("HYPOTHESIS TEST")
        self.hres_meta_var.set(meta)
        self.hres_hdr_meta.set(f"{HYP_TESTS[kind]}  |  {HYP_TAIL_NAME[tail]}")

        lo, hi = r["lo"], r["hi"]
        if lo is not None and hi is not None:
            cv_txt = f"\u00b1{hi:.3f}" if dist != "chi" else f"{lo:.3f} & {hi:.3f}"
        elif hi is not None:
            cv_txt = f"{hi:.3f}"
        else:
            cv_txt = f"{lo:.3f}"
        t = self.h_tiles
        t["cv"]["title"].set("Critical value (C.V.)")
        t["cv"]["value"].set(cv_txt)
        t["cv"]["sub"].set(f"{HYP_SYM[kind]} {HYP_OP[tail]} {HYP_SYM0[kind]}  \u2022  {HYP_TAIL_NAME[tail]}")
        t["tv"]["title"].set(f"Test value ({sn})")
        t["tv"]["value"].set(f"{r['stat']:.3f}")
        t["tv"]["sub"].set(tn)

        if r["reject"]:
            bg, fg = "#FFE4E6", "#BE123C"
            t["dec"]["value"].set("Reject H\u2080")
            t["dec"]["sub"].set("test is significant")
        else:
            bg, fg = "#D1FAE5", "#047857"
            t["dec"]["value"].set("Do not reject H\u2080")
            t["dec"]["sub"].set("test is not significant")
        t["dec"]["title"].set("Decision")
        t["dec"]["frame"].configure(bg=bg)
        for w in t["dec"]["frame"].winfo_children():
            w.configure(bg=bg)
        t["dec"]["val_lbl"].configure(fg=fg, font=(self.mono_font, 11, "bold"))
        t["dec"]["sub_lbl"].configure(fg=fg)

        st = self.h_steps
        st.configure(state="normal")
        st.delete("1.0", "end")
        for tag, text in hyp_steps(r):
            st.insert("end", text + "\n", (tag,) if tag else ())
        st.configure(state="disabled")

        self.hres_data.tkraise()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(0x00251F1C)), 4)
    except Exception:
        pass
    CIApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
