#!/usr/bin/env python3
"""Generate Pinterest pin images (1000x1500) + a Pinterest bulk-upload CSV.

  python3 tools/make_pins.py

Images go to static/pins/ (served at https://masterhandwriting.com/assets/pins/...).
The CSV goes to marketing/pinterest-bulk-upload.csv. Push the site BEFORE uploading the
CSV, because Pinterest downloads each image from its Media URL.
Needs: Pillow, and pdftoppm (poppler) for printable previews.
"""
import csv
import datetime as dt
import json
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = json.load(open(os.path.join(ROOT, "data", "site.json")))
OUT = os.path.join(ROOT, "static", "pins")
CSV_OUT = os.path.join(ROOT, "marketing", "pinterest-bulk-upload.csv")
W, H = 1000, 1500
BRAND, BRAND_D, SUN, PAPER, INK, MUTED = "#740504", "#520303", "#f6d35b", "#fbf7f1", "#221a17", "#6b5f58"
FD = "/System/Library/Fonts/Supplemental/"


def font(name, size):
    return ImageFont.truetype(FD + name, size)


SERIF_B, SERIF_BI, SERIF, SANS_B = "Georgia Bold.ttf", "Georgia Bold Italic.ttf", "Georgia.ttf", "Arial Bold.ttf"

# board names: create these boards on Pinterest first (exact spelling)
B_ADULT = "Handwriting Practice for Adults"
B_CURSIVE = "Cursive Handwriting Practice"
B_KIDS = "Handwriting Activities for Kids"
B_FREE = "Free Handwriting Printables"
B_LETTER = "Calligraphy & Hand Lettering"

