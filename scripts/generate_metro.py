#!/usr/bin/env python3
"""Generate dual-theme Commit Metro SVG cards from live GitHub activity.

Features:
- Auto-discovers all public repositories (and private repos when GH_TOKEN/GITHUB_TOKEN is set).
- Deeply scans every discovered project repository: description, README summary fallback,
  package.json/pyproject framework tags, commit counts, latest commits, languages, and
  theme-aware project screenshots/thumbnails.
- Dynamically populates Commit Metro lines, dynamic Station Cards (scaling with new repos),
  12-month multi-year Timetable (including public vs. private breakdown), Service Log,
  Language Lines, Tech Toolbox, and About/Contact cards.
- Updates <!-- METRO-CARDS:START --> ... <!-- METRO-CARDS:END --> in README.md cleanly.
"""

from __future__ import annotations

import argparse
import base64
import calendar
import html
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from PIL import Image

USERNAME = "toffee4u"
DISPLAY_NAME = "Ayush Raj"
TAGLINE = "18 y/o · Full-Stack Developer · Bihar, India"
BIO_LINES = [
    "Full-Stack Developer — Web Apps · Bots · APIs",
    "Focus: Modern UI, performance & automation",
    "Exploring: ML, Cloud + AI integrations",
]

TECH_STACK = [
    ("FRONTEND", "primary", ["HTML", "CSS", "Tailwind", "JavaScript", "TypeScript", "React", "Next.js"]),
    ("BACKEND", "accent", ["Node.js", "PHP", "Python", "Express"]),
    ("DATABASES", "orange", ["PostgreSQL", "MySQL", "SQLite"]),
    ("TOOLS", "purple", ["Git", "GitHub", "Postman", "Vercel", "Linux", "Docker"]),
]

ABOUT_BULLETS = [
    "Full-Stack Developer (18 y/o)",
    "Builds Web Apps • Bots • APIs",
    "Based in Bihar, India",
    "Love modern UI, performance & automation",
    "Exploring ML, Cloud + AI integrations",
]

FONT_SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Helvetica Neue',sans-serif"
FONT_MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0d1117",
        "card": "#11161d",
        "border": "#262c36",
        "thumb_border": "#3d444d",
        "track": "#3d444d",
        "text": "#f0f6fc",
        "muted": "#9198a1",
        "accent": "#3fb950",
        "primary": "#3178c6",
        "amber": "#d29922",
        "orange": "#DA5B0B",
        "purple": "#8957e5",
        "train_fill": "#f0f6fc",
        "heatmap": ["#151b23", "#163659", "#22548b", "#3178c6", "#79a7da"],
        "langs": {
            "Python": ("#3572A5", "#ffffff"),
            "JavaScript": ("#f1e05a", "#1f2328"),
            "Jupyter Notebook": ("#DA5B0B", "#ffffff"),
            "CSS": ("#663399", "#ffffff"),
            "TypeScript": ("#3178c6", "#ffffff"),
            "Markdown": ("#7795cb", "#ffffff"),
            "HTML": ("#e34c26", "#ffffff"),
            "PHP": ("#4F5D95", "#ffffff"),
            "Shell": ("#89e051", "#1f2328"),
            "Go": ("#00ADD8", "#ffffff"),
            "Rust": ("#dea584", "#1f2328"),
            "Java": ("#b07219", "#ffffff"),
            "C++": ("#f34b7d", "#ffffff"),
            "Dockerfile": ("#384d54", "#ffffff"),
        },
    },
    "light": {
        "bg": "#ffffff",
        "card": "#ffffff",
        "border": "#e4e8ec",
        "thumb_border": "#d1d9e0",
        "track": "#d1d9e0",
        "text": "#1f2328",
        "muted": "#59636e",
        "accent": "#1a7f37",
        "primary": "#3178c6",
        "amber": "#9a6700",
        "orange": "#DA5B0B",
        "purple": "#663399",
        "train_fill": "#1f2328",
        "heatmap": ["#f6f8fa", "#ccddf1", "#8eb5e0", "#3178c6", "#22548b"],
        "langs": {
            "Python": ("#3572A5", "#ffffff"),
            "JavaScript": ("#9d923b", "#ffffff"),
            "Jupyter Notebook": ("#DA5B0B", "#ffffff"),
            "CSS": ("#563d7c", "#ffffff"),
            "TypeScript": ("#3178c6", "#ffffff"),
            "Markdown": ("#083fa1", "#ffffff"),
            "HTML": ("#e34c26", "#ffffff"),
            "PHP": ("#4F5D95", "#ffffff"),
            "Shell": ("#2c7a3f", "#ffffff"),
            "Go": ("#00ADD8", "#ffffff"),
            "Rust": ("#9e5b32", "#ffffff"),
            "Java": ("#b07219", "#ffffff"),
            "C++": ("#c92a5d", "#ffffff"),
            "Dockerfile": ("#384d54", "#ffffff"),
        },
    },
}

