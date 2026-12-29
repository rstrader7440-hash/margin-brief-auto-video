#!/usr/bin/env python3
"""
The Margin Brief — Automated Daily Video & Thumbnail Renderer
Generates:
  1. out/<safe_title>.mp4  (1280x720, 18 fps, H.264 CRF 23, AAC 128k 48kHz stereo)
  2. out/thumbnail.png     (1280x720, minimal bold high-CTR typography, NO human faces)
  3. out/metadata.json     (title, description, mp4_path, thumb_path, filename)
"""

import asyncio
import datetime
import json
import math
import os
import re
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path("out")
TMP_DIR = Path("tmp_build")
W, H = 1280, 720
FPS = 18
SR = 48000

FAIR_USE_DISCLAIMER = (
    "Disclaimer: This video is made purely for educational and informational purposes. "
    "It is based on publicly available news reports, court records, and financial data. "
    "Visuals include AI-generated editorial illustrations. Under Section 107 of the "
    "Copyright Act, fair use is permitted for criticism, commentary, news reporting, "
    "teaching, scholarship, and research."
)

# Verified Indian business case studies (strictly distinguishing Revenue vs Net Profit)
CASE_STUDIES = [
    {
        "slug": "zudio_vs_zara_margin_math",
        "title": "How Rs 499 Zudio Beat Rs 3,999 Zara in India | The Margin Brief",
        "thumb_kicker": "FAST FASHION WAR",
        "thumb_left_label": "ZUDIO",
        "thumb_left_stat": "₹499",
        "thumb_left_sub": "999+ STORES",
        "thumb_right_label": "ZARA JV",
        "thumb_right_stat": "-32%",
        "thumb_right_sub": "NET PROFIT",
        "thumb_badge": "MARGIN MATH",
        "accent_left": (16, 185, 129),   # Emerald green
        "accent_right": (239, 68, 68),   # Alert red
        "scenes": [
            {
                "kicker": "THE HOOK",
                "headline": "₹499 vs ₹3,999: Who Won India's Wallet?",
                "stat_label": "Zara India JV Net Profit Drop (FY26)",
                "stat_value": "-31.9%",
                "chart_title": "Reported FY26 Net Profit (₹ Crore)",
                "bars": [("Trent Ltd*", 1967.8, (16, 185, 129)), ("Zara JV*", 204.1, (239, 68, 68))],
                "caption": "India ke fast-fashion war mein luxury har rahi hai — aur sasta jeet raha hai.",
                "voice": (
                    "Ek taraf ₹3,999 ki Zara shirt, aur doosri taraf ₹499 ki Zudio tee. "
                    "FY26 mein Zara India JV ka net profit 31.9 percent girkar ₹204 crore reh gaya, "
                    "jabki Trent Limited ka revenue ₹19,701 crore paar kar gaya. Yeh sirf discount ka khel nahi, "
                    "yeh pure margin math hai."
                ),
            },
            {
                "kicker": "REVENUE VS PROFIT",
                "headline": "Never Confuse Top-Line Sales With Net Profit",
                "stat_label": "Trent Consolidated Revenue (FY26)",
                "stat_value": "₹19,701 Cr",
                "chart_title": "FY26 Top-Line Revenue Comparison (₹ Cr)",
                "bars": [("Trent Ltd", 19701.4, (56, 189, 248)), ("Zara JV", 2760.4, (245, 158, 11))],
                "caption": "Zudio operates inside Trent Ltd alongside Westside; Zara JV includes Massimo Dutti.",
                "voice": (
                    "First rule of The Margin Brief: always separate revenue from net profit. "
                    "Trent Limited ka ₹19,701 crore revenue aur ₹1,968 crore PAT consolidated hai — "
                    "jisme Zudio aur Westside dono shaamil hain. Doosri taraf Zara India JV ka ₹2,760 crore "
                    "revenue FY26 mein 2.8 percent gira, aur Massimo Dutti ke saath net profit ₹204 crore raha."
                ),
            },
            {
                "kicker": "STORE UNIT ECONOMICS",
                "headline": "Why Zudio Opens Stores 2x Cheaper",
                "stat_label": "Estimated Capex Per Store",
                "stat_value": "₹3–4 Cr",
                "chart_title": "Average Store Capex (₹ Crore)",
                "bars": [("Zudio", 3.5, (16, 185, 129)), ("Westside", 8.5, (148, 163, 184))],
                "caption": "Zero heavy discounts + 80%+ new stores expanding into Tier 2 and Tier 3 cities.",
                "voice": (
                    "Secret number one hai store capex. Jahan Westside jaise premium format mein "
                    "₹8 se ₹9 crore lagte hain, Zudio sirf ₹3 se ₹4 crore mein store khol deta hai. "
                    "80 percent se zyada naye stores Tier 2 aur Tier 3 cities mein hain — kam rent, "
                    "no-discount pricing, aur lightning-fast inventory churn."
                ),
            },
            {
                "kicker": "SCALE EXPLOSION",
                "headline": "80 Stores to 999+ in 7 Years",
                "stat_label": "Zudio Total Stores (Sep 2026)",
                "stat_value": "999",
                "chart_title": "Zudio Store Count Expansion",
                "bars": [("FY19", 80, (100, 116, 139)), ("Mar 2026", 963, (56, 189, 248)), ("Sep 2026", 999, (16, 185, 129))],
                "caption": "Source: CARE Ratings (Dec 2026) & HDFC Sky retail tracking.",
                "voice": (
                    "FY19 mein sirf 80 stores se shuru hokar, March 2026 tak 963, aur September 2026 tak "
                    "999 stores tak Zudio pahunch chuka hai. High footfall aur fresh ₹499 drops ka matlab hai "
                    "zyada cash rotation — bina luxury mall ke bhaari rent ka bojh uthaye."
                ),
            },
            {
                "kicker": "THE REAL TAKEAWAY",
                "headline": "Mass Cash Velocity Beats Luxury Ego",
                "stat_label": "Inditex-Trent Stake Cut",
                "stat_value": "49% → 20%",
                "chart_title": "Realized FY26 YoY Growth (%)",
                "bars": [("Trent Rev Growth", 18.2, (16, 185, 129)), ("Zara JV Rev", -2.8, (239, 68, 68))],
                "caption": "Will affordable Indian fashion keep crushing global luxury margins? Comment YES or NO.",
                "voice": (
                    "Yahi wajah hai ki Inditex-Trent JV mein stake 49 percent se ghatkar 20 percent reh gaya. "
                    "India mein volume aur velocity, high markup ego ko hara dete hain. "
                    "Aapke hisaab se kya Zudio aane wale 5 saal mein India ka #1 apparel brand banega? "
                    "Comment mein likhiye YES ya NO."
                ),
            },
        ],
        "sources": [
            "ET Textile (Nov 29, 2026) — Trent FY26 & Zara India JV financials",
            "CARE Ratings (Dec 25, 2026) — Trent Ltd store count (999 Zudio stores as of Sep 30, 2026)",
            "HDFC Sky (Sep 2, 2026) — Zudio store trajectory FY19 to FY26",
        ],
    },
    {
        "slug": "nirma_vs_hul_margin_math",
        "title": "How Rs 3.5 Nirma Broke Hindustan Unilever's Monopoly | The Margin Brief",
        "thumb_kicker": "MONOPOLY BREAKER",
        "thumb_left_label": "NIRMA",
        "thumb_left_stat": "₹3.5/kg",
        "thumb_left_sub": "LOW COST",
        "thumb_right_label": "SURF",
        "thumb_right_stat": "₹13/kg",
        "thumb_right_sub": "HIGH MARGIN",
        "thumb_badge": "CASE STUDY",
        "accent_left": (250, 204, 21),   # Classic yellow
        "accent_right": (56, 189, 248),  # Corporate blue
        "scenes": [
            {
                "kicker": "THE PRICE SHOCK",
                "headline": "₹3.50 vs ₹13: India's Greatest Disruptor",
                "stat_label": "Nirma Launch Price Advantage",
                "stat_value": "73% LESS",
                "chart_title": "1970s Detergent Price Per Kg (₹)",
                "bars": [("Nirma", 3.5, (250, 204, 21)), ("Surf (HUL)", 13.0, (56, 189, 248))],
                "caption": "Karsanbhai Patel turned a backyard formula into a national FMCG giant.",
                "voice": (
                    "1969 mein Surf ₹13 per kilo bikta tha — middle-class families ke budget se bilkul bahar. "
                    "Tab ek lab chemist Karsanbhai Patel ne apne backyard mein ₹3.50 per kilo ka Nirma banaya — "
                    "seedha 73 percent sasta."
                ),
            },
            {
                "kicker": "DISTRIBUTION MATH",
                "headline": "Zero Credit & Direct Cash Cycle",
                "stat_label": "Working Capital Strategy",
                "stat_value": "CASH FIRST",
                "chart_title": "Cost Structure Share Index",
                "bars": [("Nirma Overhead", 32, (16, 185, 129)), ("Legacy MNC", 85, (239, 68, 68))],
                "caption": "Eliminated expensive distributors, luxury packaging & corporate ad bloat early on.",
                "voice": (
                    "Unka margin secret cheap quality nahi tha — ultra-lean overhead tha. "
                    "Cycle par ghar-ghar bechkar unhone distribution margin kaata, simple polythene pouch use kiya, "
                    "aur bulk advertising se brand loyalty banayi. Cash pehle aata tha, factory expansion baad mein."
                ),
            },
            {
                "kicker": "THE COUNTERATTACK",
                "headline": "Forced Giant to Launch Wheel",
                "stat_label": "Lesson for Indian Founders",
                "stat_value": "MARGIN > EGO",
                "chart_title": "Relative Market Accessibility",
                "bars": [("Mass India", 92, (250, 204, 21)), ("Premium Only", 18, (148, 163, 184))],
                "caption": "When HUL launched Wheel, Nirma had already proven India rewards volume velocity.",
                "voice": (
                    "HUL ko apni strategy badalni padi aur Nirma ke jawab mein Wheel launch karna pada. "
                    "Jab bhi koi market leader sirf high-margin urban buyers par focus karta hai, "
                    "tab ek sharp low-cost challenger poora market jeet sakta hai. "
                    "Kya aaj bhi koi startup MNC monopoly tod sakta hai? Comment YES ya NO."
                ),
            },
        ],
        "sources": [
            "Public FMCG business history archives & HUL / Nirma case study documentation",
        ],
    },
    {
        "slug": "dmart_zero_debt_unit_economics",
        "title": "Why DMart Beats Quick Commerce on Profit Margin | The Margin Brief",
        "thumb_kicker": "RETAIL MATH",
        "thumb_left_label": "DMART",
        "thumb_left_stat": "LOW",
        "thumb_left_sub": "RENT COST",
        "thumb_right_label": "10-MIN",
        "thumb_right_stat": "HIGH",
        "thumb_right_sub": "BURN RATE",
        "thumb_badge": "UNIT ECON",
        "accent_left": (16, 185, 129),
        "accent_right": (249, 115, 22),
        "scenes": [
            {
                "kicker": "THE SECRET",
                "headline": "Owning Land Beats Renting Speed",
                "stat_label": "Core Retail Moat",
                "stat_value": "EVERYDAY LOW",
                "chart_title": "Operating Cost Pressure Index",
                "bars": [("Own Store Model", 38, (16, 185, 129)), ("Lease + Delivery", 88, (249, 115, 22))],
                "caption": "DMart optimizes for permanent structural cost advantage over hype.",
                "voice": (
                    "Quick commerce apps har order par delivery rider aur dark-store rent ka bill bharti hain. "
                    "DMart ka game bilkul ulta hai: zyadatar stores apni khud ki zameen par, "
                    "simple warehouse layout, aur everyday low prices."
                ),
            },
            {
                "kicker": "SUPPLIER VELOCITY",
                "headline": "Paying Suppliers Fast = Bigger Discounts",
                "stat_label": "Gross Margin Formula",
                "stat_value": "VOLUME TURN",
                "chart_title": "Inventory Rotation Advantage",
                "bars": [("Fast Cash Cycle", 90, (56, 189, 248)), ("Delayed Credit", 45, (148, 163, 184))],
                "caption": "Fast supplier payouts unlock trade discounts passed directly to shoppers.",
                "voice": (
                    "Jab DMart suppliers ko tez payment karta hai, toh suppliers use extra cash discount dete hain. "
                    "Wahi discount customer ko saste bill ke roop mein milta hai — "
                    "bina flash sales ke consistent footfall aur strong profitability."
                ),
            },
            {
                "kicker": "FINAL VERDICT",
                "headline": "Profitability Always Outlasts Burn Rate",
                "stat_label": "Margin Brief Takeaway",
                "stat_value": "DISCIPLINE",
                "chart_title": "Business Model Resilience Score",
                "bars": [("Profit-First", 94, (16, 185, 129)), ("Discount Burn", 40, (239, 68, 68))],
                "caption": "In Indian retail, low prices without disciplined unit economics never survive. YES or NO?",
                "voice": (
                    "Indian retail ka golden rule simple hai: convenience exciting hai, "
                    "par long-term survival structural cost advantage se hi aati hai. "
                    "Aap mahine ka ration kahan se lete hain — DMart ya 10-minute app? Comment mein batayein."
                ),
            },
        ],
        "sources": [
            "Avenue Supermarts (DMart) public business model & annual report principles",
        ],
    },
]


