#!/usr/bin/env python3
"""The Margin Brief — Lifetime Zero-Touch Dual-Format Engine (v5 compact)."""
from __future__ import annotations
import argparse, asyncio, datetime as dt, hashlib, json, math, os, re, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import edge_tts, numpy as np, requests
from PIL import Image, ImageDraw, ImageFont

USED_TOPICS_FILE = Path("used_topics.json")
ALREADY_PUBLISHED = {"nirma_vs_hul", "byjus_fall", "campa_cola_vs_coke", "zudio_vs_zara"}
RSS_FEEDS = [
    "https://news.google.com/rss/search?q=India+company+profit+loss+crore+downfall+crisis&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=Indian+brand+IPO+shutdown+collapse+price+war&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=India+startup+revenue+loss+layoffs+funding&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en",
]
BIG_BRANDS = {
    "tata", "reliance", "jio", "amul", "parle", "dmart", "zomato", "swiggy", "zepto",
    "blinkit", "paytm", "ola", "haldiram", "balaji", "barbeque", "bajaj", "mahindra",
    "maruti", "toyota", "netflix", "apple", "airtel", "flipkart", "amazon", "nykaa",
    "boat", "lenskart", "titan", "nestle", "hul", "itc", "infosys", "tcs", "hdfc",
    "sbi", "indigo", "patanjali", "adani", "asian paints",
}
PARADOX_TRIGGERS = {
    "loss": 16, "crash": 18, "downfall": 20, "collapse": 20, "crisis": 18, "slump": 15,
    "plunge": 18, "drop": 12, "fall": 12, "halved": 20, "shutdown": 18, "ban": 16,
    "fraud": 20, "scam": 22, "war": 16, "beats": 15, "crushes": 18, "shock": 16,
    "trap": 16, "vs": 14, "why": 14, "debt": 14, "bankrupt": 20, "layoff": 16,
    "ipo": 12, "crore": 10, "billion": 10, "profit": 10, "margin": 12,
}
BORING_NOISE = {
    "sensex", "nifty", "dividend", "target price", "buy call", "sell call", "brokerage",
    "q1 preview", "q2 preview", "q3 preview", "q4 preview", "share price today",
    "closing bell", "opening bell", "top gainers", "top losers", "gold rate",
    "silver price", "stock to watch", "stocks to buy", "intraday", "fii", "dii",
}
FONTS_BOLD = [
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
FONTS_LATIN = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

CURATED = [
    {
        "slug": "barbeque_nation_buffet_paradox", "left": "FULL TABLES", "right": "₹61.9 Cr LOSS",
        "hook": "भीड़ फिर भी लॉस?",
        "short_title": "Barbeque Nation: Housefull Tables Yet ₹61.9 Cr Loss #shorts",
        "long_title": "Why Barbeque Nation Lost ₹61.9 Crore Despite Full Tables | Business Case Study",
        "bars": [("FY25 Loss", 27.0, "₹27 Cr", (245,158,11)), ("FY26 Loss", 61.9, "₹61.9 Cr", (239,68,68)), ("Q2 FY27", 6.4, "₹6.4 Cr", (16,185,129))],
        "short_vo": "हर वीकेंड Barbeque Nation में वेटिंग होती है, फिर भी FY26 में नेट लॉस बढ़कर 61.9 करोड़ रुपये कैसे हो गया? यही है अनलिमिटेड बुफे का गणित। किराया, बिजली, कोयला और स्टाफ़ फिक्स रहते हैं, जबकि ग्राहक जितना चाहे खाता है। FY25 में लॉस 27 करोड़ था, FY26 में 61.9 करोड़। लेकिन Q2 FY27 में रेवेन्यू 40.8 प्रतिशत बढ़कर 429 करोड़ पहुँचा, लॉस घटकर 6.4 करोड़ रह गया और इंडिया रेस्टोरेंट मार्जिन 13.3 प्रतिशत लौटा। कमेंट में बताओ, क्या बुफे मॉडल भारत में चलेगा?",
        "facts": "United Foodbrands (Barbeque Nation): FY26 consolidated net loss ₹61.9 Cr (vs FY25 ₹27.0 Cr). Q2 FY27 rev +40.8% YoY to ₹429 Cr, loss narrowed to ₹6.4 Cr (vs ₹23.0 Cr), India ROM 13.3%.",
    },
    {
        "slug": "dmart_481_margin_math", "left": "₹66,968 Cr", "right": "₹4.81 PROFIT",
        "hook": "₹100 पर ₹4.81?",
        "short_title": "DMart Sells ₹66,968 Cr But Keeps Only ₹4.81 Per ₹100 #shorts",
        "long_title": "How DMart Makes ₹3,224 Cr Profit Keeping Just ₹4.81 Per ₹100 | Business Case Study",
        "bars": [("FY26 Rev", 66968, "₹66,968 Cr", (56,189,248)), ("PAT", 3224, "₹3,224 Cr", (16,185,129)), ("Ready Loss", 307, "-₹307 Cr", (239,68,68))],
        "short_vo": "DMart हर 100 रुपये की बिक्री पर सिर्फ़ 4 रुपये 81 पैसे नेट प्रॉफ़िट कमाता है। फिर भी FY26 में स्टैंडअलोन प्रॉफ़िट 3,224 करोड़ रुपये रहा क्योंकि सेल 66,968 करोड़ (+15.9%) थी। सीक्रेट है खुद की ज़मीन, तेज़ सप्लायर पेमेंट और कम खर्च। पर DMart Ready ने 4,094 करोड़ रेवेन्यू पर 307 करोड़ का लॉस दिया, इसलिए कंसॉलिडेटेड PAT 2,970 करोड़ रहा।",
        "facts": "Avenue Supermarts (DMart): FY26 standalone rev ₹66,968 Cr (+15.9%), PAT ₹3,224 Cr (4.81% margin). Consolidated PAT ₹2,970 Cr due to DMart Ready (₹4,094 Cr rev, ₹307 Cr loss). Q2 FY27: 518 stores, ₹19,206 Cr rev, ₹804 Cr PAT.",
    },
    {
        "slug": "balaji_wafers_profit_paradox", "left": "3 Cr PACKS", "right": "PROFIT HALVED",
        "hook": "सेल बढ़ी, प्रॉफ़िट आधा?",
        "short_title": "Balaji Wafers Sold ₹6,459 Cr Yet Profit Halved in FY25 #shorts",
        "long_title": "How Balaji Wafers Grew Revenue 18% to ₹6,459 Cr While Profit Halved | Case Study",
        "bars": [("FY24 PAT", 579, "₹579 Cr", (16,185,129)), ("FY25 PAT", 291, "₹291 Cr", (239,68,68)), ("FY25 Rev", 6459, "₹6,459 Cr", (56,189,248))],
        "short_vo": "Balaji Wafers रोज़ 3 करोड़ पैकेट बनाता है! FY25 रेवेन्यू 18.4% बढ़कर 6,459 करोड़ हुआ, फिर भी नेट प्रॉफ़िट 579 करोड़ से गिरकर आधा—सिर्फ़ 291 करोड़ रह गया। ₹5 और ₹10 के पैकेट में महंगाई बढ़ने पर कीमत बढ़ाना मुश्किल है; EBITDA मार्जिन 7.9% रहा।",
        "facts": "Balaji Wafers: FY25 rev ₹6,459 Cr (+18.4% vs FY24 ₹5,454 Cr), PAT fell ₹579 Cr to ₹291 Cr, EBITDA margin 7.9%, ~3 crore packets/day.",
    },
    {
        "slug": "haldiram_lakh_crore_math", "left": "₹12,977 Cr", "right": "₹1,195 Cr PAT",
        "hook": "1 लाख करोड़ IPO?",
        "short_title": "How Haldiram Makes ₹1,195 Cr Net Profit With Almost Zero Debt #shorts",
        "long_title": "How Haldiram Built a ₹1,195 Cr Profit Machine & ₹1 Lakh Cr IPO Plan | Case Study",
        "bars": [("FY25 Rev", 12977, "₹12,977 Cr", (56,189,248)), ("PAT", 1195, "₹1,195 Cr", (16,185,129)), ("Debt", 64, "₹64 Cr", (245,158,11))],
        "short_vo": "1937 की एक बीकानेर दुकान आज 1 लाख करोड़ IPO की तैयारी कर रही है! Crisil के मुताबिक Haldiram FY25 रेवेन्यू 12,977 करोड़ और नेट प्रॉफ़िट 1,195 करोड़ रुपये रहा। कर्ज़ 555 करोड़ से घटकर 64 करोड़ रह गया। क्या 83x P/E पर यह सस्ता है?",
        "facts": "Haldiram Snacks Food (Crisil Jan 2026): FY25 rev ₹12,977 Cr, PAT ₹1,195 Cr (~18-19% operating margin), debt cut ₹555 Cr -> ₹64 Cr, cash >₹1,000 Cr, pre-IPO ~₹85,000 Cr, target ₹1 lakh Cr+ (~83x P/E).",
    },
    {
        "slug": "parle_agro_fy26_slide", "left": "FROOTI GIANT", "right": "-24.9% PROFIT",
        "hook": "प्रॉफ़िट 25% गिरा?",
        "short_title": "Parle Agro FY26 Revenue Down 6.6%, Profit Slides 24.9% #shorts",
        "long_title": "Why Parle Agro's Profit Dropped 24.9% in FY26 Amid India's Cola War | Case Study",
        "bars": [("FY25 Inc", 3370, "₹3,370 Cr", (56,189,248)), ("FY26 Rev", 3147, "₹3,147 Cr", (245,158,11)), ("FY25 PAT", 115.4, "₹115 Cr", (239,68,68))],
        "short_vo": "Frooti और Appy Fizz बनाने वाली Parle Agro का FY26 रेवेन्यू 6.6% गिरकर 3,147.3 करोड़ रहा (FY25: 3,370.14 करोड़), और नेट प्रॉफ़िट 24.9% लुढ़क गया। ₹10 बेवरेज प्राइस वॉर ने पतले मार्जिन पर सीधी चोट दी है।",
        "facts": "Parle Agro: FY25 gross income ₹3,370.14 Cr, PAT ₹115.38 Cr. FY26 revenue fell 6.6% to ₹3,147.3 Cr, net profit dropped 24.9%.",
    },
]

def _font(cands: List[str], size: int):
    for p in cands:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size=size)
            except OSError: pass
    return ImageFont.load_default()