ICON_PATHS: dict[str, str] = {
    "python": (
        "M11.858 0c-.978.005-1.913.088-2.736.234C6.7.662 6.26 1.558 6.26 3.21v2.182h5.725v.727H4.111"
        "c-1.664 0-3.121 1-3.577 2.903-.526 2.181-.549 3.542 0 5.82.407 1.694 1.379 2.902 3.043 2.902"
        "h1.969v-2.616c0-1.89 1.635-3.557 3.576-3.557h5.72c1.591 0 2.862-1.31 2.862-2.91v-5.45"
        "c0-1.553-1.309-2.718-2.863-2.977A18 18 0 0 0 11.858 0M8.762 1.755c.591 0 1.074.491 1.074 1.095"
        " 0 .601-.483 1.087-1.074 1.087A1.08 1.08 0 0 1 7.688 2.85c0-.604.48-1.095 1.074-1.095"
        "m9.656 4.364v2.543c0 1.971-1.671 3.63-3.577 3.63H9.122c-1.566 0-2.862 1.34-2.862 2.91v5.452"
        "c0 1.551 1.349 2.464 2.862 2.91 1.813.532 3.55.628 5.72 0 1.44-.418 2.862-1.258 2.862-2.91"
        "V18.47h-5.719v-.727h8.582c1.664 0 2.284-1.16 2.862-2.903.598-1.793.573-3.518 0-5.819"
        "-.41-1.656-1.196-2.903-2.862-2.903zm-3.216 13.807a1.08 1.08 0 0 1 1.074 1.088c0 .604-.48 1.094"
        "-1.074 1.094-.592 0-1.075-.49-1.075-1.094 0-.601.483-1.088 1.075-1.088"
    ),
    "javascript": (
        "M0 0h24v24H0V0zm22.034 18.276c-.175-1.095-.888-2.015-3.003-2.873-.736-.345-1.554-.585"
        "-1.797-1.14-.091-.33-.105-.51-.046-.705.15-.646.915-.84 1.515-.66.39.12.75.42.976.9"
        " 1.034-.676 1.034-.676 1.755-1.125-.27-.42-.404-.601-.586-.78-.63-.705-1.469-1.065-2.834-1.034"
        "l-.705.089c-.676.165-1.32.525-1.71 1.005-1.14 1.291-.811 3.541.569 4.471 1.365 1.02 3.361 1.244"
        " 3.616 2.205.24 1.17-.87 1.545-1.966 1.41-.811-.18-1.26-.586-1.755-1.336l-1.83 1.051"
        "c.21.48.45.689.81 1.109 1.74 1.756 6.09 1.666 6.871-1.004.029-.09.24-.705.074-1.65l.046.067z"
        "m-8.983-7.245h-2.248c0 1.938-.009 3.864-.009 5.805 0 1.232.063 2.363-.138 2.711-.33.689"
        "-1.18.601-1.566.48-.396-.196-.597-.466-.83-.855-.063-.105-.11-.196-.127-.196l-1.825 1.125"
        "c.305.63.75 1.172 1.324 1.517.855.51 2.004.675 3.207.405.783-.226 1.458-.691 1.811-1.411"
        ".51-.93.402-2.07.397-3.346.012-2.054 0-4.109 0-6.179l.004-.056z"
    ),
    "jupyter": (
        "M7.157 22.201A1.784 1.799 0 0 1 5.374 24a1.784 1.799 0 0 1-1.784-1.799 1.784 1.799 0 0 1"
        " 1.784-1.799 1.784 1.799 0 0 1 1.783 1.799zM20.582 1.427a1.415 1.427 0 0 1-1.415 1.428"
        " 1.415 1.427 0 0 1-1.416-1.428A1.415 1.427 0 0 1 19.167 0a1.415 1.427 0 0 1 1.415 1.427z"
        "M4.992 3.336A1.047 1.056 0 0 1 3.946 4.39a1.047 1.056 0 0 1-1.047-1.055A1.047 1.056 0 0 1"
        " 3.946 2.28a1.047 1.056 0 0 1 1.046 1.056zm7.336 1.517c3.769 0 7.06 1.38 8.768 3.424"
        "a9.363 9.363 0 0 0-3.393-4.547 9.238 9.238 0 0 0-5.377-1.728A9.238 9.238 0 0 0 6.95 3.73"
        "a9.363 9.363 0 0 0-3.394 4.547c1.713-2.04 5.004-3.424 8.772-3.424zm.001 13.295c-3.768 0"
        "-7.06-1.381-8.768-3.425a9.363 9.363 0 0 0 3.394 4.547A9.238 9.238 0 0 0 12.33 21a9.238 9.238"
        " 0 0 0 5.377-1.729 9.363 9.363 0 0 0 3.393-4.547c-1.712 2.044-5.003 3.425-8.772 3.425Z"
    ),
    "css": (
        "M0 0v20.16A3.84 3.84 0 0 0 3.84 24h16.32A3.84 3.84 0 0 0 24 20.16V3.84A3.84 3.84 0 0 0"
        " 20.16 0Zm14.256 13.08c1.56 0 2.28 1.08 2.304 2.64h-1.608c.024-.288-.048-.6-.144-.84"
        "-.096-.192-.288-.264-.552-.264-.456 0-.696.264-.696.84-.024.576.288.888.768 1.08"
        ".72.288 1.608.744 1.92 1.296q.432.648.432 1.656c0 1.608-.912 2.592-2.496 2.592-1.656 0"
        "-2.4-1.032-2.424-2.688h1.68c0 .792.264 1.176.792 1.176.264 0 .456-.072.552-.24.192-.312"
        ".24-1.176-.048-1.512-.312-.408-.912-.6-1.32-.816q-.828-.396-1.224-.936c-.24-.36-.36-.888"
        "-.36-1.536 0-1.44.936-2.472 2.424-2.448m5.4 0c1.584 0 2.304 1.08 2.328 2.64h-1.608"
        "c0-.288-.048-.6-.168-.84-.096-.192-.264-.264-.528-.264-.48 0-.72.264-.72.84s.288.888"
        ".792 1.08c.696.288 1.608.744 1.92 1.296.264.432.408.984.408 1.656.024 1.608-.888 2.592"
        "-2.472 2.592-1.68 0-2.424-1.056-2.448-2.688h1.68c0 .744.264 1.176.792 1.176.264 0"
        " .456-.072.552-.24.216-.312.264-1.176-.048-1.512-.288-.408-.888-.6-1.32-.816-.552-.264"
        "-.96-.576-1.2-.936s-.36-.888-.36-1.536c-.024-1.44.912-2.472 2.4-2.448m-11.031.018"
        "c.711-.006 1.419.198 1.839.63.432.432.672 1.128.648 1.992H9.336c.024-.456-.096-.792"
        "-.432-.96-.312-.144-.768-.048-.888.24-.12.264-.192.576-.168.864v3.504c0 .744.264 1.128"
        ".768 1.128a.65.65 0 0 0 .552-.264c.168-.24.192-.552.168-.84h1.776c.096 1.632-.984 2.712"
        "-2.568 2.688-1.536 0-2.496-.864-2.472-2.472v-4.032c0-.816.24-1.44.696-1.848.432-.408"
        " 1.146-.624 1.857-.63"
    ),
    "typescript": (
        "M1.125 0C.502 0 0 .502 0 1.125v21.75C0 23.498.502 24 1.125 24h21.75c.623 0 1.125-.502"
        " 1.125-1.125V1.125C24 .502 23.498 0 22.875 0zm17.363 9.75c.612 0 1.154.037 1.627.111"
        "a6.38 6.38 0 0 1 1.306.34v2.458a3.95 3.95 0 0 0-.643-.361 5.093 5.093 0 0 0-.717-.26"
        " 5.453 5.453 0 0 0-1.426-.2c-.3 0-.573.028-.819.086a2.1 2.1 0 0 0-.623.242c-.17.104"
        "-.3.229-.393.374a.888.888 0 0 0-.14.49c0 .196.053.373.156.529.104.156.252.304.443.444"
        "s.423.276.696.41c.273.135.582.274.926.416.47.197.892.407 1.266.628.374.222.695.473"
        ".963.753.268.279.472.598.614.957.142.359.214.776.214 1.253 0 .657-.125 1.21-.373 1.656"
        "a3.033 3.033 0 0 1-1.012 1.085 4.38 4.38 0 0 1-1.487.596c-.566.12-1.163.18-1.79.18"
        "a9.916 9.916 0 0 1-1.84-.164 5.544 5.544 0 0 1-1.512-.493v-2.63a5.033 5.033 0 0 0"
        " 3.237 1.2c.333 0 .624-.03.872-.09.249-.06.456-.144.623-.25.166-.108.29-.234.373-.38"
        "a1.023 1.023 0 0 0-.074-1.089 2.12 2.12 0 0 0-.537-.5 5.597 5.597 0 0 0-.807-.444"
        " 27.72 27.72 0 0 0-1.007-.436c-.918-.383-1.602-.852-2.053-1.405-.45-.553-.676-1.222"
        "-.676-2.005 0-.614.123-1.141.369-1.582.246-.441.58-.804 1.004-1.089a4.494 4.494 0 0 1"
        " 1.47-.629 7.536 7.536 0 0 1 1.77-.201zm-15.113.188h9.563v2.166H9.506v9.646H6.789"
        "v-9.646H3.375z"
    ),
    "markdown": (
        "M22.27 19.385H1.73A1.73 1.73 0 010 17.655V6.345a1.73 1.73 0 011.73-1.73h20.54"
        "A1.73 1.73 0 0124 6.345v11.308a1.73 1.73 0 01-1.73 1.731zM5.769 15.923v-4.5"
        "l2.308 2.885 2.307-2.885v4.5h2.308V8.078h-2.308l-2.307 2.885-2.308-2.885H3.46v7.847z"
        "M21.232 12h-2.309V8.077h-2.307V12h-2.308l3.461 4.039z"
    ),
    "html5": (
        "M1.5 0h21l-1.91 21.563L11.977 24l-8.564-2.438L1.5 0zm7.031 9.75l-.232-2.718"
        " 10.059.003.23-2.622L5.412 4.41l.698 8.01h9.126l-.326 3.426-2.91.804-2.955-.81"
        "-.188-2.11H6.248l.33 4.171L12 19.351l5.379-1.443.744-8.157H8.531z"
    ),
    "docker": (
        "M13.983 11.078h2.119a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.119"
        "a.185.185 0 00-.185.185v1.888c0 .102.083.185.185.185m-2.954-5.43h2.118a.186.186 0 00"
        ".186-.186V3.574a.186.186 0 00-.186-.185h-2.118a.185.185 0 00-.185.185v1.888c0 .102"
        ".082.185.185.185m0 2.716h2.118a.187.187 0 00.186-.186V6.29a.186.186 0 00-.186-.185"
        "h-2.118a.185.185 0 00-.185.185v1.887c0 .102.082.185.185.186m-2.93 0h2.12a.186.186"
        " 0 00.184-.186V6.29a.185.185 0 00-.185-.185H8.1a.185.185 0 00-.185.185v1.887c0 .102"
        ".083.185.185.186m-2.964 0h2.119a.186.186 0 00.185-.186V6.29a.185.185 0 00-.185-.185"
        "H5.136a.186.186 0 00-.186.185v1.887c0 .102.084.185.186.186m5.893 2.715h2.118"
        "a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.118a.185.185 0 00-.185.185"
        "v1.888c0 .102.082.185.185.185m-2.93 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00"
        "-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.083.185.185.185m-2.964 0h2.119"
        "a.185.185 0 00.185-.185V9.006a.185.185 0 00-.184-.186h-2.12a.186.186 0 00-.186.186"
        "v1.887c0 .102.084.185.186.185m-2.92 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00"
        "-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.082.185.185.185M23.763 9.89"
        "c-.065-.051-.672-.51-1.954-.51-.338.001-.676.03-1.01.087-.248-1.7-1.653-2.53-1.716-2.566"
        "l-.344-.199-.226.327c-.284.438-.49.922-.612 1.43-.23.97-.09 1.882.403 2.661-.595.332"
        "-1.55.413-1.744.42H.751a.751.751 0 00-.75.748 11.376 11.376 0 00.692 4.062c.545 1.428"
        " 1.355 2.48 2.41 3.124 1.18.723 3.1 1.137 5.275 1.137.983.003 1.963-.086 2.93-.266"
        "a12.248 12.248 0 003.823-1.389c.98-.567 1.86-1.288 2.61-2.136 1.252-1.418 1.998-2.997"
        " 2.553-4.4h.221c1.372 0 2.215-.549 2.68-1.009.309-.293.55-.65.707-1.046l.098-.288Z"
    ),
    "github": (
        "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577"
        " 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7"
        "c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305"
        " 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38"
        " 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405"
        " 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176"
        ".765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22"
        " 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297"
        "c0-6.627-5.373-12-12-12"
    ),
}

LANG_ICON_MAP = {
    "Python": "python",
    "JavaScript": "javascript",
    "Jupyter Notebook": "jupyter",
    "CSS": "css",
    "TypeScript": "typescript",
    "Markdown": "markdown",
    "HTML": "html5",
    "Dockerfile": "docker",
    "PHP": "github",
    "Shell": "github",
    "Go": "github",
    "Rust": "github",
    "Java": "github",
    "C++": "github",
}

TECH_HINTS = [
    ("react", "React"),
    ("next", "Next.js"),
    ("vite", "Vite"),
    ("tailwind", "Tailwind"),
    ("typescript", "TypeScript"),
    ("fastapi", "FastAPI"),
    ("express", "Express"),
    ("lightgbm", "LightGBM"),
    ("shap", "SHAP"),
    ("scikit-learn", "Scikit-learn"),
    ("torch", "PyTorch"),
    ("katex", "KaTeX"),
    ("mermaid", "Mermaid"),
    ("playwright", "Playwright"),
    ("vitest", "Vitest"),
    ("zustand", "Zustand"),
    ("docker", "Docker"),
]


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def http_request(
    url: str,
    token: str | None = None,
    accept: str | None = None,
    extra_headers: dict[str, str] | None = None,
    retries: int = 3,
) -> tuple[bytes, Any]:
    headers = {"User-Agent": "CommitMetroGenerator/3.1"}
    if accept:
        headers["Accept"] = accept
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.read(), resp.headers
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                last_err = exc
                time.sleep(0.8 * (attempt + 1))
                continue
            raise
        except Exception as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(0.8 * (attempt + 1))
                continue
            raise
    raise last_err or RuntimeError(f"Request failed: {url}")


def http_get_bytes(
    url: str,
    token: str | None = None,
    accept: str | None = None,
    extra_headers: dict[str, str] | None = None,
) -> bytes:
    raw, _ = http_request(url, token=token, accept=accept, extra_headers=extra_headers)
    return raw


def http_get_json(url: str, token: str | None = None) -> tuple[Any, Any]:
    raw, headers = http_request(url, token=token, accept="application/vnd.github+json")
    return json.loads(raw.decode("utf-8")), headers


def image_bytes_to_data_uri(raw: bytes, size: tuple[int, int] | None = None, fmt: str = "JPEG") -> str:
    img = Image.open(io.BytesIO(raw))
    if size is not None:
        img = img.convert("RGB")
        bg = Image.new("RGB", size, (255, 255, 255))
        copy = img.copy()
        copy.thumbnail(size, Image.Resampling.LANCZOS)
        ox = (size[0] - copy.width) // 2
        oy = (size[1] - copy.height) // 2
        bg.paste(copy, (ox, oy))
        img = bg
    buf = io.BytesIO()
    if fmt.upper() == "PNG":
        img.save(buf, format="PNG", optimize=True)
        mime = "image/png"
    else:
        img.convert("RGB").save(buf, format="JPEG", quality=88, optimize=True)
        mime = "image/jpeg"
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def parse_year_contributions(username: str, year: int, today_str: str) -> dict[str, Any]:
    url = f"https://github.com/users/{username}/contributions?from={year}-01-01&to={year}-12-31"
    html_text = http_get_bytes(url).decode("utf-8")

    cells: list[tuple[str, int, int, int, str]] = []
    for m in re.finditer(r"<td\b([^>]*)>", html_text):
        attrs = m.group(1)
        dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
        im = re.search(r'id="(contribution-day-component-(\d+)-(\d+))"', attrs)
        lm = re.search(r'data-level="(\d)"', attrs)
        if dm and im and lm:
            cells.append((dm.group(1), int(im.group(2)), int(im.group(3)), int(lm.group(1)), im.group(1)))

    tips: dict[str, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="(contribution-day-component-[^"]+)"[^>]*>([^<]+)</tool-tip>',
        html_text,
    ):
        txt = m.group(2).strip()
        if txt.startswith("No contributions"):
            tips[m.group(1)] = 0
        else:
            cm = re.match(r"(\d+)\s+contribution", txt)
            tips[m.group(1)] = int(cm.group(1)) if cm else 0

    records = sorted([(d, row, col, lvl, tips.get(cid, 0)) for d, row, col, lvl, cid in cells])
    grid: dict[tuple[int, int], tuple[int, int, str]] = {}
    month_cols: dict[int, int] = {}
    active_days = 0
    total = 0
    best_streak = 0
    cur_streak = 0
    peak_day = ("", 0)

    for d, row, col, lvl, count in records:
        if d > today_str:
            grid[(col, row)] = (0, 0, d)
            continue
        grid[(col, row)] = (lvl, count, d)
        if d.startswith(f"{year}-"):
            m_num = int(d[5:7])
            if m_num not in month_cols:
                month_cols[m_num] = col
            total += count
            if count > 0:
                active_days += 1
                cur_streak += 1
                best_streak = max(best_streak, cur_streak)
            else:
                cur_streak = 0
            if count > peak_day[1]:
                peak_day = (d, count)

    cols = max((r[2] for r in records), default=52) + 1
    return {
        "year": year,
        "records": [r for r in records if r[0] <= today_str],
        "grid": grid,
        "cols": cols,
        "month_cols": month_cols,
        "total": total,
        "active_days": active_days,
        "best_streak": best_streak,
        "peak_day": peak_day,
    }