# slug -> (pin headline lines, accent line, kicker, board, pin title, description)
GUIDES = {
    "how-to-improve-handwriting-as-an-adult": (["How to Improve", "Your Handwriting"], "as an adult", "7 FIXES + A 30-DAY PLAN", B_ADULT,
        "How to Improve Your Handwriting as an Adult: 7 Fixes + 30-Day Plan",
        "Messy handwriting? These 7 simple fixes (grip, size, spacing, slant and more) plus a 10-minute-a-day plan make adult handwriting neat in 30 days. Free practice paper included. #handwriting #handwritingpractice #penmanship #neathandwriting"),
    "how-to-learn-cursive": (["How to Learn", "Cursive"], "step by step", "FOR TEENS & ADULTS", B_CURSIVE,
        "How to Learn Cursive Step by Step (Teens & Adults)",
        "Learn cursive in the right order: basic strokes, letter families, the tricky joins (b, o, v, w), words, capitals and sentences. A realistic 4-week plan for beginners. #cursive #cursivewriting #learncursive #handwriting"),
    "cursive-alphabet-letter-groups": (["The Cursive", "Alphabet"], "made simple", "4 LETTER FAMILIES + JOINS", B_CURSIVE,
        "The Cursive Alphabet Made Simple: 4 Letter Families, Joins & Mistakes",
        "Stop learning cursive A to Z. Learn the 4 letter families (undercurve, loop, downcurve, overcurve), the hardest joins, and quick fixes for common mistakes. #cursivealphabet #cursive #handwritingpractice"),
    "how-to-teach-a-child-to-write-letters": (["How to Teach", "a Child to Write"], "letters", "AGES 3 TO 7 · STEP BY STEP", B_KIDS,
        "How to Teach a Child to Write Letters (Ages 3-7)",
        "When kids are ready to write, which pre-writing shapes come first, the best order to teach letters, and a 10-minute daily routine. Free A-Z tracing sheets. #preschool #kindergarten #handwritingforkids #lettertracing"),
    "messy-handwriting-kids-8-12": (["Fix Messy", "Handwriting"], "in kids 8-12", "CAUSES + A 2-WEEK RESET", B_KIDS,
        "How to Fix Messy Handwriting in Kids Ages 8-12",
        "Is your 10-year-old's handwriting messy? Use the 4 S's check to find the real cause, then fix it with a simple 2-week reset plan kids actually enjoy. #handwriting #homeschool #handwritingpractice #parentingtips"),
    "left-handed-writing-tips": (["Left-Handed", "Writing Tips"], "no more smudges", "9 TIPS FOR KIDS & ADULTS", B_ADULT,
        "Left-Handed Writing: 9 Tips for Neat, Smudge-Free Handwriting",
        "Paper position, grip, pens and posture for lefties: 9 tips to stop smudging and hooking, plus how to teach a left-handed child to write. #lefthanded #lefty #handwritingtips #handwriting"),
    "how-to-hold-a-pencil": (["How to Hold", "a Pencil"], "correctly", "TRIPOD GRIP + FIXES", B_KIDS,
        "How to Hold a Pencil Correctly (Tripod Grip) & Fix a Bad Grip",
        "The tripod grip step by step, which grips are fine, which ones to fix, and easy tricks to teach kids a good pencil grip. #pencilgrip #finemotorskills #occupationaltherapy #handwriting"),
    "handwriting-paper-explained": (["Which Handwriting", "Paper?"], "by age", "PRIMARY · WIDE · COLLEGE", B_FREE,
        "Handwriting Paper by Age: Primary, Wide Ruled, College & Cursive (Free PDFs)",
        "Primary paper, wide ruled, college ruled or cursive slant paper? Which lined paper suits which age, plus free printable versions of each. #handwritingpaper #freeprintables #homeschool #kindergarten"),
    "aesthetic-handwriting": (["How to Get", "Aesthetic"], "handwriting", "8 SIMPLE CHANGES", B_ADULT,
        "How to Get Aesthetic Handwriting: 8 Simple Changes",
        "Pretty, aesthetic handwriting is about consistency, not talent. 8 easy changes, popular styles and a 2-week plan for neat, rounded notes. #aesthetichandwriting #studygram #prettyhandwriting #aestheticnotes"),
    "how-to-improve-handwriting-on-ipad": (["Better Handwriting", "on iPad"], "GoodNotes & Notability", "SETUP + PRACTICE TIPS", B_ADULT,
        "How to Improve Your Handwriting on iPad (GoodNotes & Notability)",
        "Why handwriting looks worse on an iPad and the settings that fix it, plus how to practise with PDF worksheets in GoodNotes or Notability. #goodnotes #ipadnotes #digitalplanner #handwriting"),
    "faux-calligraphy-for-beginners": (["Faux Calligraphy", "for Beginners"], "with any pen", "THICK DOWN · THIN UP", B_LETTER,
        "Faux Calligraphy for Beginners: Pretty Lettering With Any Pen",
        "Fake calligraphy with any pen: the one rule (thick downstrokes, thin upstrokes), step-by-step instructions and common beginner mistakes. #fauxcalligraphy #handlettering #calligraphyforbeginners #bulletjournal"),
    "how-to-improve-your-signature": (["Design a", "Better Signature"], "you'll love", "6 STEPS + DAILY DRILLS", B_ADULT,
        "How to Improve Your Signature: Design One You Love",
        "What makes a signature look good, how to design a new one in 6 steps, and the daily drill that makes it automatic. #signature #signatureideas #handwriting #cursive"),
    "kindergarten-writing-readiness-checklist": (["Kindergarten", "Writing Readiness"], "checklist", "WHAT KIDS NEED BEFORE SCHOOL", B_KIDS,
        "Kindergarten Writing Readiness Checklist for Parents",
        "The fine motor, pre-writing and letter skills that help kids start kindergarten ready to write, as a printable checklist with fun activities. #kindergartenreadiness #preschool #finemotor #kindergarten"),
}