def _wrap(draw, text: str, font, max_w: int) -> List[str]:
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textbbox((0, 0), t, font=font)[2] <= max_w or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def _stext(draw, xy, text, font, fill, sw=4, anchor="la"):
    x, y = xy
    draw.text((x+3, y+4), text, font=font, fill=(0,0,0), anchor=anchor)
    draw.text((x, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=(0,0,0), anchor=anchor)

def load_used() -> Dict[str, List[str]]:
    d = json.loads(USED_TOPICS_FILE.read_text("utf-8")) if USED_TOPICS_FILE.exists() else {"short": [], "long": []}
    for k in ("short", "long"):
        d.setdefault(k, [])
        for b in ALREADY_PUBLISHED:
            if b not in d[k]: d[k].append(b)
    return d

def score_virality(headline: str) -> int:
    h = headline.lower()
    if any(n in h for n in BORING_NOISE): return -100
    s = sum(22 for b in BIG_BRANDS if b in h)
    s += sum(pts for w, pts in PARADOX_TRIGGERS.items() if re.search(rf"\b{re.escape(w)}\b", h))
    if re.search(r"(₹|rs\.?|\$|crore|lakh|billion|%)", h): s += 14
    if 38 <= len(headline) <= 95: s += 8
    return s

def _slug(t: str) -> str:
    return f"rss_{re.sub(r'[^a-z0-9]+', '_', t.lower()).strip('_')[:34]}_{hashlib.md5(t.encode()).hexdigest()[:6]}"

def fetch_rss_topic(used_set: set) -> Dict:
    cands = []
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 MarginBriefBot/1.0"})
            r.raise_for_status()
            for item in ET.fromstring(r.content).findall(".//item")[:25]:
                title = re.sub(r"\s+-\s+[^-]+$", "", (item.findtext("title") or "").strip()).replace("<","").replace(">","")
                if len(title) < 20 or _slug(title) in used_set: continue
                vs = score_virality(title)
                if vs >= 12: cands.append((vs, title, re.sub(r"<[^>]+>", " ", item.findtext("description") or "").strip()))
        except Exception as e: print(f"RSS warn: {e}")
    if not cands: raise RuntimeError("No high-scoring viral topics found today.")
    cands.sort(key=lambda x: x[0], reverse=True)
    score, headline, desc = cands[0]
    print(f"Picked viral topic (score={score}): {headline}")
    return {
        "slug": _slug(headline), "left": "INDIA BIZ", "right": "BREAKING", "hook": "असली गणित?",
        "short_title": f"{headline[:82]} #shorts", "long_title": f"{headline[:82]} | India Business Breakdown",
        "bars": [("Signal", 85, "HIGH", (245,158,11)), ("Margin", 92, "KEY", (16,185,129)), ("Risk", 68, "WATCH", (239,68,68))],
        "short_vo": f"आज की बड़ी इंडियन बिज़नेस खबर: {headline}। रेवेन्यू से ज़्यादा ज़रूरी होता है नेट प्रॉफ़िट और फ़िक्स्ड कॉस्ट का गणित। आपको क्या लगता है, आगे क्या होगा? कमेंट में बताओ।",
        "facts": f"{headline}. {desc[:320]}",
    }

def expand_long_script(topic: Dict) -> List[Tuple[str, str, str]]:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        try:
            prompt = f"Write a gripping Hindi-Devanagari YouTube documentary JSON for The Margin Brief on: {topic['long_title']}. Verified facts ONLY: {topic['facts']}. Return JSON key 'chapters': list of 9 [tag, title, body] items (~1450 total words, shock hook, open loops, no invented numbers)."
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=75)
            r.raise_for_status()
            chs = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"]).get("chapters", [])
            if chs: return [(c[0], c[1], c[2]) for c in chs]
        except Exception as e: print(f"Gemini key fallback: {e}")
    f = topic["facts"]
    return [
        ("01 | THE PARADOX", topic["long_title"][:52], f"Is headline के पीछे असली गणित क्या है? {f}। अक्सर लोग भीड़ या बड़ी बिक्री देखकर मान लेते हैं कि कंपनी नोट छाप रही है, पर असली कहानी हमेशा प्रॉफ़िट और लॉस अकाउंट की गहराई में छुपी होती है।"),
        ("02 | REVENUE VS PROFIT", "Numbers Don't Lie", f"सबसे पहला नियम: Revenue और Net Profit को कभी एक मत समझिए। {f}। किराया, सैलरी, कच्चा माल, ब्याज और डेप्रिसिएशन तय करते हैं कि बिक्री का कितना हिस्सा सच में मालिक की जेब में बचा।"),
        ("03 | FIXED COST TRAP", "Why Scale Can Hurt Margins", "जब कोई भारतीय ब्रांड तेज़ी से विस्तार करता है, तो फ़िक्स्ड कॉस्ट पहले बढ़ती है और प्रॉफ़िट बाद में। ऑफ़-पीक दिनों में भी किराया और बिजली पूरी लगती है। यही कारण है कि बड़े ब्रांड भी अचानक घाटे या मार्जिन प्रेशर में आ जाते हैं।"),
        ("04 | CONSUMER PSYCHOLOGY", "Price Point Power in India", "भारत का मिडिल-क्लास बाज़ार हर रुपये का हिसाब रखता है। ₹5, ₹10, ₹199 या फ़िक्स्ड बुफे प्राइस जैसी सीमाओं के बाहर कीमत बढ़ाना बहुत कठिन होता है। जब महंगाई बढ़ती है, तो कमजोर ब्रांड सबसे पहले टूटते हैं।"),
        ("05 | FINAL VERDICT", "Your Honest Call", "असली विजेता वही बनता है जो विस्तार से पहले यूनिट इकोनॉमिक्स बचाता है। कमेंट में अपना साफ़ YES या NO लिखिए और ऐसे ही सत्यापित केस स्टडी के लिए The Margin Brief को सब्सक्राइब कीजिए।"),
    ]

