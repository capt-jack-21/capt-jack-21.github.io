#!/usr/bin/env python3
"""Static blog generator for capt-jack-21.github.io.

Reads blog-src/posts/*.md (simple front matter + Markdown) and writes the blog:
listing pages with paging, theme and tag pages, an archive, post pages, RSS feeds,
search data, share cards (blog/og/) and the site's sitemap.xml and robots.txt.

Posts marked `status: draft` or `status: placeholder`, and posts dated after today
(India time), are left out until they are due. Run from anywhere:
    python blog-src/build.py                      # the live blog, into the repo
    python blog-src/build.py --drafts --out .preview   # everything, for a local preview
"""
import argparse
import html
import json
import posixpath
import re
import shutil
import sys
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import quote

import markdown
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "blog-src" / "posts"
OUT = ROOT / "blog"
SITE = "https://capt-jack-21.github.io"

# ---- the one place to change the blog's own accent colour -------------------
BLOG_ACCENT = "#ffd400"   # the blog is all yellow; change here to recolour everything
# -----------------------------------------------------------------------------

THEMES = {
    "iiot": dict(name="IIoT", color=BLOG_ACCENT,
                 blurb="Industry 4.0, Smart Buildings and Connected Vehicles."),
    "ai": dict(name="Agentic AI", color=BLOG_ACCENT,
               blurb="Agents on operational data: tool design, grounding, guardrails and evals."),
    "robotics": dict(name="Robotics / Embedded", color=BLOG_ACCENT,
                     blurb="ROS2, ESP32 and firmware: lab notes from the bench."),
    "arch": dict(name="Software Architecture", color=BLOG_ACCENT,
                 blurb="Design decisions, trade-offs and patterns for platforms that have to last."),
}
TYPES = {
    "problem": "Problem solved",
    "decision": "Decision record",
    "teardown": "Teardown",
    "lab": "Lab notes",
    "opinion": "Opinion",
}

Y = "#ffde00"      # sticker yellow
K = "#0a0a0a"      # ink
PAPER = "#e7e7e7"  # light grid paper

