#!/usr/bin/env python3
"""Render dark_mode.svg and light_mode.svg for github.com/s04.

When GH_TOKEN is provided (ideally a fine-grained PAT / classic read:user token
stored as PROFILE_TOKEN so private contributions are included), refreshes live
GitHub repository and 12-month contribution counts before regenerating both SVGs.
Never downgrades private counts if run with a public-only token.
"""

from __future__ import annotations

import html
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
CACHE = ROOT / "scripts" / "telemetry.json"

DEFAULT_TELEMETRY = {
    "contributions_1y": 15064,
    "total_repos": 216,
    "public_repos": 29,
    "private_repos": 187,
    "highlight_repo": "automated-hetzner-postgres",
    "highlight_stars": 20,
}

THEMES = {
    "dark": {
        "panel": "#161b22",
        "border": "#30363d",
        "chrome_bg": "#161b22",
        "chrome_line": "#21262d",
        "rack_stroke": "#8b949e",
        "rack_dim": "#30363d",
        "rack_unit_bg": "#0d1117",
        "rack_label": "#e6edf3",
        "rack_sub": "#7d8590",
        "title": "#e6edf3",
        "key": "#ffa657",
        "val": "#c9d1d9",
        "val_hi": "#a5d6ff",
        "muted": "#6e7681",
        "rule": "#30363d",
        "green": "#3fb950",
        "amber": "#d29922",
        "dot_r": "#f85149",
        "dot_y": "#d29922",
        "dot_g": "#3fb950",
    },
    "light": {
        "panel": "#f6f8fa",
        "border": "#d0d7de",
        "chrome_bg": "#f6f8fa",
        "chrome_line": "#d8dee4",
        "rack_stroke": "#57606a",
        "rack_dim": "#d0d7de",
        "rack_unit_bg": "#ffffff",
        "rack_label": "#1f2328",
        "rack_sub": "#656d76",
        "title": "#1f2328",
        "key": "#953800",
        "val": "#1f2328",
        "val_hi": "#0550ae",
        "muted": "#656d76",
        "rule": "#d0d7de",
        "green": "#1a7f37",
        "amber": "#9a6700",
        "dot_r": "#cf222e",
        "dot_y": "#bf8700",
        "dot_g": "#1a7f37",
    },
}

RACK_UNITS = [
    ("01", "k3s + cilium", "ebpf", "green"),
    ("02", "flux gitops", "sync", "green"),
    ("03", "cnpg + r2 wal", "repl", "green"),
    ("04", "data + mcp", "live", "amber"),
]


def load_telemetry() -> dict:
    data = dict(DEFAULT_TELEMETRY)
    if CACHE.exists():
        data.update(json.loads(CACHE.read_text(encoding="utf-8")))

    token = os.environ.get("GH_TOKEN", "").strip()
    if not token:
        return data

    query = """
    query {
      user(login: "s04") {
        publicRepos: repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { totalCount }
        privateRepos: repositories(ownerAffiliations: OWNER, isFork: false, privacy: PRIVATE) { totalCount }
        allSourceRepos: repositories(ownerAffiliations: OWNER, isFork: false) { totalCount }
        highlight: repository(name: "automated-hetzner-postgres") { stargazerCount }
        contributionsCollection {
          restrictedContributionsCount
          contributionCalendar { totalContributions }
        }
      }
    }
    """
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode("utf-8"),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "s04-profile-card",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    user = (payload.get("data") or {}).get("user")
    if not user:
        return data

    pub = user["publicRepos"]["totalCount"]
    priv = user["privateRepos"]["totalCount"]
    total = user["allSourceRepos"]["totalCount"]
    stars = (user.get("highlight") or {}).get("stargazerCount")
    contrib = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    restricted = user["contributionsCollection"]["restrictedContributionsCount"]

    if isinstance(stars, int):
        data["highlight_stars"] = stars
    if isinstance(pub, int) and pub > 0:
        data["public_repos"] = pub
    # Only overwrite private-scoped totals when the token can actually read private scope.
    if isinstance(priv, int) and priv > 0:
        data["private_repos"] = priv
    data["total_repos"] = data["public_repos"] + data["private_repos"]
    if isinstance(restricted, int) and restricted > 0:
        data["contributions_1y"] = contrib

    CACHE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def build_rows(t: dict) -> list[tuple[str, str, str]]:
    return [
        ("section", "s04@zurich", "neofetch"),
        ("kv", "Host", "Zurich, Switzerland (CET · US overlap)"),
        ("kv", "Practice", "Nullrack (nullrack.com)"),
        ("kv", "OS", "Linux (Ubuntu / Debian), macOS"),
        ("kv", "Cluster", "Bare-metal k3s · Cilium · Flux · CNPG"),
        ("kv", "Cloud", "AWS · Azure · GCP · Cloudflare Workers"),
        ("kv", "Languages", "Go · Python · TypeScript · SQL · Bash"),
        ("kv", "IaC & Ops", "Terraform · OpenTofu · Helm · Ansible"),
        ("kv", "Community", "Kubernetes 1.24 Release Team Shadow"),
        ("gap", "", ""),
        ("section", "GitHub Telemetry", "12-month live"),
        ("kv_hi", "Contributions (1y)", f"{t['contributions_1y']:,}"),
        ("kv", "Repositories", f"{t['total_repos']} total ({t['public_repos']} public · {t['private_repos']} private)"),
        ("kv", "Public Highlight", f"{t['highlight_repo']} ({t['highlight_stars']}★)"),
    ]


