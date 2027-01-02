"""숨결담 오티움 홈페이지 만들기: published.txt에 있는 원고(../글)를 docs/ 정적 사이트로 바꾼다.
실행: python build.py   (자체 점검: python build.py --test)
"""
import html, json, re, sys
from pathlib import Path
from urllib.parse import quote
from PIL import Image

ROOT = Path(__file__).resolve().parent
POSTS_DIR, IMG_DIR, OUT = ROOT.parent / "글", ROOT.parent / "이미지", ROOT / "docs"
SITE = "숨결담 오티움"
INTRO = "숨결을 담고, 향기를 담고, 소리를 담은 숨결담.<br>지친 몸과 마음을 아로마와 쉼으로 돌보는 이야기를 하루 한 편씩 나눠요."
NAVER_HOME = "https://blog.naver.com/mix10001"
BASE = "https://mix1000196-create.github.io/soomgyeoldam-otium/"
VERIFY = (ROOT / "naver-verification.txt").read_text(encoding="utf-8").strip() if (ROOT / "naver-verification.txt").exists() else ""


def inline(s):
    s = html.escape(s.replace("\\+", "+"))
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])_(.+?)_(?!\w)", r"<em>\1</em>", s)
    return s


def find_images(date, slug):
    """원고와 같은 날짜의 이미지 폴더 중, 주제어가 원고 이름에 들어 있는 폴더의 번호별 파일."""
    for d in sorted(IMG_DIR.glob(f"{date}_*")):
        if d.name.split("_", 1)[1].split("-")[0] in slug:
            files = {}
            # 번호별 파일, 미리보기 파일은 원본이 없을 때만
            for f in sorted(d.iterdir(), key=lambda f: ("미리보기" in f.name, f.name)):
                m = re.match(r"(\d\d)_", f.name)
                if m and f.suffix.lower() in (".png", ".jpg", ".jpeg") and m.group(1) != "00":
                    files.setdefault(int(m.group(1)), f)
                    files.setdefault(f.name, f)
            return files
    return {}


