#!/usr/bin/env python3
import os, re, json, html

ROOT = os.path.dirname(os.path.abspath(__file__))

BLOCK_START_RE = re.compile(
    r'^(?:<(?:div|section|article|table|details|iframe|figure|aside|ul|ol|hr|p|h[1-6]|blockquote)\b|#{1,6}\s|[-*+]\s|\d+\.\s|>|(?:-{3,}|\*{3,}|_{3,})$)',
    flags=re.I
)

def read_text(rel):
    with open(os.path.join(ROOT, rel), "r", encoding="utf-8", errors="replace") as f:
        return f.read()

def write_text(rel, text):
    with open(os.path.join(ROOT, rel), "w", encoding="utf-8") as f:
        f.write(text)

def norm_rel(path):
    if not path:
        return ""
    p = path.strip()
    if p.startswith(("http://", "https://", "mailto:", "#")):
        return p
    return p.lstrip("/")

def md_inline(text):
    placeholders = []
    def keep_html(m):
        placeholders.append(m.group(0))
        return f"\x00HTML{len(placeholders)-1}\x00"
    text = re.sub(r'<[a-zA-Z/][^>]*>', keep_html, text)
    text = re.sub(
        r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)',
        lambda m: f'<img src="{html.escape(norm_rel(m.group(2)), quote=True)}" alt="{html.escape(m.group(1), quote=True)}">',
        text
    )
    def repl_link(m):
        lbl, url = m.group(1), norm_rel(m.group(2))
        ext = ' target="_blank" rel="noopener"' if url.startswith(("http://", "https://")) and "neajc.org" not in url else ''
        return f'<a href="{html.escape(url, quote=True)}"{ext}>{lbl}</a>'
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', repl_link, text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'__(.+?)__', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<em>\1</em>', text)
    text = re.sub(r'`([^`]+)`', lambda m: f'<code>{html.escape(m.group(1))}</code>', text)
    for idx, val in enumerate(placeholders):
        text = text.replace(f"\x00HTML{idx}\x00", val)
    return text

def md_to_html(md_text):
    lines = (md_text or "").replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)
    while i < n:
        start_i = i
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if re.match(r'^<(?:div|section|article|table|details|iframe|figure|aside|ul|ol|hr|p|h[1-6]|blockquote)\b', stripped, flags=re.I):
            block = [line]
            tag_m = re.match(r'^<([a-zA-Z0-9]+)\b', stripped)
            tag = tag_m.group(1).lower() if tag_m else ""
            if tag and not stripped.endswith("/>") and f"</{tag}>" not in stripped.lower() and tag != "hr":
                depth = len(re.findall(rf'<{tag}\b', stripped, flags=re.I)) - len(re.findall(rf'</{tag}>', stripped, flags=re.I))
                i += 1
                while i < n and depth > 0:
                    block.append(lines[i])
                    depth += len(re.findall(rf'<{tag}\b', lines[i], flags=re.I)) - len(re.findall(rf'</{tag}>', lines[i], flags=re.I))
                    i += 1
            else:
                i += 1
            out.append("\n".join(block))
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', stripped):
            out.append("<hr>")
            i += 1
            continue
        hm = re.match(r'^(#{1,6})\s+(.*)$', stripped)
        if hm:
            lvl = len(hm.group(1))
            out.append(f"<h{lvl}>{md_inline(hm.group(2).strip())}</h{lvl}>")
            i += 1
            continue
        if "|" in stripped and i + 1 < n and re.match(r'^[\s|:-]+$', lines[i + 1].strip()) and "-" in lines[i + 1]:
            def split_row(r):
                r = r.strip()
                if r.startswith("|"): r = r[1:]
                if r.endswith("|"): r = r[:-1]
                return [c.strip() for c in r.split("|")]
            headers = split_row(stripped)
            i += 2
            rows = []
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                rows.append(split_row(lines[i]))
                i += 1
            tbl = ["<table>", "<thead><tr>" + "".join(f"<th>{md_inline(h)}</th>" for h in headers) + "</tr></thead>", "<tbody>"]
            for r in rows:
                tbl.append("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>")
            tbl.append("</tbody></table>")
            out.append("\n".join(tbl))
            continue
        if stripped.startswith(">"):
            bq = []
            while i < n and lines[i].strip().startswith(">"):
                bq.append(re.sub(r'^>\s?', '', lines[i].strip()))
                i += 1
            out.append("<blockquote><p>" + "<br>".join(md_inline(x) for x in bq) + "</p></blockquote>")
            continue
        if re.match(r'^[-*+]\s+', stripped):
            items = []
            while i < n and re.match(r'^[-*+]\s+', lines[i].strip()):
                items.append(re.sub(r'^[-*+]\s+', '', lines[i].strip()))
                i += 1
            out.append("<ul>\n" + "\n".join(f"  <li>{md_inline(it)}</li>" for it in items) + "\n</ul>")
            continue
        if re.match(r'^\d+\.\s+', stripped):
            items = []
            while i < n and re.match(r'^\d+\.\s+', lines[i].strip()):
                items.append(re.sub(r'^\d+\.\s+', '', lines[i].strip()))
                i += 1
            out.append("<ol>\n" + "\n".join(f"  <li>{md_inline(it)}</li>" for it in items) + "\n</ol>")
            continue

        # Always advance at least one line so lines starting with '<' cannot loop
        para = [stripped]
        i += 1
        while i < n and lines[i].strip() and not BLOCK_START_RE.match(lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + md_inline(" ".join(para)) + "</p>")

        if i <= start_i:
            i = start_i + 1
    return "\n\n".join(out)