CSS = """
:root{--y:#ffde00;--k:#0a0a0a;--w:#fff;--paper:#e7e7e7;--mono:ui-monospace,"Cascadia Code","SFMono-Regular",Consolas,"Liberation Mono",monospace;
--sans:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
--disp:"Anton","Bebas Neue",Impact,"Arial Narrow Bold","Haettenschweiler",sans-serif}
*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(rgba(0,0,0,.055) 1px,transparent 1px) 0 0/32px 32px,linear-gradient(90deg,rgba(0,0,0,.055) 1px,transparent 1px) 0 0/32px 32px,var(--paper);color:var(--k);font-family:var(--sans);line-height:1.65;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
.d{font-family:var(--disp);text-transform:uppercase;font-weight:400;letter-spacing:.015em;line-height:1.02}
/* top strip */
.strip{background:var(--y);border-bottom:2px solid var(--k);font-family:var(--mono);font-size:12px;letter-spacing:.06em}
.strip .wrap{display:flex;align-items:center;gap:0;height:40px;overflow:hidden}
.strip b{background:var(--k);color:var(--y);font-family:var(--disp);font-weight:400;font-size:20px;letter-spacing:.04em;padding:0 16px;height:100%;display:flex;align-items:center;margin-left:-20px;margin-right:16px}
.strip a{white-space:nowrap;padding:0 14px 0 0;display:inline-flex;align-items:center;gap:8px;text-transform:uppercase}
.strip a:before{content:"";width:8px;height:8px;border-radius:50%;background:var(--k)}
.strip a:hover{text-decoration:underline}
/* header box */
.top{margin:16px auto 0;background:var(--w);border:2px solid var(--k);border-radius:18px;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:10px 18px}
.logo{display:flex;align-items:center;gap:10px}
.logo i{font-style:normal;display:grid;place-items:center;width:40px;height:40px;background:var(--k);color:var(--y);font-family:var(--disp);font-size:22px;border-radius:9px;letter-spacing:.02em}
.logo span{font-family:var(--disp);font-size:34px;letter-spacing:.02em;text-transform:uppercase;line-height:1}
.logo span em{font-style:normal;color:var(--k);background:var(--y);padding:0 6px;margin-left:4px;border-radius:5px}
.top ul{display:flex;gap:22px;list-style:none;font-family:var(--disp);font-size:20px;text-transform:uppercase;letter-spacing:.03em}
.top ul a{display:inline-flex;align-items:center;gap:8px}
.top ul a:before{content:"";width:11px;height:11px;border-radius:50%;border:2px solid var(--k)}
.top ul a.on:before,.top ul a:hover:before{background:var(--y)}
.top ul a.on{text-decoration:underline;text-underline-offset:5px}
/* hero */
.hero{padding:46px 0 10px}
.kick{font-family:var(--mono);font-size:12px;letter-spacing:.18em;text-transform:uppercase;display:flex;align-items:center;gap:10px}
.kick i{width:10px;height:10px;border-radius:50%;background:var(--y);border:2px solid var(--k)}
.hero h1{font-size:clamp(64px,13vw,150px);margin:10px 0 6px;display:flex;align-items:center;gap:22px;flex-wrap:wrap}
.wave{width:clamp(90px,14vw,190px);height:auto;color:var(--k)}
.sticker{display:inline-block;background:var(--y);border:2px solid var(--k);border-radius:10px;padding:6px 14px;font-family:var(--disp);font-size:22px;text-transform:uppercase;letter-spacing:.04em;transform:rotate(-4deg);box-shadow:4px 4px 0 var(--k)}
.lede{max-width:640px;font-size:17px;color:#222;margin-top:6px}
/* theme cards */
.themes{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:34px 0 0}
.tcard{position:relative;display:flex;flex-direction:column;border:2px solid var(--k);border-radius:18px;padding:18px;min-height:230px;transition:transform .15s,box-shadow .15s;box-shadow:0 0 0 var(--k)}
.tcard:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--k)}
.tcard h3{font-size:34px;margin-bottom:8px}
.tcard p{font-size:14px;max-width:30ch;margin-bottom:14px}
.tcard .ic{width:84px;height:54px;margin-bottom:12px}
.tcard .cnt{margin-top:auto;display:flex;align-items:center;justify-content:space-between;font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;border-top:2px solid currentColor;padding-top:10px}
.t-y{background:var(--y);color:var(--k)}.t-w{background:var(--w);color:var(--k)}.t-k{background:var(--k);color:var(--y)}.t-k p{color:#e8e8e8}
/* bar */
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:44px 0 22px}
.chip{font-family:var(--disp);font-size:17px;letter-spacing:.04em;text-transform:uppercase;padding:6px 14px;border-radius:999px;border:2px solid var(--k);background:var(--w);color:var(--k);cursor:pointer;transition:background .12s}
.chip:hover{background:#fff6b0}.chip.on{background:var(--y)}
.sep{width:2px;height:26px;background:var(--k);margin:0 4px}
.search{margin-left:auto;font-family:var(--mono);font-size:13px;background:var(--w);border:2px solid var(--k);border-radius:999px;color:var(--k);padding:8px 16px;min-width:200px}
.search:focus{outline:none;box-shadow:0 0 0 3px var(--y)}
.sh{display:flex;align-items:center;gap:14px;margin:0 0 18px}
.sh h2{font-size:clamp(38px,6vw,60px)}
.sh svg{width:70px;height:20px}
/* post cards */
.list{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:18px;margin-bottom:70px}
.post{display:flex;flex-direction:column;border:2px solid var(--k);border-radius:18px;padding:14px;background:var(--w);transition:transform .15s,box-shadow .15s}
.post:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--k)}
.cov{position:relative;border:2px solid var(--k);border-radius:12px;background:var(--y);overflow:hidden;aspect-ratio:16/9;display:grid;place-items:center;color:var(--k)}
.cov svg{width:78%;height:auto}
.cov:after{content:"";position:absolute;left:0;right:0;bottom:0;height:12px;border-top:2px solid var(--k);background:repeating-linear-gradient(90deg,var(--k) 0 2px,transparent 2px 10px);opacity:.9}
.txt{display:flex;flex-direction:column;flex:1;padding:14px 4px 2px}
.tags{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-family:var(--mono);font-size:11.5px;letter-spacing:.06em;text-transform:uppercase}
.tg{background:var(--k);color:var(--y);padding:2px 9px;border-radius:999px;font-weight:700}
.post h3{font-size:30px;margin:12px 0 8px}
.post p{font-size:14px;color:#333;margin-bottom:14px}
.mr{margin-top:auto;display:flex;justify-content:space-between;align-items:center;font-family:var(--disp);font-size:16px;letter-spacing:.04em;text-transform:uppercase;border-top:2px solid var(--k);border-bottom:2px solid var(--k);padding:6px 0;margin-bottom:14px}
.btn{display:flex;align-items:center;justify-content:flex-end}
.btn b{font-family:var(--disp);font-weight:400;font-size:19px;letter-spacing:.04em;text-transform:uppercase;border:2px solid var(--k);border-radius:999px;padding:5px 20px;background:var(--w);color:var(--k);margin-right:-12px;z-index:1}
.btn s{display:grid;place-items:center;width:42px;height:42px;border:2px solid var(--k);border-radius:50%;background:var(--y);color:var(--k);text-decoration:none;font-size:20px;line-height:1;transform:rotate(-45deg);transition:transform .2s}
.post:hover .btn s{transform:rotate(0)}
.v-y{background:var(--y)}.v-y .cov{background:var(--w)}.v-y p{color:#222}
.v-k{background:var(--k);color:var(--w)}.v-k .mr{border-color:var(--y);color:var(--y)}.v-k h3{color:var(--y)}.v-k p{color:#ddd}.v-k .tg{background:var(--y);color:var(--k)}.v-k .btn b{background:var(--k);color:var(--y);border-color:var(--y)}.v-k .btn s{border-color:var(--y)}
.v-k:hover{box-shadow:6px 6px 0 var(--y)}
.v-f{grid-column:1/-1;flex-direction:row;gap:20px;background:var(--y)}
.v-f .cov{flex:0 0 42%;aspect-ratio:auto;min-height:230px;background:var(--w)}
.v-f .txt{padding:8px 8px 4px 0}.v-f h3{font-size:clamp(36px,5vw,56px)}
@media(max-width:760px){.v-f{flex-direction:column}.v-f .cov{flex:none;aspect-ratio:16/9;min-height:0}.v-f .txt{padding:14px 4px 2px}}
.ph{display:inline-block;font-family:var(--mono);font-size:10.5px;letter-spacing:.12em;padding:2px 8px;border:2px solid var(--k);border-radius:4px;color:var(--k);background:repeating-linear-gradient(-45deg,var(--y) 0 6px,var(--w) 6px 12px);font-weight:700}
.v-k .ph{border-color:var(--y)}
.empty{font-family:var(--mono);font-size:14px;padding:20px 0;display:none}
/* article */
.art{max-width:800px;margin:34px auto 0;background:var(--w);border:2px solid var(--k);border-radius:20px;padding:34px 34px 26px;box-shadow:8px 8px 0 var(--k)}
.crumb{font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;margin-bottom:16px}
.crumb a{text-decoration:underline;text-underline-offset:3px}
.art h1{font-size:clamp(40px,7vw,72px);margin:14px 0 12px}
.byline{font-family:var(--disp);font-size:16px;letter-spacing:.05em;text-transform:uppercase;border-top:2px solid var(--k);border-bottom:2px solid var(--k);padding:6px 0;margin:16px 0}
.banner{margin:22px 0;padding:26px 14px 12px;border:2px solid var(--k);border-radius:10px;font-family:var(--mono);font-size:12.5px;font-weight:700;background:repeating-linear-gradient(-45deg,var(--y) 0 14px,var(--k) 14px 28px) top/100% 12px no-repeat,var(--w)}
.banner span{background:var(--y);border:2px solid var(--k);padding:2px 8px;display:inline-block;border-radius:5px;margin-right:6px}
.body{font-size:17px}
.body h2{font-family:var(--disp);font-weight:400;font-size:34px;text-transform:uppercase;letter-spacing:.02em;margin:34px 0 12px;display:inline-block;background:var(--y);padding:2px 12px;border:2px solid var(--k);border-radius:8px;line-height:1.15}
.body p,.body ul,.body ol,.body table{margin:12px 0}
.body ul,.body ol{padding-left:22px}.body li{margin:5px 0}
.body em{color:#444}
.body code{font-family:var(--mono);font-size:.9em;background:#f1f1f1;border:2px solid var(--k);border-radius:5px;padding:0 5px}
.body pre{background:var(--k);color:var(--y);border-radius:12px;padding:16px;overflow:auto;margin:14px 0;border:2px solid var(--k)}
.body pre code{background:none;border:0;color:inherit;padding:0}
.body blockquote{border-left:6px solid var(--y);background:#fafafa;padding:8px 16px;margin:14px 0}
.body table{border-collapse:separate;border-spacing:0;width:100%;font-size:15px;border:2px solid var(--k);border-radius:10px;overflow:hidden}
.body th,.body td{border-bottom:2px solid var(--k);border-right:2px solid var(--k);padding:8px 12px;text-align:left}
.body th:last-child,.body td:last-child{border-right:0}.body tr:last-child td{border-bottom:0}
.body th{background:var(--y);font-family:var(--disp);font-weight:400;font-size:18px;letter-spacing:.04em;text-transform:uppercase}
.diagram{margin:22px 0;border:2px solid var(--k);border-radius:12px;padding:14px 14px 10px;background:#fafafa}
.diagram figcaption{font-family:var(--mono);font-size:12px;letter-spacing:.04em;margin-top:8px;color:#333}
.more{max-width:800px;margin:44px auto 70px}
.more .sh h2{font-size:44px}
.more .list{grid-template-columns:repeat(auto-fill,minmax(260px,1fr));margin-bottom:0}
.more .v-f{grid-column:auto;flex-direction:column}.more .v-f .cov{flex:none;aspect-ratio:16/9;min-height:0}.more .v-f .txt{padding:14px 4px 2px}.more .v-f h3{font-size:30px}
/* theme view + page transition */
@view-transition{navigation:auto}
::view-transition-group(*){animation-duration:.42s;animation-timing-function:cubic-bezier(.2,.8,.2,1)}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}
.th-hero{display:flex;align-items:stretch;gap:24px;border:2px solid var(--k);border-radius:22px;padding:28px;margin-top:34px;box-shadow:8px 8px 0 var(--k)}
.th-hero .l{flex:1;display:flex;flex-direction:column;align-items:flex-start;gap:12px}
.th-hero h1{font-size:clamp(54px,10vw,120px);line-height:.95}
.th-hero p{max-width:46ch;font-size:17px}
.th-hero .r{flex:0 0 260px;display:grid;place-items:center}
.th-hero .r svg{width:100%;height:auto;color:inherit}
.pill{display:inline-flex;align-items:center;gap:8px;font-family:var(--disp);font-size:18px;letter-spacing:.04em;text-transform:uppercase;border:2px solid currentColor;border-radius:999px;padding:5px 16px;background:transparent;color:inherit}
.pill:hover{background:var(--k);color:var(--y);border-color:var(--k)}
.t-k .pill:hover{background:var(--y);color:var(--k);border-color:var(--y)}
.cntp{font-family:var(--mono);font-size:12px;letter-spacing:.1em;text-transform:uppercase;border:2px solid currentColor;border-radius:999px;padding:3px 12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px;margin-bottom:46px}
.tiles .post{animation:rise .45s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i,0) * 70ms + 120ms)}
.soon{display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;gap:6px;border:3px dashed var(--k);border-radius:18px;padding:30px 18px;min-height:260px;font-family:var(--disp);font-size:30px;text-transform:uppercase;letter-spacing:.03em;background:rgba(255,255,255,.5)}
.soon small{font-family:var(--mono);font-size:12px;letter-spacing:.08em;text-transform:none}
.others{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-bottom:70px}
.others .tcard{min-height:104px;padding:14px}
.others .tcard h3{font-size:26px;margin-bottom:0}
.others .tcard .ic{width:56px;height:36px;margin-bottom:6px}
@media(max-width:760px){.th-hero{flex-direction:column;padding:20px;box-shadow:5px 5px 0 var(--k)}.th-hero .r{flex:none;width:170px}}
@media(prefers-reduced-motion:reduce){@view-transition{navigation:none}.tiles .post{animation:none}}
/* footer */
footer{background:var(--k);color:var(--y);border-top:2px solid var(--k);padding:26px 0 34px;font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
footer .wrap{display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}
footer a:hover{text-decoration:underline}
@media(max-width:720px){.top ul li.hide{display:none}.top ul{gap:14px;font-size:18px}.logo span{font-size:28px}.search{margin-left:0;width:100%}.sep{display:none}.art{padding:22px 18px;box-shadow:5px 5px 0 var(--k)}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
"""

