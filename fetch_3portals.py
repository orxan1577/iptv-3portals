import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests

BASE_DIR = Path(__file__).resolve().parent
OUT_M3U = BASE_DIR / "citynet_portal.m3u"

PLAYLIST_TITLE = "ORXAN USTA 0508932436"

SOURCES = [
    "https://yoda.az",
    "https://kinon.az/",
    "https://kontakttv.az/az",
    "https://www.citynet.az",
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

URL_CHANNEL_MAP = [
    ("space", "Space TV"),
    ("dunyatv", "Dünya TV"),
    ("ictimai", "İctimai TV"),
    ("atv", "ATV Azərbaycan"),
    ("azertv", "Az TV"),
    ("/aztv", "Az TV"),
    ("/az/", "Az TV"),
    ("xazartv", "Xəzər TV"),
    ("xezer", "Xəzər TV"),
    ("arb24", "ARB 24"),
    ("arbgunesh", "ARB Güneş"),
    ("arbkepez", "ARB Kəpəz"),
    ("/arb", "ARB TV"),
    ("kanals", "Kanal S"),
    ("kanal12", "Kanal 12"),
    ("bakutv", "Baku TV"),
    ("realtv", "Real TV"),
    ("/real/", "Real TV"),
    ("apatv", "APA TV"),
    ("apastream", "APA TV"),
    ("ftv", "FTV"),
    ("ayaz", "Ayaz TV"),
    ("azstar", "Azstar TV HD"),
    ("eltv", "EL TV"),
    ("kntv", "KNTV"),
    ("showplus", "Show Plus"),
    ("myshow", "Show Plus"),
    ("konultv", "Könül TV"),
    ("sonumidtv", "Son Ümid TV"),
    ("medeniyyet", "Mədəniyyət TV"),
    ("idman", "İdman TV"),
    ("cbc", "CBC TV"),
    ("qafkaz", "Qafqaz TV"),
    ("mtvaz", "MTV Azərbaycan"),
    ("biznestv", "Biznes TV"),
    ("qebele", "Qəbələ TV"),
    ("vilayet", "Vilayət TV"),
]

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

M3U8_RE = re.compile(r"""https?://[^\s"'<>\\)\]]+\.m3u8(?:[^\s"'<>\\)\]]*)?""", re.I)
REL_M3U8_RE = re.compile(r"""["'](/[^"'\s<>\\)\]]+\.m3u8(?:[^"'\s<>\\)\]]*)?)["']""", re.I)
ASSET_RE = re.compile(r"""(?:src|href|data-src|file|url)\s*[:=]\s*["']([^"']+)["']""", re.I)
TITLE_RE = re.compile(r"""<title[^>]*>(.*?)</title>""", re.I | re.S)


def norm(s: str) -> str:
    s = (s or "").lower().replace("i̇", "i").replace("ı", "i")
    s = re.sub(r"[^a-z0-9əğüşöç\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()


def clean_url(u: str) -> str:
    u = (u or "").strip().rstrip(").,;\"'")
    if "rtmp:" in u.lower():
        return ""
    return u


def match_by_url(u: str) -> str | None:
    low = u.lower()
    for key, ch_name in URL_CHANNEL_MAP:
        if key in low:
            return ch_name
    return None


def match_az_order(text: str) -> tuple[int, str] | None:
    nt = norm(text)
    for idx, ch_name in enumerate(AZ_ORDER):
        nc = norm(ch_name)
        if nc and nc in nt:
            return idx, ch_name
    return None


def get_page_title(text: str, fallback: str) -> str:
    m = TITLE_RE.search(text)
    if not m:
        return fallback
    title = clean_html(m.group(1))
    title = re.split(r"\s*[-|–—]\s*", title)[0].strip()
    return title or fallback


def guess_name(text: str, url: str, page_title: str, host: str) -> tuple[str, bool]:
    by_url = match_by_url(url)
    if by_url:
        return by_url, True

    pos = text.find(url)
    snippet = clean_html(text[max(0, pos - 250): min(len(text), pos + 250)]) if pos != -1 else ""
    az_match = match_az_order(f"{snippet} {page_title}")
    if az_match:
        return az_match[1], True

    parts = [p for p in urlparse(url).path.strip("/").split("/") if p]
    for part in reversed(parts):
        clean_p = re.sub(r"\.m3u8$", "", part, flags=re.I)
        if clean_p.lower() not in ("index", "mono", "playlist", "live", "stream", "video", "main", "720p", "1080p"):
            return clean_p.replace("-", " ").replace("_", " ").strip().title(), False

    return f"Kanal ({host})", False


def extract_m3u8_from_text(body: str, page_url: str, collected: dict[str, dict]) -> int:
    count = 0
    host = urlparse(page_url).netloc
    page_title = get_page_title(body, host)

    raw_urls = [m.replace("\\/", "/").strip() for m in M3U8_RE.findall(body)]
    raw_urls += [urljoin(page_url, m.replace("\\/", "/")).strip() for m in REL_M3U8_RE.findall(body)]

    for raw_u in raw_urls:
        u = clean_url(raw_u)
        if not u.startswith(("http://", "https://")) or ".m3u8" not in u.lower():
            continue
        parsed = urlparse(u)
        if not parsed.netloc:
            continue
        count += 1
        if u not in collected:
            name, is_az = guess_name(body, u, page_title, host)
            az_info = match_az_order(name)
            if az_info:
                rank = az_info[0]
                group = "Azərbaycan"
            elif is_az:
                rank = len(AZ_ORDER) + len(collected)
                group = "Azərbaycan"
            else:
                rank = 1000 + len(collected)
                group = f"Portal - {host}"

            collected[u] = {
                "rank": rank,
                "name": name,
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