def pick_topic(mode: str, forced: Optional[str]) -> Tuple[Dict, Dict[str, List[str]]]:
    used = load_used()
    used_set = set(used[mode])
    if forced:
        if forced in used_set: raise RuntimeError(f"Duplicate blocked: {forced}")
        for t in CURATED:
            if t["slug"] == forced: return t, used
    for t in CURATED:
        if t["slug"] not in used_set: return t, used
    return fetch_rss_topic(used_set), used

def make_bg(w: int, h: int, accent) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny, nx = yy / max(h-1,1), xx / max(w-1,1)
    arr = np.stack([
        np.clip(10 + 22*(1-ny) + accent[0]*0.14*np.exp(-((nx-0.15)**2+(ny-0.25)**2)*5), 0, 255),
        np.clip(14 + 26*(1-ny) + accent[1]*0.12*np.exp(-((nx-0.85)**2+(ny-0.75)**2)*5), 0, 255),
        np.clip(24 + 34*(1-ny), 0, 255),
    ], axis=-1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")

def make_thumb(topic: Dict, out: Path) -> None:
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (12,16,26))
    d = ImageDraw.Draw(img)
    for y in range(h):
        sx = int(w*0.52 - (y - h/2)*0.12)
        d.line([(0,y),(sx,y)], fill=(45,22,28))
        d.line([(sx,y),(w,y)], fill=(18,22,38))
    d.line([(int(w*0.56),0),(int(w*0.48),h)], fill=(255,255,255), width=10)
    d.line([(int(w*0.56),0),(int(w*0.48),h)], fill=(245,158,11), width=4)
    _stext(d, (60,70), topic["left"], _font(FONTS_LATIN, 72), (255,255,255), 7)
    _stext(d, (w-60,70), topic["right"], _font(FONTS_LATIN, 72), (255,220,90), 7, "ra")
    d.ellipse((w//2-56, h//2-76, w//2+56, h//2+36), fill=(220,38,38), outline=(255,255,255), width=5)
    _stext(d, (w//2, h//2-18), "VS", _font(FONTS_LATIN, 54), (255,255,255), 3, "mm")
    b = Image.new("RGBA", (620,120), (0,0,0,0))
    bd = ImageDraw.Draw(b)
    bd.polygon([(14,18),(608,8),(596,108),(4,102)], fill=(210,28,28,245))
    bd.text((310,58), topic["hook"], font=_font(FONTS_BOLD, 64), fill=(255,255,255,255), anchor="mm")
    b = b.rotate(3, resample=Image.BICUBIC, expand=True)
    img.paste(b, (54, h-185), b)
    img.save(out, "JPEG", quality=92, optimize=True)

def encode(frames, w, h, fps, audio, out, crf=29):
    p = subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-vcodec","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(fps),"-i","-","-i",str(audio),"-c:v","libx264","-preset","veryfast","-crf",str(crf),"-pix_fmt","yuv420p","-c:a","aac","-b:a","96k","-shortest","-movflags","+faststart",str(out)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fr in frames:
        try: p.stdin.write(fr.tobytes())
        except BrokenPipeError: break
    p.stdin.close(); err = p.stderr.read().decode("utf-8","ignore")
    if p.wait() != 0: raise RuntimeError(err[-900:])

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["short","long"], default="short")
    ap.add_argument("--topic", default=None)
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--mark-used", action="store_true")
    a = ap.parse_args()
    topic, used = pick_topic(a.mode, a.topic)
    out_dir = Path(a.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    thumb = out_dir / "thumbnail.jpg"; make_thumb(topic, thumb)
    vo = out_dir / "vo.mp3"; mp4 = out_dir / f"{topic['slug']}_{a.mode}.mp4"
    if a.mode == "short":
        w, h, fps, text = 1080, 1920, 10, topic["short_vo"]
        title = topic["short_title"]
        desc = f"{title}\n\nVerified case study (Revenue vs Net Profit separated). Fair Use Section 107 / AI-Assisted content.\n#shorts #businesscasestudy #themarginbrief"
    else:
        chs = expand_long_script(topic)
        w, h, fps = 1280, 720, 6
        text = "\n\n".join(f"{t}. {b}" for _, t, b in chs)
        title = topic["long_title"]
        desc = f"{title}\n\nVerified case study.\n" + "\n".join(f"- {tg}: {t}" for tg,t,_ in chs) + "\n\nFair Use Section 107 / AI-Assisted content.\n#businesscasestudy #themarginbrief"
    asyncio.run(edge_tts.Communicate(text=text, voice="hi-IN-MadhurNeural", rate="+4%").save(str(vo)))
    dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(vo)], text=True).strip())
    nf = max(1, int(math.ceil(dur * fps)))
    sents = [s.strip() for s in text.replace("।",".").split(".") if s.strip()] or [text]
    def gen():
        for i in range(nf):
            prog = i / max(1, nf-1)
            img = make_bg(w, h, (239,68,68) if prog < 0.6 else (16,185,129))
            d = ImageDraw.Draw(img)
            d.rectangle((0,0,int(w*prog),10), fill=(245,158,11))
            _stext(d, (w//2, 120 if a.mode=="short" else 70), topic["hook"], _font(FONTS_BOLD, 64 if a.mode=="short" else 48), (255,255,255), 5, "mm")
            cap = sents[min(len(sents)-1, int(prog*len(sents)))]
            cy = 1080 if a.mode=="short" else 230
            for ln in _wrap(d, cap, _font(FONTS_BOLD, 46 if a.mode=="short" else 34), w-140)[:4]:
                _stext(d, (w//2, cy), ln, _font(FONTS_BOLD, 46 if a.mode=="short" else 34), (255,255,255), 4, "mm"); cy += 62 if a.mode=="short" else 48
            mx = max(b[1] for b in topic["bars"]) or 1.0
            for bi, (lbl, val, txt, col) in enumerate(topic["bars"]):
                if a.mode=="short":
                    y = 420 + bi*140; bx0, bx1 = 110, w-110
                    d.rounded_rectangle((bx0,y,bx1,y+80), 14, fill=(28,36,54))
                    d.rounded_rectangle((bx0,y,bx0+max(24,int((bx1-bx0)*(val/mx)*min(1,prog*1.5))),y+80), 14, fill=col)
                    d.text((bx0,y-34), lbl, font=_font(FONTS_LATIN,34), fill=(220,228,240))
                    _stext(d, (bx1-16,y+40), txt, _font(FONTS_LATIN,40), (255,255,255), 3, "rm")
                else:
                    bw = (w-180)//len(topic["bars"]); bx = 70 + bi*bw
                    d.rounded_rectangle((bx,535,bx+bw-22,652), 14, fill=(22,28,44))
                    d.rounded_rectangle((bx+12,608,bx+12+max(16,int((bw-46)*(val/mx)*min(1,prog*1.5))),634), 8, fill=col)
                    d.text((bx+16,550), lbl, font=_font(FONTS_LATIN,22), fill=(200,210,228))
                    d.text((bx+bw-34,550), txt, font=_font(FONTS_LATIN,28), fill=(255,255,255), anchor="ra")
            yield np.asarray(img)
    encode(gen(), w, h, fps, vo, mp4, crf=28 if a.mode=="short" else 30)
    meta = {"mode": a.mode, "slug": topic["slug"], "title": title, "description": desc, "video_file": mp4.name, "thumb_file": thumb.name, "duration_sec": round(dur,1)}
    (out_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    if a.mark_used:
        used[a.mode].append(topic["slug"])
        USED_TOPICS_FILE.write_text(json.dumps(used, ensure_ascii=False, indent=2), "utf-8")
    print(f"OK {mp4.name} ({dur:.1f}s)")
    return 0

if __name__ == "__main__": sys.exit(main())