def parse_frontmatter(raw):
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n?(.*)$', raw, flags=re.S)
    if not m:
        return {}, raw
    meta = {}
    for line in m.group(1).splitlines():
        kv = re.match(r'^([A-Za-z0-9_-]+):\s*(.*)$', line)
        if kv:
            k, v = kv.group(1).strip(), kv.group(2).strip()
            if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
                v = v[1:-1].replace('\\"', '"').replace("\\'", "'")
            meta[k] = v
    return meta, m.group(2)

built = 0
pages_dir = os.path.join(ROOT, "content", "pages")
if os.path.isdir(pages_dir):
    for fn in sorted(os.listdir(pages_dir)):
        if not fn.endswith(".md"):
            continue
        slug = fn[:-3]
        tpl_rel = f"templates/{slug}.html"
        if not os.path.exists(os.path.join(ROOT, tpl_rel)):
            continue
        meta, body = parse_frontmatter(read_text(f"content/pages/{fn}"))
        tpl = read_text(tpl_rel)
        if meta.get("title"):
            tpl = re.sub(r'<title>.*?</title>', f'<title>{html.escape(meta["title"])}</title>', tpl, count=1, flags=re.S | re.I)
        if meta.get("description"):
            tpl = re.sub(
                r'(<meta\s+name=["\']description["\']\s+content=)["\'][^"\']*["\']',
                lambda m: m.group(1) + f'"{html.escape(meta["description"], quote=True)}"',
                tpl, count=1, flags=re.I
            )
        write_text(f"{slug}.html", tpl.replace("<!-- CMS:MAIN_BODY -->", md_to_html(body)))
        built += 1

if os.path.exists(os.path.join(ROOT, "templates/downloads.html")) and os.path.exists(os.path.join(ROOT, "content/downloads.json")):
    tpl = read_text("templates/downloads.html")
    data = json.loads(read_text("content/downloads.json"))
    rows_html = []
    for item in data.get("items", []):
        title = html.escape(item.get("title", "Document"))
        cat = html.escape(item.get("category", "General"))
        href = html.escape(norm_rel(item.get("file", "")), quote=True)
        fmt = html.escape(item.get("format", "PDF") or "PDF")
        link_cell = f'<a href="{href}" target="_blank" rel="noopener">{title}</a>' if href else title
        dl_cell = f'<a href="{href}" target="_blank" rel="noopener">{fmt}</a>' if href else fmt
        rows_html.append(f"        <tr><td>{link_cell}</td><td>{cat}</td><td>{dl_cell}</td></tr>")
    tpl = re.sub(r'<!-- CMS:DOWNLOAD_ROWS(?::\d+)? -->', "\n".join(rows_html), tpl)
    tpl = re.sub(r'\(\d+\s+Files\)', f'({len(rows_html)} Files)', tpl)
    write_text("downloads.html", tpl)
    built += 1

