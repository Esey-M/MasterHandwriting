#!/usr/bin/env python3
"""Generate the free printable PDFs (lead magnets) with no dependencies.

Writes vector PDFs (US Letter) into static/printables/.
Run:  python3 tools/make_printables.py
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "static", "printables")

W, H = 612, 792  # US Letter in points
MARGIN = 54
BRAND = "MasterHandwriting.com"


def esc(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class Page:
    def __init__(self):
        self.ops = []

    def add(self, s):
        self.ops.append(s)

    def color(self, gray):
        self.add(f"{gray:.2f} G {gray:.2f} g")

    def line(self, x1, y1, x2, y2, width=0.8, gray=0.0, dash=None):
        self.add("q")
        self.color(gray)
        self.add(f"{width} w")
        self.add(f"[{' '.join(str(d) for d in dash)}] 0 d" if dash else "[] 0 d")
        self.add(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")
        self.add("Q")

    def text(self, x, y, s, size=10, font="F1", gray=0.0, mode=0, dash=None, stroke_w=0.8):
        self.add("q")
        self.color(gray)
        if mode == 1:
            self.add(f"{stroke_w} w 1 J")
            self.add(f"[{' '.join(str(d) for d in dash)}] 0 d" if dash else "[] 0 d")
        self.add(f"BT /{font} {size} Tf {mode} Tr {x:.2f} {y:.2f} Td ({esc(s)}) Tj ET")
        self.add("Q")

    def stream(self):
        return "\n".join(self.ops).encode("latin-1")


def write_pdf(path, pages, title):
    objs = []  # list of bytes, object n = index+1

    def add(b):
        objs.append(b if isinstance(b, bytes) else b.encode("latin-1"))
        return len(objs)

    cat = add("")  # placeholder 1
    pages_id = add("")  # placeholder 2
    f1 = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2 = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    kids = []
    for p in pages:
        data = p.stream()
        c = add(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream")
        pid = add(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {W} {H}] "
            f"/Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> >> /Contents {c} 0 R >>"
        )
        kids.append(pid)
    info = add(f"<< /Title ({esc(title)}) /Author ({BRAND}) /Creator ({BRAND}) >>")
    objs[cat - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
    objs[pages_id - 1] = (
        f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, b in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + b + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for o in offsets:
        out += f"{o:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root {cat} 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    with open(path, "wb") as fh:
        fh.write(out)


def header(p, title, subtitle):
    p.text(MARGIN, H - 60, title, size=18, font="F2")
    p.text(MARGIN, H - 78, subtitle, size=9.5, gray=0.35)
    p.text(MARGIN, H - 104, "Name: ______________________________", size=10, gray=0.25)
    p.text(W - MARGIN - 150, H - 104, "Date: ________________", size=10, gray=0.25)


def footer(p, n=None):
    s = f"Free printable from {BRAND}  -  personal & classroom use"
    p.text(MARGIN, 30, s, size=8, gray=0.45)
    if n:
        p.text(W - MARGIN - 30, 30, f"p. {n}", size=8, gray=0.45)


def writing_row(p, top, h, descender=True, slant=False):
    """Draw one 3-line handwriting row. top = y of headline. h = headline->baseline."""
    base = top - h
    mid = base + h / 2
    x1, x2 = MARGIN, W - MARGIN
    p.line(x1, top, x2, top, width=0.9, gray=0.15)
    p.line(x1, mid, x2, mid, width=0.7, gray=0.45, dash=(4, 3))
    p.line(x1, base, x2, base, width=1.1, gray=0.0)
    if descender:
        p.line(x1, base - h / 2, x2, base - h / 2, width=0.4, gray=0.75, dash=(1, 3))
    if slant:
        # ~55 degree slant guides (the classic cursive slant)
        import math
        dx = h / math.tan(math.radians(55))
        x = x1
        while x + dx <= x2:
            p.line(x, base, x + dx, top, width=0.35, gray=0.75)
            x += h * 0.7
    return base


def lined_paper(title, subtitle, h, gap, pages=3, slant=False):
    out = []
    for n in range(1, pages + 1):
        p = Page()
        header(p, title, subtitle)
        top = H - 135
        while top - h - h / 2 > 50:
            base = writing_row(p, top, h, slant=slant)
            top = base - h / 2 - gap
        footer(p, n)
        out.append(p)
    return out


def tracing_pages():
    """A-Z print tracing: model letter in solid, then dotted copies to trace."""
    letters = [(c, c.lower()) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    h = 46  # headline -> baseline
    size = h / 0.718  # Helvetica cap height ~0.718 em
    xheight = 0.523 * size
    pages, per_page = [], 6
    for i in range(0, 26, per_page):
        p = Page()
        header(p, "Alphabet Tracing: A to Z", "Trace the dotted letters, then write your own on the empty space. Start at the top!")
        top = H - 140
        for up, low in letters[i:i + per_page]:
            base = top - h
            x1, x2 = MARGIN, W - MARGIN
            p.line(x1, top, x2, top, width=0.9, gray=0.15)
            p.line(x1, base + xheight, x2, base + xheight, width=0.7, gray=0.5, dash=(4, 3))
            p.line(x1, base, x2, base, width=1.1)
            p.line(x1, base - h * 0.42, x2, base - h * 0.42, width=0.4, gray=0.75, dash=(1, 3))
            pair = f"{up}{low}"
            pw = size * 1.25
            p.text(x1 + 4, base, pair, size=size, font="F1", gray=0.0)
            x = x1 + 4 + pw + 14
            while x + pw < x2 - pw * 0.4:
                p.text(x, base, pair, size=size, mode=1, dash=(1.2, 3.2), stroke_w=1.4, gray=0.35)
                x += pw + 12
            top = base - h * 0.42 - 22
        footer(p, i // per_page + 1)
        pages.append(p)
    return pages


def main():
    os.makedirs(OUT, exist_ok=True)
    sheets = {
        "primary-handwriting-paper-k-2.pdf": lined_paper(
            "Primary Handwriting Paper (K-2)",
            "Big 1-inch rows with a dashed midline. Tall letters touch the top line; small letters stop at the dashes.",
            h=48, gap=16),
        "handwriting-paper-grades-3-5.pdf": lined_paper(
            "Handwriting Paper (Grades 3-5)",
            "Medium rows with a midline to keep letter sizes consistent.",
            h=30, gap=12),
        "adult-handwriting-practice-paper.pdf": lined_paper(
            "Adult Handwriting Practice Paper",
            "Narrow guided rows. Aim for small letters that fill exactly half the row.",
            h=20, gap=10),
        "cursive-slant-practice-paper.pdf": lined_paper(
            "Cursive Practice Paper with Slant Guides",
            "Light diagonal guides at about 55 degrees. Keep every downstroke parallel to them.",
            h=34, gap=14, slant=True),
        "alphabet-tracing-a-z.pdf": tracing_pages(),
    }
    for name, pages in sheets.items():
        write_pdf(os.path.join(OUT, name), pages, name.replace("-", " ").replace(".pdf", "").title())
        print("wrote", name, len(pages), "pages")


if __name__ == "__main__":
    main()
