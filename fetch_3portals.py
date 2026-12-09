import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests

BASE_DIR = Path(__file__).resolve().parent
OUT_M3U = BASE_DIR / "citynet_portal.m3u"

PLAYLIST_TITLE = "ORXAN USTA 0508932436"

SOURCES = [
    # Əvvəlki portallar
    "https://yoda.az",
    "https://kinon.az/",
    "https://kontakttv.az/az",
    "https://www.citynet.az",
    # Rəsmi və canlı Azərbaycan TV səhifələri
    "https://aztv.az/live-tv",
    "https://idmantv.az",
    "https://itv.az",
    "https://www.arb.az",
    "https://www.arb24.az",
    "https://baku.tv/canli",
    "https://realtv.az",
    "https://apa.tv",
    "https://spacetv.az",
    "https://xezertv.az",
    "https://www.atv.az",
    "https://medeniyyettv.az",
    # Ümumi canlı TV kataloqları və açıq mənbələr
    "https://operativmm.az/az/canli-tv",
    "https://canlitv.com/azerbaycan-kanallari",
    "https://www.canlitv.vin/kanallar/azerbaycan",
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/az.m3u",
    "https://raw.githubusercontent.com/ShareASmile/FREE-IPTV/master/lists/azerbaijan.md",
    "https://raw.githubusercontent.com/Hero355/iptv/master/Azerbaijan",
]

AZ_ORDER = [
    "Space TV",
    "Dünya TV",
    "İctimai TV",
    "ATV Azərbaycan",
    "Az TV",
    "Xəzər TV",
    "ARB TV",
    "Kanal S",
    "Kanal 17",
    "ARB 24",
    "Baku TV",
    "Real TV",
    "APA TV",
    "Şirvan TV",
    "FTV",
    "Ayaz TV",
    "Azstar TV HD",
    "EL TV",
    "KNTV",
    "Show Plus",
    "Kanal 65 Music",
    "Könül TV",
    "Son Ümid TV",
    "Max TV",
    "Mahnı TV",
    "Music Azerbaijan",
    "Now Music AZ",
    "Mədəniyyət TV",
    "Sirius TV HD",
]

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

M3U8_RE = re.compile(r"""https?://[^\s"'<>\\]+\.m3u8(?:[^\s"'<>\\]*)?""", re.I)
REL_M3U8_RE = re.compile(r"""["'](/[^"'\s<>\\]+\.m3u8(?:[^"'\s<>\\]*)?)["']""", re.I)
ASSET_RE = re.compile(r"""(?:src|href|data-src|file|url)\s*[:=]\s*["']([^"']+)["']""", re.I)
TITLE_RE = re.compile(r"""<title[^>]*>(.*?)</title>""", re.I | re.S)