def fetch_monthly_private_breakdown(
    username: str,
    years_data: dict[int, dict[str, Any]],
    today: date,
) -> dict[str, Any]:
    per_year_private: dict[int, int] = defaultdict(int)
    per_year_public: dict[int, int] = defaultdict(int)
    private_events: list[dict[str, Any]] = []

    active_months: set[tuple[int, int]] = set()
    for yr, yd in years_data.items():
        for d, _, _, _, cnt in yd.get("records", []):
            if cnt > 0 and d.startswith(f"{yr}-"):
                active_months.add((yr, int(d[5:7])))

    for yr, m in sorted(active_months):
        if yr == today.year and m > today.month:
            continue
        last_day = calendar.monthrange(yr, m)[1]
        if yr == today.year and m == today.month:
            last_day = today.day
        url = (
            f"https://github.com/{username}?action=show&controller=profiles"
            f"&from={yr}-{m:02d}-01&tab=contributions&to={yr}-{m:02d}-{last_day:02d}&user_id={username}"
        )
        try:
            html_text = http_get_bytes(url, extra_headers={"X-Requested-With": "XMLHttpRequest"}).decode("utf-8")
        except Exception:
            continue

        idx = html_text.find("Contribution activity")
        if idx == -1:
            continue
        sub = html_text[idx:]
        end = sub.find("Show more activity")
        if end != -1:
            sub = sub[:end]
        clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sub)).strip()

        priv_match = re.search(
            r"([\d,]+)\s+contributions?\s+in\s+private\s+repositories(?:\s+([A-Za-z]{3}\s+\d+(?:\s+[–-]\s+[A-Za-z]{3}\s+\d+)?))?",
            clean,
        )
        if priv_match:
            p_cnt = int(priv_match.group(1).replace(",", ""))
            date_span = (priv_match.group(2) or f"{MONTH_NAMES[m - 1]}").replace("–", "-")
            per_year_private[yr] += p_cnt
            private_events.append(
                {
                    "repo": "private",
                    "private": True,
                    "sha": "PRIV",
                    "date": f"{yr}-{m:02d}-{last_day:02d}T23:59:59Z",
                    "date_label": date_span,
                    "count": p_cnt,
                    "message": f"{p_cnt:,} contributions in private repositories",
                }
            )

        pub_commits = re.search(r"Created\s+([\d,]+)\s+commits?\s+in\s+\d+\s+repositor", clean)
        if pub_commits:
            per_year_public[yr] += int(pub_commits.group(1).replace(",", ""))
        created_repos = re.findall(r"Created\s+(\d+)\s+repositor|First repository", clean)
        for cr in created_repos:
            per_year_public[yr] += int(cr) if cr else 1

    private_events.sort(key=lambda x: x["date"], reverse=True)
    return {
        "per_year_private": dict(per_year_private),
        "per_year_public": dict(per_year_public),
        "private_events": private_events,
    }


def fetch_contributions(username: str) -> dict[str, Any]:
    today = date.today()
    today_str = today.isoformat()
    cur_year = today.year

    years_data: dict[int, dict[str, Any]] = {}
    for yr in range(cur_year - 2, cur_year + 1):
        try:
            yd = parse_year_contributions(username, yr, today_str)
            if yd["total"] > 0 or yr >= cur_year - 1:
                years_data[yr] = yd
        except Exception:
            pass

    by_date: dict[str, int] = {}
    for yr in sorted(years_data):
        for d, _, _, _, cnt in years_data[yr]["records"]:
            by_date[d] = cnt

    sorted_days = sorted(by_date.items())
    longest_streak = 0
    cur = 0
    peak_all = ("", 0)
    for d, cnt in sorted_days:
        if cnt > 0:
            cur += 1
            longest_streak = max(longest_streak, cur)
        else:
            cur = 0
        if cnt > peak_all[1]:
            peak_all = (d, cnt)

    rev = list(reversed(sorted_days))
    idx = 1 if rev and rev[0][1] == 0 else 0
    current_streak = 0
    for _, cnt in rev[idx:]:
        if cnt > 0:
            current_streak += 1
        else:
            break

    breakdown = fetch_monthly_private_breakdown(username, years_data, today)
    per_year_private: dict[int, int] = {}
    per_year_public: dict[int, int] = {}
    for yr, yd in years_data.items():
        priv = min(yd["total"], breakdown["per_year_private"].get(yr, 0))
        pub = max(0, yd["total"] - priv)
        per_year_private[yr] = priv
        per_year_public[yr] = pub

    all_time_total = sum(yd["total"] for yd in years_data.values())
    all_time_private = sum(per_year_private.values())
    all_time_public = max(0, all_time_total - all_time_private)

    return {
        "years": years_data,
        "current_year": cur_year,
        "prev_year": cur_year - 1,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "all_time_total": all_time_total,
        "all_time_private": all_time_private,
        "all_time_public": all_time_public,
        "per_year_private": per_year_private,
        "per_year_public": per_year_public,
        "private_events": breakdown["private_events"],
        "peak_all": peak_all,
    }


def fetch_repo_commit_count(full_name: str, token: str | None) -> int:
    try:
        commits, headers = http_get_json(
            f"https://api.github.com/repos/{full_name}/commits?per_page=1",
            token=token,
        )
        link = headers.get("Link") or headers.get("link") or ""
        m = re.search(r'[?&]page=(\d+)>;\s*rel="last"', link)
        if m:
            return int(m.group(1))
        return len(commits)
    except urllib.error.HTTPError:
        return 0


def fetch_atom_commits(full_name: str, repo_name: str, branch: str = "main") -> list[dict[str, Any]]:
    for br in (branch, "main", "master"):
        try:
            xml_bytes = http_get_bytes(f"https://github.com/{full_name}/commits/{br}.atom")
            break
        except urllib.error.HTTPError:
            continue
    else:
        return []
    root = ET.fromstring(xml_bytes)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns)[:15]:
        eid = entry.findtext("a:id", default="", namespaces=ns)
        sha = eid.rsplit("/", 1)[-1][:7] if "/" in eid else "0000000"
        title = (entry.findtext("a:title", default="", namespaces=ns) or "").strip()
        updated = entry.findtext("a:updated", default="", namespaces=ns).strip()
        out.append(
            {
                "repo": repo_name,
                "full_name": full_name,
                "private": False,
                "sha": sha,
                "date": updated,
                "date_label": format_short_date(updated) if updated else "",
                "message": title,
            }
        )
    return out


def fetch_raw_text(full_name: str, branch: str, rel_path: str, token: str | None) -> str | None:
    try:
        url = f"https://raw.githubusercontent.com/{full_name}/{branch}/{rel_path.lstrip('/')}"
        return http_get_bytes(url, token=token).decode("utf-8", errors="replace")
    except Exception:
        return None


def extract_readme_summary(md: str) -> str:
    for line in md.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "<", "!", "[", ">", "---", "```", "|")):
            continue
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"[*_`]+", "", s).strip()
        if len(s) >= 24:
            return s
    return ""


def score_image_path(path: str) -> tuple[int, int]:
    low = path.lower()
    if not low.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return (-1, 0)
    if any(skip in low for skip in ("node_modules", "dist/", "favicon", "apple-touch", "icon-")):
        return (-1, 0)
    score = 10
    for weight, kw in (
        (60, "workspace"),
        (55, "dashboard"),
        (50, "evaluation"),
        (45, "screenshot"),
        (40, "preview"),
        (35, "demo"),
        (30, "studio"),
        (25, "banner"),
        (20, "hero"),
        (15, "figure"),
        (10, "example"),
    ):
        if kw in low:
            score += weight
    return (score, -len(path))


def scan_repo_details(repo: dict[str, Any], token: str | None) -> dict[str, Any]:
    """Deep-scan a discovered repository for summary, stack tags, and dark/light thumbnails."""
    full_name = repo["full_name"]
    branch = repo.get("default_branch") or "main"
    is_private = bool(repo.get("private", False))
    desc = (repo.get("description") or "").strip()

    readme_txt = fetch_raw_text(full_name, branch, "README.md", token if is_private else None)
    pkg_txt = fetch_raw_text(full_name, branch, "package.json", token if is_private else None)
    req_txt = fetch_raw_text(full_name, branch, "requirements.txt", token if is_private else None)
    pyproj_txt = fetch_raw_text(full_name, branch, "pyproject.toml", token if is_private else None)

    summary = desc
    if not summary and pkg_txt:
        try:
            summary = (json.loads(pkg_txt).get("description") or "").strip()
        except Exception:
            pass
    if not summary and readme_txt:
        summary = extract_readme_summary(readme_txt)
    if not summary:
        summary = "Full-stack build & engineering project."

    # Clean redundant repo-name prefixes like "Lipi — " or "Syght is "
    for pfx in (f"{repo['name']} — ", f"{repo['name']} - ", f"{repo['name']} is an ", f"{repo['name']} is a ", f"{repo['name']} is "):
        if summary.lower().startswith(pfx.lower()):
            summary = summary[len(pfx) :]
            if summary:
                summary = summary[0].upper() + summary[1:]
            break

    # Detect stack tags from dependencies and topics
    corpus = " ".join(x for x in (pkg_txt, req_txt, pyproj_txt) if x).lower()
    tags: list[str] = list(repo.get("topics") or [])
    for key, label in TECH_HINTS:
        if key in corpus and label not in tags:
            tags.append(label)

    thumb_dark = None
    thumb_light = None

    if repo["name"] != USERNAME:
        tree_paths: list[str] = []
        try:
            tree_json, _ = http_get_json(
                f"https://api.github.com/repos/{full_name}/git/trees/{branch}?recursive=1",
                token=token,
            )
            tree_paths = [item["path"] for item in tree_json.get("tree", []) if item.get("type") == "blob"]
        except Exception:
            if readme_txt:
                tree_paths = re.findall(r'(?:src="|!\[[^\]]*\]\()([^"\)\s]+\.(?:png|jpg|jpeg|webp))', readme_txt, re.I)

        candidates = sorted(
            [p for p in tree_paths if score_image_path(p)[0] > 0],
            key=score_image_path,
            reverse=True,
        )
        if candidates:
            dark_cand = next((c for c in candidates if "dark" in c.lower()), candidates[0])
            light_cand = next((c for c in candidates if "light" in c.lower()), dark_cand)
            try:
                raw_d = http_get_bytes(
                    f"https://raw.githubusercontent.com/{full_name}/{branch}/{dark_cand.lstrip('/')}",
                    token=token if is_private else None,
                )
                thumb_dark = image_bytes_to_data_uri(raw_d, size=(288, 144), fmt="JPEG")
            except Exception:
                pass
            if light_cand == dark_cand:
                thumb_light = thumb_dark
            else:
                try:
                    raw_l = http_get_bytes(
                        f"https://raw.githubusercontent.com/{full_name}/{branch}/{light_cand.lstrip('/')}",
                        token=token if is_private else None,
                    )
                    thumb_light = image_bytes_to_data_uri(raw_l, size=(288, 144), fmt="JPEG")
                except Exception:
                    thumb_light = thumb_dark

    return {
        "summary": summary,
        "tags": tags[:4],
        "homepage": (repo.get("homepage") or "").strip(),
        "thumb_dark": thumb_dark,
        "thumb_light": thumb_light,
    }