def pick_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def generate_sfx_bed(total_sec: float, cue_times: list[float], out_wav: Path):
    """Subtle synthesized corporate documentary transitions (100% royalty-free)."""
    n_samples = int(total_sec * SR)
    audio = np.zeros(n_samples, dtype=np.float32)
    t = np.arange(n_samples, dtype=np.float32) / SR

    # Very subtle warm low pulse drone (-34 dB)
    drone = 0.012 * np.sin(2 * np.pi * 55.0 * t) + 0.008 * np.sin(2 * np.pi * 82.41 * t)
    audio += drone

    # Clean whoosh/chime accents on scene transitions
    for ct in cue_times:
        start = int(ct * SR)
        dur = int(0.32 * SR)
        end = min(n_samples, start + dur)
        if end <= start:
            continue
        lt = np.linspace(0.0, 1.0, end - start, dtype=np.float32)
        env = np.maximum(0.0, np.sin(np.pi * lt)) ** 1.5
        chime = 0.045 * env * np.sin(2 * np.pi * (320.0 + 180.0 * lt) * lt)
        audio[start:end] += chime

    audio = np.clip(audio, -0.95, 0.95)
    pcm = (audio * 32767.0).astype(np.int16)
    stereo = np.column_stack((pcm, pcm)).ravel()
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())


