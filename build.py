"""يسحب خلاصات RSS من sources.json ويبني site/index.html. بدون مكتبات خارجية."""
import shutil
import html, json, re, sys, urllib.request
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from countries import ARAB, WORLD, NAMES_EN, find, find_en

HERE = Path(__file__).parent
MAX_AGE, KEEP, PER_SOURCE, PER_SECTION = timedelta(hours=48), timedelta(days=31), 40, 12
YEAR = timedelta(days=366)  # الملخصات المكتوبة تبقى سنة
SECTIONS = {
    "رياضة": "رياضة رياضي كرة مباراة الدوري دوري منتخب المنتخب هداف مدرب كأس المونديال أولمبياد فيفا",
    "اقتصاد": "اقتصاد اقتصادي اقتصادية نفط النفط بورصة أسهم أسعار تضخم بنك دولار استثمار ميزانية الذهب",
    "علوم وتقنية": "تقنية تكنولوجيا علوم فضاء ناسا الذكاء هاتف آبل غوغل تطبيق علماء مناخ روبوت",
    "صحة": "صحة الصحة صحي فيروس لقاح مرض دواء علاج أطباء سرطان السكري",
}
OTHER = "سياسة وعالم"
SECTIONS_EN = {
    "رياضة": ("Sport", "football|soccer|cup|league|match|striker|coach|olympics?|fifa|tennis|cricket|sports?"),
    "اقتصاد": ("Business", "economy|economic|oil|stocks?|markets?|inflation|bank|dollar|investment|budget|gold prices?|interest rates?"),
    "علوم وتقنية": ("Science & tech", "technology|tech|science|scientists?|space|nasa|ai|artificial intelligence|google|apple|robots?|climate"),
    "صحة": ("Health", "health|virus|vaccines?|disease|medicine|cancer|diabetes|doctors"),
    OTHER: ("World", ""),
}
RULES_EN = {s: re.compile(rf"\b(?:{w})\b", re.I) for s, (_, w) in SECTIONS_EN.items() if w}
RULES = {s: re.compile(r"(?<!\w)[وفبلك]?(?:ال)?(?:" + "|".join(w.split()) + r")(?!\w)") for s, w in SECTIONS.items()}


PATHS = {"sport": "رياضة", "sports": "رياضة", "رياضة": "رياضة", "business": "اقتصاد", "ebusiness": "اقتصاد", "economy": "اقتصاد", "اقتصاد": "اقتصاد",
         "technology": "علوم وتقنية", "tech": "علوم وتقنية", "science": "علوم وتقنية", "health": "صحة", "صحة": "صحة"}


def clean(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(html.unescape(text).split())


def local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def when(text):
    text = (text or "").strip()
    for parse in (parsedate_to_datetime, lambda t: datetime.fromisoformat(t.replace("Z", "+00:00"))):
        try:
            d = parse(text)
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except (ValueError, TypeError, IndexError):
            pass
    return None


def section(title, tags, link="", lang="ar"):
    for part in unquote(urlsplit(link).path).split("/")[1:4]:  # قسم المصدر في الرابط أدق من الكلمات
        if part in PATHS:
            return PATHS[part]
    for text in (tags, title):  # تصنيف المصدر أولًا
        for name, rule in (RULES_EN if lang == "en" else RULES).items():
            if rule.search(text):
                return name
    return OTHER


def parse(data, source, lang="ar"):
    """يحوّل RSS أو Atom أو RDF إلى قائمة أخبار، ويتجاهل أي خبر ناقص."""
    if b"<!ENTITY" in data:
        raise ValueError("XML entities are not accepted")
    out = []
    for item in (e for e in ET.fromstring(data).iter() if local(e.tag) in ("item", "entry")):
        got, tags, image = {}, [], ""
        for c in item:
            k = local(c.tag)
            if k == "category":
                tags.append(c.text or c.get("term") or "")
            elif k == "link":
                got.setdefault("link", (c.text or c.get("href") or "").strip())
            elif k in ("enclosure", "thumbnail", "content") and c.get("url") and "video" not in (c.get("type") or "") and "audio" not in (c.get("type") or ""):
                image = image or c.get("url")
            else:
                got.setdefault(k, c.text)
        title, link = clean(got.get("title")), got.get("link", "")
        date = when(got.get("pubdate") or got.get("date") or got.get("published") or got.get("updated"))
        if not title or not date or not re.match(r"https?://", link):
            continue
        text = clean(got.get("description") or got.get("summary"))
        out.append({"title": title, "link": link, "date": date, "source": source,
                    "text": text if len(text) <= 220 else text[:220].rsplit(" ", 1)[0] + "…",
                    "image": image if image.startswith("https://") else "",
                    "section": section(title, " ".join(tags), link, lang), "lang": lang})
    return out


def parse_sitemap(data, source):
    """روابط خريطة الموقع لا تحمل العنوان الأصلي، فنعرض كلمات الرابط مع تعليق الصورة ونعلّمها kind=link."""
    if b"<!ENTITY" in data:
        raise ValueError("XML entities are not accepted")
    out = []
    for u in (e for e in ET.fromstring(data).iter() if local(e.tag) == "url"):
        got = {local(c.tag): c for c in u}
        link = (got["loc"].text or "").strip() if "loc" in got else ""
        date = when(got["lastmod"].text) if "lastmod" in got else None
        slug = re.search(r"/\d+-([^/?]+)$", unquote(link))
        if not slug or not date or not link.startswith("https://") or "/video/" in link:
            continue
        title = slug[1].replace("-", " ")
        cap = next((clean(c.text) for i in u if local(i.tag) == "image" for c in i if local(c.tag) == "caption"), "")
        out.append({"title": title, "link": link, "date": date, "source": source, "text": cap, "image": "",
                    "section": section(title, "", link), "kind": "link"})
    return out


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; RSS reader)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(5_000_000)


