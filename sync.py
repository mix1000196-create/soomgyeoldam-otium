"""네이버 블로그에 새로 발행된 글을 홈페이지에 자동 반영한다.
RSS에서 새 글을 찾아 원고(../글)와 제목으로 맞추고 → published.txt에 추가 → build.py → git push.
실행: python sync.py   (예약 작업: pythonw sync.py --log, 자체 점검: python sync.py --test)
"""
import re, subprocess, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
import build

RSS = "https://rss.blog.naver.com/mix10001.xml"
PUB = build.ROOT / "published.txt"
SKIP = ("_업로드용", "_게시본", "_수정전", "_미리보기")


def key(title):
    """'｜' 앞 제목에서 글자·숫자만 남겨 비교한다 (띄어쓰기·기호 차이 무시)."""
    return re.sub(r"[^\w]", "", title.split("｜")[0].split("|")[0])


def manuscripts():
    out = {}
    for p in sorted(build.POSTS_DIR.glob("20??-??-??_*.md")):
        if not any(s in p.stem for s in SKIP):
            title = p.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
            out.setdefault(key(title), p.name)
    return out


def new_entries(rss_xml, published_text, scripts):
    done = published_text
    found = []
    for item in ET.fromstring(rss_xml).iter("item"):
        url = item.findtext("guid").strip().split("?")[0]
        name = scripts.get(key(item.findtext("title")))
        if name and url not in done and name not in done:
            found.append(f"{name} | {url}")  # 원고 없는 글(예전 글 등)은 조용히 건너뜀
    return sorted(found)  # 파일명이 날짜로 시작하니 날짜순


def git(*args):
    subprocess.run(["git", *args], cwd=build.ROOT, check=True)


def main():
    rss = urllib.request.urlopen(RSS, timeout=30).read()
    text = PUB.read_text(encoding="utf-8")
    lines = new_entries(rss, text, manuscripts())
    if not lines:
        print("새 글 없음"); return
    PUB.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    build.build()
    git("add", "-A", "published.txt", "docs")
    titles = ", ".join(l.split(" | ")[0][11:-3] for l in lines)
    git("commit", "-m", f"글 추가: {titles}")
    git("push")
    print("게시 완료:", titles)


def test():
    rss = """<rss><channel>
<item><title><![CDATA[라벤더 오일 효능｜숙면]]></title><guid>https://blog.naver.com/mix10001/2</guid></item>
<item><title>견갑거근 위치와 역할</title><guid>https://blog.naver.com/mix10001/1</guid></item>
<item><title>원고 없는 글</title><guid>https://blog.naver.com/mix10001/3</guid></item>
</channel></rss>"""
    scripts = {key("라벤더 오일 효능｜다른 부제"): "2026-12-20_라벤더-오일-효능.md",
               key("견갑거근 위치와 역할"): "2026-12-19_견갑거근-위치와-역할.md"}
    got = new_entries(rss, "2026-12-19_견갑거근-위치와-역할.md | https://blog.naver.com/mix10001/1", scripts)
    assert got == ["2026-12-20_라벤더-오일-효능.md | https://blog.naver.com/mix10001/2"], got
    assert "_업로드용" not in str(manuscripts().values())
    print("test ok")


if __name__ == "__main__":
    if "--log" in sys.argv:  # 예약 작업용: 창 없이(pythonw) 실행하고 출력은 sync.log에 남김
        import datetime
        sys.stdout = sys.stderr = open(build.ROOT / "sync.log", "a", encoding="utf-8", buffering=1)
        print(f"[{datetime.datetime.now():%Y-%m-%d %H:%M}]")
    test() if "--test" in sys.argv else main()