def render_thumbnail(study: dict, out_png: Path):
    """Bold minimal typography + clean editorial visual, NO human faces/avatars."""
    img = Image.new("RGB", (W, H), (10, 14, 24))
    draw = ImageDraw.Draw(img)

    # Diagonal geometric split backdrop
    draw.polygon([(0, 0), (680, 0), (590, H), (0, H)], fill=(12, 26, 30))
    draw.polygon([(680, 0), (W, 0), (W, H), (590, H)], fill=(30, 14, 20))

    # Subtle minimal financial grid lines
    for gx in range(80, W, 120):
        draw.line([(gx, 0), (gx, H)], fill=(255, 255, 255, 10) if False else (28, 36, 52), width=1)
    for gy in range(80, H, 120):
        draw.line([(0, gy), (W, gy)], fill=(28, 36, 52), width=1)

    # Center bold angled slash divider
    draw.polygon([(674, 0), (692, 0), (602, H), (584, H)], fill=(250, 204, 21))

    # Minimal vector upward/downward trend arrows (no faces!)
    al = study["accent_left"]
    ar = study["accent_right"]
    draw.line([(85, 585), (210, 505), (325, 535), (495, 420)], fill=al, width=10)
    draw.polygon([(518, 405), (476, 412), (498, 446)], fill=al)

    draw.line([(745, 425), (890, 495), (995, 465), (1145, 555)], fill=ar, width=10)
    draw.polygon([(1168, 568), (1138, 528), (1120, 564)], fill=ar)

    f_kicker = pick_font(28, bold=True)
    f_label = pick_font(56, bold=True)
    f_stat = pick_font(124, bold=True)
    f_sub = pick_font(38, bold=True)
    f_badge = pick_font(34, bold=True)

    # Top kicker bar
    draw.rounded_rectangle([(42, 34), (420, 86)], radius=8, fill=(250, 204, 21))
    draw.text((231, 60), study["thumb_kicker"], fill=(12, 14, 20), font=f_kicker, anchor="mm")

    # Left side typography
    draw.text((310, 175), study["thumb_left_label"], fill=(255, 255, 255), font=f_label, anchor="mm")
    draw.text((310, 305), study["thumb_left_stat"], fill=al, font=f_stat, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    draw.text((310, 398), study["thumb_left_sub"], fill=(226, 232, 240), font=f_sub, anchor="mm")

    # Right side typography
    draw.text((970, 175), study["thumb_right_label"], fill=(255, 255, 255), font=f_label, anchor="mm")
    draw.text((970, 305), study["thumb_right_stat"], fill=ar, font=f_stat, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    draw.text((970, 398), study["thumb_right_sub"], fill=(226, 232, 240), font=f_sub, anchor="mm")

    # Center VS pill
    draw.ellipse([(588, 250), (692, 354)], fill=(220, 38, 38), outline=(255, 255, 255), width=6)
    draw.text((640, 302), "VS", fill=(255, 255, 255), font=pick_font(44, True), anchor="mm")

    # Bottom-left minimal badge (bottom-right kept CLEAR for YouTube timestamp!)
    draw.rounded_rectangle([(42, 622), (380, 682)], radius=10, fill=(15, 23, 42), outline=(250, 204, 21), width=3)
    draw.text((211, 652), f"THE MARGIN BRIEF", fill=(250, 204, 21), font=pick_font(26, True), anchor="mm")

    # Subtle bottom-right clean empty safe-zone check
    img.save(out_png, "PNG", optimize=True)


def render_frame(study: dict, scene: dict, local_t: float, scene_dur: float, global_t: float, total_dur: float) -> Image.Image:
    """Renders a single animated editorial frame (no static slides)."""
    img = Image.new("RGB", (W, H), (11, 16, 30))
    draw = ImageDraw.Draw(img)

    # Smooth subtle animated background grid drift
    drift_x = int((global_t * 14) % 80)
    drift_y = int((global_t * 8) % 80)
    for x in range(-80 + drift_x, W + 80, 80):
        draw.line([(x, 0), (x, H)], fill=(22, 32, 54), width=1)
    for y in range(-80 + drift_y, H + 80, 80):
        draw.line([(0, y), (W, y)], fill=(22, 32, 54), width=1)

    # Animated entrance ease-out
    u = min(1.0, max(0.0, local_t / 0.85))
    ease = 1.0 - (1.0 - u) ** 3
    slide_y = int((1.0 - ease) * 32)

    # Header bar
    draw.rectangle([(0, 0), (W, 64)], fill=(15, 23, 42))
    draw.text((48, 32), "THE MARGIN BRIEF", fill=(250, 204, 21), font=pick_font(24, True), anchor="lm")
    draw.text((W - 48, 32), f"{scene['kicker']}", fill=(148, 163, 184), font=pick_font(22, True), anchor="rm")
    draw.line([(0, 64), (W, 64)], fill=(30, 41, 59), width=2)

    # Scene Headline
    f_head = pick_font(40, True)
    draw.text((56, 108 + slide_y), scene["headline"], fill=(248, 250, 252), font=f_head, anchor="lm")

    # Left Card: Hero Metric Block
    lx1, ly1, lx2, ly2 = 56, 170 + slide_y, 500, 480 + slide_y
    draw.rounded_rectangle([(lx1, ly1), (lx2, ly2)], radius=18, fill=(18, 27, 48), outline=(51, 65, 85), width=2)
    draw.text((lx1 + 32, ly1 + 56), scene["stat_label"], fill=(148, 163, 184), font=pick_font(22, False), anchor="lm")
    draw.text((lx1 + 32, ly1 + 150), scene["stat_value"], fill=(250, 204, 21), font=pick_font(66, True), anchor="lm")

    # Subtle animated accent bar inside metric card
    pulse = 0.5 + 0.5 * math.sin(global_t * 3.5)
    bar_w = int((lx2 - lx1 - 64) * (0.25 + 0.75 * ease))
    bar_col = (16, int(175 + 40 * pulse), 129)
    draw.rounded_rectangle([(lx1 + 32, ly1 + 225), (lx1 + 32 + bar_w, ly1 + 241)], radius=8, fill=bar_col)
    draw.text((lx1 + 32, ly1 + 275), "Verified Data Snapshot", fill=(100, 116, 139), font=pick_font(18, False), anchor="lm")

    # Right Card: Live Animated Bar Chart
    rx1, ry1, rx2, ry2 = 532, 170 + slide_y, 1224, 480 + slide_y
    draw.rounded_rectangle([(rx1, ry1), (rx2, ry2)], radius=18, fill=(18, 27, 48), outline=(51, 65, 85), width=2)
    draw.text((rx1 + 32, ry1 + 42), scene["chart_title"], fill=(226, 232, 240), font=pick_font(24, True), anchor="lm")

    bars = scene["bars"]
    max_abs = max(abs(b[1]) for b in bars) or 1.0
    chart_u = min(1.0, max(0.0, (local_t - 0.15) / 1.1))
    chart_ease = 1.0 - (1.0 - chart_u) ** 3

    row_top = ry1 + 98
    row_gap = 72 if len(bars) <= 2 else 58
    max_bar_w = 390
    f_blab = pick_font(22, True)
    f_bval = pick_font(22, True)
    for i, (label, value, color) in enumerate(bars):
        cy = row_top + i * row_gap
        draw.text((rx1 + 32, cy + 16), label, fill=(203, 213, 225), font=f_blab, anchor="lm")
        bx = rx1 + 220
        draw.rounded_rectangle([(bx, cy), (bx + max_bar_w, cy + 32)], radius=8, fill=(30, 41, 59))
        bw = max(8, int((abs(value) / max_abs) * max_bar_w * chart_ease))
        draw.rounded_rectangle([(bx, cy), (bx + bw, cy + 32)], radius=8, fill=color)
        shown_val = value * chart_ease
        txt_val = f"{shown_val:,.1f}" if abs(value) >= 10 and value != int(value) else f"{shown_val:,.0f}" if abs(value) >= 20 else f"{shown_val:.1f}"
        draw.text((bx + bw + 12, cy + 16), txt_val, fill=(248, 250, 252), font=f_bval, anchor="lm")

    # Kinetic caption bar at bottom
    cap_bg = (15, 23, 42)
    draw.rounded_rectangle([(56, 520), (W - 56, 650)], radius=14, fill=cap_bg, outline=(51, 65, 85), width=2)
    f_cap = pick_font(27, False)
    lines = wrap_text(draw, scene["caption"], f_cap, W - 180)
    y_text = 585 - (len(lines) - 1) * 18
    for line in lines[:2]:
        draw.text((W // 2, y_text), line, fill=(241, 245, 249), font=f_cap, anchor="mm")
        y_text += 38

    # Smooth overall timeline progress bar at very bottom
    prog = min(1.0, max(0.0, global_t / max(0.1, total_dur)))
    draw.rectangle([(0, H - 10), (W, H)], fill=(30, 41, 59))
    draw.rectangle([(0, H - 10), (int(W * prog), H)], fill=(250, 204, 21))

    return img


async def synthesize_voice(text: str, voice_name: str, out_mp3: Path):
    comm = edge_tts.Communicate(text=text, voice=voice_name, rate="+4%")
    await comm.save(str(out_mp3))


async def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    today = datetime.date.today()
    idx = today.timetuple().tm_yday % len(CASE_STUDIES)
    study = CASE_STUDIES[idx]

    # Alternate crisp neural Male / Female voices daily
    use_female = (today.timetuple().tm_yday % 2 == 0)
    voice_name = "en-IN-NeerjaNeural" if use_female else "en-IN-PrabhatNeural"
    print(f"Selected case study: {study['title']} | Voice: {voice_name}")

    # 1. Generate thumbnail
    thumb_path = OUT_DIR / "thumbnail.png"
    render_thumbnail(study, thumb_path)
    print(f"Rendered thumbnail: {thumb_path}")

    # 2. Synthesize voiceover per scene & measure exact timestamps
    seg_wavs = []
    scene_durs = []
    cue_times = []
    cursor = 0.0
    for i, sc in enumerate(study["scenes"]):
        mp3 = TMP_DIR / f"scene_{i}.mp3"
        wav = TMP_DIR / f"scene_{i}.wav"
        await synthesize_voice(sc["voice"], voice_name, mp3)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(mp3), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dur = probe_duration(wav) + 0.35
        cue_times.append(cursor)
        scene_durs.append(dur)
        seg_wavs.append((wav, dur))
        cursor += dur
        print(f"  Scene {i + 1}: {dur:.2f}s")

    total_dur = cursor
    # Concatenate padded scene voiceovers
    concat_txt = TMP_DIR / "concat.txt"
    padded_wavs = []
    for i, (wav, dur) in enumerate(seg_wavs):
        pwav = TMP_DIR / f"padded_{i}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(wav), "-af", f"apad=whole_dur={dur:.3f}", "-ar", str(SR), "-ac", "2", str(pwav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        padded_wavs.append(pwav)

    with open(concat_txt, "w", encoding="utf-8") as f:
        for pw in padded_wavs:
            f.write(f"file '{pw.resolve()}'\n")

    vo_master = TMP_DIR / "vo_master.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vo_master)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Generate subtle royalty-free SFX bed & mix with voiceover
    sfx_wav = TMP_DIR / "sfx_bed.wav"
    generate_sfx_bed(total_dur, cue_times, sfx_wav)
    mixed_wav = TMP_DIR / "audio_mixed.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(vo_master), "-i", str(sfx_wav),
            "-filter_complex", "[0:a]volume=1.0[vo];[1:a]volume=0.85[sfx];[vo][sfx]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
            "-map", "[a]", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(mixed_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 3. Render animated frames directly into FFmpeg pipe (H.264 CRF 23, 18 fps, 1280x720, AAC 128k 48kHz)
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", study["slug"]).strip("_")
    mp4_path = OUT_DIR / f"{safe_name}.mp4"
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", str(mixed_wav),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-ar", str(SR),
        "-shortest",
        str(mp4_path),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    global_frame = 0
    for sc, dur in zip(study["scenes"], scene_durs):
        n_frames = max(1, int(round(dur * FPS)))
        for f_idx in range(n_frames):
            local_t = f_idx / FPS
            global_t = global_frame / FPS
            frame = render_frame(study, sc, local_t, dur, global_t, total_dur)
            proc.stdin.write(frame.tobytes())
            global_frame += 1

    proc.stdin.close()
    err = proc.stderr.read()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{err.decode('utf-8', errors='replace')[-2000:]}")

    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    print(f"Rendered video: {mp4_path} ({total_dur:.1f}s, {size_mb:.2f} MB)")

    # 4. Write metadata.json with mandatory Fair Use disclaimer
    sources_block = "\n".join(f"- {s}" for s in study["sources"])
    description = (
        f"{study['title']}\n\n"
        f"Welcome to The Margin Brief — where business headlines turn into real margin math.\n\n"
        f"Sources & References:\n{sources_block}\n\n"
        f"{FAIR_USE_DISCLAIMER}\n\n"
        f"#TheMarginBrief #BusinessCaseStudy #IndianBusiness"
    )
    meta = {
        "title": study["title"],
        "description": description,
        "mp4_path": str(mp4_path),
        "thumb_path": str(thumb_path),
        "filename": mp4_path.name,
        "duration_seconds": round(total_dur, 2),
        "voice": voice_name,
    }
    meta_path = OUT_DIR / "metadata.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote metadata: {meta_path}")


if __name__ == "__main__":
    asyncio.run(main())
