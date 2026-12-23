#!/usr/bin/env python3
"""
Generate Material 3 GitHub Stats, Activity Graph & Top Languages SVG Components
100% native in-repo script using Python standard library.
Calculates & renders:
  1. components/stats/stats.svg (Streak & Contributions with Milestone Tiers)
  2. components/activity-graph/activity-graph.svg (Animated 31-day Coordinate Grid Activity Graph)
  3. components/languages/languages.svg (Animated Top Languages & Repo Metrics)
"""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, date, timedelta
from xml.sax.saxutils import escape

USERNAME = os.getenv("GITHUB_USER", "carlylekatto")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATS_SVG_PATH = os.path.join(REPO_DIR, "components", "stats", "stats.svg")
GRAPH_SVG_PATH = os.path.join(REPO_DIR, "components", "activity-graph", "activity-graph.svg")
LANGS_SVG_PATH = os.path.join(REPO_DIR, "components", "languages", "languages.svg")

# Curated Material 3-harmonized language color palette (Light, Dark)
LANG_COLORS = {
    "TypeScript": ("#2B6CB0", "#60A5FA"),
    "JavaScript": ("#C79100", "#FACC15"),
    "CSS":        ("#6750A4", "#C084FC"),
    "HTML":       ("#D84315", "#FB923C"),
    "Python":     ("#2E7D32", "#4ADE80"),
    "Java":       ("#B45309", "#F59E0B"),
    "AutoHotkey": ("#00796B", "#2DD4BF"),
    "Astro":      ("#C2185B", "#FF5C8D"),
    "Shell":      ("#455A64", "#94A3B8"),
    "Rust":       ("#A84300", "#FDBA74"),
    "Go":         ("#00838F", "#22D3EE"),
    "C++":        ("#AD1457", "#F472B6"),
    "C":          ("#546E7A", "#94A3B8"),
    "C#":         ("#1B5E20", "#86EFAC"),
    "Vue":        ("#2E7D32", "#34D399"),
    "Svelte":     ("#E64A19", "#FF7043"),
    "MDX":        ("#7E57C2", "#A78BFA"),
    "SCSS":       ("#AD1457", "#F472B6"),
    "Dockerfile": ("#0277BD", "#38BDF8"),
}

FALLBACK_COLORS = [
    ("#6750A4", "#D0BCFF"),
    ("#00639A", "#80D4FF"),
    ("#9A255B", "#FF7FA6"),
    ("#006A60", "#4DB6AC"),
    ("#7D5260", "#EFB8C8"),
    ("#5C5F66", "#A1A1AA"),
]