def render_svg(mode: str, rows: list[tuple[str, str, str]]) -> str:
    c = THEMES[mode]
    W, H = 900, 412

    rx, ry, rw, rh = 28, 66, 256, 276
    rack_parts = [
        f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="4" fill="{c["rack_unit_bg"]}" stroke="{c["rack_stroke"]}" stroke-width="1.2"/>',
        f'<line x1="{rx+12}" y1="{ry}" x2="{rx+12}" y2="{ry+rh}" stroke="{c["rack_dim"]}" stroke-width="1"/>',
        f'<line x1="{rx+rw-12}" y1="{ry}" x2="{rx+rw-12}" y2="{ry+rh}" stroke="{c["rack_dim"]}" stroke-width="1"/>',
    ]

    unit_h = 58
    for i, (unum, label, state, led_key) in enumerate(RACK_UNITS):
        uy = ry + 12 + i * (unit_h + 7)
        rack_parts.append(f'<circle cx="{rx+6}" cy="{uy+14}" r="1.7" fill="{c["rack_dim"]}"/>')
        rack_parts.append(f'<circle cx="{rx+6}" cy="{uy+unit_h-14}" r="1.7" fill="{c["rack_dim"]}"/>')
        rack_parts.append(f'<circle cx="{rx+rw-6}" cy="{uy+14}" r="1.7" fill="{c["rack_dim"]}"/>')
        rack_parts.append(f'<circle cx="{rx+rw-6}" cy="{uy+unit_h-14}" r="1.7" fill="{c["rack_dim"]}"/>')
        rack_parts.append(
            f'<rect x="{rx+18}" y="{uy}" width="{rw-36}" height="{unit_h}" rx="3" fill="{c["panel"]}" stroke="{c["border"]}" stroke-width="1"/>'
        )
        for v in range(5):
            vx = rx + 28 + v * 6
            rack_parts.append(
                f'<line x1="{vx}" y1="{uy+13}" x2="{vx}" y2="{uy+unit_h-13}" stroke="{c["rack_dim"]}" stroke-width="1.5"/>'
            )
        rack_parts.append(f'<text x="{rx+66}" y="{uy+25}" class="u-num">{unum}U · {html.escape(state)}</text>')
        rack_parts.append(f'<text x="{rx+66}" y="{uy+44}" class="u-lbl">{html.escape(label)}</text>')
        rack_parts.append(f'<circle cx="{rx+rw-32}" cy="{uy+29}" r="4" fill="{c[led_key]}" class="led led-{i}"/>')

    rack_parts.append(f'<text x="{rx}" y="{ry+rh+24}" class="caption">fig. 1 · bare-metal rack · 30+ services</text>')
    rack_parts.append(
        f'<circle cx="{rx+4}" cy="{ry+rh+40}" r="3.2" fill="{c["green"]}"/>'
        f'<text x="{rx+14}" y="{ry+rh+44}" class="caption-dim">online · 47.37°N 8.54°E · CET</text>'
    )

    tx_left, tx_right = 320, 872
    y = 78
    right_parts = []
    for kind, k, v in rows:
        if kind == "gap":
            y += 12
            continue
        if kind == "section":
            right_parts.append(f'<text x="{tx_left}" y="{y}" class="sec">{html.escape(k)}</text>')
            right_parts.append(f'<text x="{tx_right}" y="{y}" text-anchor="end" class="sec-tag">{html.escape(v)}</text>')
            right_parts.append(f'<line x1="{tx_left}" y1="{y+8}" x2="{tx_right}" y2="{y+8}" stroke="{c["rule"]}" stroke-width="1"/>')
            y += 28
            continue

        val_cls = "val-hi" if kind == "kv_hi" else "val"
        key_text = f"{k}:"
        k_end = tx_left + int(len(key_text) * 8.6) + 12
        v_start = tx_right - int(len(v) * 8.6) - 14
        right_parts.append(f'<text x="{tx_left}" y="{y}" class="key">{html.escape(key_text)}</text>')
        if v_start > k_end + 14:
            right_parts.append(
                f'<line x1="{k_end}" y1="{y-4}" x2="{v_start}" y2="{y-4}" stroke="{c["rule"]}" stroke-width="1" stroke-dasharray="2 5"/>'
            )
        right_parts.append(f'<text x="{tx_right}" y="{y}" text-anchor="end" class="{val_cls}">{html.escape(v)}</text>')
        y += 24

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Saul O'Driscoll terminal profile card">
  <style>
    text {{
      font-family: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    }}
    .chrome-title {{ font-size: 12px; fill: {c["muted"]}; }}
    .u-num {{ font-size: 10.5px; fill: {c["rack_sub"]}; letter-spacing: 0.4px; }}
    .u-lbl {{ font-size: 13px; fill: {c["rack_label"]}; font-weight: 600; }}
    .caption {{ font-size: 11px; fill: {c["rack_sub"]}; }}
    .caption-dim {{ font-size: 11px; fill: {c["muted"]}; }}
    .sec {{ font-size: 14px; fill: {c["title"]}; font-weight: 700; }}
    .sec-tag {{ font-size: 11.5px; fill: {c["muted"]}; }}
    .key {{ font-size: 13.5px; fill: {c["key"]}; font-weight: 600; }}
    .val {{ font-size: 13.5px; fill: {c["val"]}; }}
    .val-hi {{ font-size: 13.5px; fill: {c["val_hi"]}; font-weight: 700; }}
    @keyframes blink {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.35; }}
    }}
    .led-0 {{ animation: blink 4.2s ease-in-out infinite; }}
    .led-1 {{ animation: blink 5.1s ease-in-out 0.8s infinite; }}
    .led-2 {{ animation: blink 4.7s ease-in-out 1.6s infinite; }}
    .led-3 {{ animation: blink 3.6s ease-in-out 0.4s infinite; }}
  </style>

  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{c["panel"]}" stroke="{c["border"]}" stroke-width="1"/>
  <path d="M1 10.5 A9.5 9.5 0 0 1 10.5 1 H{W-10.5} A9.5 9.5 0 0 1 {W-1} 10.5 V38 H1 Z" fill="{c["chrome_bg"]}"/>
  <line x1="1" y1="38" x2="{W-1}" y2="38" stroke="{c["chrome_line"]}" stroke-width="1"/>

  <circle cx="22" cy="19.5" r="5" fill="{c["dot_r"]}" opacity="0.85"/>
  <circle cx="38" cy="19.5" r="5" fill="{c["dot_y"]}" opacity="0.85"/>
  <circle cx="54" cy="19.5" r="5" fill="{c["dot_g"]}" opacity="0.85"/>
  <text x="{W//2}" y="23.5" text-anchor="middle" class="chrome-title">s04@zurich: ~</text>

  {"".join(rack_parts)}
  {"".join(right_parts)}
</svg>
'''


def main() -> None:
    telemetry = load_telemetry()
    rows = build_rows(telemetry)
    OUT.mkdir(parents=True, exist_ok=True)
    for mode in ("dark", "light"):
        (OUT / f"{mode}_mode.svg").write_text(render_svg(mode, rows), encoding="utf-8")


if __name__ == "__main__":
    main()