def norm(s: str) -> str:
    s = (s or "").lower().replace("i̇", "i").replace("ı", "i")
    s = re.sub(r"[^a-z0-9əğüşöç\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()


def get_page_title(text: str, fallback: str) -> str:
    m = TITLE_RE.search(text)
    if not m:
        return fallback
    title = clean_html(m.group(1))
    title = re.split(r"\s*[-|–—]\s*", title)[0].strip()
    return title or fallback


def match_az_order(text: str) -> tuple[int, str] | None:
    nt = norm(text)
    for idx, ch_name in enumerate(AZ_ORDER):
        nc = norm(ch_name)
        if nc and nc in nt:
            return idx, ch_name
    return None


def guess_name(text: str, url: str, page_title: str, host: str) -> str:
    pos = text.find(url)
    snippet = clean_html(text[max(0, pos - 300): min(len(text), pos + 300)]) if pos != -1 else ""
    az_match = match_az_order(f"{snippet} {page_title} {url}")
    if az_match:
        return az_match[1]

    if snippet:
        m = re.search(
            r"([A-ZƏĞÜŞÖÇİ][A-Za-z0-9əğüşöçİĞÜŞÖÇ\s\.\-]{1,30}(?:\s+TV|\s+HD)?)",
            snippet,
        )
        if m:
            cand = m.group(1).strip(" -|–—:.,")
            if len(cand) >= 2 and not cand.lower().startswith("http"):
                return cand

    if page_title and page_title.lower() not in ("home", "ana səhifə", "index", "citynet"):
        return page_title

    parts = [p for p in urlparse(url).path.strip("/").split("/") if p]
    for part in reversed(parts):
        clean_p = re.sub(r"\.m3u8$", "", part, flags=re.I)
        if clean_p.lower() not in ("index", "mono", "playlist", "live", "stream"):
            return clean_p.replace("-", " ").replace("_", " ").strip().title()

    return f"Kanal ({host})"


def extract_m3u8_from_text(body: str, page_url: str, collected: dict[str, dict]) -> int:
    count = 0
    host = urlparse(page_url).netloc
    page_title = get_page_title(body, host)

    raw_urls = [m.replace("\\/", "/").strip() for m in M3U8_RE.findall(body)]
    raw_urls += [urljoin(page_url, m.replace("\\/", "/")).strip() for m in REL_M3U8_RE.findall(body)]

    for u in raw_urls:
        if not u.startswith(("http://", "https://")) or ".m3u8" not in u.lower():
            continue
        parsed = urlparse(u)
        if not parsed.netloc:
            continue
        count += 1
        if u not in collected:
            name = guess_name(body, u, page_title, host)
            az_info = match_az_order(f"{name} {page_title} {u}")
            if az_info:
                rank = az_info[0]
                final_name = az_info[1]
                group = "Azərbaycan"
            else:
                rank = 1000 + len(collected)
                final_name = name
                group = f"Portal - {host}"

            collected[u] = {
                "rank": rank,
                "name": final_name,
                "group": group,
                "referer": page_url,
                "url": u,
            }
    return count


def fetch_all_m3u8() -> list[dict]:
    collected: dict[str, dict] = {}
    visited: set[str] = set()

    for start_url in SOURCES:
        if start_url in visited:
            continue
        visited.add(start_url)
        host = urlparse(start_url).netloc
        print(f"Menbe yoxlanir: {start_url}")

        try:
            r = requests.get(
                start_url,
                headers={"User-Agent": UA, "Referer": start_url},
                timeout=12,
                allow_redirects=True,
            )
            print(f"  -> Status: {r.status_code}, uzunluq: {len(r.text)}")
            if r.status_code != 200 or not r.text:
                continue

            body = r.text
            c_main = extract_m3u8_from_text(body, r.url, collected)
            print(f"  -> Esas sehifede tapilan m3u8: {c_main}")

            candidate_urls: list[str] = []
            for attr_u in ASSET_RE.findall(body):
                full_u = urljoin(r.url, attr_u.replace("\\/", "/").strip())
                p = urlparse(full_u)
                if p.scheme in ("http", "https") and full_u not in visited:
                    low = full_u.lower()
                    if p.netloc == host or any(
                        k in low for k in ("tv", "live", "watch", "kanal", "kino", "film", "stream", "player", ".js", ".json")
                    ):
                        visited.add(full_u)
                        candidate_urls.append(full_u)

            for sub_u in candidate_urls[:120]:
                try:
                    sr = requests.get(
                        sub_u,
                        headers={"User-Agent": UA, "Referer": r.url},
                        timeout=7,
                        allow_redirects=True,
                    )
                    if sr.status_code == 200 and sr.text:
                        extract_m3u8_from_text(sr.text, sr.url, collected)
                except Exception:
                    pass

        except Exception as e:
            print(f"  -> Xeta ({start_url}): {e}")

    items = list(collected.values())
    items.sort(key=lambda x: (x["rank"], x["name"]))
    return items


def main() -> None:
    items = fetch_all_m3u8()
    lines = [f'#EXTM3U xtv-name="{PLAYLIST_TITLE}"']
    for it in items:
        lines.append(f'#EXTINF:-1 group-title="{it["group"]}",{it["name"]}')
        if it.get("referer"):
            lines.append(f'#EXTVLCOPT:http-referrer={it["referer"]}')
        lines.append(it["url"])

    OUT_M3U.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Cemi yazilan m3u8 sayi: {len(items)} | Fayl: {OUT_M3U.name}")


if __name__ == "__main__":
    main()