def github_api_get(url):
    """GET JSON from GitHub REST API, using GITHUB_TOKEN when available."""
    headers = {
        "User-Agent": "carlylekatto-profile-generator",
        "Accept": "application/vnd.github+json",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_contributions_for_year(username, year):
    """Fetch calendar HTML for a specific year and return {date_str: count}."""
    if year == date.today().year:
        url = f"https://github.com/users/{username}/contributions"
    else:
        url = f"https://github.com/users/{username}/contributions?from={year}-12-01&to={year}-12-31"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    day_counts = {}
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8")

        # High precision parser matching each cell component ID with its tooltip
        for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"', html):
            date_str, comp_id = m.groups()
            tt_match = re.search(r'<tool-tip[^>]*for="' + re.escape(comp_id) + r'"[^>]*>(\d+|No)\s+contribution', html)
            if tt_match:
                count = 0 if tt_match.group(1) == "No" else int(tt_match.group(1))
                day_counts[date_str] = count
    except Exception as e:
        print(f"Warning: Failed to fetch data for year {year}: {e}", file=sys.stderr)
    return day_counts


def fetch_language_metrics(username):
    """Fetch public non-fork repo language bytes and summary metrics."""
    try:
        repos = []
        page = 1
        while page <= 5:
            batch = github_api_get(
                f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&page={page}"
            )
            if not isinstance(batch, list) or not batch:
                break
            repos.extend(batch)
            if len(batch) < 100:
                break
            page += 1

        own_repos = [r for r in repos if not r.get("fork")]
        total_repos = len(own_repos)
        total_stars = sum(int(r.get("stargazers_count", 0)) for r in own_repos)

        lang_bytes = {}
        for r in own_repos:
            lang_url = r.get("languages_url")
            if not lang_url:
                continue
            try:
                data = github_api_get(lang_url)
                if isinstance(data, dict):
                    for lang, b in data.items():
                        lang_bytes[lang] = lang_bytes.get(lang, 0) + int(b)
            except Exception as e:
                print(f"Warning: Failed to fetch languages for {r.get('name')}: {e}", file=sys.stderr)

        total_bytes = sum(lang_bytes.values())
        if total_bytes == 0:
            return None

        sorted_langs = sorted(lang_bytes.items(), key=lambda kv: -kv[1])
        total_lang_count = len(sorted_langs)

        # Keep top 5 + aggregate remaining into "Other" if > 6 languages, else top 6
        if len(sorted_langs) > 6:
            top_items = sorted_langs[:5]
            other_bytes = sum(b for _, b in sorted_langs[5:])
            if other_bytes > 0:
                top_items.append(("Other", other_bytes))
        else:
            top_items = sorted_langs[:6]

        languages = []
        for idx, (name, b) in enumerate(top_items):
            pct = (b / total_bytes) * 100.0
            light_c, dark_c = LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
            languages.append({
                "name": name,
                "bytes": b,
                "pct": pct,
                "light": light_c,
                "dark": dark_c,
            })

        return {
            "total_repos": total_repos,
            "total_stars": total_stars,
            "total_lang_count": total_lang_count,
            "total_bytes": total_bytes,
            "languages": languages,
        }
    except Exception as e:
        print(f"Warning: Failed to fetch language metrics: {e}", file=sys.stderr)
        return None


def fmt_bytes(b):
    """Format byte size cleanly (e.g. 219 KB, 1.2 MB)."""
    if b >= 1_000_000:
        return f"{b / 1_000_000:.1f} MB"
    if b >= 1_000:
        return f"{b / 1_000:.0f} KB"
    return f"{b} B"


def fmt_date(d_str, include_year=True):
    """Format 'YYYY-MM-DD' to 'Mmm DD, YYYY' or 'Mmm DD'."""
    dt = datetime.strptime(d_str, "%Y-%m-%d")
    return dt.strftime("%b %d, %Y") if include_year else dt.strftime("%b %d")


def get_streak_tier(streak):
    """Assign milestone tier and badge based on current streak count."""
    if streak >= 30:
        return "tier-supernova", "👑 Supernova"
    elif streak >= 14:
        return "tier-inferno", "🔮 Inferno"
    elif streak >= 7:
        return "tier-blaze", "🔥 Blaze"
    elif streak >= 3:
        return "tier-spark", "⚡ Spark"
    else:
        return "tier-dormant", "Rest Mode"


def monotone_cubic_bezier(pts, y_base=220.0):
    """
    Convert a sequence of (x, y) points into a monotonic cubic Bezier path (PCHIP / Fritsch-Carlson).
    Guarantees:
      1. Zero overshoot at local extrema: the peak point is the EXACT crest/apex of the curve.
      2. Perfect alignment with data dots: highlight dot sits dead-center on the peak.
      3. Perfectly flat baseline on consecutive 0-contribution days.
    """
    n = len(pts)
    if n < 2:
        return ""
    if n == 2:
        return f"M {pts[0][0]:.1f} {pts[0][1]:.1f} L {pts[1][0]:.1f} {pts[1][1]:.1f}"

    dxs = [pts[k + 1][0] - pts[k][0] for k in range(n - 1)]
    dys = [pts[k + 1][1] - pts[k][1] for k in range(n - 1)]
    slopes = [dys[k] / dxs[k] if dxs[k] != 0 else 0.0 for k in range(n - 1)]

    m = [0.0] * n
    for k in range(1, n - 1):
        s0 = slopes[k - 1]
        s1 = slopes[k]
        if s0 * s1 <= 0:
            m[k] = 0.0
        else:
            m[k] = 2.0 * s0 * s1 / (s0 + s1)

    m[0] = slopes[0] if len(slopes) > 0 and slopes[0] * m[1] > 0 else 0.0
    m[-1] = slopes[-1] if len(slopes) > 0 and slopes[-1] * m[-2] > 0 else 0.0

    d = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for k in range(n - 1):
        h = dxs[k]
        p1 = pts[k]
        p2 = pts[k + 1]

        if abs(p1[1] - p2[1]) < 0.01 and abs(m[k]) < 0.01 and abs(m[k + 1]) < 0.01:
            d.append(f"L {p2[0]:.1f} {p2[1]:.1f}")
            continue

        cp1x = p1[0] + h / 3.0
        cp1y = p1[1] + m[k] * h / 3.0
        cp2x = p2[0] - h / 3.0
        cp2y = p2[1] - m[k + 1] * h / 3.0

        cp1y = min(cp1y, y_base)
        cp2y = min(cp2y, y_base)

        d.append(f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}")

    return " ".join(d)


def get_y_ticks(max_val):
    """
    Calculate round ticks for the Y-axis with a FIXED number of intervals (7 rows).
    This guarantees that with dx == dy, every grid cell is ALWAYS 100% square.
    """
    if max_val <= 7:
        step = 1
    elif max_val <= 14:
        step = 2
    elif max_val <= 21:
        step = 3
    elif max_val <= 35:
        step = 5
    elif max_val <= 70:
        step = 10
    else:
        raw_step = (max_val + 6) // 7
        step = ((raw_step + 4) // 5) * 5
    top = step * 7
    ticks = [i * step for i in range(8)]
    return ticks, top, step


def generate_activity_graph_svg(last_31_days, day_counts):
    """Generate animated Material 3 Activity Graph with a completely square grid."""
    data = [(d, day_counts.get(d, 0)) for d in last_31_days]
    counts = [c for _, c in data]
    max_count = max(counts) if counts else 0

    ticks, top_val, _ = get_y_ticks(max_count)

    cell_size = 23.0
    dx = cell_size
    dy = cell_size

    num_cols = 31
    num_rows = 7

    x_start = 65.0
    x_grid_end = x_start + num_cols * dx  # 778.0
    y_base = 220.0
    y_top = y_base - num_rows * dy        # 59.0
    y_height = y_base - y_top

    h_lines = []
    y_labels = []
    for val in ticks:
        y = y_base - (val / top_val) * y_height
        h_lines.append(
            f'<line x1="{x_start:.1f}" y1="{y:.1f}" x2="{x_grid_end:.1f}" y2="{y:.1f}" '
            f'class="grid-line" stroke-dasharray="3, 3" />'
        )
        y_labels.append(f'<text x="56" y="{y + 4:.1f}" class="axis-tick-y">{val}</text>')

    h_lines_str = "\n    ".join(h_lines)
    y_labels_str = "\n    ".join(y_labels)

    v_lines = []
    for j in range(num_cols + 1):
        x = x_start + j * dx
        v_lines.append(
            f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" y2="{y_base:.1f}" '
            f'class="grid-line" stroke-dasharray="3, 3" />'
        )
    v_lines_str = "\n    ".join(v_lines)

    x_labels = []
    pts = []
    highest_c = -1
    peak_idx = -1

    for i, (d_str, c) in enumerate(data):
        x = x_start + i * dx
        y = y_base - (c / top_val) * y_height
        pts.append((x, y, d_str, c))
        if c > highest_c:
            highest_c = c
            peak_idx = i

        day_num = str(int(d_str.split("-")[2]))
        x_labels.append(f'<text x="{x:.1f}" y="241" class="axis-tick-x">{day_num}</text>')

    x_labels_str = "\n    ".join(x_labels)

    line_path = monotone_cubic_bezier([(p[0], p[1]) for p in pts], y_base=y_base)
    area_path = f"{line_path} L {pts[-1][0]:.1f} {y_base:.1f} L {pts[0][0]:.1f} {y_base:.1f} Z" if pts else ""

    # Peak radar ripples (concentric rings centered at peak point)
    peak_ripple_svg = ""
    if peak_idx >= 0 and highest_c > 0:
        px, py, _, _ = pts[peak_idx]
        peak_ripple_svg = (
            f'<g transform="translate({px:.1f}, {py:.1f})" aria-hidden="true">\n'
            f'      <circle cx="0" cy="0" r="5" class="peak-ripple peak-ripple-1" />\n'
            f'      <circle cx="0" cy="0" r="5" class="peak-ripple peak-ripple-2" />\n'
            f'    </g>'
        )

    # Latest day subtle live halo
    live_halo_svg = ""
    if pts:
        lx, ly, _, _ = pts[-1]
        if peak_idx != len(pts) - 1:
            live_halo_svg = (
                f'<g transform="translate({lx:.1f}, {ly:.1f})" aria-hidden="true">\n'
                f'      <circle cx="0" cy="0" r="5.5" class="live-halo" />\n'
                f'    </g>'
            )

    dots_svg = []
    for i, (x, y, d_str, c) in enumerate(pts):
        is_peak = (i == peak_idx and highest_c > 0)
        dot_r = 5.0 if is_peak else 3.5
        dot_class = "data-dot-peak" if is_peak else "data-dot"
        delay_ms = 180 + i * 34
        dots_svg.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{dot_r}" class="{dot_class}" '
            f'style="animation-delay: {delay_ms}ms;"><title>{d_str}: {c} contributions</title></circle>'
        )

    dots_str = "\n    ".join(dots_svg)

    svg_template = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 280" width="100%" height="280" fill="none">
  <defs>
    <!-- Soft M3 Area Fill Gradient beneath the spline -->
    <linearGradient id="area-grad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="var(--graph-line)" stop-opacity="0.22" />
      <stop offset="85%" stop-color="var(--graph-line)" stop-opacity="0.03" />
      <stop offset="100%" stop-color="var(--graph-line)" stop-opacity="0" />
    </linearGradient>

    <style>
      :root {{
        /* Light Theme */
        --md-sys-color-surface-container: #F7F2FA;
        --md-sys-color-outline-variant: #D0C9D6;
        --md-sys-color-on-surface: #1D1B20;
        --md-sys-color-outline: #79747E;
        --graph-line: #0077B6;
        --graph-point: #0096C7;
        --graph-point-stroke: #FFFFFF;
        --grid-line-color: rgba(121, 116, 126, 0.22);
      }}

      @media (prefers-color-scheme: dark) {{
        :root {{
          /* Dark Theme */
          --md-sys-color-surface-container: #1E1A22;
          --md-sys-color-outline-variant: #3B3442;
          --md-sys-color-on-surface: #E6E0E9;
          --md-sys-color-outline: #938F99;
          --graph-line: #38BDF8;
          --graph-point: #38BDF8;
          --graph-point-stroke: #1E1A22;
          --grid-line-color: rgba(147, 143, 153, 0.20);
        }}
      }}

      /* Base Surface Card */
      .m3-surface {{
        fill: transparent;
        stroke: none;
      }}

      /* Title */
      .chart-title {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 16px;
        font-weight: 700;
        letter-spacing: 0.15px;
        fill: var(--md-sys-color-on-surface);
        text-anchor: middle;
      }}

      .axis-title {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.2px;
        fill: var(--md-sys-color-on-surface);
        text-anchor: middle;
      }}

      .axis-tick-y {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 11px;
        font-weight: 700;
        fill: var(--md-sys-color-on-surface);
        text-anchor: end;
      }}

      .axis-tick-x {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 11px;
        font-weight: 700;
        fill: var(--md-sys-color-on-surface);
        text-anchor: middle;
      }}

      /* Grid Lines */
      .grid-line {{
        stroke: var(--grid-line-color);
        stroke-width: 1px;
      }}

      /* ==================== MOTION: LINE DRAW + PEAK RADAR ==================== */
      @keyframes drawCurve {{
        from {{ stroke-dashoffset: 1; }}
        to   {{ stroke-dashoffset: 0; }}
      }}

      @keyframes areaReveal {{
        from {{ opacity: 0; }}
        to   {{ opacity: 1; }}
      }}

      @keyframes dotReveal {{
        from {{ opacity: 0; }}
        to   {{ opacity: 1; }}
      }}

      @keyframes peakRipple {{
        0%   {{ transform: scale(1);   opacity: 0.65; }}
        80%  {{ transform: scale(3.1); opacity: 0; }}
        100% {{ transform: scale(3.1); opacity: 0; }}
      }}

      @keyframes liveBreath {{
        0%, 100% {{ transform: scale(1);    opacity: 0.22; }}
        50%      {{ transform: scale(1.75); opacity: 0.55; }}
      }}

      .activity-area {{
        fill: url(#area-grad);
        opacity: 0;
        animation: areaReveal 700ms cubic-bezier(0.22, 1, 0.36, 1) 420ms forwards;
      }}

      .activity-curve {{
        stroke: var(--graph-line);
        stroke-width: 3.2px;
        stroke-linecap: round;
        stroke-linejoin: round;
        fill: none;
        stroke-dasharray: 1;
        stroke-dashoffset: 1;
        animation: drawCurve 1350ms cubic-bezier(0.22, 1, 0.36, 1) 120ms forwards;
      }}

      .data-dot {{
        fill: var(--graph-point);
        stroke: var(--graph-point-stroke);
        stroke-width: 1.5px;
        opacity: 0;
        animation: dotReveal 260ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }}

      .data-dot-peak {{
        fill: var(--graph-point);
        stroke: var(--graph-point-stroke);
        stroke-width: 2px;
        filter: drop-shadow(0 0 4px var(--graph-line));
        opacity: 0;
        animation: dotReveal 320ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }}

      .peak-ripple {{
        fill: none;
        stroke: var(--graph-line);
        stroke-width: 1.8px;
        transform-origin: 0px 0px;
        opacity: 0;
      }}

      .peak-ripple-1 {{
        animation: peakRipple 2.6s cubic-bezier(0.22, 1, 0.36, 1) 1.3s infinite;
      }}

      .peak-ripple-2 {{
        animation: peakRipple 2.6s cubic-bezier(0.22, 1, 0.36, 1) 2.6s infinite;
      }}

      .live-halo {{
        fill: var(--graph-line);
        transform-origin: 0px 0px;
        animation: liveBreath 2.4s cubic-bezier(0.45, 0, 0.55, 1) 1.5s infinite;
      }}

      @media (prefers-reduced-motion: reduce) {{
        .activity-area,
        .activity-curve,
        .data-dot,
        .data-dot-peak,
        .peak-ripple,
        .live-halo {{
          animation: none !important;
          transform: none !important;
        }}
        .activity-curve {{ stroke-dashoffset: 0 !important; }}
        .activity-area,
        .data-dot,
        .data-dot-peak {{ opacity: 1 !important; }}
        .peak-ripple {{ opacity: 0 !important; }}
        .live-halo {{ opacity: 0.25 !important; }}
      }}
    </style>
  </defs>

  <!-- M3 Surface Container (800x280, rx=28) -->
  <rect x="1" y="1" width="798" height="278" rx="28" class="m3-surface" />

  <!-- ==================== TOP TITLE ==================== -->
  <text x="400" y="38" class="chart-title">Katt's Contribution Graph</text>

  <!-- ==================== 2D GRID ==================== -->
  <!-- Horizontal Grid Lines -->
  <g id="h-grid">
    {h_lines_str}
  </g>

  <!-- Vertical Grid Lines -->
  <g id="v-grid">
    {v_lines_str}
  </g>

  <!-- ==================== AXIS LABELS ==================== -->
  <!-- Y-Axis Rotated Title and Numbers -->
  <text x="24" y="142" class="axis-title" transform="rotate(-90, 24, 142)">Contributions</text>
  <g id="y-ticks">
    {y_labels_str}
  </g>

  <!-- X-Axis Day Numbers and 'Days' Label -->
  <g id="x-ticks">
    {x_labels_str}
  </g>
  <text x="421.5" y="265" class="axis-title">Days</text>

  <!-- ==================== AREA, CURVE AND DATA POINTS ==================== -->
  <!-- Soft Area Fill -->
  <path d="{area_path}" class="activity-area" />

  <!-- Spline Curve -->
  <path d="{line_path}" pathLength="1" class="activity-curve" />

  <!-- Peak Radar Ripple & Latest-Day Live Halo -->
  <g id="graph-accents">
    {peak_ripple_svg}
    {live_halo_svg}
  </g>

  <!-- All 31 Data Points -->
  <g id="data-points">
    {dots_str}
  </g>
</svg>
"""
    return svg_template


def generate_languages_svg(metrics):
    """Generate Material 3 Animated Top Languages & Tech Metrics SVG (800x226)."""
    langs = metrics["languages"]
    total_repos = metrics["total_repos"]
    total_stars = metrics["total_stars"]
    total_langs = metrics["total_lang_count"]

    # Build CSS custom properties for each language slot (Light & Dark)
    light_vars = []
    dark_vars = []
    for idx, lang in enumerate(langs):
        light_vars.append(f"--lang-{idx}: {lang['light']};")
        dark_vars.append(f"--lang-{idx}: {lang['dark']};")
    light_vars_str = "\n        ".join(light_vars)
    dark_vars_str = "\n          ".join(dark_vars)

    # Stacked bar segments inside clipPath (x=36..764 => width=728)
    bar_x = 36.0
    bar_y = 66.0
    bar_w = 728.0
    bar_h = 12.0
    gap = 2.0
    n_langs = len(langs)
    usable_w = bar_w - gap * max(0, n_langs - 1)

    segments_svg = []
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        seg_w = max(6.0, usable_w * (lang["pct"] / 100.0))
        if idx == n_langs - 1:
            seg_w = max(4.0, (bar_x + bar_w) - cursor_x)
        segments_svg.append(
            f'<rect x="{cursor_x:.1f}" y="{bar_y:.1f}" width="{seg_w:.1f}" height="{bar_h:.1f}" '
            f'fill="var(--lang-{idx})" />'
        )
        cursor_x += seg_w + gap
    segments_str = "\n      ".join(segments_svg)

    # 2-column grid of language breakdown items (max 6 items: 3 rows x 2 cols)
    col_x = [36.0, 420.0]
    col_w = 344.0
    row_y_start = 108.0
    row_step = 38.0

    items_svg = []
    for idx, lang in enumerate(langs[:6]):
        col = idx % 2
        row = idx // 2
        x0 = col_x[col]
        y0 = row_y_start + row * row_step
        fill_w = max(4.0, col_w * (lang["pct"] / 100.0))
        enter_delay = 140 + idx * 55
        bar_delay = 220 + idx * 65
        safe_name = escape(lang["name"])
        size_label = fmt_bytes(lang["bytes"])

        # Top language (#0) gets a subtle breathing halo around its dot
        top_pulse = ""
        if idx == 0:
            top_pulse = (
                f'<circle cx="5" cy="-4" r="5" fill="var(--lang-0)" class="top-lang-pulse" aria-hidden="true" />'
            )

        items_svg.append(
            f'''    <g transform="translate({x0:.1f}, {y0:.1f})">
      <g class="lang-item" style="animation-delay: {enter_delay}ms;">
        {top_pulse}
        <circle cx="5" cy="-4" r="4.5" fill="var(--lang-{idx})" />
        <text x="18" y="0" class="lang-name">{safe_name}</text>
        <text x="{col_w - 56:.1f}" y="0" class="lang-bytes">{size_label}</text>
        <text x="{col_w:.1f}" y="0" class="lang-pct">{lang["pct"]:.1f}%</text>
        <!-- Slim M3 Meter Track & Fill -->
        <rect x="0" y="9" width="{col_w:.1f}" height="5" rx="2.5" class="meter-track" />
        <g transform="translate(0, 9)">
          <rect x="0" y="0" width="{fill_w:.1f}" height="5" rx="2.5" fill="var(--lang-{idx})" class="meter-fill" style="animation-delay: {bar_delay}ms;" />
        </g>
      </g>
    </g>'''
        )
    items_str = "\n".join(items_svg)

    # Dynamic metric pills in header (right-aligned from x=764)
    pills = [
        (f"{total_repos} Repos", 84),
        (f"{total_stars} Stars", 76),
        (f"{total_langs} Langs", 80),
    ]
    pill_gap = 8
    total_pills_w = sum(w for _, w in pills) + pill_gap * (len(pills) - 1)
    pill_cursor = 764 - total_pills_w
    pills_svg = []
    for p_idx, (label, pw) in enumerate(pills):
        p_delay = 90 + p_idx * 55
        pills_svg.append(
            f'''      <g transform="translate({pill_cursor:.1f}, -18)">
        <g class="pill-enter" style="animation-delay: {p_delay}ms;">
          <rect x="0" y="0" width="{pw}" height="24" rx="12" class="metric-pill" />
          <text x="{pw / 2:.1f}" y="16" class="metric-pill-text">{escape(label)}</text>
        </g>
      </g>'''
        )
        pill_cursor += pw + pill_gap
    pills_str = "\n".join(pills_svg)

    svg_template = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 226" width="100%" height="226" fill="none">
  <defs>
    <!-- Rounded ClipPath for Stacked Progress Bar -->
    <clipPath id="stack-bar-clip">
      <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="6" />
    </clipPath>

    <!-- Subtle Light Sheen Sweeping Across the Stacked Bar -->
    <linearGradient id="bar-sheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0" />
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.34" />
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0" />
    </linearGradient>

    <style>
      :root {{
        /* Material 3 Dynamic Tokens - Light Theme */
        --md-sys-color-surface-container: #F7F2FA;
        --md-sys-color-on-surface: #1D1B20;
        --md-sys-color-on-surface-variant: #49454F;
        --md-sys-color-outline: #79747E;
        --md-sys-color-primary: #6750A4;
        --md-sys-color-secondary-container: #E8DEF8;
        --md-sys-color-on-secondary-container: #1D192B;
        --track-bg: rgba(121, 116, 126, 0.16);
        {light_vars_str}
      }}

      @media (prefers-color-scheme: dark) {{
        :root {{
          /* Material 3 Dynamic Tokens - Dark Theme */
          --md-sys-color-surface-container: #1E1A22;
          --md-sys-color-on-surface: #E6E0E9;
          --md-sys-color-on-surface-variant: #CAC4D0;
          --md-sys-color-outline: #938F99;
          --md-sys-color-primary: #D0BCFF;
          --md-sys-color-secondary-container: #383044;
          --md-sys-color-on-secondary-container: #E8DEF8;
          --track-bg: rgba(147, 143, 153, 0.18);
          {dark_vars_str}
        }}
      }}

      .m3-surface {{
        fill: transparent;
        stroke: none;
      }}

      .section-title {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 19px;
        font-weight: 700;
        letter-spacing: 0.15px;
        fill: var(--md-sys-color-primary);
      }}

      .metric-pill {{
        fill: var(--md-sys-color-secondary-container);
      }}

      .metric-pill-text {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 11.5px;
        font-weight: 600;
        letter-spacing: 0.2px;
        fill: var(--md-sys-color-on-secondary-container);
        text-anchor: middle;
      }}

      .lang-name {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 13.5px;
        font-weight: 600;
        letter-spacing: 0.1px;
        fill: var(--md-sys-color-on-surface);
      }}

      .lang-bytes {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 11px;
        font-weight: 500;
        fill: var(--md-sys-color-outline);
        text-anchor: end;
      }}

      .lang-pct {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        font-size: 13px;
        font-weight: 700;
        fill: var(--md-sys-color-primary);
        text-anchor: end;
      }}

      .meter-track {{
        fill: var(--track-bg);
      }}

      /* ==================== MOTION: STACKED FILL + AMBIENT SHEEN ==================== */
      @keyframes fadeRise {{
        0%   {{ opacity: 0; transform: translateY(6px); }}
        100% {{ opacity: 1; transform: translateY(0); }}
      }}

      @keyframes growX {{
        0%   {{ transform: scaleX(0); }}
        100% {{ transform: scaleX(1); }}
      }}

      @keyframes sheenSweep {{
        0%        {{ transform: translateX(-180px); opacity: 0; }}
        8%        {{ opacity: 1; }}
        32%       {{ transform: translateX(800px); opacity: 1; }}
        36%, 100% {{ transform: translateX(800px); opacity: 0; }}
      }}

      @keyframes dotPulse {{
        0%, 100% {{ transform: scale(1);   opacity: 0.45; }}
        50%      {{ transform: scale(1.9); opacity: 0; }}
      }}

      .head-enter {{
        animation: fadeRise 460ms cubic-bezier(0.22, 1, 0.36, 1) both;
      }}

      .pill-enter {{
        animation: fadeRise 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
      }}

      .stack-bar-grow {{
        transform-origin: {bar_x:.1f}px {bar_y:.1f}px;
        animation: growX 780ms cubic-bezier(0.22, 1, 0.36, 1) 120ms both;
      }}

      .bar-sheen-rect {{
        fill: url(#bar-sheen);
        animation: sheenSweep 6s cubic-bezier(0.45, 0, 0.55, 1) 1.2s infinite;
      }}

      .lang-item {{
        animation: fadeRise 440ms cubic-bezier(0.22, 1, 0.36, 1) both;
      }}

      .meter-fill {{
        transform-origin: 0px 0px;
        animation: growX 650ms cubic-bezier(0.22, 1, 0.36, 1) both;
      }}

      .top-lang-pulse {{
        transform-origin: 5px -4px;
        animation: dotPulse 2.6s cubic-bezier(0.22, 1, 0.36, 1) 1s infinite;
      }}

      @media (prefers-reduced-motion: reduce) {{
        .head-enter,
        .pill-enter,
        .stack-bar-grow,
        .bar-sheen-rect,
        .lang-item,
        .meter-fill,
        .top-lang-pulse {{
          animation: none !important;
          transform: none !important;
        }}
        .head-enter,
        .pill-enter,
        .lang-item {{ opacity: 1 !important; }}
        .bar-sheen-rect,
        .top-lang-pulse {{ opacity: 0 !important; }}
      }}
    </style>
  </defs>

  <!-- M3 Surface Container (800x226, rx=28) -->
  <rect x="1" y="1" width="798" height="224" rx="28" class="m3-surface" />

  <!-- ==================== HEADER + METRIC PILLS ==================== -->
  <g transform="translate(0, 40)">
    <g class="head-enter" transform="translate(36, 0)">
      <!-- Layers / Code Spectrum Icon (20x20) -->
      <g transform="translate(0, -17) scale(0.03125)" fill="var(--md-sys-color-primary)">
        <path d="M294.5 70.6C310.7 61.8 329.3 61.8 345.5 70.6L553.5 182.6C567.3 190 576 204.4 576 220C576 235.6 567.3 250 553.5 257.4L345.5 369.4C329.3 378.2 310.7 378.2 294.5 369.4L86.5 257.4C72.7 250 64 235.6 64 220C64 204.4 72.7 190 86.5 182.6L294.5 70.6zM137.4 334.6L294.5 419.2C310.7 427.9 329.3 427.9 345.5 419.2L502.6 334.6L553.5 362C567.3 369.4 576 383.8 576 399.4C576 415 567.3 429.4 553.5 436.8L345.5 548.8C329.3 557.6 310.7 557.6 294.5 548.8L86.5 436.8C72.7 429.4 64 415 64 399.4C64 383.8 72.7 369.4 86.5 362L137.4 334.6z"/>
      </g>
      <text x="28" y="0" class="section-title">Top Languages</text>
    </g>

    <!-- Right-aligned M3 Summary Metric Pills -->
    <g id="metric-pills">
{pills_str}
    </g>
  </g>

  <!-- ==================== STACKED PROPORTIONAL BAR ==================== -->
  <g clip-path="url(#stack-bar-clip)">
    <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" class="meter-track" />
    <g class="stack-bar-grow">
      {segments_str}
    </g>
    <rect x="0" y="{bar_y:.1f}" width="160" height="{bar_h:.1f}" class="bar-sheen-rect" aria-hidden="true" />
  </g>

  <!-- ==================== 2-COLUMN LANGUAGE BREAKDOWN ==================== -->
  <g id="language-grid">
{items_str}
  </g>
</svg>
"""
    return svg_template


def calculate_stats(username):
    """Calculate all-time total contributions, streaks, date ranges and milestone tier."""
    all_days = {}
    current_year = date.today().year

    # GitHub account created in 2021
    for year in range(2021, current_year + 1):
        days = fetch_contributions_for_year(username, year)
        all_days.update(days)

    if not all_days:
        print("Error: No contribution data retrieved.", file=sys.stderr)
        return None

    sorted_dates = sorted(all_days.keys())
    total_contributions = sum(all_days.values())

    first_date = "2021-11-28"
    total_range = f"{fmt_date(first_date)} – Present"

    longest_streak = 0
    best_start = None
    best_end = None

    cur_streak = 0
    cur_start = None

    for d in sorted_dates:
        if all_days[d] > 0:
            if cur_streak == 0:
                cur_start = d
            cur_streak += 1
            if cur_streak > longest_streak:
                longest_streak = cur_streak
                best_start = cur_start
                best_end = d
        else:
            cur_streak = 0
            cur_start = None

    longest_range = f"{fmt_date(best_start)} – {fmt_date(best_end)}" if best_start and best_end else "N/A"

    today_str = date.today().strftime("%Y-%m-%d")
    current_streak = 0
    cur_streak_start = None

    past_dates = [d for d in sorted_dates if d <= today_str]
    if past_dates:
        rev_dates = list(reversed(past_dates))
        for i, d in enumerate(rev_dates):
            cnt = all_days.get(d, 0)
            if i == 0 and d == today_str and cnt == 0:
                continue
            if cnt > 0:
                current_streak += 1
                cur_streak_start = d
            else:
                break

    tier_class, tier_name = get_streak_tier(current_streak)

    if current_streak > 1 and cur_streak_start:
        current_date = f"{fmt_date(cur_streak_start, include_year=False)} – {fmt_date(today_str, include_year=False)} · {tier_name}"
    else:
        current_date = f"{fmt_date(today_str, include_year=False)} · {tier_name}"

    last_31_days = [(date.today() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(30, -1, -1)]

    return {
        "total_contributions": total_contributions,
        "total_range": total_range,
        "current_streak": current_streak,
        "current_date": current_date,
        "longest_streak": longest_streak,
        "longest_range": longest_range,
        "tier_class": tier_class,
        "tier_name": tier_name,
        "all_days": all_days,
        "last_31_days": last_31_days,
    }


def update_stats_svg(stats):
    """Update components/stats/stats.svg with calculated numbers, ranges, and tier class."""
    if not os.path.exists(STATS_SVG_PATH):
        print(f"Error: SVG file not found at {STATS_SVG_PATH}", file=sys.stderr)
        return

    with open(STATS_SVG_PATH, "r", encoding="utf-8") as f:
        svg_content = f.read()

    total_formatted = f"{stats['total_contributions']:,}"
    current_formatted = str(stats["current_streak"])
    longest_formatted = str(stats["longest_streak"])

    svg_content = re.sub(
        r'(class="center-hero\s+)[^"]*(")',
        rf'\g<1>{stats["tier_class"]}\g<2>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-total-contribs">)(.*?)(</text>)',
        rf'\g<1>{total_formatted}\g<3>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-total-range">)(.*?)(</text>)',
        rf'\g<1>{stats["total_range"]}\g<3>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-current-streak">)(.*?)(</text>)',
        rf'\g<1>{current_formatted}\g<3>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-current-date">)(.*?)(</text>)',
        rf'\g<1>{stats["current_date"]}\g<3>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-longest-streak">)(.*?)(</text>)',
        rf'\g<1>{longest_formatted}\g<3>',
        svg_content
    )
    svg_content = re.sub(
        r'(id="stat-longest-range">)(.*?)(</text>)',
        rf'\g<1>{stats["longest_range"]}\g<3>',
        svg_content
    )

    with open(STATS_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)

    print(f"Successfully updated {STATS_SVG_PATH}")


def update_activity_graph_svg(stats):
    """Render components/activity-graph/activity-graph.svg."""
    os.makedirs(os.path.dirname(GRAPH_SVG_PATH), exist_ok=True)
    svg_content = generate_activity_graph_svg(stats["last_31_days"], stats["all_days"])
    with open(GRAPH_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(f"Successfully rendered {GRAPH_SVG_PATH}")


def update_languages_svg(metrics):
    """Render components/languages/languages.svg."""
    if not metrics:
        print("Warning: Skipping languages.svg update (no metrics fetched).", file=sys.stderr)
        return
    os.makedirs(os.path.dirname(LANGS_SVG_PATH), exist_ok=True)
    svg_content = generate_languages_svg(metrics)
    with open(LANGS_SVG_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(f"Successfully rendered {LANGS_SVG_PATH}")


def main():
    print(f"Fetching GitHub activity, stats & language metrics for user: {USERNAME}...")
    stats = calculate_stats(USERNAME)
    if not stats:
        sys.exit(1)

    update_stats_svg(stats)
    update_activity_graph_svg(stats)

    metrics = fetch_language_metrics(USERNAME)
    update_languages_svg(metrics)
    print("All components generated successfully!")


if __name__ == "__main__":
    main()
