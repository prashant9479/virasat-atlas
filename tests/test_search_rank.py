"""Search ranking: whole words, small words ignored, the monument's own name first, provenance text never matched."""
from app.services import search_rank
from app.services.search_index import SearchDoc, SearchIndex

WIKIDATA = "Imported from Wikidata (CC0); not yet reviewed by a researcher."


def doc(name, text, site_type="stepwell", state="Gujarat"):
    return SearchDoc(kind="site", id=name, site_id=name, title=name, text=search_rank.clean_text(text), lat=1.0, lng=2.0,
                     language="en", state=state, aliases=search_rank.ALIASES.get(name, []), site_type=site_type)


def build():
    index = SearchIndex()
    index.rebuild([
        doc("Rani ki Vav", "A seven-storey stepwell with carved panels."),
        doc("Vav, Modhera", f"Stepwell in India. {WIKIDATA}"),
        doc("Vanarashi Vav", f"Stepwell in India. {WIKIDATA}"),
        doc("Raniji ki Baori", f"Stepwell in Rajasthan. {WIKIDATA}", state="Rajasthan"),
        doc("Adalaj Stepwell", "A five-level stepwell completed in 1498."),
        doc("Modhera Sun Temple", "A sun temple beside a stepped tank.", site_type="temple"),
        doc("Kandariya Mahadeva Temple", f"Temple in India. {WIKIDATA}", site_type="temple", state="Madhya Pradesh"),
    ])
    return index


def titles(index, query, **kw):
    return [r["title"] for r in index.search(query, 12, **kw)]


def test_provenance_text_is_removed():
    assert "Wikidata" not in search_rank.clean_text(f"Mosque in India. {WIKIDATA}")
    assert search_rank.clean_text(f"Mosque in India. {WIKIDATA}").startswith("Mosque in India")


def test_small_words_are_ignored():
    assert search_rank.significant(["rani", "ki", "vav"]) == ["rani", "vav"]
    assert search_rank.significant(["ki"]) == ["ki"]      # a query of only small words is searched as written


def test_rani_ki_vav_finds_only_rani_ki_vav_first():
    index = build()
    results = index.search("rani ki vav", 12)
    assert results[0]["title"] == "Rani ki Vav" and results[0]["exact"] is True
    # other vavs that merely share a word, or only mention the importer, are not matches
    assert "Vanarashi Vav" not in [r["title"] for r in results]
    assert "Vav, Modhera" not in [r["title"] for r in results]


def test_wikidata_boilerplate_never_matches():
    assert titles(build(), "wikidata") == []


def test_name_starts_with_beats_description_match():
    index = build()
    assert titles(index, "modhera")[:2] == ["Modhera Sun Temple", "Vav, Modhera"]
    assert titles(index, "adalaj")[0] == "Adalaj Stepwell"


def test_single_word_type_query_lists_that_type():
    found = titles(build(), "stepwell")
    assert "Adalaj Stepwell" in found and "Rani ki Vav" in found


def test_hindi_and_gujarati_names_find_the_monument():
    index = build()
    assert titles(index, "रानी की वाव")[0] == "Rani ki Vav"
    assert titles(index, "રાણી કી વાવ")[0] == "Rani ki Vav"


def test_a_typo_still_finds_the_place():
    assert titles(build(), "adalaj stepwel")[0] == "Adalaj Stepwell"


def test_region_filter_still_applies():
    assert titles(build(), "stepwell", region="rajasthan") == ["Raniji ki Baori"]


def test_snippets_quote_only_the_description_never_the_tags():
    index = SearchIndex()
    index.rebuild([SearchDoc(
        kind="site", id="a", site_id="a", title="Rani ki Vav", lat=1.0, lng=2.0, language="en", state="Gujarat",
        text="A seven-storey stepwell with carved panels. stepwell Chaulukya (Solanki) water-architecture stone-carving pilgrimage",
        body="A seven-storey stepwell with carved panels.", site_type="stepwell")])
    snippet = index.search("stepwell", 5)[0]["snippet"]
    assert snippet == "A seven-storey stepwell with carved panels."
    for tag in ("Chaulukya", "water-architecture", "pilgrimage"):
        assert tag not in snippet
    # the tags are still searchable even though they are never shown
    assert index.search("pilgrimage", 5)[0]["title"] == "Rani ki Vav"
    assert "pilgrimage" not in index.search("pilgrimage", 5)[0]["snippet"]


def test_snippet_is_about_140_characters_around_the_match():
    index = SearchIndex()
    long_text = ("Introduction without the word. " * 8) + "The stepwell has seven levels of carved panels. " + ("More text follows here. " * 8)
    index.rebuild([SearchDoc(kind="site", id="b", site_id="b", title="Vav", lat=1.0, lng=2.0, language="en", state="Gujarat",
                             text=long_text + " tagword", body=long_text, site_type="stepwell")])
    snippet = index.search("stepwell", 5)[0]["snippet"]
    assert "stepwell" in snippet and len(snippet) <= 175 and snippet.startswith("…") and snippet.endswith("…")
    assert "tagword" not in snippet
