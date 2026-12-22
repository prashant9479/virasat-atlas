"""Ranking rules for monument search: whole words only, small words ignored, the monument's own name first.

The TF-IDF layer in search_index.py finds candidates fuzzily (typos, Hindi and Gujarati). This layer decides which of
them really match and in what order, so "rani ki vav" lists Rani ki Vav first and does not drag in every page that
contains the letters "ki" (for example inside "Wikidata").
"""
import difflib
import re

# Joining words and filler in English, Hindi and Gujarati. They carry no meaning for finding a place.
STOPWORDS = {
    "ki", "ka", "ke", "ko", "ni", "no", "na", "nu", "of", "the", "in", "at", "on", "and", "an", "to", "for", "is", "a",
    "की", "का", "के", "को", "में", "और", "से", "है", "कि", "ની", "નો", "ના", "નું", "નુ", "માં", "અને", "છે", "કી", "કા", "કે",
}
# Boilerplate that records where a row came from. It must never match a search.
_PROVENANCE_RE = re.compile(r"\s*Imported from Wikidata\b[^\n]*?(?:researcher\.?|$)", re.I)

# Hindi and Gujarati names for well-known monuments, so a search in those scripts finds the English-named record.
# FOR NATIVE-SPEAKER REVIEW (see i18n_review.md).
ALIASES: dict[str, list[str]] = {
    "Rani ki Vav": ["रानी की वाव", "રાણી કી વાવ", "રાણકી વાવ", "રાણીની વાવ"],
    "Adalaj Stepwell": ["अडालज की वाव", "અડાલજની વાવ", "અડાલજ વાવ"],
    "Modhera Sun Temple": ["मोढेरा सूर्य मंदिर", "મોઢેરા સૂર્ય મંદિર"],
    "Dholavira": ["धोलावीरा", "ધોળાવીરા"],
    "Lothal": ["लोथल", "લોથલ"],
    "Somnath Temple": ["सोमनाथ मंदिर", "સોમનાથ મંદિર"],
    "Dwarkadhish Temple": ["द्वारकाधीश मंदिर", "દ્વારકાધીશ મંદિર"],
    "Sabarmati Ashram": ["साबरमती आश्रम", "સાબરમતી આશ્રમ"],
    "Sidi Saiyyed Mosque": ["सीदी सैयद मस्जिद", "સીદી સૈયદ મસ્જિદ"],
    "Jama Masjid, Ahmedabad": ["जामा मस्जिद अहमदाबाद", "જામા મસ્જિદ અમદાવાદ"],
    "Bhadra Fort": ["भद्र किला", "ભદ્રનો કિલ્લો"],
    "Laxmi Vilas Palace": ["लक्ष्मी विलास पैलेस", "લક્ષ્મી વિલાસ પેલેસ"],
    "Aina Mahal": ["आइना महल", "આઈના મહેલ"],
    "Uparkot Fort": ["उपरकोट किला", "ઉપરકોટ કિલ્લો"],
    "Champaner-Pavagadh Archaeological Park": ["चंपानेर पावागढ़", "ચાંપાનેર પાવાગઢ"],
    "Taj Mahal": ["ताजमहल", "તાજમહેલ"],
    "Qutb Minar": ["कुतुब मीनार", "કુતુબ મિનાર"],
    "Charminar": ["चारमीनार", "ચારમિનાર"],
}


def clean_text(text: str) -> str:
    """Drop the provenance sentence ("Imported from Wikidata …") from text that will be searched."""
    return _PROVENANCE_RE.sub("", text or "").strip()


def significant(tokens: list[str]) -> list[str]:
    """Query words that can identify a place: not a stopword and at least 3 characters.
    A query made only of small words is searched as written."""
    keep = [t for t in tokens if t not in STOPWORDS and len(t) >= 3]
    return keep or [t for t in tokens if t not in STOPWORDS] or tokens


def _close(word: str, tokens: set[str]) -> bool:
    if word in tokens:
        return True
    if len(word) < 5:
        return False        # short words must match exactly: no typo guessing on "vav" or "fort"
    return any(abs(len(word) - len(t)) <= 2 and difflib.SequenceMatcher(None, word, t).ratio() >= 0.84 for t in tokens)


def tier(query_sig: list[str], query_sig_text: str, names: list[list[str]], body: set[str], site_type: str | None) -> int | None:
    """0 exact name, 1 name starts with the query, 2 every word is in the name, 3 every word is in the text,
    4 the query is the type of place (for example "stepwell"). None when it does not match."""
    best = None
    for name in names:
        name_sig = significant(name) if name else []
        if not name_sig:
            continue
        if name_sig == query_sig:
            return 0
        if " ".join(name_sig).startswith(query_sig_text):
            best = 1 if best is None else min(best, 1)
            continue
        if all(_close(word, set(name)) for word in query_sig):
            best = 2 if best is None else min(best, 2)
    if best is not None:
        return best
    if all(_close(word, body) for word in query_sig):
        return 3
    if site_type and len(query_sig) == 1 and query_sig[0] == site_type:
        return 4
    return None
