from datetime import datetime, timedelta, timezone
import pytest
import build

NOW = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)


def rss(*items):
    return ('<rss version="2.0"><channel>' + "".join(
        f"<item><title>{t}</title><link>{l}</link><pubDate>{d}</pubDate><description>{x}</description></item>"
        for t, l, d, x in items) + "</channel></rss>").encode()


D = "Mon, 28 Dec 2026 10:00:00 +0300"


def test_parse_rss_and_timezone():
    i, = build.parse(rss(("اختبار", "https://a.example/1", D, "&lt;p&gt;نص&lt;/p&gt;")), "م")
    assert i["date"].hour == 7 and i["text"] == "نص"


def test_bad_items_skipped():
    assert build.parse(rss(("x", "javascript:alert(1)", D, ""), ("x", "https://a.example", "bad", ""), ("", "https://a.example", D, "")), "م") == []


def test_atom():
    a = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>T</title><link href="https://a.example/1"/><updated>2026-12-28T09:00:00Z</updated></entry></feed>'
    assert build.parse(a, "م")[0]["link"] == "https://a.example/1"


def test_entities_refused():
    with pytest.raises(ValueError):
        build.parse(b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', "م")


@pytest.mark.parametrize("title,want", [("فوز المنتخب في كأس آسيا", "رياضة"), ("ارتفاع أسعار النفط", "اقتصاد"), ("قمة بين رئيسين", "سياسة وعالم"), ("لقاح جديد", "صحة"), ("قتلى في تدافع بملعب قبيل حفل", "سياسة وعالم")])
def test_section(title, want):
    assert build.section(title, "") == want


def item(title, hours, source="م"):
    return {"title": title, "link": "https://a.example/?a=1&b=2", "date": NOW - timedelta(hours=hours), "source": source, "text": "", "section": build.OTHER}


def test_select_dedupes_drops_old_and_sorts():
    got = build.select([item("ب", 3), item("أ", 1), item("أ!", 2), item("قديم", 60), item("مستقبل", -5)], NOW)
    assert [i["title"] for i in got] == ["أ", "ب"]


def test_render_escapes():
    page = build.render([item("<script>x</script>", 1), item("ثاني", 2)], NOW)
    assert "<script>x" not in page and "&lt;script&gt;x" in page and "{{" not in page


def test_section_from_link_path():
    assert build.section("قمة بين رئيسين", "", "https://a.example/sport/1-x") == "رياضة"


@pytest.mark.parametrize("text,want", [
    ("المنتخب السعودي يفوز", ["السعودية"]), ("مصرف جديد يفتح أبوابه", []), ("القاهرة تستضيف قمة", ["مصر"]),
    ("محادثات في جنوب السودان", []), ("المصريون في الخارج", ["مصر"]), ("سلطنة عُمان وللبحرين", ["البحرين", "عُمان"]),
    ("مؤتمر في عمّان", []), ("الرياضة في الجزائر", ["الجزائر"]), ("قمة الرياض", ["السعودية"]), ("مباراة للكويتيين", ["الكويت"]), ("اللاعبون السوريون", ["سوريا"]), ("زيارة إلى لبنان والعراق", ["العراق", "لبنان"]),
])
def test_countries(text, want):
    assert sorted(build.find(text)) == sorted(want)


def test_sitemap_uses_link_words_and_skips_video():
    x = ("<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9' xmlns:i='u'><url><loc>https://a.example/sport/12-فوز-كبير</loc><i:image><i:loc>x</i:loc><i:caption>لقطة</i:caption></i:image><lastmod>2026-12-27T15:00:00+04:00</lastmod></url>"
         "<url><loc>https://a.example/video/13-مقطع</loc><lastmod>2026-12-27T15:00:00+04:00</lastmod></url></urlset>").encode()
    i, = build.parse_sitemap(x, "م")
    assert (i["title"], i["text"], i["section"], i["kind"]) == ("فوز كبير", "لقطة", "رياضة", "link")


def test_merge_prefers_first_and_roundtrips(tmp_path):
    a, b = item("أصلي", 1), {**item("مختصر", 1), "kind": "link"}
    got = build.merge([a], [b])
    assert [i["title"] for i in got] == ["أصلي"]
    (tmp_path / "a.json").write_text(build.pack(got), encoding="utf-8")
    assert build.unpack(tmp_path / "a.json")[0]["date"] == a["date"]


def test_briefs_are_complete():
    for b in build.briefs():
        assert b["title"] and b["text"] and b["link"].startswith("https://") and b["section"] in [build.OTHER, *build.SECTIONS]


def test_english():
    assert build.section("Oil prices rise", "", "", "en") == "اقتصاد"
    assert build.section("Leaders meet", "", "", "en") == build.OTHER
    assert build.find_en("Saudi Arabia hosts Egyptian team") == ["السعودية", "مصر"]
    assert build.find_en("Fighting in South Sudan") == []
    assert len(build.briefs("en")) == len(build.briefs("ar"))
    page = build.render([item("خبر", 1)], NOW, build.briefs("en"))
    assert 'data-l="en" hidden' in page and "{{" not in page


def test_briefs_have_unique_links_and_english():
    rows = build.briefs()
    assert len({b["link"] for b in rows}) == len(rows) == len(build.merge(rows))
    assert not [b for b in build.briefs("en") if any("\u0621" <= c <= "\u064a" for c in b["title"] + b["text"] + b["source"])]


def test_every_country_has_flag_colours():
    page = (build.Path(build.__file__).parent / "template.html").read_text(encoding="utf-8")
    flags = page[page.index("flags={"):page.index("function dress")]
    import countries
    assert not [c for c in countries.COUNTRIES if f"'{c}':[" not in flags]


@pytest.mark.parametrize("text,want", [
    ("ترامب يلتقي الرئيس الصيني في بكين", ["أمريكا", "الصين"]),
    ("تركي آل الشيخ يعلن موعد النزال", []),
    ("الرئيس التركي يصل أنقرة", ["تركيا"]),
    ("سيول تجتاح القرى ومجرى النهر", []),
    ("نهائي كوبا أمريكا", []),
    ("المستشار الألماني يزور ألمانيا الشرقية سابقًا", ["ألمانيا"]),
    ("دول أمريكا اللاتينية تجتمع", []),
    ("كوريا الشمالية تطلق صاروخًا", ["كوريا الشمالية"]),
])
def test_world_countries(text, want):
    assert sorted(build.find(text)) == sorted(want)


def test_world_countries_english():
    assert build.find_en("U.S. and Russia hold talks") == ["أمريكا", "روسيا"]
    assert build.find_en("Tell us about South America") == []


def test_page_never_shows_photos():
    x = ("<rss><channel><item><title>خبر</title><link>https://a.example/1</link><pubDate>Mon, 28 Dec 2026 09:00:00 GMT</pubDate>"
         "<enclosure url='https://a.example/p.jpg' type='image/jpeg'/><description>&lt;img src='https://a.example/q.jpg'&gt; نص</description></item></channel></rss>").encode()
    got = build.parse(x, "م")
    page = build.render(got, NOW, got)
    assert got and "<img" not in page and ".jpg" not in page and ".jpg" not in build.pack(got)