PRINTABLES = {
    "alphabet-tracing-a-z.pdf": (["Free Alphabet", "Tracing Sheets"], "A to Z", "FREE PDF · AGES 3-6", B_FREE,
        "Free Alphabet Tracing Worksheets A-Z (Printable PDF)",
        "Free printable A-Z tracing sheets: every uppercase and lowercase letter with a model and dotted letters to trace. No signup. #alphabettracing #freeprintables #preschool #kindergarten"),
    "primary-handwriting-paper-k-2.pdf": (["Free Primary", "Handwriting Paper"], "for K-2", "FREE PDF · BIG 1-INCH ROWS", B_FREE,
        "Free Primary Handwriting Paper for Kindergarten to 2nd Grade (PDF)",
        "Free printable primary writing paper with big rows and a dashed midline: the classic paper for beginning writers. No signup. #kindergartenwriting #handwritingpaper #freeprintable #homeschool"),
    "handwriting-paper-grades-3-5.pdf": (["Free Handwriting", "Paper"], "grades 3-5", "FREE PDF · WITH MIDLINE", B_FREE,
        "Free Handwriting Paper for Grades 3-5 (Printable PDF)",
        "Free printable handwriting paper with medium rows and a midline for kids ages 8-11. No signup. #handwritingpractice #freeprintables #homeschool #3rdgrade"),
    "adult-handwriting-practice-paper.pdf": (["Free Handwriting", "Practice Sheets"], "for adults", "FREE PDF · NARROW GUIDED ROWS", B_FREE,
        "Free Handwriting Practice Sheets for Adults (Printable PDF)",
        "Free printable handwriting practice paper for adults and teens, with a dashed midline for perfectly even letter size. No signup. #handwritingpractice #adulthandwriting #freeprintable #penmanship"),
    "cursive-slant-practice-paper.pdf": (["Free Cursive", "Practice Paper"], "with slant guides", "FREE PDF · TEENS & ADULTS", B_FREE,
        "Free Cursive Practice Paper With Slant Guides (Printable PDF)",
        "Free printable cursive practice paper with light slant lines so every letter leans the same way. No signup. #cursivepractice #cursive #freeprintables #handwriting"),
}


def wrap_center(d, text, f, y, fill, maxw=860, gap=10):
    words, line, lines = text.split(), "", []
    for w in words:
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            line = t
        else:
            lines.append(line)
            line = w
    lines.append(line)
    for ln in lines:
        d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=fill)
        y += f.size + gap
    return y


def fit(d, lines, name, start, maxw=880):
    size = start
    while any(d.textlength(l, font=font(name, size)) > maxw for l in lines):
        size -= 4
    return font(name, size)