# ---------- original telemetry-flavoured motifs (all drawn here) ----------
SW = 'fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
MOTIFS = {
    # factory + connected building
    "iiot": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
             # ground
             '<path d="M10 202H390"/>'
             # factory body, sawtooth roof, chimney, door
             '<path d="M24 202V120H194V202"/><path d="M24 120V88L68 120V88L112 120V88L156 120V88L194 120"/>'
             '<path d="M30 90V44H50V98"/><rect x="92" y="160" width="36" height="42"/>'
             # building, antenna, signal waves
             '<rect x="252" y="68" width="92" height="134"/><path d="M298 68V38"/>'
             '<path d="M276 26Q298 6 320 26"/><path d="M262 18Q298 -14 334 18" />'
             # dotted data line between them
             '<path d="M200 176H246" stroke-dasharray="1 13"/></g>'
             '<g fill="currentColor"><circle cx="298" cy="34" r="6"/>'
             '<rect x="42" y="138" width="30" height="12"/><rect x="138" y="138" width="30" height="12"/><rect x="42" y="168" width="30" height="12"/><rect x="146" y="168" width="22" height="12"/>'
             '<rect x="266" y="86" width="16" height="14"/><rect x="292" y="86" width="16" height="14"/><rect x="318" y="86" width="16" height="14"/>'
             '<rect x="266" y="114" width="16" height="14"/><rect x="292" y="114" width="16" height="14"/><rect x="318" y="114" width="16" height="14"/>'
             '<rect x="266" y="142" width="16" height="14"/><rect x="292" y="142" width="16" height="14"/><rect x="318" y="142" width="16" height="14"/>'
             '<rect x="266" y="170" width="16" height="14"/><rect x="318" y="170" width="16" height="14"/></g></svg>'),
    # agent node graph
    "ai": f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}><circle cx="200" cy="110" r="34"/><circle cx="200" cy="110" r="8" fill="currentColor"/>'
          f'<path d="M172 90L110 50M228 90L290 50M168 120L90 150M232 120L310 150M200 144V190"/>'
          f'<circle cx="96" cy="42" r="16"/><rect x="274" y="28" width="34" height="34"/><circle cx="78" cy="156" r="16"/><rect x="298" y="134" width="34" height="34"/><circle cx="200" cy="198" r="14"/></g></svg>',
    # robot arm
    "robotics": f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}><path d="M60 196H200M110 196V168H170V196"/><circle cx="140" cy="150" r="18"/><path d="M140 132L108 74"/><circle cx="108" cy="66" r="16"/>'
                f'<path d="M122 56L226 32"/><circle cx="240" cy="30" r="14"/><path d="M250 38L300 86M300 86L282 118M300 86L330 108"/><path d="M290 170H350M320 170V196" /></g></svg>',
    # chained blocks
    "arch": f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}><rect x="120" y="14" width="160" height="40" rx="8"/><rect x="120" y="90" width="160" height="40" rx="8"/><rect x="120" y="166" width="160" height="40" rx="8"/><path d="M200 54V90M200 130V166"/><rect x="14" y="90" width="64" height="40" rx="8"/><rect x="322" y="90" width="64" height="40" rx="8"/><path d="M78 110H120M280 110H322" stroke-dasharray="1 13"/></g></svg>',
}