def fetch(src):
    try:
        items = parse(download(src["url"]), src["name"], src.get("lang", "ar"))
        return src["name"], items, None if items else "no items"
    except Exception as e:  # مصدر متعطل لا يوقف الباقي
        return src["name"], [], f"{type(e).__name__}: {e}"


def select(items, now):
    seen, count, out = set(), {}, []
    for i in sorted(items, key=lambda i: i["date"], reverse=True):
        key = re.sub(r"\W+", "", i["title"])
        n = count.get(i["source"], 0)
        if key in seen or n >= PER_SOURCE or not now - MAX_AGE <= i["date"] <= now + timedelta(minutes=10):
            continue
        seen.add(key); count[i["source"]] = n + 1; out.append(i)
    return out


def key(link):
    return unquote(link).split("?")[0].rstrip("/")


def merge(*lists):
    """يدمج القوائم بلا تكرار، والأولوية للقائمة الأولى."""
    links, titles, out = set(), set(), []
    for i in (i for items in lists for i in items):
        k, t = key(i["link"]), re.sub(r"\W+", "", i["title"])
        if k not in links and t not in titles:
            links.add(k); titles.add(t); out.append(i)
    return sorted(out, key=lambda i: i["date"], reverse=True)


def pack(items):
    """سطر JSON لكل خبر، حتى تبقى فروقات git صغيرة."""
    rows = [{"t": i["title"], "l": i["link"], "d": i["date"].isoformat(timespec="minutes"), "s": i["source"], "x": i["text"],
             "c": i["section"], "k": (find_en if i.get("lang") == "en" else find)(i["title"] + " " + i["text"]), "n": i.get("kind", ""), "g": i.get("lang", "ar")} for i in items]
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n"


def unpack(path):
    if not path.exists():
        return []
    return [{"title": r["t"], "link": r["l"], "date": datetime.fromisoformat(r["d"]), "source": r["s"], "text": r["x"], "image": "",
             "section": r["c"], "kind": r["n"], "lang": r.get("g", "ar")} for r in json.loads(path.read_text(encoding="utf-8"))]


SOURCES_EN = {"وام": "WAM", "ماسبيرو": "Maspero", "يورونيوز": "Euronews Arabic", "الشرق القطرية": "Al-Sharq", "الوئام": "Alweeam", "العربية": "Al Arabiya",
              "أموال الغد": "Amwal Al Ghad", "اليوم السابع": "Youm7", "رؤيا": "Roya News", "واع": "INA", "وفا": "WAFA", "سانا": "SANA", "بوابة الوسط": "Al Wasat",
              "موزاييك": "Mosaique FM", "الشعب الجزائرية": "Ech-Chaab", "الجزيرة": "Al Jazeera", "وكالة الأنباء العمانية": "Oman News Agency", "العربي": "Al Araby TV", "سكاي نيوز عربية": "Sky News Arabia",
              "إذاعة عموم الهند": "All India Radio", "غلف نيوز": "Gulf News", "خليج تايمز": "Khaleej Times", "أخبار الأمم المتحدة": "UN News", "شفق نيوز": "Shafaq News",
              "الاقتصادية": "Al Eqtisadiah", "الهيئة العامة للإحصاء": "GASTAT", "الأهرام أونلاين": "Ahram Online", "كوبرنيكوس": "Copernicus", "ويكيبيديا": "Wikipedia",
              "الشرق الأوسط": "Asharq Al-Awsat", "النهار": "An-Nahar", "نيبون دوت كوم": "Nippon.com", "سكاي سبورتس": "Sky Sports", "الاتحاد الأوروبي لكرة القدم": "UEFA",
              "مؤسسة نوبل": "The Nobel Foundation", "سعودي غازيت": "Saudi Gazette", "يو إس نيوز": "U.S. News"}


def briefs(lang="ar"):
    rows = json.loads((HERE / "briefs.json").read_text(encoding="utf-8"))
    x = "_en" if lang == "en" else ""
    return [{"title": b["title" + x], "text": b["text" + x], "link": b["link"], "section": b["section"], "source": SOURCES_EN.get(b["source"], b["source"]) if x else b["source"],
             "date": datetime.fromisoformat(b["date"] + "T06:00:00+00:00"), "image": "", "kind": "brief", "lang": lang} for b in rows if b.get("title" + x)]