def fetch_all_repos(url: str, token: str | None) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        sep = "&" if "?" in url else "?"
        batch, _ = http_get_json(f"{url}{sep}page={page}", token=token)
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return [r for r in repos if not r.get("fork")]


def fetch_github_data(
    username: str,
    token: str | None = None,
    snapshot_path: Path | None = None,
) -> dict[str, Any]:
    authenticated = False
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8")) if snapshot_path and snapshot_path.exists() else None

    try:
        if token:
            try:
                profile, _ = http_get_json("https://api.github.com/user", token=token)
                authenticated = profile.get("login", "").lower() == username.lower()
            except urllib.error.HTTPError:
                profile, _ = http_get_json(f"https://api.github.com/users/{username}", token=token)
        else:
            profile, _ = http_get_json(f"https://api.github.com/users/{username}")

        repos_url = (
            "https://api.github.com/user/repos?visibility=all&affiliation=owner&per_page=100&sort=pushed"
            if authenticated
            else f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed"
        )
        repos = fetch_all_repos(repos_url, token=token)

        lang_totals: dict[str, int] = defaultdict(int)
        commits_all: list[dict[str, Any]] = []
        repo_commit_counts: dict[str, int] = {}
        repo_langs: dict[str, dict[str, int]] = {}
        repo_details: dict[str, dict[str, Any]] = {}

        for repo in repos:
            full_name = repo["full_name"]
            name = repo["name"]
            is_private = bool(repo.get("private", False))

            langs, _ = http_get_json(repo["languages_url"], token=token)
            repo_langs[name] = langs
            for lang, size in langs.items():
                lang_totals[lang] += int(size)

            repo_commit_counts[name] = fetch_repo_commit_count(full_name, token=token)
            repo_details[name] = scan_repo_details(repo, token=token)

            try:
                commits, _ = http_get_json(
                    f"https://api.github.com/repos/{full_name}/commits?per_page=15",
                    token=token,
                )
                for c in commits:
                    msg = (c["commit"]["message"] or "").splitlines()[0].strip()
                    dt_iso = c["commit"]["author"]["date"]
                    commits_all.append(
                        {
                            "repo": name,
                            "full_name": full_name,
                            "private": is_private,
                            "sha": c["sha"][:7],
                            "date": dt_iso,
                            "date_label": format_short_date(dt_iso),
                            "message": msg,
                        }
                    )
            except urllib.error.HTTPError:
                pass
    except urllib.error.HTTPError as exc:
        if exc.code != 403 or not snapshot:
            raise
        profile = snapshot["profile"]
        repos = snapshot["repos"]
        repo_langs = snapshot["repo_langs"]
        repo_commit_counts = snapshot["repo_commit_counts"]
        repo_details = snapshot.get("repo_details") or {
            r["name"]: scan_repo_details(r, token=None) for r in repos
        }
        lang_totals = defaultdict(int)
        for langs in repo_langs.values():
            for lang, size in langs.items():
                lang_totals[lang] += int(size)
        commits_all = []
        for repo in repos:
            commits_all.extend(
                fetch_atom_commits(repo["full_name"], repo["name"], repo.get("default_branch", "main"))
            )

    commits_all.sort(key=lambda x: x["date"], reverse=True)
    contributions = fetch_contributions(username)

    avatar_raw = http_get_bytes(f"{profile['avatar_url']}&s=200")
    avatar_uri = image_bytes_to_data_uri(avatar_raw, fmt="PNG")

    private_count = None
    if authenticated:
        private_count = profile.get("owned_private_repos")
        if private_count is None:
            private_count = profile.get("total_private_repos")
        if private_count is None:
            private_count = sum(1 for r in repos if r.get("private"))

    return {
        "authenticated": authenticated,
        "profile": profile,
        "public_repos": int(profile.get("public_repos", len([r for r in repos if not r.get("private")]))),
        "private_repos": private_count,
        "repos": repos,
        "repo_langs": repo_langs,
        "repo_details": repo_details,
        "lang_totals": dict(sorted(lang_totals.items(), key=lambda kv: kv[1], reverse=True)),
        "commits": commits_all,
        "repo_commit_counts": repo_commit_counts,
        "contributions": contributions,
        "avatar_uri": avatar_uri,
    }


def lang_style(theme: dict[str, Any], lang: str) -> tuple[str, str]:
    return theme["langs"].get(lang, (theme["primary"], "#ffffff"))


def symbol_def(icon_key: str) -> str:
    d = ICON_PATHS.get(icon_key)
    if not d:
        return ""
    return f'<symbol id="lg-{icon_key}" viewBox="0 0 24 24"><path d="{d}"/></symbol>'


def collect_symbols(keys: list[str]) -> str:
    seen: list[str] = []
    for k in keys:
        if k not in seen and k in ICON_PATHS:
            seen.append(k)
    return "".join(symbol_def(k) for k in seen)


def format_short_date(iso_str: str) -> str:
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    return dt.strftime("%b %d")


def format_ymd_short(ymd: str) -> str:
    if not ymd:
        return ""
    dt = datetime.strptime(ymd, "%Y-%m-%d")
    return dt.strftime("%b %d, %Y")


