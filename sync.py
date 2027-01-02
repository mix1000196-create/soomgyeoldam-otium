"""네이버 블로그에 새로 발행된 글을 홈페이지에 자동 반영한다.
RSS에서 새 글을 찾아 원고(../글)와 제목으로 맞추고 → published.txt에 추가 → build.py → git push.
실행: python sync.py   (예약 작업: pythonw sync.py --log, 자체 점검: python sync.py --test)
임시저장 글 먼저 올리기: python sync.py --draft 2026-12-23_주제.md  (주소는 블로그 홈으로 두었다가, 발행되면 sync.py가 실제 주소로 바꿈)
"""
import re, subprocess, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
import build

RSS = "https://rss.blog.naver.com/mix10001.xml"
PUB = build.ROOT / "published.txt"
SKIP = ("_업로드용", "_게시본", "_수정전", "_미리보기")
DRAFT_URL = build.NAVER_HOME  # 네이버 발행 전(임시저장)에 먼저 올린 글의 자리 주소


def key(title):
    """'｜' 앞 제목에서 글자·숫자만 남겨 비교한다 (띄어쓰기·기호 차이 무시)."""
    return re.sub(r"[^\w]", "", title.split("｜")[0].split("|")[0])


def manuscripts():
    out = {}
    for p in sorted(build.POSTS_DIR.glob("20??-??-??_*.md")):
        if not any(s in p.stem for s in SKIP):
            title = p.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
            out.setdefault(key(title), p.name)
    for name, p in build.load_cache().items():  # 원고를 지운 글도 네이버 주소를 반영할 수 있게
        out.setdefault(key(p["title"]), name)
    return out


def new_entries(rss_xml, published_text, scripts):
    """새로 올릴 줄 목록과, 임시저장본으로 먼저 올린 글의 실제 주소 {원고 파일명: 주소}."""
    done = published_text
    drafts = {l.split(" | ")[0] for l in done.splitlines() if l.strip().endswith(" | " + DRAFT_URL)}
    found, fix = [], {}
    for item in ET.fromstring(rss_xml).iter("item"):
        url = item.findtext("guid").strip().split("?")[0]
        name = scripts.get(key(item.findtext("title")))
        if not name or url in done:
            continue  # 원고 없는 글(예전 글 등)은 조용히 건너뜀
        if name in drafts:
            fix[name] = url
        elif name not in done:
            found.append(f"{name} | {url}")
    return sorted(found), fix  # 파일명이 날짜로 시작하니 날짜순


def git(*args):
    subprocess.run(["git", *args], cwd=build.ROOT, check=True)


def publish(text, msg):
    PUB.write_text(text, encoding="utf-8")
    build.build()
    git("add", "-A", "published.txt", "posts.json", "docs")
    git("commit", "-m", msg)
    git("push")


def main():
    rss = urllib.request.urlopen(RSS, timeout=30).read()
    text = PUB.read_text(encoding="utf-8")
    lines, fix = new_entries(rss, text, manuscripts())
    if not lines and not fix:
        print("새 글 없음"); return
    for name, url in fix.items():
        text = text.replace(f"{name} | {DRAFT_URL}", f"{name} | {url}")
    text = text.rstrip("\n") + "\n" + "".join(l + "\n" for l in lines)
    titles = ", ".join([l.split(" | ")[0][11:-3] for l in lines] + [f"{n[11:-3]}(네이버 주소 반영)" for n in fix])
    publish(text, f"글 추가: {titles}")
    print("게시 완료:", titles)


def draft(name):
    """네이버에 임시저장한 글을 발행 전에 홈페이지에 먼저 올린다. 이미 있으면 다시 올리지 않는다."""
    if not (build.POSTS_DIR / name).exists():
        sys.exit(f"원고 없음: {name}")
    text = PUB.read_text(encoding="utf-8")
    if any(l.split(" | ")[0].strip() == name for l in text.splitlines()):
        print("이미 홈페이지에 있음:", name); return
    publish(text.rstrip("\n") + f"\n{name} | {DRAFT_URL}\n", f"글 추가(임시저장본): {name[11:-3]}")
    print("게시 완료:", name[11:-3])


def test():
    rss = """<rss><channel>
<item><title><![CDATA[라벤더 오일 효능｜숙면]]></title><guid>https://blog.naver.com/mix10001/2</guid></item>
<item><title>견갑거근 위치와 역할</title><guid>https://blog.naver.com/mix10001/1</guid></item>
<item><title>원고 없는 글</title><guid>https://blog.naver.com/mix10001/3</guid></item>
</channel></rss>"""
    scripts = {key("라벤더 오일 효능｜다른 부제"): "2026-12-20_라벤더-오일-효능.md",
               key("견갑거근 위치와 역할"): "2026-12-19_견갑거근-위치와-역할.md"}
    got = new_entries(rss, "2026-12-19_견갑거근-위치와-역할.md | https://blog.naver.com/mix10001/1", scripts)
    assert got == (["2026-12-20_라벤더-오일-효능.md | https://blog.naver.com/mix10001/2"], {}), got
    got = new_entries(rss, f"2026-12-20_라벤더-오일-효능.md | {DRAFT_URL}\n2026-12-19_견갑거근-위치와-역할.md | https://blog.naver.com/mix10001/1", scripts)
    assert got == ([], {"2026-12-20_라벤더-오일-효능.md": "https://blog.naver.com/mix10001/2"}), got
    assert "_업로드용" not in str(manuscripts().values())
    print("test ok")


if __name__ == "__main__":
    if "--log" in sys.argv:  # 예약 작업용: 창 없이(pythonw) 실행하고 출력은 sync.log에 남김
        import datetime
        sys.stdout = sys.stderr = open(build.ROOT / "sync.log", "a", encoding="utf-8", buffering=1)
        print(f"[{datetime.datetime.now():%Y-%m-%d %H:%M}]")
    if "--test" in sys.argv:
        test()
    elif "--draft" in sys.argv:
        draft(sys.argv[sys.argv.index("--draft") + 1])
    else:
        main()
