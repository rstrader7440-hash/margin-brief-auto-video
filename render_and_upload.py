#!/usr/bin/env python3
"""The Margin Brief — Zero-Touch Dual-Format Engine (v7.0 Visual Scene + Ken Burns + TTS-Retry)."""
from __future__ import annotations
import argparse, asyncio, hashlib, json, math, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from io import BytesIO
from urllib.parse import quote
import edge_tts, numpy as np, requests
from PIL import Image, ImageDraw, ImageFont

USED_TOPICS_FILE = Path("used_topics.json")
ALREADY_PUBLISHED = {
    "nirma_vs_hul", "byjus_fall", "campa_cola_vs_coke",
    "zudio_vs_zara", "barbeque_nation_buffet_paradox", "dmart_481_margin_math",
}
GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
RETRY_DELAYS = (5, 15, 30)
MIN_LONG_WORDS = 950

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

CURATED: List[Dict] = [
    {
        "slug": "balaji_wafers_profit_paradox",
        "left": "3 Cr PACKS/DAY",
        "right": "PROFIT HALVED",
        "hook": "सेल बढ़ी, प्रॉफ़िट आधा?",
        "short_title": "Balaji Wafers Sold ₹6,459 Cr Yet Profit Halved in FY25 #shorts",
        "long_title": "How Balaji Wafers Grew Revenue 18% to ₹6,459 Cr While Profit Halved | Case Study",
        "bars": [
            ("FY24 PAT", 579, "₹579 Cr", (16, 185, 129)),
            ("FY25 PAT", 291, "₹291 Cr", (239, 68, 68)),
            ("FY25 Rev", 6459, "₹6,459 Cr", (56, 189, 248)),
        ],
        "short_vo": (
            "Balaji Wafers रोज़ करीब तीन करोड़ पैकेट बेचता है, फिर भी उसका मुनाफ़ा आधा कैसे हो गया? "
            "FY25 में कंपनी का रेवेन्यू 18.4 प्रतिशत बढ़कर 6,459 करोड़ रुपये पहुँचा, जो FY24 में 5,454 करोड़ था। "
            "लेकिन नेट प्रॉफ़िट 579 करोड़ से सीधे गिरकर सिर्फ़ 291 करोड़ रुपये रह गया। "
            "असली वजह है पाँच और दस रुपये के पैकेट का प्राइस ट्रैप—आलू, पैकेजिंग और खाने के तेल के दाम बढ़ने पर भी कीमत बढ़ाना मुश्किल होता है, इसलिए मार्जिन सीधे सिकुड़ जाता है। "
            "फिर भी General Atlantic ने कंपनी को करीब 35,000 करोड़ रुपये पर वैल्यू किया। "
            "कमेंट में बताओ, क्या Balaji को कीमत बढ़ानी चाहिए?"
        ),
        "facts": (
            "Balaji Wafers Pvt Ltd (Rajkot, Tofler/CapitalVia filings): FY22 rev ₹4,003 Cr (PAT ₹6 Cr); "
            "FY23 rev ₹4,925 Cr (PAT ₹409 Cr); FY24 rev ₹5,454 Cr (PAT ₹579 Cr); "
            "FY25 rev ₹6,459 Cr (+18.4% YoY), PAT halved to ₹291 Cr. ~3 crore packets/day. "
            "General Atlantic announced ~7% stake deal in Jan 2026 (~₹35,000 Cr valuation, CCI approved Mar 2026)."
        ),
        "long_chapters": [
            ("01 | THE PARADOX", "3 Crore Packets Daily, Yet Profit Halved",
             "ज़रा सोचिए, एक भारतीय कंपनी रोज़ करीब तीन करोड़ वेफ़र पैकेट बेच रही है। उसकी फ़ैक्ट्रियाँ पूरी क्षमता से चल रही हैं और सालाना बिक्री हर साल नई ऊँचाई छू रही है। FY25 में Balaji Wafers का रेवेन्यू 18.4 प्रतिशत बढ़कर 6,459 करोड़ रुपये पहुँच गया। किसी भी आम दर्शक को लगेगा कि कंपनी नोट छाप रही होगी। लेकिन जैसे ही हम प्रॉफ़िट एंड लॉस अकाउंट खोलते हैं, कहानी पलट जाती है। FY24 में 579 करोड़ रुपये का नेट प्रॉफ़िट कमाने वाली Balaji Wafers का FY25 मुनाफ़ा लगभग आधा होकर सिर्फ़ 291 करोड़ रुपये रह गया। यही है स्नैक इंडस्ट्री का सबसे बड़ा पैराडॉक्स—जहाँ बिक्री बढ़ती रहती है, पर मालिक की जेब में बचने वाला मुनाफ़ा अचानक गायब हो सकता है।"),
            ("02 | REVENUE VS PROFIT", "The 4-Year Financial Rollercoaster",
             "असली कहानी समझने के लिए रेवेन्यू और नेट प्रॉफ़िट को अलग-अलग देखना ज़रूरी है। कंपनी रजिस्ट्रार फाइलिंग्स के मुताबिक FY21 में Balaji की बिक्री 2,939 करोड़ रुपये थी और नेट प्रॉफ़िट सिर्फ़ 25 करोड़ रुपये बचा था। FY22 में तो और चौंकाने वाला आँकड़ा सामने आया—बिक्री उछलकर 4,003 करोड़ रुपये हुई, लेकिन नेट प्रॉफ़िट घटकर मात्र 6 करोड़ रुपये रह गया। इसके बाद FY23 में 4,925 करोड़ की बिक्री पर 409 करोड़ का प्रॉफ़िट आया और FY24 में 5,454 करोड़ की बिक्री पर 579 करोड़ का रिकॉर्ड मुनाफ़ा दर्ज हुआ। फिर FY25 में बिक्री 6,459 करोड़ पार कर गई, पर प्रॉफ़िट फिसलकर 291 करोड़ पर आ गया। मतलब सेल्स लाइन सीधी ऊपर है, पर प्रॉफ़िट लाइन रोलरकोस्टर की तरह उछल-कूद कर रही है।"),
            ("03 | THE ₹5 AND ₹10 TRAP", "Why Price Hikes Are Nearly Impossible",
             "अब सबसे बड़ा सवाल—इतने बड़े ब्रांड ने अपने पैकेट का दाम क्यों नहीं बढ़ाया? जवाब है भारत के मास-मार्केट की साइकोलॉजी। छोटे शहरों, रेलवे स्टेशनों और किराना दुकानों में पाँच रुपये और दस रुपये सिर्फ़ कीमत नहीं, बल्कि आदत हैं। अगर एक ग्राहक की जेब में दस रुपये का सिक्का है, तो वह बारह रुपये का पैकेट नहीं खरीदेगा—वह तुरंत बगल में टँगा दूसरा ब्रांड उठा लेगा। इसलिए Balaji और उसके प्रतिद्वंद्वियों को कीमत स्थिर रखनी पड़ती है और ग्रामेज़ से बैलेंस बनाना पड़ता है। लेकिन Balaji की पहचान ही 'ज़्यादा वेफ़र्स कम दाम में' रही है, इसलिए हर बार वज़न घटाने पर ब्रांड के भरोसे को चोट लग सकती है।"),
            ("04 | COMMODITY SQUEEZE", "How Potato & Oil Prices Eat Margins",
             "नमकीन और चिप्स के धंधे में दो कच्चे माल सबसे बड़ी जान और सबसे बड़ा ख़तरा होते हैं—आलू और खाने का तेल। जब भी मानसून बिगड़ता है या ग्लोबल ऑयल मार्केट में तेज़ी आती है, तो पैकेट के अंदर की लागत तुरंत बढ़ जाती है। अगर कंपनी रोज़ तीन करोड़ पैकेट बना रही है, तो हर पैकेट पर सिर्फ़ दस पैसे की अतिरिक्त लागत भी सालाना स्तर पर करोड़ों रुपये के प्रॉफ़िट को साफ़ कर सकती है। इसके अलावा पैकेजिंग फ़िल्म, डीज़ल और ट्रांसपोर्टेशन खर्च लगातार ऊपर जाते हैं। FY22 में 4,003 करोड़ की बिक्री पर सिर्फ़ 6 करोड़ प्रॉफ़िट यही दिखाता है कि पतले मार्जिन वाले बिज़नेस में इनपुट कॉस्ट की एक छोटी लहर भी मुनाफ़े को शून्य के करीब ला सकती है।"),
            ("05 | DISTRIBUTION MOAT", "How A Cinema Canteen Beat Giants",
             "इतनी कड़ी चुनौती के बावजूद Balaji ने PepsiCo जैसे ग्लोबल दिग्गज को गुजरात और महाराष्ट्र में कड़ी टक्कर कैसे दी? राजकोट के एक छोटे सिनेमा कैंटीन से निकली चंदूभाई विरानी की कंपनी ने विज्ञापन से ज़्यादा पैकेट की क्वालिटी, स्थानीय स्वाद और सप्लाई चेन पर पैसा लगाया। जहाँ बड़ी मल्टीनेशनल कंपनियाँ सेलिब्रिटी प्रचार और ऊँचे ट्रेड मार्जिन पर खर्च करती थीं, वहाँ Balaji ने कम विज्ञापन खर्च के साथ ज़्यादा मात्रा देकर किराना दुकानदारों का भरोसा जीता। यही वजह है कि साल 2014 में करीब 1,000 करोड़ की बिक्री के समय जब एक मल्टीनेशनल कंपनी ने 4,000 करोड़ से ज़्यादा का ऑफर दिया, तो विरानी परिवार ने कंट्रोल बेचने से साफ़ मना कर दिया।"),
            ("06 | NORTH INDIA EXPANSION", "Why Costs Jump Before Profits Arrive",
             "अब Balaji सिर्फ़ पश्चिम भारत की कंपनी नहीं रहना चाहती। उत्तर प्रदेश के संडीला (हरदोई) में करीब 497 करोड़ रुपये की परियोजना इसके नए विस्तार का संकेत है। जब कोई क्षेत्रीय ब्रांड नए राज्यों में पाँचवाँ या छठा प्लांट लगाता है, तो फ़ैक्ट्री, कोल्ड स्टोरेज, नई मशीनें और डिस्ट्रीब्यूशन नेटवर्क का खर्च पहले ही दिन शुरू हो जाता है। लेकिन उसी इलाके से पूरा मुनाफ़ा लौटने में कई साल लगते हैं। इस बीच डिप्रिसिएशन, मार्केट एंट्री डिस्काउंट और लॉजिस्टिक्स लागतें सीधे नेट प्रॉफ़िट पर दबाव डालती हैं।"),
            ("07 | ₹35,000 Cr VALUATION", "Why General Atlantic Still Bought In",
             "अब एक दिलचस्प मोड़ देखिए—अगर FY25 में प्रॉफ़िट आधा हो गया था, तो फिर बड़े निवेशक इतनी ऊँची कीमत क्यों दे रहे हैं? जनवरी 2026 में Balaji Wafers और General Atlantic ने एक डील की घोषणा की, जिसमें रिपोर्टों के मुताबिक करीब 7 प्रतिशत हिस्सेदारी लगभग 2,000 करोड़ रुपये से ज़्यादा में बेची गई—यानी कंपनी का वैल्यूएशन करीब 35,000 करोड़ रुपये आँका गया। मार्च 2026 में CCI से मंज़ूरी भी मिली। प्राइवेट इक्विटी निवेशक एक खराब साल का प्रॉफ़िट नहीं देखते; वे देखते हैं 6,459 करोड़ रुपये का भरोसेमंद रेवेन्यू बेस, भारी रिपीट डिमांड और पूरे भारत में फैलने की क्षमता।"),
            ("08 | RISKS & LEGAL WATCH", "What Can Slow Balaji Down Next",
             "लेकिन आगे का रास्ता बिल्कुल आसान नहीं है। पहली बड़ी चुनौती है कॉम्पिटिशन—Haldiram Snacks Food, Bikaji और Lay's अब हर राज्य में आक्रामक दामों के साथ लड़ रहे हैं। दूसरी चुनौती है रेगुलेटरी और टैक्स मामले, जैसे 172 करोड़ रुपये वाला GST क्लासिफिकेशन विवाद। तीसरी चुनौती है कमोडिटी साइकिल—अगर अगले दो साल आलू और तेल महंगे रहे, तो विस्तार के साथ मार्जिन सँभालना और कठिन हो जाएगा। अनलिस्टेड कंपनी होने की वजह से छोटे निवेशकों के लिए हर तिमाही के आँकड़े तुरंत बाहर भी नहीं आते।"),
            ("09 | FINAL VERDICT", "Volume King vs Margin Reality",
             "तो Balaji Wafers की कहानी हमें बिज़नेस का सबसे ज़रूरी सबक सिखाती है। बड़ी बिक्री और भीड़ देखकर किसी कंपनी की सेहत का अंदाज़ा मत लगाओ। असली जीत तब होती है जब आप पाँच और दस रुपये की सीमा में रहते हुए भी अपनी सप्लाई चेन और कच्चे माल की लागत को काबू में रखें। 6,459 करोड़ की सेल और 291 करोड़ का प्रॉफ़िट बताता है कि वॉल्यूम में Balaji राजा है, पर अगले दशक की लड़ाई मार्जिन बचाने की है। कमेंट में साफ़ बताइए—क्या अगले पाँच साल में Balaji पूरे भारत की नंबर एक स्नैक कंपनी बन पाएगी? और ऐसे ही सत्यापित केस स्टडी के लिए The Margin Brief को सब्सक्राइब कीजिए।"),
        ],
    },
    {
        "slug": "haldiram_lakh_crore_math",
        "left": "₹12,977 Cr REV",
        "right": "₹1,195 Cr PAT",
        "hook": "₹1 लाख Cr IPO?",
        "short_title": "How Haldiram Makes ₹1,195 Cr Net Profit With Almost Zero Debt #shorts",
        "long_title": "How Haldiram Built a ₹1,195 Cr Profit Machine & ₹1 Lakh Cr IPO Plan | Case Study",
        "bars": [
            ("FY25 Rev", 12977, "₹12,977 Cr", (56, 189, 248)),
            ("FY25 PAT", 1195, "₹1,195 Cr", (16, 185, 129)),
            ("Debt Left", 64, "₹64 Cr", (245, 158, 11)),
        ],
        "short_vo": (
            "साल 1937 की एक छोटी बीकानेर की नमकीन दुकान आज एक लाख करोड़ रुपये से ज़्यादा के IPO की तैयारी कैसे कर रही है? "
            "Crisil की जनवरी 2026 रिपोर्ट के मुताबिक Haldiram Snacks Food का FY25 रेवेन्यू 12,977 करोड़ रुपये और नेट प्रॉफ़िट 1,195 करोड़ रुपये रहा, यानी 9.2 प्रतिशत नेट मार्जिन। "
            "कंपनी ने अपना कर्ज़ 555 करोड़ से घटाकर सिर्फ़ 64 करोड़ रुपये कर लिया और बैंक में 1,000 करोड़ रुपये से ज़्यादा नकदी रखी है। "
            "लेकिन बड़ा सवाल है—करीब 83 गुना P/E पर यह IPO महंगा सौदा है या भारत की सबसे मजबूत FMCG प्रॉफ़िट मशीन? कमेंट में अपना जवाब बताओ।"
        ),
        "facts": (
            "Haldiram Snacks Food Pvt Ltd (Crisil Ratings Jan 29, 2026): FY25 revenue ₹12,977 Cr, PAT ₹1,195 Cr "
            "(9.2% PAT margin, ~18-19% operating margin). Debt cut from ₹555 Cr (FY25) to ₹64 Cr (Dec 2025). "
            "Cash/liquid investments >₹1,000 Cr. Annual cash accruals expected ₹1,400-1,500 Cr. "
            "Pre-IPO valuation ~₹85,000 Cr ($10B); reported IPO target above ₹1 lakh Cr (~83x FY25 PAT)."
        ),
        "long_chapters": [
            ("01 | THE PARADOX", "Why Is A Cash-Rich Giant Going Public?",
             "ज़्यादातर भारतीय कंपनियाँ शेयर बाज़ार में IPO तब लाती हैं जब या तो उन्हें भारी कर्ज़ चुकाना हो या काम चलाने के लिए पैसे की कमी हो। लेकिन Haldiram Snacks Food के साथ मामला बिल्कुल उल्टा है। कंपनी पहले से ही भारी मुनाफ़े में है। बैंक में एक हज़ार करोड़ रुपये से ज़्यादा नकदी पड़ी है और कर्ज़ घटकर लगभग खत्म हो चुका है। फिर भी यह एक लाख करोड़ रुपये से ज़्यादा वैल्यूएशन वाला IPO प्लान कर रही है। तो आखिर 1937 में बीकानेर की एक छोटी सी दुकान से शुरू हुई यह कंपनी जनता से पैसा क्यों माँग रही है? चलिए असली आँकड़ों के साथ इसका पूरा गणित समझते हैं।"),
            ("02 | REVENUE VS PROFIT", "Inside The ₹12,977 Crore Machine",
             "Crisil Ratings की 29 जनवरी 2026 की रिपोर्ट के अनुसार FY25 में Haldiram Snacks Food का रेवेन्यू 12,977 करोड़ रुपये रहा। लेकिन सिर्फ़ बिक्री का आंकड़ा काफ़ी नहीं होता; असली ताकत दिखती है नेट प्रॉफ़िट में। इसी साल कंपनी ने 1,195 करोड़ रुपये का नेट प्रॉफ़िट कमाया। मतलब हर सौ रुपये की बिक्री पर करीब नौ रुपये बीस पैसे शुद्ध मुनाफ़ा बचा। अगर ऑपरेटिंग मार्जिन देखें तो वह करीब 18 से 19 प्रतिशत है, जो भारत की दिग्गज FMCG कंपनियों के बराबर खड़ा होता है। जहाँ दूसरी स्नैक कंपनियाँ पतले मार्जिन से जूझ रही हैं, वहाँ Haldiram का यह मार्जिन असाधारण है।"),
            ("03 | NEAR-ZERO DEBT", "Balance Sheet Built Like A Fortress",
             "कई परिवार-संचालित कंपनियाँ तेज़ विस्तार के चक्कर में कर्ज़ के बोझ तले दब जाती हैं। Haldiram ने उल्टा रास्ता चुना। Crisil के मुताबिक कंपनी ने अपने टर्म लोन समय से पहले चुकाकर कुल बकाया कर्ज़ 555 करोड़ रुपये से घटाकर दिसंबर 2025 तक सिर्फ़ 64 करोड़ रुपये कर लिया। इतनी बड़ी कंपनी पर केवल 64 करोड़ का कर्ज़ न के बराबर है। इंटरेस्ट कवरेज रेशियो 63.9 गुना है और सालाना कैश एक्रुअल 1,400 से 1,500 करोड़ रुपये रहने की उम्मीद है, जबकि सालाना कैपेक्स सिर्फ़ 500 से 600 करोड़ के आसपास है। मतलब कंपनी अपने विस्तार का खर्च खुद के कैश से निकाल लेती है।"),
            ("04 | BRAND & PRICING POWER", "Why Indians Trust Bhujia Over Chips",
             "इतने ऊँचे मार्जिन के पीछे सिर्फ़ पैकेट बेचना नहीं, बल्कि एक सदी का भरोसा है। 1937 में गंगा बिशन अग्रवाल की एक दुकान से शुरू हुआ ब्रांड आज भुजिया, नमकीन, मिठाई और रेडी-टू-ईट श्रेणी में भारत का सबसे पहचाना नाम बन चुका है। जब कोई परिवार त्योहार पर मिठाई खरीदता है या सफ़र में नमकीन उठाता है, तो वह अक्सर पाँच रुपये ज़्यादा देकर भी भरोसेमंद नाम चुनता है। इसी ब्रांड पावर की वजह से Haldiram को सिर्फ़ डिस्काउंट की लड़ाई नहीं लड़नी पड़ती, जैसा कई क्षेत्रीय ब्रांड्स को करना पड़ता है।"),
            ("05 | CONSOLIDATION EDGE", "Merging Scale Without Losing Focus",
             "Haldiram Snacks Food के पीछे अलग-अलग क्षेत्रीय इकाइयों का एकीकरण और मजबूत डिस्ट्रीब्यूशन नेटवर्क है। जब कई प्लांट और ब्रांड एक ही बड़ी छतरी के नीचे आते हैं, तो कच्चे माल की खरीद थोक में होती है, लॉजिस्टिक्स की लागत घटती है और नई श्रेणियों में तेज़ी से पहुँचा जा सकता है। लेकिन एकीकरण के साथ चुनौती भी आती है—अलग टीमों और सिस्टम को जोड़ते समय शुरुआत में ग्रोथ की रफ़्तार थोड़ी धीमी हो सकती है।"),
            ("06 | THE ₹85,000 Cr TO ₹1 LAKH Cr JUMP", "Fresh Issue vs OFS Reality",
             "साल 2025 के प्री-IPO निवेश राउंड में कंपनी का वैल्यूएशन करीब 85,000 करोड़ रुपये (लगभग 10 बिलियन डॉलर) आँका गया था। अब मीडिया रिपोर्ट्स बताती हैं कि IPO का लक्ष्य एक लाख करोड़ रुपये से ऊपर है। यहाँ खुदरा निवेशक को एक बेहद ज़रूरी बात देखनी होगी—प्रस्तावित इश्यू में Fresh Issue कितना है और Offer for Sale यानी OFS कितना है। Fresh Issue का पैसा कंपनी के विकास में जाता है, जबकि OFS का पैसा पुराने शेयरधारकों और निवेशकों को एग्ज़िट देने के लिए बाहर जाता है। नकदी से भरी कंपनी में बड़ा OFS कोई आश्चर्य की बात नहीं होगी।"),
            ("07 | 83x P/E CHECK", "Is The Valuation Already Priced In?",
             "अब सबसे सीधा मूल्यांकन सवाल। अगर FY25 का नेट प्रॉफ़िट 1,195 करोड़ रुपये है और IPO वैल्यूएशन एक लाख करोड़ रुपये से ज़्यादा रखा जाता है, तो implied P/E रेशियो करीब 83 गुना बैठता है। यह किसी भी पैमाने पर सस्ता नहीं है। तुलना के लिए Nestlé India जैसी बड़ी लिस्टेड FMCG कंपनियाँ लगभग 70 गुना और Britannia करीब 57 गुना के आसपास रही हैं। जब आप किसी कंपनी के लिए 83 गुना P/E चुकाते हैं, तो बाज़ार पहले से मान चुका होता है कि वह अगले कई साल तक बिना रुके तेज़ मुनाफ़ा बढ़ाती रहेगी।"),
            ("08 | GROWTH RISKS", "Why FY26 Might Be Slower",
             "Crisil ने FY26 में कंपनी की रेवेन्यू ग्रोथ करीब 9 से 10 प्रतिशत रहने का अनुमान जताया है, जो इसके बड़े बेस और शुरुआती कंसॉलिडेशन चुनौतियों को दर्शाता है। इसके अलावा एक्सपोर्ट मार्केट में टैरिफ और विदेशी नियम भी एक जोख़िम हैं। देश के भीतर Balaji Wafers, Bikaji Foods और PepsiCo से लगातार टक्कर मिलती रहती है। अगर अगले दो साल में ग्रोथ एक अंक में फँस गई, तो 83x जैसा महंगा वैल्यूएशन टिकाए रखना कठिन हो सकता है।"),
            ("09 | FINAL VERDICT", "Great Company vs Right Price",
             "शेयर बाज़ार और बिज़नेस का सबसे पुराना नियम याद रखिए—एक शानदार कंपनी और एक अच्छा निवेश हमेशा एक ही चीज़ नहीं होते। वित्तीय रूप से Haldiram Snacks Food भारत की सबसे मजबूत पैकेज्ड फ़ूड कंपनियों में से एक है—12,977 करोड़ रेवेन्यू, 1,195 करोड़ प्रॉफ़िट और लगभग शून्य कर्ज़। लेकिन निवेशक की कमाई कंपनी के इतिहास से नहीं, बल्कि उसके खरीदने के भाव और आगे की ग्रोथ से तय होती है। कमेंट में साफ़ लिखो—क्या आप 83 गुना P/E पर इस IPO में पैसा लगाएंगे? और ऐसे ही साफ़ वित्तीय विश्लेषण के लिए The Margin Brief को सब्सक्राइब कीजिए।"),
        ],
    },
    {
        "slug": "parle_agro_fy26_slide",
        "left": "FROOTI GIANT",
        "right": "-24.9% PROFIT",
        "hook": "प्रॉफ़िट 25% गिरा?",
        "short_title": "Parle Agro FY26 Revenue Down 6.6%, Profit Slides 24.9% #shorts",
        "long_title": "Why Parle Agro's Profit Dropped 24.9% in FY26 Amid India's Cola War | Case Study",
        "bars": [
            ("FY25 Inc", 3370, "₹3,370 Cr", (56, 189, 248)),
            ("FY26 Rev", 3147, "₹3,147 Cr", (245, 158, 11)),
            ("FY25 PAT", 115.4, "₹115 Cr", (239, 68, 68)),
        ],
        "short_vo": (
            "Frooti और Appy Fizz बनाने वाली मशहूर भारतीय कंपनी Parle Agro का FY26 में रेवेन्यू भी गिरा और नेट प्रॉफ़िट तो सीधे एक चौथाई टूट गया। "
            "FY25 में कंपनी की ग्रॉस इनकम 3,370.14 करोड़ रुपये और नेट प्रॉफ़िट 115.38 करोड़ रुपये था—मतलब पहले से ही सिर्फ़ करीब 3.4 प्रतिशत मार्जिन। "
            "लेकिन FY26 में रेवेन्यू 6.6 प्रतिशत घटकर 3,147.3 करोड़ रुपये रह गया और नेट प्रॉफ़िट 24.9 प्रतिशत लुढ़क गया। "
            "आखिर Campa Cola, Coke और Pepsi की 10 रुपये वाली ड्रिंक वॉर ने इतने बड़े ब्रांड का मुनाफ़ा कैसे निचोड़ दिया? कमेंट में बताओ।"
        ),
        "facts": (
            "Parle Agro: FY25 gross income ₹3,370.14 Cr, PAT ₹115.38 Cr. "
            "FY26 revenue fell 6.6% YoY to ₹3,147.3 Cr, net profit dropped 24.9% YoY amid India's ₹10 beverage price war."
        ),
        "long_chapters": [
            ("01 | THE PARADOX", "A Household Icon Feeling The Heat",
             "भारत में शायद ही कोई ऐसा व्यक्ति हो जिसने बचपन में Frooti या Appy Fizz न पी हो। दशकों से Parle Agro भारतीय बेवरेज बाज़ार की सबसे मजबूत घरेलू कंपनियों में गिनी जाती रही है। फिर ऐसा क्या हुआ कि FY26 में इस ब्रांड की बिक्री 6.6 प्रतिशत घटकर 3,147.3 करोड़ रुपये रह गई और नेट प्रॉफ़िट सीधे 24.9 प्रतिशत लुढ़क गया? असली जवाब किसी एक खराब विज्ञापन में नहीं, बल्कि भारत के दस रुपये वाले कोल्ड ड्रिंक प्राइस वॉर और पतले मार्जिन के गणित में छुपा है।"),
            ("02 | REVENUE VS PROFIT", "Reading The FY25 To FY26 Slide",
             "पहले आंकड़ों को साफ़-साफ़ अलग रखते हैं। FY25 में Parle Agro की ग्रॉस इनकम 3,370.14 करोड़ रुपये थी और नेट प्रॉफ़िट 115.38 करोड़ रुपये रहा। ध्यान दीजिए—तीन हज़ार तीन सौ सत्तर करोड़ रुपये के कारोबार पर भी नेट मार्जिन सिर्फ़ करीब तीन दशमलव चार प्रतिशत के आसपास था। अब ऐसे पतले मार्जिन पर अगर FY26 में बिक्री 6.6 प्रतिशत गिरकर 3,147.3 करोड़ रुपये रह जाए, तो फ़िक्स्ड कॉस्ट का असर कई गुना तेज़ पड़ता है। इसी वजह से सिर्फ़ 6.6 प्रतिशत की सेल गिरावट ने नेट प्रॉफ़िट को 24.9 प्रतिशत तक नीचे धकेल दिया।"),
            ("03 | OPERATING LEVERAGE", "Why A 6% Dip Cuts Profit By 25%",
             "इस गणित को बिज़नेस की भाषा में ऑपरेटिंग लीवरेज कहते हैं। बॉटलिंग प्लांट, कोल्ड चेन, स्टाफ़ सैलरी, डिस्ट्रीब्यूशन और विज्ञापन खर्च पहले से तय होते हैं। जब बोतलें तेज़ी से बिकती हैं, तो यह खर्च हर बोतल में बँट जाता है और मुनाफ़ा उछलता है। लेकिन जैसे ही वॉल्यूम छह या सात प्रतिशत घटता है, तयशुदा खर्च कम नहीं होते और सीधे नेट प्रॉफ़िट में भारी गिरावट दिखाई देती है। यही कारण है कि FY26 में बिक्री की तुलना में मुनाफ़ा लगभग चार गुना ज़्यादा तेज़ी से फिसला।"),
            ("04 | THE ₹10 PRICE WAR", "Campa Cola, Coke & Pepsi Collision",
             "पिछले कुछ वर्षों में भारतीय बेवरेज बाज़ार का मैदान पूरी तरह बदल गया है। Campa Cola की वापसी और Coca-Cola तथा PepsiCo के आक्रामक जवाब ने दस रुपये वाली बोतल पर सबसे तीखी जंग छेड़ दी। जब बड़ी जेब वाली कंपनियाँ दुकानदार को ज़्यादा मार्जिन और ग्राहक को सस्ती या बड़ी बोतल देने लगती हैं, तो बीच में खड़े हर ब्रांड को या तो अपना मुनाफ़ा कुर्बान करना पड़ता है या फिर सेल्फ-स्पेस खोना पड़ता है। इस लड़ाई में सबसे पहले चोट उसी पर पड़ती है जिसका बैलेंस शीट कुशन तुलनात्मक रूप से छोटा हो।"),
            ("05 | SUMMER & INPUT COST", "Seasonality Hurts Beverage Makers",
             "बेवरेज बिज़नेस की एक और बड़ी कमज़ोरी है मौसम पर निर्भरता। भारत में इस उद्योग की सबसे बड़ी कमाई गर्मियों के कुछ महीनों में होती है। अगर अप्रैल से जून के बीच बारिश जल्दी आ जाए या मौसम थोड़ा ठंडा रह जाए, तो पूरे साल का वॉल्यूम टारगेट हिल जाता है। ऊपर से चीनी, आम के पल्प, पैकेजिंग PET बोतल और मालभाड़े में हल्की बढ़त भी पतले मार्जिन को तुरंत दबा देती है।"),
            ("06 | DISTRIBUTION REALITY", "Shelf Space Is The Real Battlefield",
             "किराना दुकानों के छोटे से फ्रिज में सीमित जगह होती है। जिस ब्रांड को दुकानदार सबसे आगे रखता है और जिस पर उसे ज़्यादा कमीशन मिलता है, ग्राहक अक्सर वही ठंडी बोतल उठा लेता है। बड़ी कंपनियाँ फ्रीज़र, ट्रेड डिस्काउंट और स्कीमों पर भारी पैसा खर्च करती हैं। Frooti और Appy Fizz जैसे मजबूत ब्रांड भी जब फ्रिज में पीछे खिसकते हैं, तो सीधी बिक्री पर असर आता है।"),
            ("07 | STRENGTHS THAT REMAIN", "Why Parle Agro Isn't Out",
             "इतनी चुनौतियों के बाद भी Parle Agro को कम आंकना ग़लती होगी। कंपनी का ब्रांड रिकॉल पीढ़ियों पुराना है और FY26 की गिरावट के बाद भी यह तीन हज़ार करोड़ रुपये से ज़्यादा का बड़ा कारोबार है। मैंगो ड्रिंक और फ़िज़ी एप्पल कैटेगरी में इसकी पहचान सीधे कोला दिग्गजों से थोड़ी अलग है, जो लंबे समय में इसका सबसे बड़ा सहारा बन सकती है।"),
            ("08 | WHAT MUST CHANGE", "Margin Defense Playbook",
             "आगे के वर्षों में Parle Agro को सिर्फ़ दस रुपये की जंग में फँसे रहने के बजाय दो चीज़ों पर ध्यान देना होगा—पहला, ऊँचे मार्जिन वाले बड़े पैक और प्रीमियम पेय की हिस्सेदारी बढ़ाना, और दूसरा, क्षेत्रीय सप्लाई चेन में ट्रांसपोर्ट व पैकेजिंग लागत घटाना। जब तक नेट मार्जिन तीन से चार प्रतिशत से ऊपर नहीं जाता, तब तक हर प्राइस वॉर कंपनी की बॉटम लाइन को झटका देती रहेगी।"),
            ("09 | FINAL VERDICT", "Lesson For Every Indian Brand",
             "Parle Agro की FY26 कहानी हर भारतीय संस्थापक और निवेशक के लिए एक चेतावनी है। मज़बूत ब्रांड नाम आपको शुरुआती भरोसा दिला सकता है, लेकिन जब बड़े पूँजीपति दस रुपये की जंग छेड़ दें, तो सिर्फ़ पतले मार्जिन से युद्ध नहीं जीता जाता। कमेंट में बताओ—क्या Frooti आने वाले सालों में फिर से ज़ोरदार वापसी कर पाएगा? ऐसे ही साफ़ और डेटा-आधारित विश्लेषण के लिए The Margin Brief को सब्सक्राइब कीजिए।"),
        ],
    },
]