def parse(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    category = next((l.split(":", 1)[1].split(" (")[0].strip() for l in lines[:12] if "카테고리" in l), "")
    i = 1
    while i < len(lines) and (not lines[i].strip() or lines[i].lstrip("- ").startswith(("카테고리", "핵심", "작성일")) or lines[i].strip() == "---"):
        i += 1
    body, tags = [], []
    for l in lines[i:]:
        s = l.strip()
        if s.startswith("#") and not s.startswith("# ") and not s.startswith("##"):
            tags = [t for t in s.replace(" ", "").split("#") if t]
            break
        if s.startswith("태그:"):
            tags = [t for t in s[3:].replace(" ", "").split("#") if t]
            break
        if s.startswith("## "):
            break
        body.append(s)
    while body and body[-1] in ("", "---"):
        body.pop()
    return title, category, body, tags


def render(body, images, slug):
    out, used = [], []
    lines = [l for l in body if l]
    k = 0
    while k < len(lines):
        s = lines[k]
        m = re.match(r"\[(?:이미지|사진) (\d+)", s)
        if m:
            n = int(m.group(1))
            named = re.search(r"\d\d_[^\s/]+?\.(?:png|jpg|jpeg)", s)
            src = images.get(named.group(0)) if named else None
            src = src or images.get(n)
            if src:
                used.append((n, src))
                alt = re.split(r"[–/]", s.strip("[]").split("·", 1)[-1])[0].strip()
                out.append(f'<figure><img src="../images/{slug}/{n:02d}.jpg" alt="{html.escape(alt)}" loading="lazy"></figure>')
        elif s.startswith("["):
            pass  # [스티커] 같은 네이버 전용 자리 표시
        elif s in ("---", "* * *", "***"):
            out.append("<hr>")
        elif s.startswith("👉") and k + 1 < len(lines) and lines[k + 1].startswith("http"):
            out.append(f'<p class="link"><a href="{html.escape(lines[k+1])}" target="_blank" rel="noopener">{inline(s[1:].strip())}</a></p>')
            k += 1
        elif s.startswith("http"):
            out.append(f'<p class="link"><a href="{html.escape(s)}" target="_blank" rel="noopener">{html.escape(s)}</a></p>')
        elif re.fullmatch(r"\*\*[^*]+\*\*", s):
            out.append(f"<h2>{inline(s[2:-2])}</h2>")
        else:
            out.append(f"<p>{inline(s)}</p>")
        k += 1
    return "\n".join(out), used


def save_image(src, dst):
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGB")
    im.thumbnail((1400, 1400))
    im.save(dst, "JPEG", quality=82, optimize=True)


def page(title, body, desc, depth=0, canonical=None):
    up = "../" * depth
    canon = f'<link rel="canonical" href="{canonical}">' if canonical else ""
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{html.escape(desc)}">{canon}
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Gowun+Batang:wght@400;700&display=swap" rel="stylesheet">
{f'<meta name="naver-site-verification" content="{VERIFY}">' if VERIFY and not depth else ""}<link rel="stylesheet" href="{up}style.css"><link rel="icon" href="{up}favicon.svg">
</head><body>
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top"><div class="wrap"><a class="brand" href="{up}index.html">숨결담 <span>오티움</span></a>
<nav><a href="{up}index.html#posts">글 목록</a><a href="{NAVER_HOME}" target="_blank" rel="noopener">네이버 블로그</a></nav></div></header>
<main id="main">{body}</main>
<footer><div class="wrap"><p>© 숨결담 오티움 · 하루 한 편, 쉼과 향기의 기록</p><p>글 속 이미지는 대부분 AI로 만들었어요. 건강 정보는 참고용이며, 증상이 있으면 의료진과 상담해 주세요.</p></div></footer>
</body></html>"""


def load_cache():
    """원고를 지운 뒤에도 지난 글을 지키려고 build()가 남겨 둔 {원고 파일명: 글}."""
    f = ROOT / "posts.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def build():
    entries, cache = [], load_cache()
    for line in (ROOT / "published.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, _, url = (x.strip() for x in line.partition("|"))
            entries.append((name, url))
    posts = []
    for name, url in entries:
        path = POSTS_DIR / name
        date, slug = name[:10], name[11:-3]
        images = find_images(date, slug)
        old = cache.get(name)
        if old and (not path.exists() or (old["thumb"] and not images)):  # 원고나 이미지를 지운 글은 보관본 그대로
            posts.append({**old, "url": url}); continue
        if not path.exists():
            sys.exit(f"원고도 보관본도 없어 멈춤(글 목록에서 빠지는 것 방지): {name}")
        title, category, body, tags = parse(path)
        content, used = render(body, images, slug)
        for n, src in used:
            save_image(src, OUT / "images" / slug / f"{n:02d}.jpg")
        thumb = f"images/{slug}/{used[0][0]:02d}.jpg" if used else ""
        text = re.sub(r"<[^>]+>", "", content)
        posts.append(dict(date=date, slug=slug, title=title, category=category, tags=tags, url=url,
                          content=content, thumb=thumb, desc=re.sub(r"\s+", " ", text)[:120]))
    cache.update({f'{p["date"]}_{p["slug"]}.md': p for p in posts})
    (ROOT / "posts.json").write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    posts.sort(key=lambda p: p["date"], reverse=True)
    (OUT / "posts").mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(posts):
        newer, older = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        nav = '<nav class="pager">' + (f'<a href="{older["slug"]}.html"><small>이전 글</small>{html.escape(older["title"].split("｜")[0])}</a>' if older else "<span></span>") \
            + (f'<a class="next" href="{newer["slug"]}.html"><small>다음 글</small>{html.escape(newer["title"].split("｜")[0])}</a>' if newer else "<span></span>") + "</nav>"
        tags = "".join(f"<li>#{html.escape(t)}</li>" for t in p["tags"])
        body = f"""<article class="post wrap narrow">
<p class="meta">{html.escape(p["category"])} · <time datetime="{p["date"]}">{p["date"].replace("-", ". ")}</time></p>
<h1>{html.escape(p["title"])}</h1>
<div class="content">{p["content"]}</div>
<ul class="tags">{tags}</ul>
<p class="origin"><a class="btn" href="{html.escape(p["url"])}" target="_blank" rel="noopener">네이버 블로그에서 읽고 댓글 남기기</a></p>
{nav}</article>"""
        (OUT / "posts" / f"{p['slug']}.html").write_text(page(f"{p['title']} | {SITE}", body, p["desc"], 1, BASE + "posts/" + quote(p["slug"]) + ".html"), encoding="utf-8")

    def card(p, cls="card"):
        img = f'<div class="ph"><img src="{p["thumb"]}" alt="" loading="lazy"></div>' if p["thumb"] else '<div class="ph empty"></div>'
        return f'<a class="{cls}" href="posts/{p["slug"]}.html">{img}<div class="tx"><p class="meta">{html.escape(p["category"])} · {p["date"].replace("-", ". ")}</p><h3>{html.escape(p["title"])}</h3><p class="ex">{html.escape(p["desc"])}…</p></div></a>'

    latest = card(posts[0], "card feature") if posts else ""
    grid = "".join(card(p) for p in posts[1:])
    body = f"""<section class="hero wrap"><p class="eyebrow">아로마 · 절기 · 책 · 몸 이야기</p>
<h1>오늘도 지친 하루,<br>한 방울의 쉼을</h1><p class="lead">{INTRO}</p></section>
<section class="wrap" id="posts"><h2 class="sec">오늘의 글</h2>{latest}
<h2 class="sec">지난 글</h2><div class="grid">{grid}</div></section>"""
    (OUT / "index.html").write_text(page(f"{SITE} | 아로마와 쉼의 기록", body, "숨결담 오티움: 아로마·절기·책·몸 이야기를 하루 한 편씩 나누는 블로그"), encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    urls = [(BASE, posts[0]["date"] if posts else "")] + [(BASE + "posts/" + quote(p["slug"]) + ".html", p["date"]) for p in posts]
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    print(f"완료: 글 {len(posts)}편 → {OUT}")
    return posts


def test():
    """임시 폴더에서 글 하나를 만들고, 원고·이미지를 지운 뒤에도 결과가 같은지 본다."""
    import shutil, tempfile
    global ROOT, POSTS_DIR, IMG_DIR, OUT
    keep = ROOT, POSTS_DIR, IMG_DIR, OUT
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        ROOT, POSTS_DIR, IMG_DIR, OUT = d, d / "글", d / "이미지", d / "docs"
        POSTS_DIR.mkdir(); (IMG_DIR / "2026-01-02_시험").mkdir(parents=True)
        Image.new("RGB", (30, 20)).save(IMG_DIR / "2026-01-02_시험" / "01_대표.png")
        name = "2026-01-02_시험-글.md"
        (POSTS_DIR / name).write_text("# 시험 글｜부제\n\n카테고리: 일상\n\n---\n\n[이미지 1 · 01_대표.png / AI 활용 표시]\n\n**소제목**\n\n본문\n\n"
            "👉 지난 글\n\nhttps://blog.naver.com/x/1\n\n[스티커]\n\n#가#나\n\n---\n\n## 올리기 전 체크\n", encoding="utf-8")
        (ROOT / "published.txt").write_text(f"{name} | https://blog.naver.com/x/2\n", encoding="utf-8")
        build()
        files = lambda: {f: f.read_bytes() for f in OUT.rglob("*") if f.is_file()}
        first, h = files(), (OUT / "posts" / "시험-글.html").read_text(encoding="utf-8")
        assert "<h2>소제목</h2>" in h and "images/시험-글/01.jpg" in h and 'href="https://blog.naver.com/x/1"' in h and "<li>#나</li>" in h
        assert "[스티커]" not in h and "올리기 전" not in h
        shutil.rmtree(IMG_DIR); build(); assert files() == first
        shutil.rmtree(POSTS_DIR); build(); assert files() == first
        (ROOT / "posts.json").unlink()
        try:
            build()
        except SystemExit:
            assert files() == first
        else:
            raise AssertionError("보관본이 없으면 멈춰야 한다")
    ROOT, POSTS_DIR, IMG_DIR, OUT = keep
    print("test ok")


if __name__ == "__main__":
    test() if "--test" in sys.argv else build()