def card(i, big=False):
    e = {k: html.escape(str(v), quote=True) for k, v in i.items() if k != "date"}
    e["title"] = re.sub(r"(\d)-(\d)", "\\1\u2060-\u2060\\2", e["title"])  # لا تنكسر النتيجة 1-0 على سطرين
    img = f'<img src="{e["image"]}" alt="" loading="lazy" referrerpolicy="no-referrer">' if i["image"] else ""
    h = "h2" if big else "h3"
    p = f'<p>{e["text"]}</p>' if i["text"] and i["text"] != i["title"] else ""
    return (f'<article data-s="{e["section"]}" data-src="{e["source"]}">{img}<{h}><a href="{e["link"]}" target="_blank" rel="noopener">{e["title"]}</a></{h}>'
            f'{p}<small><b>{e["source"]}</b> <time datetime="{i["date"].isoformat()}">{i["date"]:%Y-%m-%d %H:%M} UTC</time></small></article>')


def pick_front(items):
    """أحدث خبر من كل مصدر، حتى لا يسيطر مصدر واحد على الواجهة."""
    top, used = [], set()
    for i in items:
        if i["source"] not in used and len(top) < 4:
            used.add(i["source"]); top.append(i)
    return top + [i for i in items if i not in top][:4 - len(top)]


def front(items, lang):
    top = pick_front(items)
    if not top:
        return ""
    return (f'<div class="front" data-l="{lang}"{" hidden" if lang == "en" else ""}><div class="lead">{card(top[0], True)}</div>'
            f'<div class="side">{"".join(card(i) for i in top[1:])}</div></div>')


def blocks(items, lang):
    top = pick_front(items)
    rest = [i for i in items if i not in top]
    out = ""
    for s in [OTHER, *SECTIONS]:
        cards = "".join(card(i) for i in [r for r in rest if r["section"] == s][:PER_SECTION])
        if cards:
            out += f'<section class="sec" data-l="{lang}"{" hidden" if lang == "en" else ""}><h2>{SECTIONS_EN[s][0] if lang == "en" else s}</h2><div class="grid">{cards}</div></section>'
    return out


def render(items, now, english=()):
    esc = lambda t: html.escape(t, quote=True)
    names = lambda rows, sep: sep.join(esc(x) for x in dict.fromkeys(i["source"] for i in rows))
    parts = {"FRONT": front(items, "ar") + front(english, "en"), "BLOCKS": blocks(items, "ar") + blocks(english, "en"), "NOW": now.isoformat(),
             "NAV": "".join(f'<button aria-pressed="false" data-f="{s}" data-en="{esc(SECTIONS_EN[s][0])}">{s}</button>' for s in [OTHER, *SECTIONS]),
             "SOURCES": f'<span data-l="ar">{names(items, "، ")}</span><span data-l="en" hidden>{names(english, ", ")}</span>',
             "COUNTRIES": "".join(f'<h3 data-en="{en}">{ar}</h3>' + "".join(f'<button aria-pressed="false" data-k="{c}" data-en="{NAMES_EN[c]}">{c}</button>' for c in group) for ar, en, group in (("الدول العربية", "Arab countries", ARAB), ("العالم", "World", WORLD)))}
    page = (HERE / "template.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: parts[m[1]], page)


def main():
    now = datetime.now(timezone.utc)
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    everything = []
    with ThreadPoolExecutor(8) as pool:
        for name, items, err in pool.map(fetch, sources):
            print(f"{name}: {err or len(items)}"); everything += items
    fresh = select(everything, now)
    items = [i for i in fresh if i.get("lang", "ar") == "ar"]
    english = [i for i in fresh if i.get("lang") == "en"]
    if not items:
        sys.exit("No news from any source; keeping the previous site.")
    recent = lambda rows, keep=KEEP: [i for i in rows if now - keep <= i["date"] <= now + timedelta(minutes=10)]
    path = HERE / "archive.json"
    keep = {x["name"] for x in sources if x.get("archive")}  # نؤرشف فقط المصادر التي راجعنا سماحها بذلك
    older = unpack(path)
    if "--backfill" in sys.argv:
        for x in sources:
            if x.get("sitemap"):
                older += parse_sitemap(download(x["sitemap"]), x["name"])
    archive = merge([i for i in items if i["source"] in keep], recent(older))
    path.write_text(pack(archive), encoding="utf-8")
    english_all = merge(english, recent(briefs("en"), YEAR))
    everything = sorted(merge(items, recent(briefs(), YEAR), archive) + english_all, key=lambda i: i["date"], reverse=True)
    out = HERE / "site"; out.mkdir(exist_ok=True)
    shutil.copytree(HERE / "static", out, dirs_exist_ok=True)
    (out / "news.json").write_text(pack(everything), encoding="utf-8")
    (out / "index.html").write_text(render(items, now, english or english_all), encoding="utf-8")
    print(f"built: {len(items)} ar + {len(english)} en from feeds, {len(everything)} searchable")


if __name__ == "__main__":
    main()