if os.path.exists(os.path.join(ROOT, "templates/committee.html")) and os.path.exists(os.path.join(ROOT, "content/committee.json")):
    tpl = read_text("templates/committee.html")
    data = json.loads(read_text("content/committee.json"))
    pr_items = [
        f"            <li><strong>{html.escape(p.get('title', ''))}:</strong> {html.escape(p.get('description', ''))}</li>" if p.get("title")
        else f"            <li>{html.escape(p.get('description', ''))}</li>"
        for p in data.get("priorities", [])
    ]
    if pr_items:
        tpl = re.sub(
            r'(<ul class="excom-priorities-list">)(.*?)(</ul>)',
            lambda m: m.group(1) + "\n" + "\n".join(pr_items) + "\n          " + m.group(3),
            tpl, count=1, flags=re.S
        )
    for mem in data.get("members", []):
        mid = mem.get("id", "")
        if not mid:
            continue
        def upd_tile(m):
            blk = m.group(0)
            if mem.get("name"):
                blk = re.sub(r'(<h3[^>]*>).*?(</h3>)', lambda hm: hm.group(1) + html.escape(mem["name"]) + hm.group(2), blk, count=1, flags=re.S)
            if mem.get("photo"):
                blk = re.sub(r'(<img[^>]*src=)["\'][^"\']*["\']', lambda im: im.group(1) + f'"{html.escape(norm_rel(mem["photo"]), quote=True)}"', blk, count=1, flags=re.I)
            if mem.get("linkedin"):
                blk = re.sub(r'(href=)["\']https?://[^"\']*linkedin\.com[^"\']*["\']', lambda lm: lm.group(1) + f'"{html.escape(mem["linkedin"], quote=True)}"', blk, count=1, flags=re.I)
            if mem.get("summary"):
                blk = re.sub(r'(<p class="member-summary">).*?(</p>)', lambda sm: sm.group(1) + html.escape(mem["summary"]) + sm.group(2), blk, count=1, flags=re.S)
            return blk
        tpl = re.sub(rf'<article class="member-tile"[^>]*data-member-id="{re.escape(mid)}"[^>]*>.*?</article>', upd_tile, tpl, count=1, flags=re.S)
        if mem.get("bio"):
            bio_html = md_to_html(mem["bio"])
            tpl = re.sub(
                rf'(<div id="data-{re.escape(mid)}"[^>]*>.*?<div class="src-bio">).*?(</div>\s*</div>)',
                lambda bm: bm.group(1) + bio_html + bm.group(2),
                tpl, count=1, flags=re.S
            )
    write_text("committee.html", tpl)
    built += 1

if os.path.exists(os.path.join(ROOT, "templates/membership.html")) and os.path.exists(os.path.join(ROOT, "content/membership.json")):
    tpl = read_text("templates/membership.html")
    d = json.loads(read_text("content/membership.json"))
    if d.get("page_lead"):
        tpl = re.sub(r'(<p class="join-page-lead">).*?(</p>)', lambda m: m.group(1) + html.escape(d["page_lead"]) + m.group(2), tpl, count=1, flags=re.S)
    if d.get("why_join_intro"):
        tpl = re.sub(r'(<p class="why-join-intro">).*?(</p>)', lambda m: m.group(1) + html.escape(d["why_join_intro"]) + m.group(2), tpl, count=1, flags=re.S)
    if d.get("benefits"):
        lis = [f'          <li>\n            <strong>{html.escape(b.get("title", ""))}</strong>\n            <span>{html.escape(b.get("description", ""))}</span>\n          </li>' for b in d["benefits"]]
        tpl = re.sub(r'(<ul class="why-join-points">).*?(</ul>)', lambda m: m.group(1) + "\n" + "\n".join(lis) + "\n        " + m.group(2), tpl, count=1, flags=re.S)
    if d.get("dues_heading") and d.get("dues_summary"):
        fee_html = f'<div class="fee-title">{html.escape(d["dues_heading"])}</div>\n          <div>{html.escape(d["dues_summary"])}</div>\n          <div style="color:var(--muted);margin-top:3px;">{html.escape(d.get("dues_note", ""))}</div>'
        tpl = re.sub(r'(<div class="join-fee-box">).*?(</div>\s*</aside>)', lambda m: m.group(1) + "\n          " + fee_html + "\n        " + m.group(2), tpl, count=1, flags=re.S)
    if d.get("google_form_url"):
        tpl = re.sub(r'(<iframe[^>]*src=)["\'][^"\']*["\']', lambda m: m.group(1) + f'"{html.escape(d["google_form_url"], quote=True)}"', tpl, count=1, flags=re.I)
    if d.get("facebook_heading"):
        tpl = re.sub(
            r'(<div class="join-fb-cta-copy">\s*<h2>).*?(</h2>\s*<p>).*?(</p>)',
            lambda m: m.group(1) + html.escape(d["facebook_heading"]) + m.group(2) + html.escape(d.get("facebook_text", "")) + m.group(3),
            tpl, count=1, flags=re.S
        )
    if d.get("facebook_url"):
        tpl = re.sub(r'(<a class="join-fb-btn"[^>]*href=)["\'][^"\']*["\']', lambda m: m.group(1) + f'"{html.escape(d["facebook_url"], quote=True)}"', tpl, count=1, flags=re.I)
    write_text("membership.html", tpl)
    built += 1