TX = 'font-family="Anton,Impact,sans-serif" font-weight="700" fill="currentColor" stroke="none" text-anchor="middle"'
COVERS = {
    # packets 1,3,2,4 arriving out of order, a swap arrow, and a twin below
    "out-of-order-events-and-the-digital-twin": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<rect x="30" y="44" width="70" height="66" rx="8"/><rect x="120" y="44" width="70" height="66" rx="8"/><rect x="210" y="44" width="70" height="66" rx="8"/><rect x="300" y="44" width="70" height="66" rx="8"/>'
        '<path d="M160 30Q205 2 250 30"/><path d="M238 14L252 30L234 36"/>'
        '<path d="M200 120V150"/><path d="M188 138L200 150L212 138"/>'
        '<rect x="150" y="156" width="100" height="46" rx="8"/><rect x="164" y="168" width="100" height="46" rx="8" stroke-dasharray="1 12"/></g>'
        f'<g {TX} font-size="46"><text x="65" y="94">1</text><text x="155" y="94">3</text><text x="245" y="94">2</text><text x="335" y="94">4</text></g></svg>'),
    # sensor -> broker -> two paths -> database, with a magnifier and tally marks
    "where-did-my-iot-data-go": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<rect x="14" y="84" width="44" height="44" rx="6"/><path d="M58 106H86"/><circle cx="108" cy="106" r="22"/>'
        '<path d="M130 106L172 60H200M130 106L172 152H200"/><rect x="200" y="46" width="54" height="30" rx="5"/><rect x="200" y="138" width="54" height="30" rx="5"/>'
        '<path d="M254 61H282V106M254 153H282V106"/>'
        '<ellipse cx="338" cy="70" rx="36" ry="12"/><path d="M302 70V138C302 154 374 154 374 138V70"/><path d="M302 104C302 120 374 120 374 104"/>'
        '<circle cx="176" cy="108" r="30"/><path d="M198 130L222 156"/>'
        '<path d="M20 190V206M44 190V206M68 190V206M92 190V206M116 190V206M164 190V206M188 190V206M212 190V206M236 190V206M260 190V206"/></g></svg>'),
    # an agent giving a confident number with no unit
    "what-an-ai-agent-gets-wrong-about-building-telemetry": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<circle cx="86" cy="104" r="34"/><path d="M86 70V48"/><circle cx="86" cy="42" r="6" fill="currentColor"/><path d="M64 98H72M100 98H108"/><path d="M70 118Q86 130 102 118"/>'
        '<path d="M130 70H356Q368 70 368 82V132Q368 144 356 144H196L160 176V144H142Q130 144 130 132Z"/>'
        '<rect x="66" y="156" width="14" height="42" rx="7"/><circle cx="73" cy="204" r="10"/></g>'
        f'<g {TX} font-size="50"><text x="250" y="124">21 ?</text></g></svg>'),
    # a toolbox with tools, as the controlled set an agent may use
    "designing-tools-for-an-ops-agent": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<rect x="80" y="104" width="240" height="94" rx="12"/><path d="M80 138H320"/><path d="M160 104V84H240V104"/><rect x="186" y="128" width="28" height="22" rx="4" fill="currentColor"/>'
        '<path d="M120 104L142 58"/><circle cx="148" cy="46" r="14"/><path d="M270 104V52"/><rect x="262" y="30" width="16" height="22" rx="3"/>'
        '<path d="M206 104V74"/></g></svg>'),
    # a pump, a chip and a waveform
    "lab-notes-esp32-pump-health-monitor": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<circle cx="104" cy="130" r="46"/><circle cx="104" cy="130" r="14"/><path d="M104 84V50H146M58 130H24M24 118V142"/><path d="M60 176H148"/>'
        '<rect x="250" y="106" width="76" height="76" rx="8"/><path d="M266 106V90M288 106V90M310 106V90M266 182V198M288 182V198M310 182V198M250 124H234M250 146H234M250 168H234M326 124H342M326 146H342M326 168H342"/>'
        '<path d="M154 130H234" stroke-dasharray="1 13"/><path d="M200 40H230L242 18L256 62L268 30L280 40H372"/></g></svg>'),
    # a robot arm taking orders from an agent node
    "lab-notes-putting-an-ai-agent-on-ros2": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<path d="M24 200H150M60 200V172H116V200"/><circle cx="88" cy="154" r="16"/><path d="M88 138L66 92"/><circle cx="62" cy="82" r="13"/><path d="M74 74L154 56"/><circle cx="166" cy="54" r="12"/><path d="M174 62L204 92M204 92L192 116M204 92L224 108"/>'
        '<circle cx="320" cy="76" r="30"/><circle cx="320" cy="76" r="8" fill="currentColor"/><path d="M296 58L272 40M344 58L368 40M320 106V138"/><circle cx="266" cy="36" r="12"/><rect x="356" y="26" width="24" height="24"/><circle cx="320" cy="150" r="12"/>'
        '<path d="M226 112Q270 130 296 100" stroke-dasharray="1 13"/></g></svg>'),
    # an event stream flowing into a chain
    "treating-on-chain-events-like-device-telemetry": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<path d="M10 110H44L58 70L78 152L94 92L108 110H138"/><path d="M130 100L144 110L130 120"/>'
        '<rect x="156" y="78" width="60" height="64" rx="8"/><rect x="236" y="78" width="60" height="64" rx="8"/><rect x="316" y="78" width="60" height="64" rx="8"/>'
        '<path d="M216 110H236M296 110H316"/><path d="M170 100H202M170 118H190M250 100H282M250 118H270M330 100H362M330 118H350"/>'
        '<path d="M156 176H376"/><path d="M156 168V184M196 168V184M236 168V184M276 168V184M316 168V184M356 168V184"/></g></svg>'),
    # an agent holding a key, a building with a lock
    "giving-a-claude-agent-the-keys-to-a-building": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<path d="M10 202H390"/>'
        '<circle cx="74" cy="92" r="30"/><path d="M74 62V40"/><circle cx="74" cy="34" r="6" fill="currentColor"/><path d="M58 86H66M82 86H90"/><path d="M60 104Q74 116 88 104"/>'
        '<path d="M74 122V150"/><circle cx="74" cy="170" r="16"/><path d="M90 170H150M132 170V186M114 170V182"/>'
        '<path d="M166 170H238" stroke-dasharray="1 13"/>'
        '<rect x="252" y="62" width="120" height="140"/><path d="M312 62V34"/><path d="M290 26Q312 8 334 26"/>'
        '<rect x="284" y="150" width="56" height="52"/><rect x="298" y="162" width="28" height="22" rx="4"/><path d="M304 162V154Q304 146 312 146Q320 146 320 154V162"/></g>'
        '<g fill="currentColor"><circle cx="312" cy="32" r="6"/><circle cx="312" cy="173" r="4"/>'
        '<rect x="268" y="82" width="20" height="16"/><rect x="302" y="82" width="20" height="16"/><rect x="336" y="82" width="20" height="16"/>'
        '<rect x="268" y="112" width="20" height="16"/><rect x="302" y="112" width="20" height="16"/><rect x="336" y="112" width="20" height="16"/></g></svg>'),
    # a wallet versus an ID badge
    "wallet-sign-in-vs-conventional-iam": (f'<svg viewBox="0 0 400 220" aria-hidden="true"><g {SW}>'
        '<rect x="24" y="70" width="140" height="106" rx="14"/><path d="M24 104H164"/><rect x="120" y="124" width="44" height="30" rx="8"/><circle cx="138" cy="139" r="5" fill="currentColor"/>'
        '<path d="M50 70L78 40H128"/>'
        '<rect x="248" y="52" width="124" height="148" rx="12"/><rect x="288" y="36" width="44" height="22" rx="6"/>'
        '<circle cx="310" cy="106" r="18"/><path d="M272 170Q310 126 348 170"/></g>'
        f'<g {TX} font-size="38"><text x="206" y="124">VS</text></g></svg>'),
}
WAVE = ('<svg class="wave" viewBox="0 0 200 60" aria-hidden="true"><path d="M2 30H40L52 8L70 52L84 18L96 40L106 30H198" fill="none" '
        'stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
SQUIG = ('<svg viewBox="0 0 70 20" aria-hidden="true"><path d="M2 10C10 -2 16 22 24 10S38 -2 46 10S60 22 68 10" fill="none" '
         'stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/></svg>')
ICONS = {k: v.replace('<svg viewBox="0 0 400 220"', '<svg class="ic" viewBox="0 0 400 220"') for k, v in MOTIFS.items()}


# ---- extra styles for the paging, archive, tag, contents and share parts -----
CSS2 = """
.strip .sp{flex:1}
.strip .x{padding:0 0 0 14px}.strip .x:before{display:none}
.pager{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:-40px 0 70px;font-family:var(--disp);font-size:18px;letter-spacing:.04em;text-transform:uppercase}
.pager a,.pager span.off{border:2px solid var(--k);border-radius:999px;padding:6px 18px;background:var(--w)}
.pager a:hover{background:var(--y)}.pager span.off{opacity:.35}
.pager em{font-style:normal;font-family:var(--mono);font-size:12px;letter-spacing:.08em}
.mini{padding:40px 0 6px}.mini h1{font-size:clamp(48px,9vw,96px);margin:10px 0 6px}
.arch{background:var(--w);border:2px solid var(--k);border-radius:18px;padding:8px 22px 18px;margin:30px 0 70px;box-shadow:8px 8px 0 var(--k)}
.arch h2{font-family:var(--disp);font-weight:400;font-size:30px;text-transform:uppercase;letter-spacing:.02em;margin:22px 0 8px;display:inline-block;background:var(--y);padding:2px 12px;border:2px solid var(--k);border-radius:8px}
.arch ul{list-style:none}
.arch li{display:flex;gap:14px;align-items:baseline;padding:8px 0;border-bottom:2px dashed #cfcfcf;font-size:16px}
.arch li:last-child{border-bottom:0}
.arch time{font-family:var(--mono);font-size:12px;min-width:54px;letter-spacing:.06em}
.arch a{font-weight:700}.arch a:hover{text-decoration:underline;text-underline-offset:3px}
.arch small{margin-left:auto;font-family:var(--mono);font-size:11px;letter-spacing:.06em;text-transform:uppercase;white-space:nowrap}
.cloud{display:flex;flex-wrap:wrap;gap:10px;margin:30px 0 70px}
.cloud a{font-family:var(--disp);font-size:18px;letter-spacing:.04em;text-transform:uppercase;border:2px solid var(--k);border-radius:999px;padding:6px 16px;background:var(--w)}
.cloud a:hover{background:var(--y)}.cloud a b{font-family:var(--mono);font-size:11px;font-weight:700;margin-left:6px}
.art .tags a{text-decoration:underline;text-underline-offset:3px}
.share{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0 4px}
.share a,.share button{font-family:var(--disp);font-size:16px;letter-spacing:.04em;text-transform:uppercase;border:2px solid var(--k);border-radius:999px;padding:4px 14px;background:var(--w);color:var(--k);cursor:pointer}
.share a:hover,.share button:hover{background:var(--y)}
.toc{border:2px solid var(--k);border-radius:12px;padding:12px 18px;margin:20px 0;background:#fafafa}
.toc b{font-family:var(--disp);font-weight:400;font-size:18px;letter-spacing:.05em;text-transform:uppercase}
.toc ol{padding-left:20px;margin-top:6px;font-size:15px}.toc li{margin:3px 0}
.toc a{text-decoration:underline;text-underline-offset:3px}
.body h2,.body h3{scroll-margin-top:20px}
.body pre{position:relative}
.cp{position:absolute;top:8px;right:8px;font-family:var(--mono);font-size:11px;letter-spacing:.06em;text-transform:uppercase;background:var(--y);color:var(--k);border:2px solid var(--y);border-radius:6px;padding:2px 8px;cursor:pointer}
.pn{display:grid;grid-template-columns:1fr 1fr;gap:14px;max-width:800px;margin:26px auto 0}
.pn a{border:2px solid var(--k);border-radius:14px;padding:12px 16px;background:var(--w);transition:transform .15s,box-shadow .15s}
.pn a:hover{transform:translate(-3px,-3px);box-shadow:6px 6px 0 var(--k)}
.pn small{display:block;font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.pn span{font-family:var(--disp);font-size:22px;text-transform:uppercase;line-height:1.1}
.pn .nx{text-align:right;grid-column:2}
.tiles~.pager{margin-top:-20px}
.secnav{display:flex;flex-wrap:wrap;gap:8px;margin:-8px 0 30px}
.secnav a{font-family:var(--mono);font-size:12px;letter-spacing:.06em;text-transform:uppercase;border:2px solid var(--k);border-radius:999px;padding:5px 12px;background:var(--w)}
.secnav a:hover{background:#fff6b0}.secnav a b{margin-left:6px}
.sec{scroll-margin-top:20px}
.sec h2{font-family:var(--disp);font-size:clamp(28px,4vw,40px);text-transform:uppercase;letter-spacing:.02em;border-bottom:3px solid var(--k);padding-bottom:6px;margin:0 0 18px}
@media(max-width:720px){.pn{grid-template-columns:1fr}.pn .nx{grid-column:1}.strip .x{display:none}}
"""


AUTHOR = "Adithya Venkatesh"
TAGLINE = "Connect. Build. Automate."
PER_PAGE = 12          # cards per listing page
FEED_ITEMS = 30        # newest posts in each RSS feed
SEARCH_WORDS = 400     # words of each post kept for the search box
IST = timezone(timedelta(hours=5, minutes=30))
# Broad sub-sections inside a theme page, in display order. A post picks one with
# "section: <key>" in its front matter. A section with no live posts stays hidden.
SECTIONS = {
    "iiot": {
        "protocols": "Connectivity and protocols",
        "devices": "Device management and security",
        "edge": "Edge and gateways",
        "data": "IoT data pipelines and high volume ingestion",
    },
    "arch": {
        "timeseries": "Time-series and databases",
        "pipelines": "Data platforms and pipelines",
        "saas": "Multi-tenant SaaS and security",
        "cloud": "Cloud infrastructure and cost",
    },
    "ai": {
        "tools": "Tools and grounding",
        "safety": "Safety and governance",
        "evals": "Evals and quality",
        "architecture": "Agent architecture",
        "factory": "Agentic software factory",
    },
    "robotics": {
        "firmware": "Firmware and microcontrollers",
        "control": "Sensors, signals and control",
        "ros2": "ROS2 and robots",
        "hardware": "Hardware and boards",
    },
}

THEME_CLS = {k: ["t-y", "t-k", "t-w", "t-y"][i % 4] for i, k in enumerate(THEMES)}

# set in main(): relative=True writes relative links for previews; CUR is the page being written
CFG = {"relative": False}
CUR = {"path": "/blog/"}


def motif(theme):
    return MOTIFS.get(theme, MOTIFS["arch"])


def icon(theme):
    return ICONS.get(theme, ICONS["arch"])


def esc(s):
    return html.escape(s, quote=True)


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "tag"


def u(target):
    """Link to a site path such as /blog/posts/x/. Absolute on the live site; relative
    (ending in index.html) in preview builds so the pages work from any folder."""
    if not CFG["relative"]:
        return target
    frag = ""
    if "#" in target:
        target, frag = target.split("#", 1)
        frag = "#" + frag
    rel = posixpath.relpath(target, CUR["path"])
    if target.endswith("/"):
        rel = ("" if rel == "." else rel + "/") + "index.html"
    return rel + frag


def js_base():
    """(blog folder prefix, index suffix) for links that the page script builds."""
    if not CFG["relative"]:
        return "/blog/", ""
    rel = posixpath.relpath("/blog/", CUR["path"])
    return ("" if rel == "." else rel + "/"), "index.html"


def ld(obj):
    return ('<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
            + "</script>")


def head(title, desc, url, image, og_type="website", extra=""):
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{AUTHOR}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="AV Connected · Blog" href="{SITE}/blog/feed.xml">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="AV Connected · Blog">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{image}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{image}">
<meta name="theme-color" content="#ffde00">{extra}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23ffde00' stroke='%230a0a0a' stroke-width='4'/%3E%3Cpath d='M14 48 28 16l8 18M32 16l16 32' fill='none' stroke='%230a0a0a' stroke-width='7' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Anton&display=swap" rel="stylesheet">
<style>{CSS}{CSS2}</style></head><body>"""


def strip():
    links = "".join(f'<a href="{u(f"/blog/{k}/")}">{v["name"]}</a>' for k, v in THEMES.items())
    return (f'<div class="strip"><div class="wrap"><b>Log</b>{links}<span class="sp"></span>'
            f'<a class="x" href="{u("/blog/archive/")}">Archive</a><a class="x" href="{u("/blog/tags/")}">Tags</a>'
            f'<a class="x" href="{u("/blog/feed.xml")}">RSS</a></div></div>')


def nav():
    return (f'<div class="wrap"><nav class="top"><a class="logo" href="{u("/blog/")}"><i>AV</i><span>Blog</span></a>'
            f'<ul><li class="hide"><a href="{u("/#cases")}">Case studies</a></li><li class="hide"><a href="{u("/#builds")}">Builds</a></li>'
            f'<li><a href="{u("/blog/")}" class="on">Blog</a></li><li><a href="{u("/")}">Portfolio</a></li></ul></nav></div>')


def foot():
    return (f'<footer><div class="wrap"><span>{AUTHOR} · AV Connected · {TAGLINE}</span>'
            f'<span><a href="{u("/")}">Portfolio</a> · <a href="{u("/blog/")}">Blog</a> · <a href="{u("/blog/archive/")}">Archive</a> · '
            f'<a href="{u("/blog/feed.xml")}">RSS</a> · <a href="https://github.com/capt-jack-21" rel="noopener">GitHub</a></span></div></footer>')


VARIANTS = ["v-f", "", "v-k", "", "v-y", "v-k", "", "v-y"]


def sec_crumb(p):
    name = SECTIONS.get(p["theme"], {}).get(p["section"])
    if not name:
        return ""
    return f' / <a href="{u(f"/blog/{p["theme"]}/")}#sec-{p["section"]}">{esc(name)}</a>'


def badge(p):
    if p["placeholder"]:
        return '<span class="ph">PLACEHOLDER</span>'
    if p["draft"]:
        return '<span class="ph">DRAFT</span>'
    if p["scheduled"]:
        return f'<span class="ph">SCHEDULED {p["date"]}</span>'
    return ""


def card(p, i=0, feature=True, variant=None):
    v = VARIANTS[i % len(VARIANTS)] if variant is None else variant
    if v == "v-f" and not feature:
        v = "v-y"
    style = f' style="--i:{i}"' if variant is not None else ""
    return (f'<a class="post {v}"{style} href="{u(f"/blog/posts/{p["slug"]}/")}">'
            f'<div class="cov">{COVERS.get(p["slug"], motif(p["theme"]))}</div><div class="txt">'
            f'<div class="tags"><span class="tg">{THEMES[p["theme"]]["name"]}</span><span>{TYPES[p["type"]]}</span>{badge(p)}</div>'
            f'<h3 class="d">{esc(p["title"])}</h3><p>{esc(p["summary"])}</p>'
            f'<div class="mr"><span>{p["date_h"]}</span><span>{p["mins"]} min read</span></div>'
            f'<div class="btn"><b>Read post</b><s>↑</s></div></div></a>')


def pages_of(items):
    return [items[i:i + PER_PAGE] for i in range(0, len(items), PER_PAGE)] or [[]]


def page_path(base, n):
    return base if n == 1 else f"{base}page/{n}/"


def pager(base, n, total):
    if total < 2:
        return ""
    newer = f'<a href="{u(page_path(base, n - 1))}">← Newer</a>' if n > 1 else '<span class="off">← Newer</span>'
    older = f'<a href="{u(page_path(base, n + 1))}">Older →</a>' if n < total else '<span class="off">Older →</span>'
    return (f'<nav class="pager" id="pager" aria-label="Pages">{newer}<em>Page {n} of {total} · '
            f'<a href="{u("/blog/archive/")}" style="border:0;padding:0;background:none;text-decoration:underline">archive</a></em>{older}</nav>')


def templates():
    # the theme drawings, for cards that the search script draws
    return "".join(f'<template id="mot-{k}">{motif(k)}</template>' for k in THEMES)


FILTER_JS = """<script>
(function(){var B=%s,IX=%s,T0=%s,T=T0,Y="",Q="",D=null,orig=null,oc="",V=["v-y","","v-k",""];
var list=document.getElementById('list'),pg=document.getElementById('pager'),none=document.getElementById('none');
var cs=[].slice.call(document.querySelectorAll('.chip'));
function e(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function cardH(p,i){var m=document.getElementById('mot-'+p.theme);return '<a class="post '+V[i%%4]+'" href="'+B+'posts/'+p.slug+'/'+IX+'"><div class="cov">'+(m?m.innerHTML:'')+'</div><div class="txt"><div class="tags"><span class="tg">'+e(p.themeName)+'</span><span>'+e(p.type)+'</span></div><h3 class="d">'+e(p.title)+'</h3><p>'+e(p.summary)+'</p><div class="mr"><span>'+e(p.dateH)+'</span><span>'+p.mins+' min read</span></div><div class="btn"><b>Read post</b><s>\\u2191</s></div></div></a>'}
function sync(){cs.forEach(function(c){if(c.dataset.t!==undefined)c.classList.toggle('on',c.dataset.t===T);if(c.dataset.y!==undefined)c.classList.toggle('on',c.dataset.y===Y)})}
function run(){sync();if(T===T0&&!Y&&!Q){if(orig!==null){list.innerHTML=orig;list.className=oc;orig=null}if(pg)pg.style.display='';none.style.display='none';return}
if(!D){fetch(B+'search.json').then(function(r){return r.json()}).then(function(d){D=d;run()}).catch(function(){none.textContent='Search needs the live site.';none.style.display='block'});return}
var w=Q.split(/\\s+/).filter(Boolean);
var hits=D.filter(function(p){return(!T||p.theme===T)&&(!Y||p.typeKey===Y)&&w.every(function(x){return p.q.indexOf(x)>-1})});
if(orig===null){orig=list.innerHTML;oc=list.className}if(list.dataset.flat)list.className=list.dataset.flat;list.innerHTML=hits.map(cardH).join('');if(pg)pg.style.display='none';none.style.display=hits.length?'none':'block'}
cs.forEach(function(c){c.addEventListener('click',function(){if(c.dataset.t!==undefined)T=c.dataset.t;else Y=c.dataset.y;run()})});
var q=document.getElementById('q');if(q)q.addEventListener('input',function(ev){Q=ev.target.value.toLowerCase().trim();run()})})();
</script>"""


def filter_js(theme=""):
    b, ix = js_base()
    return FILTER_JS % (json.dumps(b), json.dumps(ix), json.dumps(theme))


def index_page(posts, n, total, chunk):
    CUR["path"] = page_path("/blog/", n)
    url = SITE + page_path("/blog/", n)
    names = ", ".join(t["name"] for t in THEMES.values())
    title = "Blog · Adithya Venkatesh · AV Connected" + ("" if n == 1 else f" · page {n}")
    desc = f"Problems solved, decisions and lab notes across {names}."
    extra = ld({"@context": "https://schema.org", "@type": "Blog", "name": "AV Connected · Blog", "url": f"{SITE}/blog/",
                "description": desc, "author": {"@type": "Person", "name": AUTHOR, "url": f"{SITE}/"}}) if n == 1 else ""
    h = head(title, desc, url, f"{SITE}/blog/og/_index.png", extra=extra) + strip() + nav()
    if n == 1:
        sub = (f"Problems I have solved, decisions I have made and things I build on the bench. "
               f"{len(THEMES)} themes, written plainly.")
        h += (f'<header class="hero"><div class="wrap"><div class="kick"><i></i> Notes from the field</div>'
              f'<h1 class="d">Blog{WAVE}<span class="sticker">{len(THEMES)} themes</span></h1><p class="lede">{esc(sub)}</p>')
        cards = ""
        for i, (key, t) in enumerate(THEMES.items()):
            cnt = sum(1 for p in posts if p["theme"] == key)
            cls = ["t-y", "t-k", "t-w"][i % 3]
            cards += (f'<a class="tcard {cls}" href="{u(f"/blog/{key}/")}" style="view-transition-name:t-{key}">{icon(key)}<h3 class="d">{t["name"]}</h3><p>{esc(t["blurb"])}</p>'
                      f'<div class="cnt"><span>{cnt} post{"s" if cnt != 1 else ""}</span><span>Open →</span></div></a>')
        h += f'<div class="themes">{cards}</div></div></header>'
    else:
        h += (f'<header class="mini"><div class="wrap"><div class="kick"><i></i> Blog / page {n}</div>'
              f'<h1 class="d">Older posts</h1></div></header>')
    h += '<main class="wrap">'
    tchips = '<button class="chip on" data-t="">All themes</button>' + "".join(
        f'<button class="chip" data-t="{k}">{v["name"]}</button>' for k, v in THEMES.items())
    ychips = '<button class="chip on" data-y="">All types</button>' + "".join(
        f'<button class="chip" data-y="{k}">{v}</button>' for k, v in TYPES.items())
    h += (f'<div class="bar">{tchips}<span class="sep"></span>{ychips}<input class="search" id="q" type="search" '
          f'placeholder="search all posts" aria-label="Search all posts"></div>')
    h += f'<div class="sh"><h2 class="d">{"Latest posts" if n == 1 else f"Page {n}"}</h2>{SQUIG}</div>'
    h += ('<div class="list" id="list">' + "".join(card(p, i, feature=(n == 1)) for i, p in enumerate(chunk))
          + '</div><p class="empty" id="none">No posts match yet.</p>' + pager("/blog/", n, total) + '</main>')
    h += templates() + foot() + filter_js() + "</body></html>"
    return h


def theme_page(posts, key, n, total, chunk):
    t = THEMES[key]
    base = f"/blog/{key}/"
    CUR["path"] = page_path(base, n)
    mine = [p for p in posts if p["theme"] == key]
    cls = THEME_CLS[key]
    title = f"{t['name']} · Blog · Adithya Venkatesh" + ("" if n == 1 else f" · page {n}")
    h = head(title, t["blurb"], SITE + page_path(base, n), f"{SITE}/blog/og/_index.png",
             extra=f'\n<link rel="alternate" type="application/rss+xml" title="{esc(t["name"])} · AV Connected" href="{SITE}{base}feed.xml">') + strip() + nav()
    cnt = len(mine)
    h += (f'<div class="wrap"><section class="th-hero {cls}" style="view-transition-name:t-{key}">'
          f'<div class="l"><div class="kick"><i></i> Blog / {esc(t["name"])}{"" if n == 1 else f" / page {n}"}</div><h1 class="d">{esc(t["name"])}</h1>'
          f'<p>{esc(t["blurb"])}</p><span class="cntp">{cnt} post{"s" if cnt != 1 else ""}</span>'
          f'<a class="pill" href="{u("/blog/")}">← All themes</a></div><div class="r">{motif(key)}</div></section>')
    types_here = [k for k in TYPES if any(p["type"] == k for p in mine)]
    if cnt > 1:
        ychips = '<button class="chip on" data-y="">All types</button>' + "".join(
            f'<button class="chip" data-y="{k}">{TYPES[k]}</button>' for k in types_here)
        h += (f'<div class="bar">{ychips}<input class="search" id="q" type="search" placeholder="search {esc(t["name"])}" '
              f'aria-label="Search posts"></div>')
    else:
        h += '<div class="bar"></div>'
    secs = SECTIONS.get(key)
    if secs:
        groups = [(sk, sn, [p for p in chunk if p["section"] == sk]) for sk, sn in secs.items()]
        rest = [p for p in chunk if p["section"] not in secs]
        if rest:
            groups.append(("more", f"More {t['name']}", rest))
        groups = [g for g in groups if g[2]]
        h += ('<nav class="secnav" aria-label="Sections">' + "".join(
            f'<a href="#sec-{sk}">{esc(sn)}<b>{len(items)}</b></a>' for sk, sn, items in groups) + "</nav>")
        body = ""
        for sk, sn, items in groups:
            tiles = "".join(card(p, i, feature=False, variant=["v-y", "", "v-k", ""][i % 4]) for i, p in enumerate(items))
            body += f'<section class="sec" id="sec-{sk}"><h2>{esc(sn)}</h2><div class="tiles">{tiles}</div></section>'
        h += f'<div id="list" data-flat="tiles">{body}</div><p class="empty" id="none">No posts match.</p>'
    else:
        tiles = ""
        for i, p in enumerate(chunk):
            v = "v-f" if (n == 1 and cnt >= 3 and i == 0) else ["v-y", "", "v-k", ""][i % 4]
            tiles += card(p, i, feature=True, variant=v)
        if cnt < 3 and n == 1:
            tiles += f'<div class="soon"><span>More {esc(t["name"])} posts</span><small>On the way. Check back soon.</small></div>'
        h += f'<div class="tiles" id="list">{tiles}</div><p class="empty" id="none">No posts match.</p>'
    h += pager(base, n, total)
    h += '<div class="sh"><h2 class="d">Other themes</h2>' + SQUIG + '</div><div class="others">'
    for k, v in THEMES.items():
        if k != key:
            h += (f'<a class="tcard {THEME_CLS[k]}" href="{u(f"/blog/{k}/")}" style="view-transition-name:t-{k}">{icon(k)}'
                  f'<h3 class="d">{v["name"]}</h3></a>')
    h += "</div></div>" + templates() + foot() + filter_js(key) + "</body></html>"
    return h


def tag_page(tag, items, n, total, chunk):
    base = f"/blog/tags/{slugify(tag)}/"
    CUR["path"] = page_path(base, n)
    title = f"#{tag} · Blog · Adithya Venkatesh" + ("" if n == 1 else f" · page {n}")
    h = head(title, f"Posts tagged {tag}.", SITE + page_path(base, n), f"{SITE}/blog/og/_index.png") + strip() + nav()
    h += (f'<header class="mini"><div class="wrap"><div class="kick"><i></i> <a href="{u("/blog/tags/")}">Tags</a> / {esc(tag)}</div>'
          f'<h1 class="d">#{esc(tag)}</h1><p class="lede">{len(items)} post{"s" if len(items) != 1 else ""}</p></div></header>')
    h += ('<main class="wrap" style="margin-top:30px"><div class="list" id="list">'
          + "".join(card(p, i + 1, feature=False) for i, p in enumerate(chunk)) + "</div>"
          + pager(base, n, total) + "</main>" + foot() + "</body></html>")
    return h


def tags_index(tagmap):
    CUR["path"] = "/blog/tags/"
    h = head("Tags · Blog · Adithya Venkatesh", "Every topic on the blog.", f"{SITE}/blog/tags/",
             f"{SITE}/blog/og/_index.png") + strip() + nav()
    h += ('<header class="mini"><div class="wrap"><div class="kick"><i></i> Blog / tags</div><h1 class="d">Tags</h1>'
          f'<p class="lede">{len(tagmap)} topics across the blog.</p></div></header><main class="wrap"><div class="cloud">')
    for tag, items in sorted(tagmap.items(), key=lambda kv: (-len(kv[1]), kv[0].lower())):
        h += f'<a href="{u(f"/blog/tags/{slugify(tag)}/")}">#{esc(tag)}<b>{len(items)}</b></a>'
    h += "</div></main>" + foot() + "</body></html>"
    return h


def archive_page(posts):
    CUR["path"] = "/blog/archive/"
    h = head("Archive · Blog · Adithya Venkatesh", "Every post on the blog, by month.", f"{SITE}/blog/archive/",
             f"{SITE}/blog/og/_index.png") + strip() + nav()
    h += ('<header class="mini"><div class="wrap"><div class="kick"><i></i> Blog / archive</div><h1 class="d">Archive</h1>'
          f'<p class="lede">{len(posts)} posts, newest first.</p></div></header><main class="wrap"><div class="arch">')
    month = None
    for p in posts:
        m = p["dt"].strftime("%B %Y")
        if m != month:
            h += ("</ul>" if month else "") + f"<h2>{m}</h2><ul>"
            month = m
        h += (f'<li><time datetime="{p["date"]}">{p["dt"].strftime("%d %b")}</time>'
              f'<a href="{u(f"/blog/posts/{p["slug"]}/")}">{esc(p["title"])}</a><small>{THEMES[p["theme"]]["name"]}</small></li>')
    h += ("</ul>" if month else "<p>No posts yet.</p>") + "</div></main>" + foot() + "</body></html>"
    return h


POST_JS = """<script>
(function(){function cp(t,b,l){(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){b.textContent='Copied';setTimeout(function(){b.textContent=l},1500)}).catch(function(){b.textContent='Copy failed'})}
var s=document.getElementById('cl');if(s)s.addEventListener('click',function(){cp(s.dataset.u,s,'Copy link')});
[].forEach.call(document.querySelectorAll('.body pre'),function(p){var b=document.createElement('button');b.className='cp';b.type='button';b.textContent='Copy';
b.addEventListener('click',function(){cp(p.innerText.replace(/Copy(ed)?$/,'').trim(),b,'Copy')});p.appendChild(b)})})();
</script>"""


def post_page(p, posts):
    CUR["path"] = f"/blog/posts/{p['slug']}/"
    t = THEMES[p["theme"]]
    url = f"{SITE}/blog/posts/{p['slug']}/"
    img = f"{SITE}/blog/og/{p['slug']}.png"
    extra = (f'\n<meta property="article:published_time" content="{p["date"]}">'
             f'<meta property="article:modified_time" content="{p["updated"]}">'
             f'<meta property="article:section" content="{esc(t["name"])}">'
             + "".join(f'<meta property="article:tag" content="{esc(x)}">' for x in p["tags"])
             + ld({"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"][:110],
                   "description": p["summary"], "datePublished": p["date"], "dateModified": p["updated"],
                   "author": {"@type": "Person", "name": AUTHOR, "url": f"{SITE}/"},
                   "publisher": {"@type": "Person", "name": AUTHOR, "url": f"{SITE}/"},
                   "image": img, "mainEntityOfPage": url, "url": url, "articleSection": t["name"],
                   "keywords": ", ".join(p["tags"]), "wordCount": p["words"]})
             + ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                 {"@type": "ListItem", "position": 1, "name": "Blog", "item": f"{SITE}/blog/"},
                 {"@type": "ListItem", "position": 2, "name": t["name"], "item": f"{SITE}/blog/{p['theme']}/"},
                 {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]}))
    h = head(f"{p['title']} · Adithya Venkatesh", p["summary"], url, img, og_type="article", extra=extra) + strip() + nav()
    ban = ('<div class="banner"><span>PLACEHOLDER</span> This is an outline with the structure of the final post. '
           'The real write-up will replace it.</div>') if p["placeholder"] else ""
    tags = "".join(f'<a href="{u(f"/blog/tags/{slugify(x)}/")}">#{esc(x)}</a>' for x in p["tags"])
    upd = f' · updated {p["updated_h"]}' if p["updated"] != p["date"] else ""
    toc = ""
    if len(p["toc"]) >= 3:
        toc = ('<nav class="toc" aria-label="Contents"><b>In this post</b><ol>'
               + "".join(f'<li><a href="#{esc(tid)}">{esc(name)}</a></li>' for tid, name in p["toc"]) + "</ol></nav>")
    share = (f'<div class="share"><button type="button" id="cl" data-u="{url}">Copy link</button>'
             f'<a href="https://www.linkedin.com/sharing/share-offsite/?url={quote(url, safe="")}" rel="noopener" target="_blank">Share on LinkedIn</a></div>')
    h += (f'<div class="wrap"><article class="art"><div class="crumb"><a href="{u("/blog/")}">Blog</a> / <a href="{u(f"/blog/{p["theme"]}/")}">{t["name"]}</a>{sec_crumb(p)}</div>'
          f'<div class="tags"><span class="tg">{t["name"]}</span><span>{TYPES[p["type"]]}</span>{badge(p)}</div>'
          f'<h1 class="d">{esc(p["title"])}</h1><div class="byline">{AUTHOR} · <time datetime="{p["date"]}">{p["date_h"]}</time>{upd} · {p["mins"]} min read</div>'
          f'<div class="tags">{tags}</div>{share}{ban}{toc}<div class="body">{p["html"]}</div></article>')
    i = next(k for k, x in enumerate(posts) if x["slug"] == p["slug"])
    newer = posts[i - 1] if i > 0 else None
    older = posts[i + 1] if i + 1 < len(posts) else None
    if newer or older:
        h += '<nav class="pn" aria-label="More posts">'
        if older:
            h += f'<a href="{u(f"/blog/posts/{older["slug"]}/")}"><small>← Older</small><span>{esc(older["title"])}</span></a>'
        if newer:
            h += f'<a class="nx" href="{u(f"/blog/posts/{newer["slug"]}/")}"><small>Newer →</small><span>{esc(newer["title"])}</span></a>'
        h += "</nav>"
    near = {x["slug"] for x in (newer, older) if x}
    rel = [x for x in posts if x["theme"] == p["theme"] and x["slug"] != p["slug"] and x["slug"] not in near]
    if len(rel) < 2:
        rel += [x for x in posts if x["theme"] != p["theme"] and x["slug"] not in near and x["slug"] != p["slug"]][:2 - len(rel)]
    if rel:
        h += ('<div class="more"><div class="sh"><h2 class="d">Keep reading</h2>' + SQUIG + '</div><div class="list">'
              + "".join(card(x, 2 + k, feature=False) for k, x in enumerate(rel[:2])) + "</div></div>")
    h += "</div>" + foot() + POST_JS + "</body></html>"
    return h


def rss(posts, title, link, desc, self_url):
    def cdata(s):
        return "<![CDATA[" + s.replace("]]>", "]]]]><![CDATA[>") + "]]>"
    items = ""
    for p in posts[:FEED_ITEMS]:
        url = f"{SITE}/blog/posts/{p['slug']}/"
        cats = "".join(f"<category>{esc(c)}</category>" for c in [THEMES[p["theme"]]["name"]] + p["tags"])
        items += (f"<item><title>{esc(p['title'])}</title><link>{url}</link><guid isPermaLink=\"true\">{url}</guid>"
                  f"<pubDate>{format_datetime(datetime.combine(p['dt'], time(9, 0), IST))}</pubDate>"
                  f"<description>{esc(p['summary'])}</description>{cats}"
                  f"<content:encoded>{cdata(p['html'])}</content:encoded></item>\n")
    built = format_datetime(datetime.combine(posts[0]["dt"], time(9, 0), IST)) if posts else ""
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" '
            f'xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>\n<title>{esc(title)}</title><link>{link}</link>'
            f'<description>{esc(desc)}</description><language>en</language><lastBuildDate>{built}</lastBuildDate>'
            f'<atom:link href="{self_url}" rel="self" type="application/rss+xml"/>\n{items}</channel></rss>\n')


def find_font(names):
    """A bold font for the share cards: Linux paths first, then Windows."""
    for n in names:
        for d in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "C:/Windows/Fonts"):
            f = Path(d) / n
            if f.exists():
                return str(f)
    return None


FONT_MONO = find_font(["DejaVuSansMono-Bold.ttf", "consolab.ttf"])
FONT_SANS = find_font(["DejaVuSans-Bold.ttf", "arialbd.ttf"])


def load_font(path, size):
    if path:
        return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size)
    except TypeError:                                   # Pillow older than 10.1
        return ImageFont.load_default()


def share_card(path, title, label, color=None):
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), Y)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 48):
        d.line([(x, 0), (x, H)], fill="#f2cf00")
    for y in range(0, H, 48):
        d.line([(0, y), (W, y)], fill="#f2cf00")
    d.rounded_rectangle([28, 28, W - 28, H - 28], radius=36, outline=K, width=8)
    f_small, f_title = load_font(FONT_MONO, 28), load_font(FONT_SANS, 66)
    tw = d.textlength(label.upper(), font=f_small)
    d.rounded_rectangle([72, 70, 72 + tw + 40, 120], radius=25, fill=K)
    d.text((92, 80), label.upper(), font=f_small, fill=Y)
    words, lines, cur = title.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f_title) > W - 170:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    y = 170
    for ln in lines[:4]:
        d.text((72, y), ln.upper(), font=f_title, fill=K)
        y += 86
    d.line([(72, H - 112), (W - 72, H - 112)], fill=K, width=5)
    d.text((72, H - 90), "ADITHYA VENKATESH  ·  AV CONNECTED  ·  BLOG", font=f_small, fill=K)
    im.save(path, optimize=True)


def parse_day(s, name, field):
    if re.fullmatch(r"\d{4}-\d{2}", s):                 # month only, e.g. 2024-02
        dt = date.fromisoformat(s + "-01")
        return dt, dt.strftime("%B %Y")
    try:
        dt = date.fromisoformat(s)
    except ValueError:
        sys.exit(f"{name}: '{field}' must look like 2026-12-11 or 2026-12, not '{s}'")
    return dt, f"{dt.day} {dt.strftime('%B %Y')}"


def parse(path, today):
    raw = path.read_text(encoding="utf-8-sig")           # tolerate a BOM from Windows editors
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        sys.exit(f"{path.name}: missing front matter (a block between two --- lines)")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    for key in ("title", "theme", "type", "date", "summary"):
        if not meta.get(key):
            sys.exit(f"{path.name}: front matter lacks '{key}'")
    if meta["theme"] not in THEMES:
        sys.exit(f"{path.name}: unknown theme '{meta['theme']}'. Use one of: {', '.join(THEMES)}")
    if meta["type"] not in TYPES:
        sys.exit(f"{path.name}: unknown type '{meta['type']}'. Use one of: {', '.join(TYPES)}")
    meta["dt"], meta["date_h"] = parse_day(meta["date"], path.name, "date")
    meta["date"] = meta["dt"].isoformat()
    if meta.get("updated"):
        udt, meta["updated_h"] = parse_day(meta["updated"], path.name, "updated")
        meta["updated"] = udt.isoformat()
    else:
        meta["updated"], meta["updated_h"] = meta["date"], meta["date_h"]
    meta["slug"] = path.stem
    meta["section"] = meta.get("section", "").strip().lower()
    secs = SECTIONS.get(meta["theme"], {})
    if meta["section"] and meta["section"] not in secs:
        sys.exit(f"{path.name}: unknown section '{meta['section']}' for theme '{meta['theme']}'."
                 + (f" Use one of: {', '.join(secs)}" if secs else " This theme has no sections yet."))
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    status = meta.get("status", "").lower()
    meta["placeholder"] = status == "placeholder"
    meta["draft"] = status == "draft"
    meta["scheduled"] = meta["dt"] > today
    meta["live"] = not (meta["placeholder"] or meta["draft"] or meta["scheduled"])
    body = m.group(2).strip()
    plain = re.sub(r"<[^>]+>", " ", body)
    meta["words"] = len(re.findall(r"\w+", plain))
    meta["mins"] = max(1, round(meta["words"] / 200))
    md = markdown.Markdown(extensions=["fenced_code", "tables", "sane_lists", "toc"],
                           extension_configs={"toc": {"toc_depth": "2"}})
    meta["html"] = md.convert(body)
    meta["toc"] = [(tk["id"], tk["name"]) for tk in md.toc_tokens if tk["level"] == 2]
    words = re.findall(r"\S+", re.sub(r"[#*_`>\[\]()|]", " ", plain))
    meta["search"] = " ".join([meta["title"], meta["summary"], " ".join(meta["tags"]), THEMES[meta["theme"]]["name"],
                               " ".join(words[:SEARCH_WORDS])]).lower()
    return meta


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description="Build the blog from blog-src/posts/*.md")
    ap.add_argument("--drafts", action="store_true",
                    help="also show drafts, placeholders and posts dated in the future (needs --out)")
    ap.add_argument("--out", help="write the site here instead of the repo (for previews)")
    ap.add_argument("--relative", action="store_true", help="relative links, so the preview opens from any folder")
    ap.add_argument("--today", help="pretend today is this date (YYYY-MM-DD) when deciding what is published")
    a = ap.parse_args()
    if a.drafts and not a.out:
        sys.exit("--drafts writes unpublished posts, so it needs --out (for example --out .preview) to keep them out of the live blog")
    CFG["relative"] = a.relative
    today = date.fromisoformat(a.today) if a.today else datetime.now(IST).date()
    site_root = Path(a.out).resolve() if a.out else ROOT
    out = site_root / "blog"

    every = [parse(p, today) for p in SRC.glob("*.md")]
    posts = [p for p in every if p["live"] or a.drafts]
    posts.sort(key=lambda p: (p["date"], p["title"]), reverse=True)
    held = [p for p in every if not p["live"]]

    if out.exists():
        shutil.rmtree(out)
    (out / "og").mkdir(parents=True)

    # listing pages
    chunks = pages_of(posts)
    for n, chunk in enumerate(chunks, 1):
        write(out / page_path("/blog/", n)[6:] / "index.html", index_page(posts, n, len(chunks), chunk))
    urls = [(page_path("/blog/", n), None) for n in range(1, len(chunks) + 1)]
    for key, t in THEMES.items():
        mine = [p for p in posts if p["theme"] == key]
        tch = [mine] if SECTIONS.get(key) else pages_of(mine)
        for n, chunk in enumerate(tch, 1):
            write(out / page_path(f"/blog/{key}/", n)[6:] / "index.html", theme_page(posts, key, n, len(tch), chunk))
            urls.append((page_path(f"/blog/{key}/", n), None))
        write(out / key / "feed.xml", rss(mine, f"{t['name']} · AV Connected · Blog", f"{SITE}/blog/{key}/",
                                         t["blurb"], f"{SITE}/blog/{key}/feed.xml"))
    tagmap, tagname = {}, {}
    for p in posts:
        for tg in p["tags"]:
            tagname.setdefault(slugify(tg), tg)
            tagmap.setdefault(tagname[slugify(tg)], []).append(p)
    write(out / "tags" / "index.html", tags_index(tagmap))
    urls.append(("/blog/tags/", None))
    for tg, items in tagmap.items():
        base = f"/blog/tags/{slugify(tg)}/"
        tch = pages_of(items)
        for n, chunk in enumerate(tch, 1):
            write(out / page_path(base, n)[6:] / "index.html", tag_page(tg, items, n, len(tch), chunk))
            urls.append((page_path(base, n), None))
    write(out / "archive" / "index.html", archive_page(posts))
    urls.append(("/blog/archive/", None))

    # posts and share cards
    for p in posts:
        write(out / "posts" / p["slug"] / "index.html", post_page(p, posts))
        share_card(out / "og" / f"{p['slug']}.png", p["title"], f"{THEMES[p['theme']]['name']} · {TYPES[p['type']]}")
        urls.append((f"/blog/posts/{p['slug']}/", p["updated"]))
    share_card(out / "og" / "_index.png", "Problems solved, decisions made, things built on the bench.", "Blog")

    # feeds, search data and the home page strip
    write(out / "feed.xml", rss(posts, "AV Connected · Blog", f"{SITE}/blog/",
                                "Problems solved, decisions made and notes from the bench.", f"{SITE}/blog/feed.xml"))
    write(out / "search.json", json.dumps([
        {"slug": p["slug"], "title": p["title"], "summary": p["summary"], "theme": p["theme"],
         "themeName": THEMES[p["theme"]]["name"], "typeKey": p["type"], "type": TYPES[p["type"]],
         "dateH": p["date_h"], "mins": p["mins"], "q": p["search"]} for p in posts], separators=(",", ":")))
    write(out / "posts.json", json.dumps([
        {"slug": p["slug"], "title": p["title"], "theme": p["theme"], "themeName": THEMES[p["theme"]]["name"],
         "color": THEMES[p["theme"]]["color"], "type": TYPES[p["type"]], "mins": p["mins"],
         "placeholder": not p["live"]} for p in posts], indent=1))

    # sitemap and robots.txt at the site root
    sm = [f"<url><loc>{SITE}/</loc></url>"] + [
        f"<url><loc>{SITE}{path}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}</url>" for path, lm in urls]
    write(site_root / "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(sm) + "\n</urlset>\n")
    write(site_root / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")

    print(f"built {len(posts)} posts, {len(chunks)} index page(s), {len(THEMES)} themes, {len(tagmap)} tags"
          + (f" -> {site_root}" if a.out else ""))
    if held and not a.drafts:
        for p in sorted(held, key=lambda p: p["date"]):
            why = "placeholder" if p["placeholder"] else "draft" if p["draft"] else f"scheduled for {p['date']}"
            print(f"  not published: {p['slug']} ({why})")


if __name__ == "__main__":
    main()
