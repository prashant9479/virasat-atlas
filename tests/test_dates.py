"""Dates found in heritage text: Common Era, BCE, centuries, Indian calendars and Indian scripts."""
from app.services.dates import find_dates, timeline


def one(text):
    found = find_dates(text)
    assert len(found) == 1, found
    return found[0]


def test_plain_years_ranges_and_circa():
    assert one("Completed in 1498, it has five storeys.")["year"] == 1498
    r = one("Built in 1026-27 under Bhimdev I.")
    assert (r["year"], r["end_year"], r["precision"]) == (1026, 1027, "range")
    c = one("Built in c. 1573 before the Mughals.")
    assert c["year"] == 1573 and c["approximate"] is True
    assert one("from 1411 to 1442 the city grew")["end_year"] == 1442


def test_numbers_that_are_not_dates_are_ignored():
    assert find_dates("It has 1000 steps, 1,000 carvings and 500 panels.") == []
    assert find_dates("The well is 1200 metres away.") == []


def test_bce_and_centuries():
    b = one("A Harappan city of about 2600 BCE.")
    assert b["year"] == -2600 and b["calendar"] == "BCE"
    assert one("occupied 2600-1900 BCE")["end_year"] == -1900
    c = one("an 11th century stepwell")
    assert (c["year"], c["end_year"], c["precision"]) == (1001, 1100, "century")
    assert one("the seventh century BCE")["year"] == -700


def test_hindi_and_gujarati_dates():
    assert one("यह वाव ११वीं सदी में बनी")["year"] == 1001
    assert one("ઈ.સ. પૂર્વે ૨૫૦૦ નું નગર")["year"] == -2500
    assert one("ईसा पूर्व 2500 का नगर")["year"] == -2500
    assert one("૧૧મી સદીનું મંદિર")["precision"] == "century"


def test_indian_calendars_are_converted_and_marked_approximate():
    vs = one("संवत् १५५५ में मरम्मत हुई")
    assert (vs["calendar"], vs["year"], vs["approximate"]) == ("Vikram Samvat", 1498, True)
    assert vs["written"] == "संवत् १५५५"                    # the words as the source wrote them, in its own script
    assert one("Vikram Samvat 1555")["common_era"] == "about 1498-99 CE"
    assert one("Shaka 1420")["year"] == 1498
    assert one("dated 980 AH")["calendar"] == "Hijri"


def test_each_date_keeps_its_sentence():
    text = "The temple was built in 1026. Later repairs followed. A gate was added in 1572."
    found = find_dates(text)
    assert [d["quote"] for d in found] == ["The temple was built in 1026.", "A gate was added in 1572."]


def test_timeline_orders_oldest_first_and_carries_the_source():
    events = timeline([
        {"text": "Restored in 1890.", "key": 2, "unit_number": 2},
        {"text": "Founded in the 11th century and rebuilt in 1498.", "key": 1, "unit_number": 1},
        {"text": "Founded in the 11th century.", "key": 1, "unit_number": 1},      # same date on the same page: once
    ])
    assert [e["year"] for e in events] == [1001, 1498, 1890]
    assert [e["unit_number"] for e in events] == [1, 1, 2]


def test_the_same_date_from_two_records_is_one_entry_with_both_sources():
    from app.services.dates import merge_same_dates

    events = merge_same_dates(timeline([
        {"text": "Inscribed in 2014.", "key": "description", "source": "description"},
        {"text": "It was inscribed by UNESCO in 2014.", "key": "c1", "source": "claim", "url": "/claim.html?id=c1"},
        {"text": "Built in the 11th century.", "key": "description", "source": "description"},
    ]))
    assert [e["year"] for e in events] == [1001, 2014]
    both = events[1]
    assert [s["source"] for s in both["sources"]] == ["description", "claim"]
    assert both["source"] == "claim" and both["quote"] == "It was inscribed by UNESCO in 2014."   # the claim's wording is shown