if os.path.exists(os.path.join(ROOT, "templates/index.html")) and os.path.exists(os.path.join(ROOT, "content/home.json")):
    tpl = read_text("templates/index.html")
    h = json.loads(read_text("content/home.json"))
    if h.get("hero_image"):
        tpl = re.sub(r'(<img[^>]*src=)["\'][^"\']*NEAJ_Handover[^"\']*["\']', lambda m: m.group(1) + f'"{html.escape(norm_rel(h["hero_image"]), quote=True)}"', tpl, count=1, flags=re.I)
    if h.get("hero_title") and h.get("hero_link"):
        tpl = re.sub(
            r'(<a[^>]*href=)["\']7th-executive-committee-election\.html["\']([^>]*>).*?(</a>)',
            lambda m: m.group(1) + f'"{html.escape(norm_rel(h["hero_link"]), quote=True)}"' + m.group(2) + html.escape(h["hero_title"]) + m.group(3),
            tpl, count=1, flags=re.S | re.I
        )
    if h.get("about_body"):
        def repl_about(m):
            attrs = m.group(1) or ""
            body_html = md_to_html(h["about_body"])
            if attrs:
                body_html = re.sub(r'<p>', f'<p{attrs}>', body_html)
            return body_html
        tpl = re.sub(r'<!-- CMS:ABOUT_BODY(?:\|([^>]*))? -->', repl_about, tpl, count=1)
    ann_file = os.path.join(ROOT, "content/announcements.json")
    if os.path.exists(ann_file):
        anns = json.loads(read_text("content/announcements.json")).get("items", [])
        if anns:
            cards = []
            for a in anns:
                dt = html.escape(a.get("date", ""))
                yr = dt[:4] if len(dt) >= 4 and dt[:4].isdigit() else "2026"
                ttl = html.escape(a.get("title", ""))
                sm = html.escape(a.get("summary", ""))
                lnk = norm_rel(a.get("link", ""))
                ttl_html = f'<a href="{html.escape(lnk, quote=True)}">{ttl}</a>' if lnk else ttl
                cards.append(
                    f'<div class="cms-announcement-row" data-year="{yr}" style="padding:12px 14px;border:1px solid #d5dde6;border-left:3px solid #163a63;border-radius:6px;margin-bottom:10px;background:#fff;">'
                    f'<div style="font-size:12px;color:#526071;font-family:monospace;">{dt}</div>'
                    f'<div style="font-weight:700;margin:2px 0 4px;">{ttl_html}</div>'
                    + (f'<div style="font-size:14px;color:#2c3a47;">{sm}</div>' if sm else '')
                    + '</div>'
                )
            tpl = re.sub(r'(<h2[^>]*>\s*Events\s*&amp;\s*Announcements\s*</h2>)', lambda m: m.group(1) + "\n" + "\n".join(cards) + "\n", tpl, count=1, flags=re.I)
    write_text("index.html", tpl)
    built += 1

print(f"build.py: Successfully built {built} page(s).")