def _font(cands: List[str], size: int):
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _wrap(draw, text: str, font, max_w: int) -> List[str]:
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textbbox((0, 0), t, font=font)[2] <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _stext(draw, xy, text, font, fill, sw=4, anchor="la"):
    x, y = xy
    draw.text((x + 3, y + 4), text, font=font, fill=(0, 0, 0), anchor=anchor)
    draw.text((x, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=(0, 0, 0), anchor=anchor)


def load_used() -> Dict[str, List[str]]:
    d = json.loads(USED_TOPICS_FILE.read_text("utf-8")) if USED_TOPICS_FILE.exists() else {"short": [], "long": []}
    for k in ("short", "long"):
        d.setdefault(k, [])
        for b in ALREADY_PUBLISHED:
            if b not in d[k]:
                d[k].append(b)
    return d


def score_virality(headline: str) -> int:
    h = headline.lower()
    if any(n in h for n in BORING_NOISE):
        return -100
    s = sum(22 for b in BIG_BRANDS if b in h)
    s += sum(pts for w, pts in PARADOX_TRIGGERS.items() if re.search(rf"\b{re.escape(w)}\b", h))
    if re.search(r"(₹|rs\.?|\$|crore|lakh|billion|%)", h):
        s += 14
    if 38 <= len(headline) <= 95:
        s += 8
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
                title = re.sub(r"\s+-\s+[^-]+$", "", (item.findtext("title") or "").strip()).replace("<", "").replace(">", "")
                if len(title) < 20 or _slug(title) in used_set:
                    continue
                vs = score_virality(title)
                if vs >= 12:
                    cands.append((vs, title, re.sub(r"<[^>]+>", " ", item.findtext("description") or "").strip()))
        except Exception as e:
            print(f"RSS warn: {e}")
    if not cands:
        raise RuntimeError("No high-scoring viral topics found today.")
    cands.sort(key=lambda x: x[0], reverse=True)
    score, headline, desc = cands[0]
    print(f"Picked viral topic (score={score}): {headline}")
    return {
        "slug": _slug(headline),
        "left": "INDIA BIZ",
        "right": "BREAKING",
        "hook": "असली गणित?",
        "short_title": f"{headline[:82]} #shorts",
        "long_title": f"{headline[:82]} | India Business Breakdown",
        "bars": [("Signal", 85, "HIGH", (245, 158, 11)), ("Margin", 92, "KEY", (16, 185, 129)), ("Risk", 68, "WATCH", (239, 68, 68))],
        "short_vo": (
            f"आज की बड़ी इंडियन बिज़नेस खबर: {headline}। "
            "किसी भी कंपनी की असली ताक़त बड़ी हेडलाइन या बिक्री में नहीं, बल्कि नेट प्रॉफ़िट और फ़िक्स्ड कॉस्ट के असली गणित में छुपी होती है। "
            "अगर मार्जिन कमजोर है तो तेज़ विस्तार भी भारी पड़ सकता है। आपको क्या लगता है, आगे इस कंपनी के साथ क्या होगा? कमेंट में अपना जवाब बताओ।"
        ),
        "facts": f"{headline}. {desc[:320]}",
    }


def _word_count_chapters(chs: List[Tuple[str, str, str]]) -> int:
    return sum(len(f"{t} {b}".split()) for _, t, b in chs)


def _call_gemini_chapters(topic: Dict, key: str) -> Optional[List[Tuple[str, str, str]]]:
    prompt = (
        f"Write a gripping Hindi-Devanagari YouTube documentary JSON for The Margin Brief on: {topic['long_title']}. "
        f"Use ONLY these verified facts (never invent numbers, never mention unrelated industries like buffets unless in facts): {topic['facts']}. "
        "Return JSON with key 'chapters': list of 9 [tag, title, body] items totaling ~1450 words with shock hook and open loops."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        for attempt, delay in enumerate(RETRY_DELAYS, start=1):
            try:
                r = requests.post(url, json=payload, timeout=90)
                if r.status_code in (429, 500, 502, 503, 504):
                    print(f"Gemini {model} HTTP {r.status_code} (attempt {attempt}/{len(RETRY_DELAYS)}), retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                r.raise_for_status()
                raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                chs = json.loads(raw).get("chapters", [])
                parsed = [(str(c[0]), str(c[1]), str(c[2])) for c in chs if len(c) >= 3]
                wc = _word_count_chapters(parsed)
                if len(parsed) >= 6 and wc >= MIN_LONG_WORDS:
                    print(f"Gemini {model} OK: {len(parsed)} chapters, {wc} words")
                    return parsed
                print(f"Gemini {model} too short ({len(parsed)} ch, {wc} words < {MIN_LONG_WORDS}), trying next...")
                break
            except Exception as e:
                print(f"Gemini {model} attempt {attempt} warn: {e}")
                if attempt < len(RETRY_DELAYS):
                    time.sleep(delay)
    return None


def expand_long_script(topic: Dict) -> List[Tuple[str, str, str]]:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        api_chs = _call_gemini_chapters(topic, key)
        if api_chs:
            return api_chs
    if topic.get("long_chapters"):
        wc = _word_count_chapters(topic["long_chapters"])
        print(f"Using verified pre-written chapters ({len(topic['long_chapters'])} ch, {wc} words)")
        return topic["long_chapters"]
    raise RuntimeError(
        f"ABORT: No Gemini script >= {MIN_LONG_WORDS} words and no pre-written chapters for '{topic['slug']}'. "
        "Refusing to publish a short generic fallback video."
    )


def pick_topic(mode: str, forced: Optional[str]) -> Tuple[Dict, Dict[str, List[str]]]:
    used = load_used()
    used_set = set(used[mode])
    if forced:
        if forced in used_set:
            raise RuntimeError(f"Duplicate blocked: {forced}")
        for t in CURATED:
            if t["slug"] == forced:
                return t, used
    for t in CURATED:
        if t["slug"] not in used_set:
            return t, used
    return fetch_rss_topic(used_set), used


def make_bg(w: int, h: int, accent, phase: float = 0.0) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ny, nx = yy / max(h - 1, 1), xx / max(w - 1, 1)
    cx = 0.18 + 0.64 * (0.5 + 0.5 * math.sin(phase))
    cy = 0.25 + 0.45 * (0.5 + 0.5 * math.cos(phase * 0.7))
    arr = np.stack([
        np.clip(10 + 20 * (1 - ny) + accent[0] * 0.18 * np.exp(-((nx - cx) ** 2 + (ny - cy) ** 2) * 5.0), 0, 255),
        np.clip(14 + 24 * (1 - ny) + accent[1] * 0.14 * np.exp(-((nx - (1 - cx)) ** 2 + (ny - 0.75) ** 2) * 5.0), 0, 255),
        np.clip(26 + 34 * (1 - ny) + accent[2] * 0.08, 0, 255),
    ], axis=-1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def _fetch_scene_image(prompt: str, w: int, h: int, seed: int, fallback_img: Optional[Image.Image] = None) -> Optional[Image.Image]:
    """Fetch a free 2D editorial cartoon scene (₹0, no API key) via Pollinations.ai."""
    styled = (
        f"Crisp 2D animated business documentary illustration, clean cel-shaded editorial cartoon style, "
        f"rich warm-and-navy cinematic lighting, expressive Indian business characters, no text, no watermark: {prompt}"
    )
    url = f"https://image.pollinations.ai/prompt/{quote(styled)}?width={w}&height={h}&nologo=true&seed={seed}"
    for attempt in range(1, 3):
        try:
            r = requests.get(url, timeout=45, headers={"User-Agent": "Mozilla/5.0 MarginBriefBot/2.0"})
            if r.status_code == 200 and len(r.content) > 12000:
                img = Image.open(BytesIO(r.content)).convert("RGB")
                # Cover-crop cleanly to target aspect ratio
                tw, th = w, h
                scale = max(tw / img.width, th / img.height)
                nw, nh = max(tw, int(img.width * scale)), max(th, int(img.height * scale))
                img = img.resize((nw, nh), Image.Resampling.LANCZOS)
                left, top = (nw - tw) // 2, (nh - th) // 2
                return img.crop((left, top, left + tw, top + th))
        except Exception as e:
            print(f"Scene fetch warn (attempt {attempt}/2, seed={seed}): {e}")
            time.sleep(3)
    return fallback_img


def _fetch_commons_fallback(query: str, w: int, h: int) -> Optional[Image.Image]:
    """Secondary ₹0 free real-photo fallback from Wikimedia Commons if Pollinations is unreachable."""
    try:
        r = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query", "generator": "search", "gsrnamespace": 6,
                "gsrsearch": query, "gsrlimit": 3, "prop": "imageinfo",
                "iiprop": "url|mime", "iiurlwidth": w, "format": "json",
            },
            timeout=20,
            headers={"User-Agent": "MarginBriefBot/2.0 (https://youtube.com/@rstraderrstrader)"},
        )
        pages = (r.json().get("query", {}) or {}).get("pages", {})
        for p in pages.values():
            ii = (p.get("imageinfo") or [{}])[0]
            mime = ii.get("mime", "")
            u = ii.get("thumburl") or ii.get("url")
            if u and mime in ("image/jpeg", "image/png"):
                ir = requests.get(u, timeout=25, headers={"User-Agent": "MarginBriefBot/2.0"})
                if ir.status_code == 200 and len(ir.content) > 15000:
                    img = Image.open(BytesIO(ir.content)).convert("RGB")
                    scale = max(w / img.width, h / img.height)
                    nw, nh = max(w, int(img.width * scale)), max(h, int(img.height * scale))
                    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
                    left, top = (nw - w) // 2, (nh - h) // 2
                    return img.crop((left, top, left + w, top + h))
    except Exception as e:
        print(f"Wikimedia fallback warn ({query}): {e}")
    return None


def _ken_burns_frame(base: Image.Image, w: int, h: int, prog: float, style_idx: int) -> Image.Image:
    """Smooth continuous camera zoom/pan so every shot feels alive (no frozen slides)."""
    # Slight overscan (1.0 -> 1.14)
    p = max(0.0, min(1.0, prog))
    mode = style_idx % 4
    if mode == 0:  # slow zoom in center
        zoom, px, py = 1.0 + 0.12 * p, 0.5, 0.5
    elif mode == 1:  # slow zoom out center-right
        zoom, px, py = 1.12 - 0.10 * p, 0.5 + 0.18 * (1 - p), 0.45
    elif mode == 2:  # slow pan left -> right
        zoom, px, py = 1.10, 0.15 + 0.70 * p, 0.5
    else:  # slow pan right -> left + slight zoom
        zoom, px, py = 1.06 + 0.08 * p, 0.85 - 0.70 * p, 0.48
    cw, ch = max(1, int(w / zoom)), max(1, int(h / zoom))
    max_x, max_y = max(0, base.width - cw), max(0, base.height - ch)
    x0, y0 = int(max_x * px), int(max_y * py)
    return base.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.BILINEAR)


def _draw_caption_band(img: Image.Image, text: str, w: int, h: int, is_short: bool) -> Image.Image:
    """Crisp translucent bottom subtitle band (never covers the whole scene illustration)."""
    rgba = img.convert("RGBA")
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    band_h = 330 if is_short else 165
    y0 = h - band_h - (220 if is_short else 22)
    od.rectangle((0, y0, w, y0 + band_h), fill=(8, 12, 22, 178))
    img = Image.alpha_composite(rgba, ov).convert("RGB")
    d = ImageDraw.Draw(img)
    fsize = 44 if is_short else 33
    font = _font(FONTS_BOLD, fsize)
    lines = _wrap(d, text, font, w - (120 if is_short else 160))[:3]
    line_gap = 60 if is_short else 46
    total_h = len(lines) * line_gap
    cy = y0 + (band_h - total_h) // 2 + line_gap // 2
    for ln in lines:
        _stext(d, (w // 2, cy), ln, font, (255, 255, 255), 3, "mm")
        cy += line_gap
    return img


def _split_sentences(text: str) -> List[str]:
    parts = [s.strip() for s in re.split(r"[।.!?]+", text) if s.strip()]
    return parts or [text.strip()]


def make_thumb(topic: Dict, out: Path) -> None:
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), (12, 16, 26))
    d = ImageDraw.Draw(img)
    for y in range(h):
        sx = int(w * 0.52 - (y - h / 2) * 0.12)
        d.line([(0, y), (sx, y)], fill=(45, 22, 28))
        d.line([(sx, y), (w, y)], fill=(18, 22, 38))
    d.line([(int(w * 0.56), 0), (int(w * 0.48), h)], fill=(255, 255, 255), width=10)
    d.line([(int(w * 0.56), 0), (int(w * 0.48), h)], fill=(245, 158, 11), width=4)
    _stext(d, (60, 70), topic["left"], _font(FONTS_LATIN, 64), (255, 255, 255), 7)
    _stext(d, (w - 60, 70), topic["right"], _font(FONTS_LATIN, 64), (255, 220, 90), 7, "ra")
    d.ellipse((w // 2 - 56, h // 2 - 76, w // 2 + 56, h // 2 + 36), fill=(220, 38, 38), outline=(255, 255, 255), width=5)
    _stext(d, (w // 2, h // 2 - 18), "VS", _font(FONTS_LATIN, 54), (255, 255, 255), 3, "mm")
    b = Image.new("RGBA", (660, 124), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    bd.polygon([(14, 18), (648, 8), (636, 112), (4, 106)], fill=(210, 28, 28, 245))
    bd.text((330, 60), topic["hook"], font=_font(FONTS_BOLD, 62), fill=(255, 255, 255, 255), anchor="mm")
    b = b.rotate(3, resample=Image.BICUBIC, expand=True)
    img.paste(b, (54, h - 188), b)
    img.save(out, "JPEG", quality=92, optimize=True)


def _tts_save_chunk(chunk_text: str, out_mp3: Path, primary_voice: str, fallback_voice: str) -> None:
    attempts = [
        (primary_voice, "+20%", 0),
        (primary_voice, "+20%", 4),
        (primary_voice, "+18%", 8),
        (fallback_voice, "+20%", 15),
    ]
    last_err: Optional[Exception] = None
    for idx, (voice, rate, wait_s) in enumerate(attempts, start=1):
        if wait_s:
            print(f"edge_tts retry {idx}/{len(attempts)} in {wait_s}s ({voice}, rate={rate})...")
            time.sleep(wait_s)
        try:
            if out_mp3.exists():
                out_mp3.unlink()
            asyncio.run(edge_tts.Communicate(text=chunk_text, voice=voice, rate=rate).save(str(out_mp3)))
            if out_mp3.exists() and out_mp3.stat().st_size > 2048:
                return
            last_err = RuntimeError(f"Empty/tiny TTS output ({out_mp3.stat().st_size if out_mp3.exists() else 0} bytes)")
        except Exception as e:
            last_err = e
            print(f"edge_tts warn (attempt {idx}/{len(attempts)}, {voice}): {e}")
    raise RuntimeError(f"edge_tts failed after {len(attempts)} attempts: {last_err}")


def synthesize_vo(chunks: List[str], mode: str, out_mp3: Path, tmp_dir: Path) -> None:
    primary = "hi-IN-SwaraNeural" if mode == "short" else "hi-IN-MadhurNeural"
    fallback = "hi-IN-MadhurNeural" if mode == "short" else "hi-IN-SwaraNeural"
    clean_chunks = [c.strip() for c in chunks if c and c.strip()]
    if not clean_chunks:
        raise RuntimeError("No narration text provided for TTS.")
    if len(clean_chunks) == 1:
        _tts_save_chunk(clean_chunks[0], out_mp3, primary, fallback)
        return
    part_files: List[Path] = []
    list_file = tmp_dir / "vo_concat.txt"
    try:
        for i, chunk in enumerate(clean_chunks, start=1):
            pf = tmp_dir / f"vo_part_{i:02d}.mp3"
            print(f"Synthesizing TTS chunk {i}/{len(clean_chunks)} ({len(chunk.split())} words)...")
            _tts_save_chunk(chunk, pf, primary, fallback)
            part_files.append(pf)
        list_file.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in part_files),
            "utf-8",
        )
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1", "-b:a", "128k",
                str(out_mp3),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        if not out_mp3.exists() or out_mp3.stat().st_size < 10240:
            raise RuntimeError("Merged TTS MP3 is missing or too small.")
    finally:
        for pf in part_files:
            if pf.exists():
                pf.unlink()
        if list_file.exists():
            list_file.unlink()


def encode(frames, w, h, fps, audio, out, crf=28):
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-i", str(audio),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
        "-shortest", "-movflags", "+faststart", str(out),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fr in frames:
        try:
            p.stdin.write(fr.tobytes())
        except BrokenPipeError:
            break
    p.stdin.close()
    err = p.stderr.read().decode("utf-8", "ignore")
    if p.wait() != 0:
        raise RuntimeError(err[-900:])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["short", "long"], default="short")
    ap.add_argument("--topic", default=None)
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--mark-used", action="store_true")
    a = ap.parse_args()
    topic, used = pick_topic(a.mode, a.topic)
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    thumb = out_dir / "thumbnail.jpg"
    make_thumb(topic, thumb)
    vo = out_dir / "vo.mp3"
    mp4 = out_dir / f"{topic['slug']}_{a.mode}.mp4"
    accents = [(239, 68, 68), (56, 189, 248), (245, 158, 11), (16, 185, 129)]

    if a.mode == "short":
        w, h, fps, text = 1080, 1920, 15, topic["short_vo"]
        title = topic["short_title"]
        chapters_meta: List[Tuple[str, str]] = [("00 | HOOK", topic["hook"])]
        desc = (
            f"{title}\n\nVerified case study (Revenue vs Net Profit separated). "
            "Fair Use Section 107 / AI-Assisted content.\n#shorts #businesscasestudy #themarginbrief"
        )
    else:
        chs = expand_long_script(topic)
        w, h, fps = 1280, 720, 12
        text = "\n\n".join(f"{t}. {b}" for _, t, b in chs)
        title = topic["long_title"]
        chapters_meta = [(tg, t) for tg, t, _ in chs]
        desc = (
            f"{title}\n\nVerified case study (Revenue vs Net Profit separated).\n"
            + "\n".join(f"- {tg}: {t}" for tg, t, _ in chs)
            + "\n\nFair Use Section 107 / AI-Assisted content.\n#businesscasestudy #themarginbrief"
        )

    if a.mode == "short":
        vo_chunks = [text]
    else:
        vo_chunks = [f"{t}. {b}" for _, t, b in chs]
    synthesize_vo(vo_chunks, a.mode, vo, out_dir)
    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(vo)],
            text=True,
        ).strip()
    )
    if a.mode == "long" and dur < 300:
        print(f"WARNING: Long duration {dur:.1f}s is under 5 min threshold!")
    if a.mode == "short" and (dur < 40 or dur > 58):
        print(f"WARNING: Short duration {dur:.1f}s is outside 40-55s target window!")

    # Build per-scene prompts & chapter sentence timings (synced proportionally to word count)
    if a.mode == "short":
        sents_all = _split_sentences(text)
        n_scenes = min(4, max(2, len(sents_all)))
        scene_prompts = [
            f"{topic['left']} vs {topic['right']}, Indian business case study scene {i+1}: {topic['short_title']} — {sents_all[min(len(sents_all)-1, i)]}"
            for i in range(n_scenes)
        ]
        chapters_sents = [(chapters_meta[0][0], chapters_meta[0][1], sents_all)]
    else:
        scene_prompts = [
            f"{topic['long_title']}, scene {i+1}: {tg} {t} — {b[:140]}"
            for i, (tg, t, b) in enumerate(chs)
        ]
        chapters_sents = [(tg, t, _split_sentences(b)) for tg, t, b in chs]

    # Fetch real story-specific 2D scenes (Pollinations.ai free, fallback Wikimedia Commons, last-resort gradient)
    scene_imgs: List[Image.Image] = []
    last_good: Optional[Image.Image] = None
    brand_q = topic["slug"].replace("_", " ")
    for i, sp in enumerate(scene_prompts):
        print(f"Fetching visual scene {i+1}/{len(scene_prompts)}...")
        im = _fetch_scene_image(sp, w, h, seed=100 + i * 37 + len(topic["slug"]), fallback_img=None)
        if im is None:
            im = _fetch_commons_fallback(brand_q, w, h)
        if im is None:
            im = last_good if last_good is not None else make_bg(w, h, accents[i % len(accents)], phase=i * 1.1)
        else:
            last_good = im
        scene_imgs.append(im)

    # Precompute sentence weights across each chapter for tighter VO-to-visual sync
    chapter_weights = [max(1, sum(len(s.split()) for s in s_list)) for _, _, s_list in chapters_sents]
    total_w = float(sum(chapter_weights))
    nf = max(1, int(math.ceil(dur * fps)))
    ch_bounds: List[Tuple[int, int]] = []
    cursor = 0.0
    for cw in chapter_weights:
        nxt = cursor + (cw / total_w) * nf
        ch_bounds.append((int(cursor), max(int(cursor) + 1, int(nxt))))
        cursor = nxt
    ch_bounds[-1] = (ch_bounds[-1][0], nf)
    xfade_frames = max(1, int(0.5 * fps))

    def gen():
        for i in range(nf):
            prog = i / max(1, nf - 1)
            sec_idx = len(ch_bounds) - 1
            for ci, (f0, f1) in enumerate(ch_bounds):
                if f0 <= i < f1:
                    sec_idx = ci
                    break
            f0, f1 = ch_bounds[sec_idx]
            sec_prog = (i - f0) / max(1, f1 - f0)
            tg, ch_title, s_list = chapters_sents[sec_idx]
            scene_idx = sec_idx % len(scene_imgs) if a.mode == "long" else min(len(scene_imgs) - 1, int(prog * len(scene_imgs)))
            img = _ken_burns_frame(scene_imgs[scene_idx], w, h, sec_prog, scene_idx)
            # Smooth 0.5s crossfade from previous scene
            if sec_idx > 0 and (i - f0) < xfade_frames:
                prev_idx = (sec_idx - 1) % len(scene_imgs) if a.mode == "long" else max(0, scene_idx - 1)
                prev_img = _ken_burns_frame(scene_imgs[prev_idx], w, h, 1.0, prev_idx)
                alpha = (i - f0) / float(xfade_frames)
                img = Image.blend(prev_img, img, alpha)
            # Pick synced sentence inside current chapter proportional to word count
            s_weights = [max(1, len(s.split())) for s in s_list]
            sw_tot = float(sum(s_weights))
            acc = 0.0
            cap = s_list[-1]
            for s_txt, sw in zip(s_list, s_weights):
                acc += sw / sw_tot
                if sec_prog <= acc:
                    cap = s_txt
                    break
            img = _draw_caption_band(img, cap, w, h, is_short=(a.mode == "short"))
            d = ImageDraw.Draw(img)
            # Thin top progress bar
            d.rectangle((0, 0, int(w * prog), 8), fill=(245, 158, 11))
            if a.mode == "short":
                _stext(d, (w // 2, 105), topic["hook"], _font(FONTS_BOLD, 56), (255, 224, 92), 5, "mm")
                # Compact floating metric pills at top (never covers center character art)
                mx = max(b[1] for b in topic["bars"]) or 1.0
                for bi, (lbl, val, txt, col) in enumerate(topic["bars"][:2]):
                    px = 60 + bi * (w // 2 - 40)
                    d.rounded_rectangle((px, 165, px + (w // 2 - 80), 245), 14, fill=(10, 14, 24), outline=col, width=3)
                    d.text((px + 18, 205), f"{lbl}: {txt}", font=_font(FONTS_LATIN, 28), fill=(255, 255, 255), anchor="lm")
            else:
                d.rounded_rectangle((36, 26, 290, 68), 8, fill=accents[sec_idx % len(accents)])
                d.text((163, 47), tg, font=_font(FONTS_LATIN, 20), fill=(12, 16, 26), anchor="mm")
                _stext(d, (310, 47), ch_title[:44], _font(FONTS_LATIN, 24), (255, 255, 255), 3, "lm")
                # Compact top-right metric pill rotating through verified facts
                mlbl, _, mtxt, mcol = topic["bars"][sec_idx % len(topic["bars"])]
                d.rounded_rectangle((w - 300, 22, w - 28, 72), 10, fill=(10, 14, 24), outline=mcol, width=3)
                d.text((w - 164, 47), f"{mlbl}: {mtxt}", font=_font(FONTS_LATIN, 22), fill=(255, 255, 255), anchor="mm")
            yield np.asarray(img)

    encode(gen(), w, h, fps, vo, mp4, crf=26 if a.mode == "short" else 28)
    meta = {
        "mode": a.mode,
        "slug": topic["slug"],
        "title": title,
        "description": desc,
        "video_file": mp4.name,
        "thumb_file": thumb.name,
        "duration_sec": round(dur, 1),
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), "utf-8")
    if a.mark_used:
        if topic["slug"] not in used[a.mode]:
            used[a.mode].append(topic["slug"])
        USED_TOPICS_FILE.write_text(json.dumps(used, ensure_ascii=False, indent=2), "utf-8")
    print(f"OK {mp4.name} ({dur:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
