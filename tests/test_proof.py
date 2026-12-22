"""Proof trail matching: the quoted excerpt is found on the right line or lines, or nothing is pointed at."""
from app.services.proof import locate

LINES = [
    {"text": "क्षेत्र डायरी - गुजरात विरासत", "box": [0.05, 0.07, 0.4, 0.09]},
    {"text": "सोलंकी काल की यह वाव सात मंज़िला है।", "box": [0.05, 0.39, 0.59, 0.09]},
    {"text": "दीवारों पर विष्णु के अवतारों की", "box": [0.05, 0.54, 0.6, 0.09]},
    {"text": "मूर्तियाँ हैं।", "box": [0.05, 0.62, 0.3, 0.09]},
]


def test_exact_line_is_found():
    assert locate("सोलंकी काल की यह वाव सात मंज़िला है।", LINES)["indices"] == [1]


def test_quote_spread_over_two_lines_is_found_as_one_run():
    assert locate("दीवारों पर विष्णु के अवतारों की मूर्तियाँ हैं।", LINES)["indices"] == [2, 3]


def test_small_reading_differences_are_tolerated():
    ocr = [{"text": "Rani ki Vav in Patan was bui1t in the 11th century.", "box": [0, 0, 1, 0.1]}]
    found = locate("Rani ki Vav in Patan was built in the 11th century.", ocr)
    assert found["indices"] == [0] and found["score"] > 0.9


def test_a_quote_inside_a_longer_line_is_found():
    long_line = [{"text": "Notes. The gate was rebuilt in 1890 by the state, and the well cleaned.", "box": [0, 0, 1, 0.1]}]
    assert locate("The gate was rebuilt in 1890", long_line)["indices"] == [0]


def test_nothing_is_highlighted_when_the_quote_is_not_on_the_page():
    found = locate("Shah Jahan built the Taj Mahal.", LINES)
    assert found["indices"] == [] and found["score"] < 0.6
    assert locate("", LINES)["indices"] == []