def ruled(d, x0, x1, y, h):
    d.line([(x0, y), (x1, y)], fill="#9fb7d6", width=3)
    for x in range(x0, x1, 22):
        d.line([(x, y + h // 2), (x + 11, y + h // 2)], fill="#e48a8a", width=3)
    d.line([(x0, y + h), (x1, y + h)], fill="#333333", width=4)


def pdf_preview(pdf):
    tmp = tempfile.mkdtemp()
    subprocess.run(["pdftoppm", "-r", "90", "-png", "-f", "1", "-l", "1", pdf, os.path.join(tmp, "p")], check=True)
    f = [x for x in os.listdir(tmp) if x.endswith(".png")][0]
    return Image.open(os.path.join(tmp, f)).convert("RGB")


def make_pin(path, lines, accent, kicker, cta, preview=None):
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    # top band
    d.rectangle([0, 0, W, 120], fill=BRAND)
    s = "MASTERHANDWRITING.COM"
    f = font(SANS_B, 34)
    d.text(((W - d.textlength(s, font=f)) / 2, 42), s, font=f, fill=SUN)
    # kicker
    f = font(SANS_B, 30)
    kw = d.textlength(kicker, font=f)
    d.rounded_rectangle([(W - kw) / 2 - 26, 175, (W + kw) / 2 + 26, 235], radius=30, fill=SUN)
    d.text(((W - kw) / 2, 188), kicker, font=f, fill=INK)
    # headline
    fh = fit(d, lines, SERIF_B, 112)
    y = 275
    for ln in lines:
        d.text(((W - d.textlength(ln, font=fh)) / 2, y), ln, font=fh, fill=INK)
        y += fh.size + 14
    fa = fit(d, [accent], SERIF_BI, 96)
    ruled(d, 80, 920, y + 6, fa.size + 18)
    d.text(((W - d.textlength(accent, font=fa)) / 2, y + 2), accent, font=fa, fill=BRAND)
    y += fa.size + 70
    if preview is not None:
        # tilted worksheet preview with shadow
        pw = 620
        pv = preview.resize((pw, int(preview.height * pw / preview.width)))
        pv = pv.crop((0, 0, pw, min(pv.height, H - y - 230)))
        card = Image.new("RGBA", (pv.width + 40, pv.height + 40), (0, 0, 0, 0))
        sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle([24, 28, card.width - 8, card.height - 4], fill=(60, 20, 10, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(12))
        card.alpha_composite(sh)
        card.paste(pv, (12, 12))
        card = card.rotate(-3, expand=True, resample=Image.BICUBIC)
        im.paste(card, ((W - card.width) // 2, y), card)
    else:
        # decorative practice sheet for guides
        top = y + 20
        d.rounded_rectangle([90, top, 910, H - 240], radius=24, fill="#ffffff", outline="#e7ddd2", width=3)
        rows = int((H - 240 - top - 60) / 120)
        for i in range(rows):
            ruled(d, 140, 860, top + 50 + i * 120, 60)
        sample = "practice makes progress"
        script = "SnellRoundhand.ttc" if os.path.exists(FD + "SnellRoundhand.ttc") else SERIF_BI
        fs = fit(d, [sample], script, 84, maxw=680)
        bb = d.textbbox((0, 0), sample, font=fs)
        for i, col in ((0, INK), (1, "#c9bdb5")):
            base = top + 50 + i * 120 + 60  # baseline of row i
            d.text((150, base - bb[3]), sample, font=fs, fill=col)
    # CTA
    f = font(SANS_B, 40)
    cw = d.textlength(cta, font=f)
    d.rounded_rectangle([(W - cw) / 2 - 50, H - 190, (W + cw) / 2 + 50, H - 100], radius=45, fill=BRAND)
    d.text(((W - cw) / 2, H - 166), cta, font=f, fill="#ffffff")
    d.rectangle([0, H - 30, W, H], fill=BRAND)
    im.save(path, optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.dirname(CSV_OUT), exist_ok=True)
    base = SITE["url"].rstrip("/")
    utm = "?utm_source=pinterest&utm_medium=social&utm_campaign="
    rows = []
    for slug, (lines, accent, kicker, board, title, desc) in GUIDES.items():
        fn = f"guide-{slug}.png"
        make_pin(os.path.join(OUT, fn), lines, accent, kicker, "Read the free guide")
        rows.append([title, f"{base}/assets/pins/{fn}", board, "", desc, f"{base}/guides/{slug}/{utm}{slug}", "", ""])
    for pdf, (lines, accent, kicker, board, title, desc) in PRINTABLES.items():
        fn = f"free-{pdf.replace('.pdf', '')}.png"
        prev = pdf_preview(os.path.join(ROOT, "static", "printables", pdf))
        make_pin(os.path.join(OUT, fn), lines, accent, kicker, "Free download", preview=prev)
        rows.append([title, f"{base}/assets/pins/{fn}", board, "", desc, f"{base}/free-printables/{utm}{pdf[:-4]}", "", ""])
    # schedule: interleave, 2 pins a day starting tomorrow at 15:00 and 20:00 UTC (US daytime)
    start = dt.date.today() + dt.timedelta(days=1)
    for i, r in enumerate(rows):
        day = start + dt.timedelta(days=i // 2)
        hour = 15 if i % 2 == 0 else 20
        r[6] = f"{day.isoformat()}T{hour:02d}:00:00"
        r[7] = ", ".join(t.strip("#") for t in r[4].split() if t.startswith("#"))
    with open(CSV_OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"])
        w.writerows(rows)
    print(f"{len(rows)} pins -> static/pins/, CSV -> marketing/pinterest-bulk-upload.csv")


if __name__ == "__main__":
    main()