def build_metro_lines(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Build 4 animated metro lines dynamically from all discovered repositories & languages."""
    repos = data["repos"]
    repo_langs = data["repo_langs"]
    repo_details = data["repo_details"]
    priv_total = data["contributions"]["all_time_private"]

    slots = [
        {
            "path": "M150,110 L280,110 L440,270 L481,230 L850,230",
            "dur": "9s",
            "delay": "0s",
            "tbegin": "1.5s",
            "left": [(195, 110, True, 0.80), (255, 110, False, 0.90)],
            "right": [(575, 230, False, 1.02), (680, 230, True, 1.12), (785, 230, False, 1.22)],
        },
        {
            "path": "M150,170 L340,170 L440,270 L561,150 L850,150",
            "dur": "11s",
            "delay": "0.25s",
            "tbegin": "2.1s",
            "left": [(235, 170, False, 0.98)],
            "right": [(635, 150, False, 1.10), (765, 150, True, 1.20)],
        },
        {
            "path": "M150,380 L330,380 L440,270 L561,390 L850,390",
            "dur": "13s",
            "delay": "0.5s",
            "tbegin": "2.7s",
            "left": [(240, 380, True, 1.16)],
            "right": [(640, 390, False, 1.28), (770, 390, True, 1.38)],
        },
        {
            "path": "M150,440 L270,440 L440,270 L481,310 L850,310",
            "dur": "15s",
            "delay": "0.75s",
            "tbegin": "3.3s",
            "left": [(212, 440, True, 1.32)],
            "right": [(615, 310, True, 1.42), (755, 310, False, 1.50)],
        },
    ]

    # Pick top 4 languages across all repos (excluding CSS/HTML noise unless needed)
    major_langs = [
        lg for lg in data["lang_totals"] if lg not in {"CSS", "HTML"}
    ] + [lg for lg in data["lang_totals"] if lg in {"CSS", "HTML"}]
    for fallback in ("Python", "JavaScript", "TypeScript", "Markdown"):
        if len(major_langs) < 4 and fallback not in major_langs:
            major_langs.append(fallback)
    top_langs = major_langs[:4]

    # Sort repos by commit activity & recency so flagship builds come first
    ranked_repos = sorted(
        repos,
        key=lambda r: (
            0 if r["name"] == USERNAME else 1,
            data["repo_commit_counts"].get(r["name"], 0),
            r.get("pushed_at", ""),
        ),
        reverse=True,
    )

    lines = []
    used_extras: set[str] = set()
    for idx, lang in enumerate(top_langs):
        slot = slots[idx]
        coords = slot["left"] + slot["right"]

        # Repos that meaningfully use this language (>8% of repo bytes or primary language)
        matching: list[str] = []
        for r in ranked_repos:
            rname = r["name"]
            rlangs = repo_langs.get(rname, {})
            rtot = sum(rlangs.values()) or 1
            share = rlangs.get(lang, 0) / rtot
            if r.get("language") == lang or share >= 0.08 or (lang == "Markdown" and rname == USERNAME):
                lbl = f"priv:{rname}" if r.get("private") else rname
                if len(lbl) > 15:
                    lbl = lbl[:14] + "…"
                if lbl not in matching:
                    matching.append(lbl)

        # Pad remaining line stations with unique auto-detected tags from primary/major repos
        extras: list[str] = []
        for r in ranked_repos:
            if len(matching) + len(extras) >= len(coords):
                break
            rname = r["name"]
            rlangs = repo_langs.get(rname, {})
            rtot = sum(rlangs.values()) or 1
            share = rlangs.get(lang, 0) / rtot
            if r.get("language") == lang or share >= 0.15:
                for tag in repo_details.get(rname, {}).get("tags", []):
                    if len(matching) + len(extras) >= len(coords):
                        break
                    t_lbl = tag.lower().replace(" ", "_")
                    if t_lbl == lang.lower().replace(" ", "_"):
                        continue
                    if t_lbl not in matching and t_lbl not in extras and t_lbl not in used_extras:
                        extras.append(t_lbl)
                        used_extras.add(t_lbl)
        if idx == 3 and not data["authenticated"] and priv_total > 0:
            if len(matching) + len(extras) >= len(coords) and extras:
                extras[-1] = f"private ({priv_total:,})"
            else:
                extras.append(f"private ({priv_total:,})")
        if len(matching) + len(extras) < 2 and idx == 3 and USERNAME not in matching:
            extras.append(USERNAME)

        station_names = (matching + extras)[: len(coords)]
        if not station_names:
            station_names = [USERNAME]

        stops = []
        for s_idx, sname in enumerate(station_names):
            sx, sy, above, pop_d = coords[s_idx]
            stops.append((sx, sy, sname, above, pop_d))

        disp_lbl = "JUPYTER" if lang == "Jupyter Notebook" else lang.upper()
        lines.append(
            {
                "label": disp_lbl[:11],
                "icon": LANG_ICON_MAP.get(lang, "github"),
                "lang": lang,
                "path": slot["path"],
                "dur": slot["dur"],
                "delay": slot["delay"],
                "tbegin": slot["tbegin"],
                "stops": stops,
            }
        )
    return lines


def render_metro_map(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    lines = build_metro_lines(data)
    symbols = collect_symbols([ln["icon"] for ln in lines])
    paths_svg = []
    nodes_svg = []

    for idx, ln in enumerate(lines):
        stroke, pill_text = lang_style(t, ln["lang"])
        paths_svg.append(
            f'<path id="line{idx}" d="{ln["path"]}" fill="none" stroke="{stroke}" '
            f'stroke-width="9" stroke-linejoin="round" stroke-linecap="round" '
            f'class="draw" pathLength="1" style="animation-delay:{ln["delay"]}"/>'
        )
        for sx, sy, sname, above, pop_delay in ln["stops"]:
            ty = sy - 16 if above else sy + 26
            nodes_svg.append(
                f'<circle cx="{sx}" cy="{sy}" r="8" fill="{t["bg"]}" stroke="{stroke}" '
                f'stroke-width="4" class="pop" style="transform-origin:{sx}px {sy}px;'
                f'animation-delay:{pop_delay:.2f}s"/>'
                f'<text x="{sx}" y="{ty}" font-family="{FONT_SANS}" font-size="12" '
                f'font-weight="600" fill="{t["text"]}" text-anchor="middle">{esc(sname)}</text>'
            )

        pill_y = int(ln["path"].split(",")[1].split()[0])
        pill_w = max(72, round(len(ln["label"]) * 6.9 + 34))
        pill_x = 142 - pill_w
        nodes_svg.append(
            f'<rect x="{pill_x:.1f}" y="{pill_y - 12}" width="{pill_w:.1f}" height="24" '
            f'rx="12" fill="{stroke}"/>'
            f'<use href="#lg-{ln["icon"]}" x="{pill_x + 7:.1f}" y="{pill_y - 7}" '
            f'width="14" height="14" fill="{pill_text}"/>'
            f'<text x="{pill_x + 27:.1f}" y="{pill_y + 4}" font-family="{FONT_MONO}" '
            f'font-size="11" font-weight="700" fill="{pill_text}">{esc(ln["label"])}</text>'
        )
        nodes_svg.append(
            f'<g class="train"><rect x="-14" y="-7" width="28" height="14" rx="5" '
            f'fill="{t["train_fill"]}" stroke="{stroke}" stroke-width="3"/>'
            f'<animateMotion dur="{ln["dur"]}" begin="{ln["tbegin"]}" repeatCount="indefinite" rotate="auto">'
            f'<mpath href="#line{idx}" xlink:href="#line{idx}"/></animateMotion></g>'
        )

    handle = f"@{USERNAME}"
    handle_w = round(len(handle) * 8.4 + 24)
    handle_x = 440 - handle_w / 2
    aria = f"{DISPLAY_NAME} ({USERNAME}) commit metro map"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="880" height="500" viewBox="0 0 880 500" role="img" aria-label="{esc(aria)}">'
        f'<style>'
        f'.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.4s ease-out forwards}}'
        f'@keyframes draw{{to{{stroke-dashoffset:0}}}}'
        f'.pop{{transform:scale(0);animation:pop .4s ease-out forwards}}'
        f'@keyframes pop{{to{{transform:scale(1)}}}}'
        f'.hubp{{opacity:0;animation:hubp 2.6s ease-out 2s infinite}}'
        f'@keyframes hubp{{from{{opacity:.8;transform:scale(1)}}to{{opacity:0;transform:scale(1.9)}}}}'
        f'@media (prefers-reduced-motion: reduce){{.draw{{stroke-dashoffset:0}}.pop{{transform:none}}.train{{display:none}}*{{animation:none!important}}}}'
        f'</style>'
        f'<defs>{symbols}<clipPath id="hub"><circle cx="440" cy="270" r="23.5"/></clipPath></defs>'
        f'<text x="0" y="26" font-family="{FONT_MONO}" font-size="12" letter-spacing=".14em" fill="{t["accent"]}">COMMIT METRO</text>'
        f'<text x="0" y="56" font-family="{FONT_SANS}" font-size="26" font-weight="700" letter-spacing="-.02em" fill="{t["text"]}">Every line is a language, every stop a project</text>'
        f'{"".join(paths_svg)}'
        f'{"".join(nodes_svg)}'
        f'<circle cx="440" cy="270" r="32" fill="none" stroke="{t["accent"]}" stroke-width="2" class="hubp" style="transform-origin:440px 270px"/>'
        f'<circle cx="440" cy="270" r="26" fill="{t["bg"]}" stroke="{t["text"]}" stroke-width="5"/>'
        f'<image href="{data["avatar_uri"]}" x="416.5" y="246.5" width="47" height="47" preserveAspectRatio="xMidYMid slice" clip-path="url(#hub)"/>'
        f'<rect x="{handle_x:.1f}" y="304" width="{handle_w:.1f}" height="20" rx="10" fill="{t["bg"]}"/>'
        f'<text x="440" y="318" font-family="{FONT_SANS}" font-size="14" font-weight="800" fill="{t["text"]}" text-anchor="middle">{esc(handle)}</text>'
        f'</svg>'
    )


def render_year_heatmap_block(
    yd: dict[str, Any],
    t: dict[str, Any],
    title: str,
    subtitle: str,
    y_header: int,
    base_delay: float,
) -> str:
    cols = min(53, int(yd.get("cols", 53)))
    grid = yd.get("grid", {})
    month_cols = yd.get("month_cols", {})
    y_months = y_header + 22
    y_grid = y_header + 31

    parts = [
        f'<text x="44" y="{y_header}" font-family="{FONT_MONO}" font-size="12" font-weight="700" letter-spacing=".06em" fill="{t["text"]}">{esc(title)}</text>',
        f'<text x="836" y="{y_header}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{t["muted"]}">{esc(subtitle)}</text>',
    ]

    for m_num in range(1, 13):
        if m_num in month_cols:
            col = month_cols[m_num]
            mx = 44 + col * 15
            parts.append(
                f'<text x="{mx}" y="{y_months}" font-family="{FONT_MONO}" font-size="10.5" fill="{t["muted"]}">{MONTH_NAMES[m_num - 1]}</text>'
            )

    for col in range(cols):
        for row in range(7):
            if (col, row) not in grid:
                continue
            lvl, _, _ = grid[(col, row)]
            fill = t["heatmap"][min(4, max(0, lvl))]
            cx = 44 + col * 15
            cy = y_grid + row * 15
            delay = base_delay + col * 0.015 + row * 0.008
            parts.append(
                f'<rect x="{cx}" y="{cy}" width="12" height="12" rx="2.5" fill="{fill}" '
                f'class="hw" style="animation-delay:{delay:.2f}s"/>'
            )

    return "".join(parts)


def render_metro_log(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    c = data["contributions"]
    cur_yr = c["current_year"]
    prev_yr = c["prev_year"]
    y_cur = c["years"].get(cur_yr, {})
    y_prev = c["years"].get(prev_yr, {})

    cur_total = int(y_cur.get("total", 0))
    prev_total = int(y_prev.get("total", 0))
    cur_priv = c["per_year_private"].get(cur_yr, 0)
    cur_pub = c["per_year_public"].get(cur_yr, 0)
    prev_priv = c["per_year_private"].get(prev_yr, 0)
    prev_pub = c["per_year_public"].get(prev_yr, 0)
    prev_active = int(y_prev.get("active_days", 0))
    cur_active = int(y_cur.get("active_days", 0))
    cur_peak_date, cur_peak_val = y_cur.get("peak_day", ("", 0))
    prev_streak = int(y_prev.get("best_streak", 0))

    cur_lbl = f"{c['current_streak']} day" + ("" if c["current_streak"] == 1 else "s")
    long_lbl = f"{c['longest_streak']} day" + ("" if c["longest_streak"] == 1 else "s")

    steps = [round(cur_total * p) for p in (0, 0.25, 0.48, 0.67, 0.81, 0.90, 0.96, 0.99)]
    step_nodes = []
    for idx, val in enumerate(steps):
        delay = 0.35 + idx * 0.15
        step_nodes.append(
            f'<text x="646" y="114" font-family="{FONT_SANS}" font-size="22" font-weight="800" '
            f'fill="{t["text"]}" class="yr" style="animation-delay:{delay:.2f}s">{val:,}</text>'
        )
    step_nodes.append(
        f'<text x="646" y="114" font-family="{FONT_SANS}" font-size="22" font-weight="800" '
        f'fill="{t["text"]}" class="yre">{cur_total:,}</text>'
    )

    cur_sub = f"{cur_priv:,} private · {cur_pub:,} public · {cur_active}d active"
    if cur_peak_val > 0:
        cur_sub += f" · peak {cur_peak_val} ({format_ymd_short(cur_peak_date).replace(f', {cur_yr}', '')})"

    prev_sub = f"{prev_priv:,} private · {prev_pub:,} public · {prev_active}d active · {prev_streak}d streak"

    cur_block = render_year_heatmap_block(
        y_cur, t, f"{cur_yr} · ALL 12 MONTHS", cur_sub, y_header=152, base_delay=0.10
    )
    prev_block = render_year_heatmap_block(
        y_prev, t, f"{prev_yr} · LAST YEAR (ALL 12 MONTHS)", prev_sub, y_header=316, base_delay=0.25
    )

    priv_pct = round(c["all_time_private"] / max(1, c["all_time_total"]) * 100, 1)
    archive_parts = [f"{yr}: {yd['total']:,}" for yr, yd in sorted(c["years"].items())]
    archive_txt = "Archive (" + " · ".join(archive_parts) + f") · {priv_pct}% private"

    legend_squares = "".join(
        f'<rect x="{720 + i * 16}" y="466" width="12" height="12" rx="2.5" fill="{col}"/>'
        for i, col in enumerate(t["heatmap"])
    )

    right_header = f"{c['all_time_total']:,} total ({c['all_time_private']:,} private · {c['all_time_public']:,} public)"
    aria = (
        f"{cur_lbl} active streak, {long_lbl} best streak, {prev_total:,} contributions in {prev_yr}, "
        f"{cur_total:,} in {cur_yr}, {c['all_time_total']:,} total ({c['all_time_private']:,} private)"
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="498" viewBox="0 0 880 498" '
        f'role="img" aria-label="{esc(aria)}">'
        f'<style>'
        f'.yr{{opacity:0;animation:yr 0.155s steps(1) 1}}@keyframes yr{{from,to{{opacity:1}}}}'
        f'.yre{{animation:yre 1.56s steps(1) 1}}@keyframes yre{{from,to{{opacity:0}}}}'
        f'.hw{{animation:hw .4s ease-out both}}@keyframes hw{{from{{opacity:0}}}}'
        f'@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}'
        f'</style>'
        f'<rect x=".5" y=".5" width="879" height="497" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["primary"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["primary"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Timetable · Full-Year Log (All 12 Months)</text>'
        f'<text x="836" y="52" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" font-weight="700" fill="{t["accent"]}">{esc(right_header)}</text>'
        f'<line x1="44" y1="70" x2="836" y2="70" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="44" y="88" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">RUNNING FOR</text>'
        f'<text x="44" y="114" font-family="{FONT_SANS}" font-size="22" font-weight="800" fill="{t["text"]}">{esc(cur_lbl)}</text>'
        f'<line x1="224" y1="78" x2="224" y2="120" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="246" y="88" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">LONGEST SERVICE</text>'
        f'<text x="246" y="114" font-family="{FONT_SANS}" font-size="22" font-weight="800" fill="{t["text"]}">{esc(long_lbl)}</text>'
        f'<line x1="424" y1="78" x2="424" y2="120" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="446" y="88" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">{prev_yr} (LAST YEAR)</text>'
        f'<text x="446" y="114" font-family="{FONT_SANS}" font-size="22" font-weight="800" fill="{t["text"]}">{prev_total:,}</text>'
        f'<line x1="624" y1="78" x2="624" y2="120" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="646" y="88" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">{cur_yr} (THIS YEAR)</text>'
        f'{"".join(step_nodes)}'
        f'<line x1="44" y1="128" x2="836" y2="128" stroke="{t["border"]}" stroke-width="1"/>'
        f'{cur_block}'
        f'{prev_block}'
        f'<text x="44" y="476" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">{esc(archive_txt)}</text>'
        f'<text x="712" y="476" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">Less</text>'
        f'{legend_squares}'
        f'<text x="836" y="476" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{t["muted"]}">More</text>'
        f'</svg>'
    )


def render_metro_about(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    p = data["profile"]
    followers = int(p.get("followers", 0))
    pub = data["public_repos"]
    priv_repos = data["private_repos"]
    c = data["contributions"]

    if priv_repos is not None:
        repo_summary = f"{pub} public · {priv_repos} private repos"
    else:
        repo_summary = f"{pub} public repos · {c['all_time_private']:,} private contribs"

    meta_line = f"Bihar, India · {followers} followers · {repo_summary} · {c['all_time_total']:,} contribs"
    aria = f"About {DISPLAY_NAME} ({USERNAME}): {' '.join(BIO_LINES)}"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="880" height="266" viewBox="0 0 880 266" role="img" aria-label="{esc(aria)}">'
        f'<style>@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>'
        f'<rect x=".5" y=".5" width="879" height="265" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["primary"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["primary"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Interchange · Profile</text>'
        f'<text x="844" y="52" text-anchor="end" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t["accent"]}">18 y/o · Web Dev · Bihar, India</text>'
        f'<text x="36" y="98" font-family="{FONT_SANS}" font-size="30" font-weight="800" letter-spacing="-.02em" fill="{t["text"]}">{esc(DISPLAY_NAME)}</text>'
        f'<text x="202" y="95" font-family="{FONT_MONO}" font-size="13" font-weight="700" fill="{t["accent"]}">@{esc(USERNAME)}</text>'
        f'<defs><clipPath id="av-metro"><circle cx="782" cy="148" r="62"/></clipPath></defs>'
        f'<image href="{data["avatar_uri"]}" x="720" y="86" width="124" height="124" preserveAspectRatio="xMidYMid slice" clip-path="url(#av-metro)"/>'
        f'<circle cx="782" cy="148" r="64" fill="none" stroke="{t["primary"]}" stroke-width="4"/>'
        f'<text x="36" y="130" font-family="{FONT_SANS}" font-size="16" font-weight="600" fill="{t["text"]}">{esc(BIO_LINES[0])}</text>'
        f'<text x="36" y="158" font-family="{FONT_SANS}" font-size="14.5" fill="{t["text"]}" fill-opacity=".84">{esc(BIO_LINES[1])}</text>'
        f'<text x="36" y="182" font-family="{FONT_SANS}" font-size="14.5" fill="{t["text"]}" fill-opacity=".84">{esc(BIO_LINES[2])}</text>'
        f'<line x1="36" y1="205" x2="688" y2="205" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="36" y="232" font-family="{FONT_MONO}" font-size="12" fill="{t["muted"]}">{esc(meta_line)}</text>'
        f'</svg>'
    )


def render_metro_toolbox(mode: str) -> str:
    t = THEMES[mode]
    rows_svg = []
    total_items = sum(len(items) for _, _, items in TECH_STACK)

    for idx, (cat, color_key, items) in enumerate(TECH_STACK):
        y = 112 + idx * 50
        color = t[color_key]
        rows_svg.append(
            f'<line x1="142" y1="{y}" x2="844" y2="{y}" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-opacity=".55"/>'
            f'<rect x="36" y="{y - 13}" width="108" height="26" rx="13" fill="{color}"/>'
            f'<text x="90" y="{y + 4}" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="#ffffff">{esc(cat)}</text>'
        )
        cx = 160
        for item in items:
            w = max(48, round(len(item) * 7.6 + 26))
            rows_svg.append(
                f'<rect x="{cx}" y="{y - 14}" width="{w}" height="28" rx="14" fill="{t["bg"]}" stroke="{color}" stroke-width="2"/>'
                f'<circle cx="{cx + 12}" cy="{y}" r="3.5" fill="{color}"/>'
                f'<text x="{cx + 21}" y="{y + 4}" font-family="{FONT_SANS}" font-size="12" font-weight="600" fill="{t["text"]}">{esc(item)}</text>'
            )
            cx += w + 9

    aria = "Full-Stack Tech Stack: Frontend, Backend, Databases, and Tools"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="304" viewBox="0 0 880 304" '
        f'role="img" aria-label="{esc(aria)}">'
        f'<rect x=".5" y=".5" width="879" height="303" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["primary"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["primary"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Transit Stack · Tech Toolbox</text>'
        f'<text x="844" y="52" text-anchor="end" font-family="{FONT_MONO}" font-size="12" fill="{t["muted"]}">{total_items} technologies · 4 lines</text>'
        f'<line x1="36" y1="72" x2="844" y2="72" stroke="{t["border"]}" stroke-width="1"/>'
        f'{"".join(rows_svg)}'
        f'</svg>'
    )


def render_metro_connect(mode: str) -> str:
    t = THEMES[mode]
    about_svg = []
    for idx, line in enumerate(ABOUT_BULLETS):
        y = 124 + idx * 26
        dot_color = t["accent"] if idx % 2 == 0 else t["primary"]
        about_svg.append(
            f'<circle cx="42" cy="{y - 4}" r="4" fill="{dot_color}"/>'
            f'<text x="58" y="{y}" font-family="{FONT_SANS}" font-size="14" fill="{t["text"]}" fill-opacity=".9">{esc(line)}</text>'
        )

    contacts = [
        ("TG / DC", "@soloo_enough", t["primary"]),
        ("EMAIL", "toffee4uuh@gmail.com", t["orange"]),
        ("GITHUB", f"github.com/{USERNAME}", t["accent"]),
    ]
    contact_svg = []
    for idx, (tag, val, col) in enumerate(contacts):
        y = 112 + idx * 42
        contact_svg.append(
            f'<rect x="528" y="{y}" width="316" height="32" rx="8" fill="{t["bg"]}" stroke="{t["border"]}"/>'
            f'<rect x="536" y="{y + 7}" width="64" height="18" rx="5" fill="{col}" fill-opacity=".2" stroke="{col}" stroke-width="1"/>'
            f'<text x="568" y="{y + 20}" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{col}">{esc(tag)}</text>'
            f'<text x="612" y="{y + 21}" font-family="{FONT_MONO}" font-size="12.5" font-weight="600" fill="{t["text"]}">{esc(val)}</text>'
        )

    aria = f"About {DISPLAY_NAME} and Reach Me: @soloo_enough, toffee4uuh@gmail.com, github.com/{USERNAME}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="254" viewBox="0 0 880 254" '
        f'role="img" aria-label="{esc(aria)}">'
        f'<rect x=".5" y=".5" width="879" height="253" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["accent"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["accent"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Station Info · About &amp; Reach Me</text>'
        f'<text x="844" y="52" text-anchor="end" font-family="{FONT_MONO}" font-size="12" fill="{t["muted"]}">Bihar, India · Open to build</text>'
        f'<line x1="36" y1="72" x2="844" y2="72" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="36" y="96" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">ABOUT ME</text>'
        f'{"".join(about_svg)}'
        f'<line x1="504" y1="84" x2="504" y2="232" stroke="{t["border"]}" stroke-width="1"/>'
        f'<text x="528" y="96" font-family="{FONT_MONO}" font-size="11" letter-spacing=".1em" fill="{t["muted"]}">REACH ME</text>'
        f'{"".join(contact_svg)}'
        f'</svg>'
    )


def build_vector_thumb(card: dict[str, Any], t: dict[str, Any], accent: str) -> str:
    kind = card.get("thumb_kind", "metro")
    if kind == "private":
        priv_pct = card.get("priv_pct", 0)
        priv_sub = card.get("priv_sub", "")
        bar_w = max(12, round(120 * (priv_pct / 100.0)))
        return (
            f'<rect x="260" y="78" width="144" height="72" rx="8" fill="{t["bg"]}"/>'
            f'<rect x="272" y="88" width="56" height="16" rx="4" fill="{accent}" fill-opacity=".22" stroke="{accent}" stroke-width="1"/>'
            f'<text x="300" y="99" text-anchor="middle" font-family="{FONT_MONO}" font-size="9" font-weight="700" fill="{accent}">PRIVATE</text>'
            f'<text x="392" y="99" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{t["accent"]}">{priv_pct}%</text>'
            f'<rect x="272" y="114" width="120" height="7" rx="3.5" fill="{t["track"]}"/>'
            f'<rect x="272" y="114" width="{bar_w}" height="7" rx="3.5" fill="{accent}"/>'
            f'<text x="332" y="138" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{t["muted"]}">{esc(priv_sub)}</text>'
        )
    tags = card.get("tags") or []
    if tags:
        top_txt = " · ".join(tags[:2])[:18]
        bot_txt = (card.get("homepage") or "").replace("https://", "").rstrip("/")[:20] or (" · ".join(tags[2:4])[:18] or "GitHub Repo")
        return (
            f'<rect x="260" y="78" width="144" height="72" rx="8" fill="{t["bg"]}"/>'
            f'<circle cx="276" cy="98" r="4.5" fill="{t["accent"]}"/>'
            f'<text x="287" y="102" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{t["text"]}">{esc(top_txt)}</text>'
            f'<rect x="272" y="114" width="120" height="7" rx="3.5" fill="{t["track"]}"/>'
            f'<rect x="272" y="114" width="96" height="7" rx="3.5" fill="{accent}"/>'
            f'<text x="332" y="138" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{t["muted"]}">{esc(bot_txt)}</text>'
        )
    return (
        f'<rect x="260" y="78" width="144" height="72" rx="8" fill="{t["bg"]}"/>'
        f'<path d="M274 96 H312 L332 114 L352 96 H390" fill="none" stroke="{t["primary"]}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<path d="M274 132 H312 L332 114 L352 132 H390" fill="none" stroke="{t["accent"]}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="332" cy="114" r="9" fill="{t["bg"]}" stroke="{t["text"]}" stroke-width="3"/>'
        f'<circle cx="292" cy="96" r="4.5" fill="{t["bg"]}" stroke="{t["primary"]}" stroke-width="2.5"/>'
        f'<circle cx="372" cy="132" r="4.5" fill="{t["bg"]}" stroke="{t["accent"]}" stroke-width="2.5"/>'
    )


def render_station_card(card: dict[str, Any], idx: int, mode: str) -> str:
    t = THEMES[mode]
    accent, icon_fg = lang_style(t, card["lang"])
    if card.get("accent_override"):
        accent = card["accent_override"]
        icon_fg = card.get("icon_fg_override", "#ffffff")
    icon_key = LANG_ICON_MAP.get(card["lang"], "github")
    sym = symbol_def(icon_key)

    img_uri = card.get(f"image_{mode}") or card.get("image_uri")
    if img_uri:
        thumb = (
            f'<defs><clipPath id="pic-metro-{idx}"><rect x="260" y="78" width="144" height="72" rx="8"/></clipPath></defs>'
            f'<image href="{img_uri}" x="260" y="78" width="144" height="72" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#pic-metro-{idx})"/>'
        )
    else:
        thumb = build_vector_thumb(card, t, accent)

    priv_badge = ""
    if card.get("private"):
        priv_badge = (
            f'<rect x="136" y="34" width="58" height="17" rx="8.5" fill="{t["amber"]}" fill-opacity=".18" stroke="{t["amber"]}"/>'
            f'<text x="165" y="46" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" fill="{t["amber"]}">PRIVATE</text>'
        )

    title = card["title"]
    if len(title) > 20:
        title = title[:19] + "…"
    lang_lbl = card["lang_label"]
    lang_text_w = round(len(lang_lbl) * 7.3)
    badge_x = 404 - lang_text_w - 23

    aria = f"{title}: {card['line1']} {card['line2']}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="430" height="204" viewBox="0 0 430 204" role="img" aria-label="{esc(aria)}">'
        f'<defs>{sym}</defs>'
        f'<rect x=".5" y=".5" width="429" height="203" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="430" height="10" rx="5" fill="{accent}"/>'
        f'<circle cx="41" cy="43" r="11" fill="{accent}"/>'
        f'<text x="41" y="47" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="{icon_fg}">M</text>'
        f'<text x="60" y="48" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Station {idx + 1:02d}</text>'
        f'{priv_badge}'
        f'<circle cx="378" cy="46" r="20" fill="{accent}"/>'
        f'<use href="#lg-{icon_key}" x="366.8" y="34.8" width="22.4" height="22.4" fill="{icon_fg}"/>'
        f'<text x="30" y="88" font-family="{FONT_MONO}" font-size="16" font-weight="800" fill="{t["text"]}">{esc(title)}</text>'
        f'{thumb}'
        f'<rect x="260" y="78" width="144" height="72" rx="8" fill="none" stroke="{t["thumb_border"]}"/>'
        f'<text x="30" y="114" font-family="{FONT_SANS}" font-size="13" fill="{t["text"]}" fill-opacity=".84">{esc(card["line1"])}</text>'
        f'<text x="30" y="133" font-family="{FONT_SANS}" font-size="13" fill="{t["text"]}" fill-opacity=".84">{esc(card["line2"])}</text>'
        f'<text x="30" y="172" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t["muted"]}" xml:space="preserve">{esc(card["stats"])}</text>'
        f'<rect x="{badge_x}" y="159" width="17" height="17" rx="3.7" fill="{accent}"/>'
        f'<use href="#lg-{icon_key}" x="{badge_x + 2.9:.1f}" y="161.9" width="11.2" height="11.2" fill="{icon_fg}"/>'
        f'<text x="404" y="172" text-anchor="end" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{t["muted"]}">{esc(lang_lbl)}</text>'
        f'</svg>'
    )


def render_metro_commits(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    c_stats = data["contributions"]

    if data["authenticated"]:
        all_commits = data["commits"]
        rich = [c for c in all_commits if c["message"].lower() not in {"update readme.md", "create readme.md"}]
        items = (rich if len(rich) >= 5 else all_commits)[:5]
        right_lbl = (
            f"{sum(data['repo_commit_counts'].values()):,} commits · "
            f"{c_stats['all_time_private']:,} private contribs"
        )
    else:
        pub = [
            c for c in data["commits"] if c["message"].lower() not in {"update readme.md", "create readme.md"}
        ]
        # Take up to 4 latest public commits across diverse repos + top recent private activity event
        priv_ev = c_stats["private_events"][:2]
        combined = sorted(priv_ev[:1] + pub[:4], key=lambda x: x["date"], reverse=True)[:5]
        items = combined
        right_lbl = (
            f"{sum(data['repo_commit_counts'].values()):,} public commits · "
            f"{c_stats['all_time_private']:,} private contribs"
        )

    rows_svg = []
    for idx, c in enumerate(items):
        y = 94 + idx * 34
        msg = c["message"]
        if len(msg) > 64:
            msg = msg[:61] + "..."
        dstr = c.get("date_label") or format_short_date(c["date"])
        delay = 0.08 + idx * 0.08
        is_priv = bool(c.get("private"))
        dot_color = t["amber"] if is_priv else (t["accent"] if idx == 0 else t["primary"])
        sha_color = t["amber"] if is_priv else t["accent"]
        repo_label = "PRIVATE" if is_priv else c["repo"][:10]
        badge_stroke = t["amber"] if is_priv else t["border"]

        rows_svg.append(
            f'<g class="rv" style="animation-delay:{delay:.2f}s">'
            f'<circle cx="42" cy="{y - 4}" r="4.5" fill="{dot_color}"/>'
            f'<text x="58" y="{y}" font-family="{FONT_MONO}" font-size="12" font-weight="700" fill="{sha_color}">{esc(c["sha"])}</text>'
            f'<rect x="124" y="{y - 14}" width="88" height="19" rx="6" fill="{t["bg"]}" stroke="{badge_stroke}"/>'
            f'<text x="168" y="{y - 1}" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" font-weight="700" fill="{t["text"]}">{esc(repo_label)}</text>'
            f'<text x="224" y="{y}" font-family="{FONT_SANS}" font-size="13.5" fill="{t["text"]}" fill-opacity=".9">{esc(msg)}</text>'
            f'<text x="844" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{t["muted"]}">{esc(dstr)}</text>'
            f'</g>'
        )

    aria = f"Service Log: Public & Private Activity ({right_lbl})"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="262" viewBox="0 0 880 262" '
        f'role="img" aria-label="{esc(aria)}">'
        f'<style>'
        f'.rv{{animation:rv .45s cubic-bezier(.2,.7,.2,1) both}}'
        f'@keyframes rv{{from{{opacity:0;transform:translateY(6px)}}}}'
        f'@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}'
        f'</style>'
        f'<rect x=".5" y=".5" width="879" height="261" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["primary"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["primary"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Service Log · Public &amp; Private Activity</text>'
        f'<text x="844" y="52" text-anchor="end" font-family="{FONT_MONO}" font-size="11.5" fill="{t["muted"]}">{esc(right_lbl)}</text>'
        f'<line x1="42" y1="90" x2="42" y2="230" stroke="{t["border"]}" stroke-width="2"/>'
        f'{"".join(rows_svg)}'
        f'</svg>'
    )


def render_metro_stack(data: dict[str, Any], mode: str) -> str:
    t = THEMES[mode]
    totals = data["lang_totals"]
    grand = sum(totals.values()) or 1
    top_items = list(totals.items())[:5]
    max_val = top_items[0][1] if top_items else 1

    icon_keys = [LANG_ICON_MAP.get(k, "github") for k, _ in top_items]
    symbols = collect_symbols(icon_keys)

    rows_svg = []
    aria_parts = []
    for idx, (lang, byte_count) in enumerate(top_items):
        pct = byte_count / grand * 100.0
        pct_lbl = f"{pct:.1f}%" if pct < 1.0 else f"{round(pct)}%"
        bar_w = max(18, round(540 * (byte_count / max_val)))
        fill, icon_fg = lang_style(t, lang)
        icon_key = LANG_ICON_MAP.get(lang, "github")
        y_box = 93 + idx * 36
        y_bar = 96 + idx * 36
        y_txt = 110 + idx * 36
        rv_delay = 0.10 + idx * 0.08
        gr_delay = idx * 0.10
        disp_lang = "Jupyter" if lang == "Jupyter Notebook" else lang
        aria_parts.append(f"{disp_lang} {pct_lbl}")

        rows_svg.append(
            f'<g class="rv" style="animation-delay:{rv_delay:.2f}s">'
            f'<rect x="36" y="{y_box}" width="22" height="22" rx="4.8" fill="{fill}"/>'
            f'<use href="#lg-{icon_key}" x="39.7" y="{y_box + 3.7:.1f}" width="14.5" height="14.5" fill="{icon_fg}"/>'
            f'<text x="68" y="{y_txt}" font-family="{FONT_SANS}" font-size="15" font-weight="700" fill="{t["text"]}">{esc(disp_lang)}</text>'
            f'</g>'
            f'<rect x="230" y="{y_bar}" width="540" height="16" rx="8" fill="{t["track"]}"/>'
            f'<rect x="230" y="{y_bar}" width="{bar_w}" height="16" rx="8" fill="{fill}" class="grow" style="animation-delay:{gr_delay:.1f}s"/>'
            f'<text x="844" y="{y_txt}" text-anchor="end" font-family="{FONT_MONO}" font-size="14" font-weight="700" fill="{t["muted"]}">{esc(pct_lbl)}</text>'
        )

    aria = f"Lines: {', '.join(aria_parts)}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="880" height="288" viewBox="0 0 880 288" role="img" aria-label="{esc(aria)}">'
        f'<style>'
        f'.grow{{transform-box:fill-box;transform-origin:left;animation:gr 1.2s cubic-bezier(.2,.7,.2,1) both}}'
        f'@keyframes gr{{from{{transform:scaleX(0)}}}}'
        f'.rv{{animation:rv .45s cubic-bezier(.2,.7,.2,1) both}}'
        f'@keyframes rv{{from{{opacity:0;transform:translateY(8px)}}}}'
        f'@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}'
        f'</style>'
        f'<defs>{symbols}</defs>'
        f'<rect x=".5" y=".5" width="879" height="287" rx="16" fill="{t["card"]}" stroke="{t["border"]}"/>'
        f'<rect x="0" y="0" width="880" height="10" rx="5" fill="{t["primary"]}"/>'
        f'<circle cx="47" cy="47" r="11" fill="{t["primary"]}"/>'
        f'<text x="47" y="51" text-anchor="middle" font-family="{FONT_SANS}" font-size="12" font-weight="800" fill="#ffffff">M</text>'
        f'<text x="66" y="52" font-family="{FONT_SANS}" font-size="13" font-weight="800" letter-spacing=".04em" fill="{t["text"]}">Lines</text>'
        f'{"".join(rows_svg)}'
        f'</svg>'
    )


def wrap_two_lines(text: str, limit: int = 33) -> tuple[str, str]:
    words = (text or "Full-stack project repository.").split()
    l1, l2 = [], []
    for w in words:
        if sum(len(x) + 1 for x in l1) + len(w) <= limit and not l2:
            l1.append(w)
        elif sum(len(x) + 1 for x in l2) + len(w) <= limit:
            l2.append(w)
        else:
            if l2:
                l2[-1] = l2[-1][: max(1, limit - len(" ".join(l2[:-1])) - 2)] + "…"
            break
    return " ".join(l1), " ".join(l2)


def build_station_cards(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Build even pairs of Station Cards dynamically from all discovered public & private repos."""
    repos = data["repos"]
    details = data["repo_details"]
    priv_total = data["contributions"]["all_time_private"]

    # Sort projects: real projects first, then profile repo; ordered by commits & pushed_at
    ranked = sorted(
        repos,
        key=lambda r: (
            0 if r["name"] == USERNAME else 1,
            int(r.get("stargazers_count", 0)),
            data["repo_commit_counts"].get(r["name"], 0),
            r.get("pushed_at", ""),
        ),
        reverse=True,
    )

    project_repos = [r for r in ranked if r["name"] != USERNAME]
    profile_repo = next((r for r in ranked if r["name"] == USERNAME), None)

    cards: list[dict[str, Any]] = []
    # Cap at up to 7 project repos + Private Workspace/profile card so grid stays crisp (max 8 cards)
    for r in project_repos[:7]:
        name = r["name"]
        lang = r.get("language") or "Markdown"
        commits = data["repo_commit_counts"].get(name, 0)
        stars = int(r.get("stargazers_count", 0))
        forks = int(r.get("forks_count", 0))
        d = details.get(name, {})
        l1, l2 = wrap_two_lines(d.get("summary") or r.get("description") or "")
        disp_lang = "Jupyter" if lang == "Jupyter Notebook" else lang

        cards.append(
            {
                "title": name,
                "line1": l1,
                "line2": l2,
                "stats": f"★ {stars}   ⑂ {forks}   {commits:,} commits",
                "lang": lang,
                "lang_label": disp_lang,
                "private": bool(r.get("private")),
                "image_dark": d.get("thumb_dark"),
                "image_light": d.get("thumb_light"),
                "tags": d.get("tags") or [],
                "homepage": d.get("homepage") or "",
                "thumb_kind": "private" if r.get("private") else "metro",
                "url": None if r.get("private") else r.get("html_url"),
            }
        )

    # Add profile hub card if <= 2 project repos so user sees all real public repos + Private Workspace (4 total)
    if len(cards) <= 2 and profile_repo is not None:
        stars = int(profile_repo.get("stargazers_count", 0))
        forks = int(profile_repo.get("forks_count", 0))
        commits = data["repo_commit_counts"].get(USERNAME, 0)
        cards.append(
            {
                "title": USERNAME,
                "line1": "Auto-updating Commit Metro hub &",
                "line2": "multi-year GitHub activity engine.",
                "stats": f"★ {stars}   ⑂ {forks}   {commits:,} commits",
                "lang": profile_repo.get("language") or "Python",
                "lang_label": "Auto-Sync",
                "private": False,
                "tags": ["Python", "Actions"],
                "homepage": f"github.com/{USERNAME}",
                "thumb_kind": "metro",
                "url": profile_repo.get("html_url"),
            }
        )

    # If unauthenticated and odd count (or <=3 cards), append Private Workspace card to keep clean 2-column grid
    if not data["authenticated"] and (len(cards) % 2 == 1 or len(cards) < 4) and priv_total > 0:
        c_stats = data["contributions"]
        priv_pct = round(priv_total / max(1, c_stats["all_time_total"]) * 100, 1)
        prev_yr = c_stats["prev_year"]
        cur_yr = c_stats["current_year"]
        p_prev = c_stats["per_year_private"].get(prev_yr, 0)
        p_cur = c_stats["per_year_private"].get(cur_yr, 0)
        fmt_k = lambda n: f"{n / 1000:.1f}k" if n >= 1000 else str(n)
        cards.append(
            {
                "title": "Private Workspace",
                "line1": "Web apps, bots, APIs & automation",
                "line2": "built across private repositories.",
                "stats": f"{priv_total:,} contribs   {priv_pct}%",
                "priv_pct": priv_pct,
                "priv_sub": f"{prev_yr}: {fmt_k(p_prev)} · {cur_yr}: {fmt_k(p_cur)}",
                "lang": "Markdown",
                "lang_label": "Full-Stack",
                "private": True,
                "accent_override": "#d29922",
                "icon_fg_override": "#1f2328",
                "thumb_kind": "private",
                "url": f"https://github.com/{USERNAME}",
            }
        )

    # Ensure even card count for 2-column pairing if needed
    if len(cards) % 2 == 1 and profile_repo is not None and all(c["title"] != USERNAME for c in cards):
        stars = int(profile_repo.get("stargazers_count", 0))
        forks = int(profile_repo.get("forks_count", 0))
        commits = data["repo_commit_counts"].get(USERNAME, 0)
        cards.append(
            {
                "title": USERNAME,
                "line1": "Auto-updating Commit Metro hub &",
                "line2": "multi-year GitHub activity engine.",
                "stats": f"★ {stars}   ⑂ {forks}   {commits:,} commits",
                "lang": profile_repo.get("language") or "Python",
                "lang_label": "Auto-Sync",
                "private": False,
                "tags": ["Python", "Actions"],
                "homepage": f"github.com/{USERNAME}",
                "thumb_kind": "metro",
                "url": profile_repo.get("html_url"),
            }
        )

    return cards[:8]


def build_readme_cards_block(cards: list[dict[str, Any]]) -> str:
    rows = []
    for i in range(0, len(cards), 2):
        pair = []
        for offset, card in enumerate(cards[i : i + 2]):
            idx = i + offset
            alt = esc(f"{card['title']}: {card['line1']} {card['line2']}")
            pic = (
                f'<picture><source media="(prefers-color-scheme: light)" '
                f'srcset="./assets/metro-card-{idx}-light.svg" />'
                f'<img src="./assets/metro-card-{idx}-dark.svg" width="49%" alt="{alt}" /></picture>'
            )
            if card.get("url"):
                pair.append(f'<a href="{esc(card["url"])}">{pic}</a>')
            else:
                pair.append(pic)
        rows.append(" ".join(pair))
    return "\n".join(rows)


def update_readme_cards(readme_path: Path, cards: list[dict[str, Any]]) -> None:
    if not readme_path.exists():
        return
    content = readme_path.read_text(encoding="utf-8")
    start_tag = "<!-- METRO-CARDS:START -->"
    end_tag = "<!-- METRO-CARDS:END -->"
    if start_tag not in content or end_tag not in content:
        return
    block = f"{start_tag}\n{build_readme_cards_block(cards)}\n{end_tag}"
    updated = re.sub(
        re.escape(start_tag) + r".*?" + re.escape(end_tag),
        lambda _: block,
        content,
        flags=re.DOTALL,
    )
    readme_path.write_text(updated, encoding="utf-8")


def write_assets(data: dict[str, Any], out_dir: Path, readme_path: Path | None = None) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove any stale station cards before writing fresh ones
    for old in out_dir.glob("metro-card-*.svg"):
        old.unlink()

    cards = build_station_cards(data)

    for mode in ("dark", "light"):
        (out_dir / f"metro-map-{mode}.svg").write_text(render_metro_map(data, mode), encoding="utf-8")
        (out_dir / f"metro-log-{mode}.svg").write_text(render_metro_log(data, mode), encoding="utf-8")
        (out_dir / f"metro-about-{mode}.svg").write_text(render_metro_about(data, mode), encoding="utf-8")
        (out_dir / f"metro-commits-{mode}.svg").write_text(render_metro_commits(data, mode), encoding="utf-8")
        (out_dir / f"metro-stack-{mode}.svg").write_text(render_metro_stack(data, mode), encoding="utf-8")
        (out_dir / f"metro-toolbox-{mode}.svg").write_text(render_metro_toolbox(mode), encoding="utf-8")
        (out_dir / f"metro-connect-{mode}.svg").write_text(render_metro_connect(mode), encoding="utf-8")
        for idx, card in enumerate(cards):
            (out_dir / f"metro-card-{idx}-{mode}.svg").write_text(
                render_station_card(card, idx, mode), encoding="utf-8"
            )

    if readme_path is not None:
        update_readme_cards(readme_path, cards)
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Commit Metro SVG assets.")
    parser.add_argument("--username", default=USERNAME)
    parser.add_argument("--out-dir", default="assets")
    parser.add_argument("--update-readme", action="store_true")
    parser.add_argument("--snapshot", default=None, help="Optional JSON fallback snapshot on REST 403")
    parser.add_argument(
        "--token",
        default=os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"),
        help="GitHub PAT with repo + read:user scopes to include private repo names & commit messages",
    )
    args = parser.parse_args()

    snap_path = Path(args.snapshot) if args.snapshot else None
    data = fetch_github_data(args.username, token=args.token, snapshot_path=snap_path)
    cards = write_assets(
        data,
        Path(args.out_dir),
        readme_path=Path("README.md") if args.update_readme else None,
    )
    c = data["contributions"]
    priv_txt = f", {data['private_repos']} private repos" if data["private_repos"] is not None else ""
    print(
        f"Generated Commit Metro SVGs in {args.out_dir}/ for @{args.username} "
        f"(repos={len(data['repos'])}, cards={len(cards)}, auth={data['authenticated']}{priv_txt}, "
        f"total={c['all_time_total']:,}, private={c['all_time_private']:,}, public={c['all_time_public']:,})."
    )


if __name__ == "__main__":
    main()
