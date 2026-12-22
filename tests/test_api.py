"""API tests against a temporary SQLite database (see conftest.py)."""
import io

import pytest
from PIL import Image

from app.services import ocr_service

API = "/api/v1"

RANI_KI_VAV = {
    "name": "Rani ki Vav", "site_type": "stepwell", "era": "Chaulukya (Solanki)",
    "century": 11, "district": "Patan", "lat": 23.8593, "lng": 72.1017,
    "description": "Stepwell with seven levels of carved sculpture.",
    "themes": ["water-architecture", "stone-carving"], "unesco": True,
}
MODHERA = {
    "name": "Modhera Sun Temple", "site_type": "temple", "era": "Chaulukya (Solanki)",
    "century": 11, "district": "Mehsana", "lat": 23.5835, "lng": 72.1330,
    "description": "Sun temple with a stepped tank in front.",
    "themes": ["stone-carving", "pilgrimage"], "unesco": False,
}


def png_bytes(size: tuple[int, int] = (8, 8)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 120, 60)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def sites(client, auth_headers) -> dict:
    """Two sites created once for the module, keyed by name."""
    created = {}
    for payload in (RANI_KI_VAV, MODHERA):
        res = client.post(f"{API}/sites", json=payload, headers=auth_headers)
        assert res.status_code == 201, res.text
        created[payload["name"]] = res.json()
    return created


# --- basics and error envelope ---
def test_health(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get(f"{API}/health").status_code == 200


def test_unknown_api_path_uses_error_envelope(client):
    res = client.get(f"{API}/sites/00000000-0000-0000-0000-000000000000")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"


def test_validation_error_is_clean_json(client):
    res = client.get(f"{API}/sites/nearby", params={"lat": 999, "lng": 72})
    assert res.status_code == 422
    body = res.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["detail"][0]["loc"][-1] == "lat"


# --- sites ---
def test_create_site_without_token_is_401(client):
    assert client.post(f"{API}/sites", json=RANI_KI_VAV).status_code == 401


def test_create_site_with_bad_token_is_401(client):
    res = client.post(
        f"{API}/sites", json=RANI_KI_VAV, headers={"Authorization": "Bearer nonsense"}
    )
    assert res.status_code == 401


def test_create_site_rejects_unknown_theme(client, auth_headers):
    res = client.post(
        f"{API}/sites", json={**MODHERA, "name": "X", "themes": ["not-a-theme"]},
        headers=auth_headers,
    )
    assert res.status_code == 422


def test_list_sites_and_filters(client, sites):
    everything = client.get(f"{API}/sites").json()
    assert everything["total"] == len(everything["items"]) >= 2

    stepwells = client.get(f"{API}/sites", params={"type": "stepwell"}).json()
    assert [s["name"] for s in stepwells["items"]] == ["Rani ki Vav"]

    unesco = client.get(f"{API}/sites", params={"unesco": "true"}).json()
    assert {s["name"] for s in unesco["items"]} == {"Rani ki Vav"}

    carved = client.get(f"{API}/sites", params={"theme": "stone-carving"}).json()
    assert {"Rani ki Vav", "Modhera Sun Temple"} <= {s["name"] for s in carved["items"]}

    era = client.get(f"{API}/sites", params={"era": "chaulukya (solanki)"}).json()
    assert era["total"] >= 2


def test_list_sites_rejects_unknown_type(client):
    assert client.get(f"{API}/sites", params={"type": "spaceship"}).status_code == 422


def test_nearby_sites_sorted_with_distance(client, sites):
    res = client.get(
        f"{API}/sites/nearby", params={"lat": 23.86, "lng": 72.10, "radius_km": 50}
    ).json()
    names = [s["name"] for s in res["items"]]
    assert names[0] == "Rani ki Vav"
    assert "Modhera Sun Temple" in names
    assert res["items"][0]["distance_km"] < res["items"][1]["distance_km"]
    assert res["items"][0]["distance_km"] < 1

    tight = client.get(
        f"{API}/sites/nearby", params={"lat": 23.86, "lng": 72.10, "radius_km": 5}
    ).json()
    assert [s["name"] for s in tight["items"]] == ["Rani ki Vav"]


def test_get_site_detail_includes_entries(client, sites):
    site_id = sites["Rani ki Vav"]["id"]
    client.post(
        f"{API}/entries",
        data={"title": "Morning light", "body": "Carved panels glow at sunrise.", "site_id": site_id},
    )
    detail = client.get(f"{API}/sites/{site_id}").json()
    assert detail["name"] == "Rani ki Vav"
    assert any(e["title"] == "Morning light" for e in detail["entries"])
    assert detail["entry_count"] == len(detail["entries"])


# --- entries ---
def test_entry_auto_attaches_to_nearest_site_within_2km(client, sites):
    res = client.post(
        f"{API}/entries",
        data={
            "title": "Stepwell notes", "body": "A deep stepwell with carved panels.",
            "kind": "journal", "author": "Demo Fellow", "lat": "23.8600", "lng": "72.1020",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["site_id"] == sites["Rani ki Vav"]["id"]
    assert body["auto_attached"] is True
    assert body["author"] == "Demo Fellow"
    assert body["language"] == "en"
    assert set(body["tags"]) >= {"site_type", "era", "century", "themes", "language", "source"}


def test_entry_far_from_any_site_stays_unattached(client, sites):
    res = client.post(
        f"{API}/entries",
        data={"title": "Far away", "body": "Mumbai note.", "lat": "19.0760", "lng": "72.8777"},
    )
    assert res.status_code == 201
    assert res.json()["site_id"] is None
    assert res.json()["auto_attached"] is False


def test_entry_explicit_site_id_wins_over_coordinates(client, sites):
    modhera = sites["Modhera Sun Temple"]["id"]
    res = client.post(
        f"{API}/entries",
        data={"title": "Override", "body": "x", "site_id": modhera,
              "lat": "23.8600", "lng": "72.1020"},
    )
    assert res.json()["site_id"] == modhera
    assert res.json()["auto_attached"] is False


def test_entry_hindi_text_is_detected(client, sites):
    res = client.post(
        f"{API}/entries",
        data={"title": "रानी की वाव", "body": "पाटन की रानी की वाव सोलंकी काल की बावड़ी है।"},
    )
    assert res.status_code == 201
    assert res.json()["language"] == "hi"


def test_entry_unknown_site_is_404(client):
    res = client.post(
        f"{API}/entries",
        data={"title": "t", "body": "b", "site_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert res.status_code == 404


@pytest.mark.parametrize(
    "data",
    [
        {"body": "no title"},
        {"title": "t", "kind": "podcast"},
        {"title": "t", "lat": "23.0"},
        {"title": "t", "lat": "abc", "lng": "72"},
        {"title": "t", "lat": "95", "lng": "72"},
        {"title": "t", "site_id": "not-a-uuid"},
    ],
)
def test_entry_validation_errors_are_422_envelopes(client, data):
    res = client.post(f"{API}/entries", data=data)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_entry_with_image_is_stored_and_served(client):
    res = client.post(
        f"{API}/entries",
        data={"title": "Photo", "body": "carving", "kind": "photo"},
        files={"image": ("../../evil name.png", png_bytes(), "image/png")},
    )
    assert res.status_code == 201, res.text
    url = res.json()["image_url"]
    assert url.startswith("/media/") and url.endswith(".png")
    assert "evil" not in url  # random server-side name, client filename unused
    served = client.get(url)
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"


def test_entry_rejects_non_image_with_image_name(client):
    res = client.post(
        f"{API}/entries",
        data={"title": "Fake", "body": "x"},
        files={"image": ("photo.png", b"this is plain text, not a png", "image/png")},
    )
    assert res.status_code == 415
    assert res.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_entry_rejects_svg(client):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    res = client.post(
        f"{API}/entries",
        data={"title": "Svg", "body": "x"},
        files={"image": ("a.svg", svg, "image/svg+xml")},
    )
    assert res.status_code == 415


def test_entry_oversized_image_is_413(client):
    # 8.5 MB passes the request-size guard, so this exercises the per-file limit.
    res = client.post(
        f"{API}/entries",
        data={"title": "Big", "body": "x"},
        files={"image": ("big.png", b"\0" * int(8.5 * 1024 * 1024), "image/png")},
    )
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_request_far_over_limit_is_rejected_early(client):
    res = client.post(
        f"{API}/entries",
        data={"title": "Huge", "body": "x"},
        files={"image": ("huge.png", b"\0" * (10 * 1024 * 1024), "image/png")},
    )
    assert res.status_code == 413


def test_get_entry_by_id(client):
    created = client.post(f"{API}/entries", data={"title": "Lookup", "body": "b"}).json()
    assert client.get(f"{API}/entries/{created['id']}").json()["title"] == "Lookup"


# --- tag, meta, search, trails ---
def test_tag_endpoint_shape(client):
    res = client.post(f"{API}/tag", json={"text": "An 11th century stepwell in Patan"})
    assert res.status_code == 200
    body = res.json()
    assert body["site_type"] == "stepwell"
    assert body["century"] == 11
    assert body["language"] == "en"


def test_tag_rejects_empty_text(client):
    assert client.post(f"{API}/tag", json={"text": ""}).status_code == 422


def test_meta_counts(client, sites):
    meta = client.get(f"{API}/meta").json()
    types = {t["value"]: t["count"] for t in meta["types"]}
    assert types["stepwell"] >= 1 and types["temple"] >= 1
    assert meta["sites"] >= 2
    assert meta["entries"] >= 1
    assert {"value": "unesco", "count": 1} in meta["themes"]
    assert any(l["value"] == "en" for l in meta["languages"])


def test_search_finds_site_and_entry(client, sites):
    res = client.get(f"{API}/search", params={"q": "stepwell", "k": 5}).json()
    assert res["query"] == "stepwell"
    titles = [r["title"] for r in res["results"]]
    assert "Rani ki Vav" in titles
    top = res["results"][0]
    assert top["score"] > 0 and top["snippet"]


def test_search_finds_hindi_entry(client, sites):
    client.post(
        f"{API}/entries",
        data={"title": "बावड़ी की यात्रा", "body": "सुबह की रोशनी में नक्काशीदार पत्थर चमक उठे।"},
    )
    res = client.get(f"{API}/search", params={"q": "बावड़ी"}).json()
    assert any(r["language"] == "hi" for r in res["results"])


def test_search_requires_query(client):
    assert client.get(f"{API}/search").status_code == 422
    assert client.get(f"{API}/search", params={"q": "x", "k": 500}).status_code == 422


def test_trail_from_site_ids(client, sites):
    ids = [sites["Rani ki Vav"]["id"], sites["Modhera Sun Temple"]["id"]]
    res = client.post(f"{API}/trails", json={"site_ids": ids, "max_stops": 5})
    assert res.status_code == 200, res.text
    trail = res.json()
    assert [s["order"] for s in trail["stops"]] == [1, 2]
    assert {s["id"] for s in trail["stops"]} == set(ids)
    assert 25 < trail["total_km"] < 50  # Patan to Modhera is about 33 km in a straight line
    assert trail["est_hours"] > 2  # 2 stops = 2 h plus travel time
    assert len(trail["polyline"]) >= 2 and len(trail["polyline"][0]) == 2


def test_trail_by_theme_and_start(client, sites):
    res = client.post(
        f"{API}/trails",
        json={"theme": "stone-carving", "start_lat": 23.2156, "start_lng": 72.6369},
    )
    assert res.status_code == 200, res.text
    assert len(res.json()["stops"]) >= 2


def test_trail_errors(client, sites):
    one = [sites["Rani ki Vav"]["id"]]
    assert client.post(f"{API}/trails", json={"site_ids": one}).status_code == 422
    assert client.post(f"{API}/trails", json={"theme": "nonsense"}).status_code == 422
    assert client.post(f"{API}/trails", json={"max_stops": 1}).status_code == 422
    assert client.post(f"{API}/trails", json={"start_lat": 23.0}).status_code == 422
    missing = {"site_ids": [one[0], "00000000-0000-0000-0000-000000000000"]}
    assert client.post(f"{API}/trails", json=missing).status_code == 404


# --- OCR ---
def test_ocr_returns_501_when_tesseract_missing(client, monkeypatch):
    monkeypatch.setattr(ocr_service, "tesseract_available", lambda: False)
    res = client.post(
        f"{API}/ocr", files={"file": ("scan.png", png_bytes(), "image/png")}
    )
    assert res.status_code == 501
    err = res.json()["error"]
    assert err["code"] == "NOT_IMPLEMENTED"
    assert "Tesseract" in err["message"]


def test_ocr_rejects_bad_lang(client, monkeypatch):
    monkeypatch.setattr(ocr_service, "tesseract_available", lambda: True)
    for lang in ("eng --psm 1", "../../x", "hin+", "e"):
        res = client.post(
            f"{API}/ocr",
            data={"lang": lang},
            files={"file": ("scan.png", png_bytes(), "image/png")},
        )
        assert res.status_code == 422, lang


def test_ocr_rejects_non_image(client, monkeypatch):
    monkeypatch.setattr(ocr_service, "tesseract_available", lambda: True)
    res = client.post(f"{API}/ocr", files={"file": ("scan.png", b"not an image", "image/png")})
    assert res.status_code == 415


def test_ocr_success_returns_text_language_and_tags(client, monkeypatch):
    monkeypatch.setattr(ocr_service, "tesseract_available", lambda: True)
    monkeypatch.setattr(
        ocr_service, "run_ocr", lambda data, lang: "रानी की वाव ग्यारहवीं सदी की बावड़ी है"
    )
    res = client.post(
        f"{API}/ocr", files={"file": ("scan.png", png_bytes(), "image/png")}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["language"] == "hi"
    assert body["tags"]["language"] == "hi"
    assert "वाव" in body["text"]


def test_ocr_lang_pattern():
    assert ocr_service.valid_lang("hin+eng")
    assert ocr_service.valid_lang("guj")
    assert not ocr_service.valid_lang("hin; rm")
    assert not ocr_service.valid_lang("")


def test_site_image_lookup_uses_backend_and_degrades(client, monkeypatch):
    """GET /sites/{id}/image returns the looked-up photo, or empty fields when none is found."""
    from app.services import site_images

    site_id = client.get("/api/v1/sites").json()["items"][0]["id"]
    found = {"image_url": "https://upload.wikimedia.org/x.jpg", "page_url": "https://en.wikipedia.org/wiki/X",
             "title": "X", "source": "Wikipedia"}

    async def fake_found(name):
        return found

    async def fake_none(name):
        return None

    monkeypatch.setattr(site_images, "get_site_image", fake_found)
    assert client.get(f"/api/v1/sites/{site_id}/image").json()["image_url"] == found["image_url"]

    monkeypatch.setattr(site_images, "get_site_image", fake_none)
    assert client.get(f"/api/v1/sites/{site_id}/image").json() == {
        "image_url": None, "page_url": None, "title": None, "source": None}

    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/api/v1/sites/{missing}/image").status_code == 404


def test_a_craft_has_no_3d_view_but_a_building_does():
    from types import SimpleNamespace

    from app.routes.landmarks import _record

    def site(kind):
        return SimpleNamespace(id="x", name="n", lat=1.0, lng=2.0, site_type=kind, era="e", state="s", description="d")

    assert _record(site("craft"), None, None)["has_3d"] is False
    assert _record(site("stepwell"), None, None)["has_3d"] is True
    real = SimpleNamespace(sha256="a" * 64, width_metres=5, bearing=0, credit="c", license="l", source_url="", accuracy="a")
    assert _record(site("craft"), None, real)["has_3d"] is True


def test_site_gallery_returns_credited_photos_or_an_empty_list(client, monkeypatch):
    from app.services import site_images

    site_id = client.get("/api/v1/sites").json()["items"][0]["id"]
    photo = {"image_url": "https://upload.wikimedia.org/x.jpg", "page_url": "https://commons.wikimedia.org/wiki/File:X.jpg",
             "title": "X", "credit": "A. Photographer", "license": "CC BY-SA 4.0"}

    async def found(name, limit=8):
        return [photo]

    async def none(name, limit=8):
        return []

    monkeypatch.setattr(site_images, "get_site_gallery", found)
    assert client.get(f"/api/v1/sites/{site_id}/images").json() == {"photos": [photo]}
    monkeypatch.setattr(site_images, "get_site_gallery", none)
    assert client.get(f"/api/v1/sites/{site_id}/images").json() == {"photos": []}
    assert client.get("/api/v1/sites/00000000-0000-0000-0000-000000000000/images").status_code == 404


def test_gallery_only_keeps_free_licensed_photos_that_name_the_place():
    import asyncio

    from app.services import site_images

    assert site_images._tokens("Rani ki Vav") == ["rani", "vav"]

    class Resp:
        def raise_for_status(self): pass
        def json(self):
            def page(i, title, lic):
                return {"index": i, "title": "File:" + title, "imageinfo": [{"mime": "image/jpeg", "thumburl": "https://x/" + title,
                        "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": "<a>Ann</a>"}}}]}
            return {"query": {"pages": {"1": page(1, "Rani ki vav front.jpg", "CC BY-SA 4.0"),
                                        "2": page(2, "Rani ki vav fair use.jpg", "Fair use"),
                                        "3": page(3, "Some other tank.jpg", "CC BY 4.0")}}}

    class Client:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, *a, **k): return Resp()

    original = site_images.httpx.AsyncClient
    site_images.httpx.AsyncClient = Client
    try:
        photos = asyncio.run(site_images._gallery_lookup("Rani ki Vav"))
    finally:
        site_images.httpx.AsyncClient = original
    assert [p["title"] for p in photos] == ["Rani ki vav front"]
    assert photos[0]["credit"] == "Ann" and photos[0]["license"] == "CC BY-SA 4.0"


def test_tour_and_read_aloud_assets_are_served_and_wired(client):
    for path in ("/tour.js", "/listen.js", "/nav.js", "/theme.css"):
        assert client.get(path).status_code == 200, path
    assert b"/tour.js" in client.get("/nav.js").content                       # every page loads the tour
    assert b"data-start-tour" in client.get("/guide.html").content and b"data-start-tour" in client.get("/nav.js").content  # the guide can start it
    assert b"listen.js" in client.get("/").content and b"listen.js" in client.get("/ask.html").content
    assert b"Take the tour" in client.get("/nav.js").content


def test_reconstruction_manifest_links_point_clouds_and_credits(client):
    import json
    from pathlib import Path

    from app.routes.landmarks import reconstruction_for

    root = Path(__file__).resolve().parents[1] / "frontend" / "assets" / "reconstructions"
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert {"Taj Mahal", "Rani ki Vav"} <= set(manifest)
    for name, entry in manifest.items():
        found = reconstruction_for(name)
        assert found and found["view_url"] == f"/reconstruction.html?name={entry['slug']}"
        assert 0 < entry["photos_used"] <= entry["photos_total"]
        assert (root / entry["slug"] / "points.ply").stat().st_size > 1_000_000
        assert client.get(found["points"]).status_code == 200
        assert client.get(found["credits"]).status_code == 200
    assert reconstruction_for("A place with no reconstruction") is None
    assert client.get("/reconstruction.html").status_code == 200


def test_ask_citation_carries_the_monument_link_for_claims():
    from app.services.ask import citation

    passage = {"n": 1, "kind": "claim", "evidence": "reviewed claim", "id": "c1", "title": "Rani ki Vav",
               "text": "t", "url": "/claim.html?id=c1", "site_url": "/index.html?site=s1"}
    assert citation(passage)["site_url"] == "/index.html?site=s1"
    del passage["site_url"]
    assert "site_url" not in citation(passage)


def test_interface_language_switch_is_wired_and_translations_cover_both_languages(client):
    assert b"lang-select" in client.get("/nav.js").content and b"/i18n.js" in client.get("/nav.js").content
    full = client.get("/i18n.js").content.decode("utf-8")
    source = full.split("  /* ---- more strings")[0]          # the main dictionary
    extra = "  /* ---- more strings" + full.split("  /* ---- more strings")[1]
    hi, gu = source.split("    gu: {")[0], "    gu: {" + source.split("    gu: {")[1]
    import re

    keys = lambda block: set(re.findall(r"'([^']+)':", block))
    # the extra strings (MORE) and the state names are complete in both languages too
    more_hi = extra.split("  var MORE = {")[1].split("'gu': {")[0] + extra.split("Object.assign(MORE.hi")[1].split("Object.assign(MORE.gu")[0]
    more_gu = extra.split("  var MORE = {")[1].split("'gu': {")[1].split("  Object.assign(MORE.hi")[0] + extra.split("Object.assign(MORE.gu")[1].split("['hi', 'gu']")[0]
    assert keys(more_hi) - {"hi"} == keys(more_gu) - {"gu"}, keys(more_hi) ^ keys(more_gu)
    states_hi, states_gu = extra.split("  var STATES = {")[1].split("  var MORE")[0].split("'gu': {")
    assert keys(states_hi) - {"hi"} == keys(states_gu)
    # Every English string translated into Hindi is translated into Gujarati too, and the other way round.
    only_hi, only_gu = keys(hi) - keys(gu), keys(gu) - keys(hi)
    assert not only_gu, only_gu
    assert not {k for k in only_hi if not k.startswith(("T = ", "hi"))}, only_hi


def test_front_page_is_the_map_and_the_3d_pilot_is_one_click_away(client):
    from pathlib import Path

    frontend = Path(__file__).resolve().parents[1] / "frontend"
    assert client.get("/").content == (frontend / "index.html").read_bytes()
    assert client.get("/index.html").content == (frontend / "index.html").read_bytes()
    assert client.get("/explore.html").content == (frontend / "explore.html").read_bytes()
    assert b"/nav.js" in client.get("/").content                  # the shared top bar is on the map
    assert b"/3d.html" in client.get("/nav.js").content          # and the 3D menu opens the 3D page
    assert b"/explore.html" in client.get("/3d.html").content     # which links to the 3D pilot


def test_then_now_pairs_are_freely_licensed_and_credited(client):
    import json
    from pathlib import Path

    pairs = json.loads((Path(__file__).resolve().parents[1] / "frontend" / "assets" / "then_now.json").read_text(encoding="utf-8"))
    assert {"Taj Mahal", "Qutb Minar", "Somnath Temple"} <= set(pairs)
    for name, pair in pairs.items():
        for side in ("old", "new"):
            photo = pair[side]
            assert photo["image_url"].startswith(("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")), (name, side)
            assert photo["page_url"].startswith("https://commons.wikimedia.org/wiki/File:"), (name, side)
            assert photo["credit"] and photo["license"], (name, side)
        assert pair["old"]["license"].lower().startswith(("public domain", "pd", "cc0")), name   # the old photo is out of copyright
    items = client.get("/api/v1/sites").json()["items"]
    if items:
        assert client.get(f"/api/v1/sites/{items[0]['id']}/then-now").status_code in (200, 404)
    assert client.get("/api/v1/sites/00000000-0000-0000-0000-000000000000/then-now").status_code == 404


def test_guide_has_a_qr_code_for_phones_and_the_new_reading_tools_are_served(client):
    assert b"qr-live.svg" in client.get("/guide.html").content
    svg = client.get("/assets/qr-live.svg")
    assert svg.status_code == 200 and b"<svg" in svg.content
    for path in ("/compare.js", "/contribute.js", "/reconstruction.js", "/assets/then_now.json"):
        assert client.get(path).status_code == 200, path


def test_heritage_registry_only_holds_official_google_embeds_at_the_right_place(client):
    import importlib.util
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("check_heritage_views", root / "scripts" / "check_heritage_views.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)

    registry = json.loads((root / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))
    assert check.problems(registry) == []                       # everything shipped passes
    assert "Rani ki Vav" in registry and registry["Rani ki Vav"]["has_360"] is True

    good = registry["Rani ki Vav"]["street_view_embed"]
    base = {"lat": 23.8589, "lng": 72.1017, "has_360": True, "street_view_embed": good}
    assert check.problems({"Rani ki Vav": base}) == []
    # a panorama of somewhere else under this monument is refused
    assert any("m from the monument" in p for p in check.problems({"Rani ki Vav": {**base, "lat": 23.0, "lng": 72.5}}))
    # only official share-generated embeds are accepted
    assert check.problems({"X": {**base, "street_view_embed": "https://evil.example/maps/embed?pb=!1d1"}})
    assert check.problems({"X": {**base, "street_view_embed": "https://www.google.com/maps/@23.8,72.1,3a,75y"}})
    assert check.problems({"X": {**base, "street_view_embed": good + '"onload="alert(1)'}})
    # claims need a URL behind them
    assert check.problems({"X": {"lat": 1.0, "lng": 1.0, "has_360": True}})
    assert check.problems({"X": {**base, "invented_field": 1}})
    assert client.get("/heritage.html").status_code == 200 and client.get("/heritage.js").status_code == 200
    assert b"/heritage.html" in client.get("/nav.js").content or b"heritage.html" in client.get("/nav.js").content


def test_heritage_registry_accepts_several_checked_viewpoints():
    import importlib.util
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("check_heritage_views", root / "scripts" / "check_heritage_views.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    good = json.loads((root / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))["Rani ki Vav"]["street_view_embed"]
    base = {"lat": 23.8589, "lng": 72.1017, "has_360": True, "street_view_embed": good}
    two = {**base, "street_views": [{"label": "Entrance", "embed": good, "has_walk": True}, {"label": "Well", "embed": good, "has_walk": None}]}
    assert check.problems({"Rani ki Vav": two}) == []
    far = {**base, "lat": 23.0, "lng": 72.5}
    assert any("viewpoint 1" in p for p in check.problems({"X": {**far, "street_views": [{"label": "Entrance", "embed": good}]}}))
    assert check.problems({"X": {**base, "street_views": [{"label": "A", "embed": "https://evil.example/x"}]}})
    assert check.problems({"X": {**base, "street_views": [{"label": "A", "embed": good, "extra": 1}]}})


def test_heritage_batch_file_is_parsed_into_headed_blocks():
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("import_heritage_batch", root / "scripts" / "import_heritage_batch.py")
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    text = "# comment\n\nAdalaj Stepwell | Entrance | walk=yes\n<iframe src=\"https://www.google.com/maps/embed?pb=!1\"></iframe>\n\nModhera | map\n<iframe src=\"x\"></iframe>\n"
    parsed = list(batch.blocks(text))
    assert [h for h, _ in parsed] == ["Adalaj Stepwell | Entrance | walk=yes", "Modhera | map"]
    assert parsed[0][1].startswith("<iframe")


def test_heritage_registry_checks_mapillary_viewpoints():
    import importlib.util
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("check_heritage_views", root / "scripts" / "check_heritage_views.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    registry = json.loads((root / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))
    name = "Amritavarshini Vav"
    entry = registry[name]
    assert check.problems({name: entry}) == []
    point = next(p for p in entry["street_views"] if p.get("provider") == "mapillary")

    def with_point(**changes):
        return {name: {**entry, "street_views": [{**point, **changes}]}}

    assert any("m from the monument" in p for p in check.problems(with_point(lat=23.5, lng=72.9)))     # photo taken somewhere else
    assert check.problems(with_point(image_key="abc"))                                                  # not a numeric id
    assert check.problems(with_point(embed="https://evil.example/"))                                    # no free-form embed here
    assert check.problems(with_point(lat=None))


def test_mapillary_search_keeps_only_nearby_spaced_360_photos():
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("find_mapillary", root / "scripts" / "find_mapillary.py")
    finder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(finder)
    centre = (23.0, 72.0)

    def photo(identifier, dlat, pano=True, user="asha"):
        return {"id": identifier, "is_pano": pano, "geometry": {"coordinates": [72.0, 23.0 + dlat]}, "creator": {"username": user}}

    images = [photo("11111111", 0.0010), photo("22222222", 0.00105), photo("33333333", 0.0020), photo("44444444", 0.0008, pano=False),
              photo("55555555", 0.0100), photo("abc", 0.0005), {"id": "66666666", "is_pano": True}]
    chosen = finder.pick(images, centre, radius=250, limit=3, gap=40)
    assert [c["id"] for c in chosen] == ["11111111", "33333333"]       # the 5 m neighbour, flat photo, far photo, bad id and no-position are dropped
    assert chosen[0]["distance"] == 111 and chosen[0]["creator"] == "asha"
    assert finder.pick(images, centre, radius=250, limit=1, gap=40)[0]["id"] == "11111111"
    assert finder.pick([], centre, 250, 3, 40) == []


def test_360_tours_page_is_served_linked_and_lists_only_registered_monuments(client):
    import json
    from pathlib import Path

    assert client.get("/tours.html").status_code == 200 and client.get("/tours.js").status_code == 200
    assert b"tours.html" in client.get("/nav.js").content
    registry = json.loads((Path(__file__).resolve().parents[1] / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))
    assert sum(1 for e in registry.values() if e.get("has_360")) >= 20          # the Gujarat set is registered
    assert all(e.get("street_view_embed") or e.get("street_views") for e in registry.values() if e.get("has_360"))


def test_database_addresses_from_hosted_providers_are_understood():
    from app.core.config import Settings

    neon = Settings(DATABASE_URL="postgresql://u:p@ep-x.us-east-2.aws.neon.tech/db?sslmode=require&channel_binding=require")
    assert neon.DATABASE_URL.startswith("postgresql+asyncpg://") and "sslmode" not in neon.DATABASE_URL
    assert "channel_binding" not in neon.DATABASE_URL and neon.DB_SSL is True and neon.is_postgres
    supabase = Settings(DATABASE_URL="postgres://u:p@db.abc.supabase.co:5432/postgres")
    assert supabase.DATABASE_URL.startswith("postgresql+asyncpg://") and supabase.DB_SSL is True
    assert Settings(DATABASE_URL="postgresql+asyncpg://v:v@localhost:5432/v").DB_SSL is False      # local Postgres has no TLS
    assert Settings(DATABASE_URL="postgresql+asyncpg://v:v@db:5432/v").DB_SSL is False             # docker compose service name
    assert Settings(DATABASE_URL="postgres://u:p@h.example.com/db", DB_SSL=False).DB_SSL is False  # can be switched off
    assert Settings(DATABASE_URL="postgres://u:p@h.example.com/db", USE_POSTGIS=False).use_postgis is False
    sqlite = Settings(DATABASE_URL="sqlite+aiosqlite:///./x.db")
    assert not sqlite.is_postgres and not sqlite.use_postgis and sqlite.DATABASE_URL == "sqlite+aiosqlite:///./x.db"


def test_satellite_tiles_are_proxied_cached_capped_and_safe(client, monkeypatch, tmp_path):
    from pydantic import SecretStr

    from app.routes import tiles

    tiles.reset()
    monkeypatch.setattr(tiles, "CACHE_DIR", tmp_path / "tiles")
    monkeypatch.setattr(tiles.settings, "MAPTILER_KEY", SecretStr(""))
    assert client.get("/api/v1/tiles/status").json()["satellite"] is False
    assert client.get("/api/v1/tiles/satellite/17/1/1").status_code == 404                  # not set up: an empty tile, not an error page

    monkeypatch.setattr(tiles.settings, "MAPTILER_KEY", SecretStr("test-key"))
    calls = []

    class FakeResponse:
        status_code, content = 200, b"jpeg-bytes"

    class FakeClient:
        is_closed = False
        async def get(self, url, params=None):
            calls.append((url, params))
            return FakeResponse()

    monkeypatch.setattr(tiles, "shared_client", lambda: FakeClient())
    assert client.get("/api/v1/tiles/status").json()["satellite"] is True
    first = client.get("/api/v1/tiles/satellite/17/93949/54000")
    assert first.status_code == 200 and first.content == FakeResponse.content and first.headers["content-type"] == "image/jpeg"
    assert first.headers["cache-control"] == "public, max-age=604800"                        # a week in the browser
    assert client.get("/api/v1/tiles/satellite/17/93949/54000").status_code == 200
    assert len(calls) == 1                                                                   # the second one came from memory
    assert calls[0][1] == {"key": "test-key"} and "satellite-v2/17/93949/54000.jpg" in calls[0][0]
    assert "test-key" not in str(dict(first.headers))                                        # the key never reaches the browser
    # the tile is on disk, so after a restart (memory emptied) it is still served with no upstream call
    assert (tmp_path / "tiles" / "17" / "93949" / "54000.jpg").read_bytes() == FakeResponse.content
    tiles._memory.clear()
    assert client.get("/api/v1/tiles/satellite/17/93949/54000").content == FakeResponse.content
    assert len(calls) == 1
    assert client.get("/api/v1/tiles/satellite/17/999999/1").status_code == 404              # outside the tile grid
    assert client.get("/api/v1/tiles/satellite/25/1/1").status_code == 404
    monkeypatch.setattr(tiles.settings, "TILES_DAILY", 1)
    assert client.get("/api/v1/tiles/satellite/17/93950/54000").status_code == 204           # daily cap reached: an empty tile
    tiles.reset()


def test_satellite_tile_upstream_failure_is_an_empty_tile_not_a_hang(client, monkeypatch, tmp_path):
    from pydantic import SecretStr

    from app.routes import tiles

    tiles.reset()
    monkeypatch.setattr(tiles, "CACHE_DIR", tmp_path / "tiles")
    monkeypatch.setattr(tiles.settings, "MAPTILER_KEY", SecretStr("test-key"))

    class SlowClient:
        is_closed = False
        async def get(self, url, params=None):
            raise tiles.httpx.ReadTimeout("too slow")

    monkeypatch.setattr(tiles, "shared_client", lambda: SlowClient())
    result = client.get("/api/v1/tiles/satellite/17/93951/54000")
    assert result.status_code == 204 and result.content == b""
    assert not (tmp_path / "tiles").exists()                                                  # nothing half-written is cached
    tiles.reset()


def test_simultaneous_requests_for_one_tile_share_one_upstream_call(client, monkeypatch, tmp_path):
    import asyncio

    from pydantic import SecretStr

    from app.routes import tiles

    tiles.reset()
    monkeypatch.setattr(tiles, "CACHE_DIR", tmp_path / "tiles")
    monkeypatch.setattr(tiles.settings, "MAPTILER_KEY", SecretStr("test-key"))
    calls = []

    class SlowOk:
        status_code, content = 200, b"jpeg"

    class Client:
        is_closed = False
        async def get(self, url, params=None):
            calls.append(url)
            await asyncio.sleep(0.05)
            return SlowOk()

    monkeypatch.setattr(tiles, "shared_client", lambda: Client())

    async def both():
        return await asyncio.gather(tiles.get_tile(17, 5, 5), tiles.get_tile(17, 5, 5), tiles.get_tile(17, 6, 6))

    results = client.portal.call(both)
    assert results == [b"jpeg", b"jpeg", b"jpeg"] and len(calls) == 2                        # two distinct tiles, three requests
    tiles.reset()


# --- readable links, site descriptions and the welcome page ---
def test_site_can_be_found_by_its_readable_name(client, sites):
    found = client.get(f"{API}/sites/slug/rani-ki-vav")
    assert found.status_code == 200 and found.json()["name"] == "Rani ki Vav"
    assert client.get(f"{API}/sites/slug/Rani_ki_Vav").json()["id"] == found.json()["id"]
    assert client.get(f"{API}/sites/slug/no-such-place").status_code == 404


def test_site_description_source_is_returned(client, auth_headers):
    created = client.post(f"{API}/sites", json={**RANI_KI_VAV, "name": "Source Test Vav"}, headers=auth_headers).json()
    assert created["description_source"] is None
    assert client.get(f"{API}/sites/{created['id']}").json()["description_source"] is None


def test_seeded_gujarat_descriptions_are_sourced_and_unreviewed():
    import json
    from pathlib import Path

    rows = json.loads((Path(__file__).resolve().parents[1] / "scripts" / "data" / "site_descriptions.json").read_text(encoding="utf-8"))
    assert len(rows) == 15 and "Rani ki Vav" in {row["name"] for row in rows}
    for row in rows:
        assert len(row["description"]) > 150 and "Unreviewed" in row["source"]


def test_welcome_screen_and_start_here_are_on_the_map_page(client):
    page = client.get("/index.html").text
    assert 'id="intro"' in page and 'id="startHere"' in page and "Explore the map" in page
    assert 'id="btnOcr"' not in page and "languages</dt>" not in page   # clutter removed from the sidebar
    assert "intro=1" in client.get("/nav.js").text                              # the logo reopens the welcome screen


def test_demo_guide_moved_out_of_the_top_bar(client):
    nav = client.get("/nav.js").text
    assert "nav-help" in nav and "'Demo guide', ['/guide.html'" not in nav


# --- round 2: plurals, Ask translation, 3D page, Preserve and the map panel ---
def test_counts_use_the_right_singular_and_plural_in_every_language():
    import json
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    source = Path(__file__).resolve().parents[1] / "frontend" / "i18n.js"
    script = (
        "global.window = {}; global.document = {readyState: 'complete', getElementById: () => null, body: {}, "
        "documentElement: {setAttribute() {}}, addEventListener() {}, dispatchEvent() {}};"
        "global.MutationObserver = class { observe() {} }; global.localStorage = {getItem: () => null, setItem() {}};"
        "global.CustomEvent = class {}; global.requestAnimationFrame = (f) => f();"
        f"require('vm').runInThisContext(require('fs').readFileSync({json.dumps(str(source))}, 'utf8'));"
        "const c = window.VirasatI18n.count;"
        "console.log(JSON.stringify([c(1,'state','en'), c(2,'state','en'), c(0,'site','en'), c(1,'site','en'), c(12,'claim','en'),"
        "c(1,'connection','en'), c(1,'state','gu'), c(2,'state','gu'), c(1,'state','hi'), c(2,'state','hi'), c(1,'entry','en'), c(2,'entry','en')]));"
    )
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got[:6] == ["1 state", "2 states", "0 sites", "1 site", "12 reviewed claims", "1 connection"]
    assert got[6] != got[7] and got[8] == "1 राज्य" and got[9] == "2 राज्य"      # Gujarati has a plural form, Hindi keeps one word
    assert got[10:] == ["1 field entry", "2 field entries"]


def test_connections_page_builds_its_counts_through_the_plural_helper():
    from pathlib import Path

    graph = (Path(__file__).resolve().parents[1] / "frontend" / "graph.js").read_text(encoding="utf-8")
    assert "${c.state} states" not in graph and "VirasatI18n.count" in graph


def test_ask_adds_an_english_translation_under_a_hindi_source(client, monkeypatch):
    from app.routes import ask as ask_route

    async def fake_answer(db, question, site=None):
        return {"question": question, "language": "en", "answer": "It has seven levels [1].", "grounded": True,
                "citations": [{"n": 1, "title": "Rani ki Vav", "kind": "claim", "text": "रानी की वाव में सात मंज़िलें हैं।", "url": "/x"},
                              {"n": 2, "title": "Rani ki Vav", "kind": "site", "text": "A seven-storey stepwell.", "url": "/y"}]}

    async def fake_translate(text, engine="free"):
        return {"source": "hi", "translation": "Rani ki Vav has seven levels.", "provider": "test"}

    monkeypatch.setattr(ask_route.ask_service, "answer", fake_answer)
    monkeypatch.setattr(ask_route.translation, "to_english", fake_translate)
    cited = client.post(f"{API}/ask", json={"question": "How many levels does it have?"}).json()["citations"]
    assert cited[0]["translation"] == "Rani ki Vav has seven levels."
    assert "translation" not in cited[1]                     # English sources are not translated


def test_ask_does_not_translate_when_the_question_is_not_english(client, monkeypatch):
    from app.routes import ask as ask_route

    async def fake_answer(db, question, site=None):
        return {"question": question, "language": "hi", "answer": "x [1]", "grounded": True,
                "citations": [{"n": 1, "title": "t", "kind": "claim", "text": "रानी की वाव", "url": "/x"}]}

    monkeypatch.setattr(ask_route.ask_service, "answer", fake_answer)
    assert "translation" not in client.post(f"{API}/ask", json={"question": "रानी की वाव कहाँ है?"}).json()["citations"][0]


def test_3d_page_leads_with_the_two_reconstructions(client):
    page = client.get("/3d.html").text
    assert page.index("Rani ki Vav: reconstructed from 168 photos") < page.index("Taj Mahal: reconstructed from 102 photos") < page.index("Old Ahmedabad walk")
    assert "Experimental" in page and "/reconstruction.html?name=rani-ki-vav" in page and "/explore.html" in page
    tour = client.get("/tour.js").text
    assert "/reconstruction.html?name=rani-ki-vav" in tour and tour.index("reconstruction.html") < tour.index("'/guide.html'")


def test_preserve_leads_with_the_demo_button_and_hides_developer_text_in_demo(client):
    page = client.get("/preserve.html").text
    assert page.index("preserve-demo-btn") < page.index('name="email"')                 # demo first, the form second
    assert "Upload → Extract" not in page and "Walk in 3D" not in page                  # the extra header lines are gone
    assert 'id="preserve-steps"' in page and 'id="preserve-dev"' in page and "AI reading is off in this demo" in page
    assert "isDemo" in client.get("/preserve.js").text


def test_map_panel_has_no_duplicate_facts_and_orders_actions():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "frontend" / "app.js").read_text(encoding="utf-8")
    assert "class: 'facts'" not in js                                                    # the grid that repeated the labels is gone
    assert "tour: 1, reco: 2, earth: 3, model: 4, graph: 5" in js
    assert "title: 'Copy link'" in js and "dr-share" in js


def test_site_timeline_lists_dates_from_the_description_oldest_first(client, auth_headers):
    created = client.post(f"{API}/sites", json={**RANI_KI_VAV, "name": "Timeline Test Vav",
                          "description": "Repaired in 1890. First built in the 11th century, enlarged in 1063."}, headers=auth_headers).json()
    events = client.get(f"{API}/sites/{created['id']}/timeline").json()["events"]
    assert [e["year"] for e in events] == [1001, 1063, 1890]
    assert all(e["source"] == "description" and e["quote"] for e in events)
    assert client.get(f"{API}/sites/00000000-0000-0000-0000-000000000000/timeline").status_code == 404


def test_monument_passport_gathers_one_page_with_qr_codes(client, auth_headers, monkeypatch):
    from app.routes import passport as passport_route

    async def no_photo(name):
        return None

    monkeypatch.setattr(passport_route.site_images, "get_site_image", no_photo)
    created = client.post(f"{API}/sites", json={**RANI_KI_VAV, "name": "Passport Test Vav",
                          "description": "Built in the 11th century and repaired in 1890."}, headers=auth_headers).json()
    by_id = client.get(f"{API}/passport/{created['id']}").json()
    by_name = client.get(f"{API}/passport/passport-test-vav").json()
    assert by_id["name"] == by_name["name"] == "Passport Test Vav" and by_id["slug"] == "passport-test-vav"
    assert [e["year"] for e in by_id["timeline"]] == [1001, 1890]
    keys = [link["key"] for link in by_id["links"]]
    assert keys[0] == "map" and keys[-1] == "earth"
    # printed codes use the public site and the readable name, so they open on any phone and on any server
    assert by_id["links"][0]["url"].startswith("https://") and by_id["links"][0]["url"].endswith("site=passport-test-vav")
    assert all(link["qr"].startswith("<svg") for link in by_id["links"])
    assert client.get(f"{API}/passport/no-such-monument").status_code == 404


def test_passport_names_rani_ki_vav_in_hindi_and_gujarati():
    from app.routes.passport import names_in_scripts

    names = names_in_scripts("Rani ki Vav")
    assert names["hi"] == "रानी की वाव" and names["gu"].startswith("રા")


def test_script_switch_turns_devanagari_into_gujarati_and_back():
    import json
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    source = Path(__file__).resolve().parents[1] / "frontend" / "script.js"
    script = ("global.window = {};"
              f"require('vm').runInThisContext(require('fs').readFileSync({json.dumps(str(source))}, 'utf8'));"
              "const S = window.VirasatScript;"
              "const hi = 'रानी की वाव, पाटन। ज़मीन ११'; const gu = S.toGujarati(hi);"
              "console.log(JSON.stringify([gu, S.toDevanagari(gu), S.scriptOf(hi), S.scriptOf(gu), S.scriptOf('English only')]));")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.returncode == 0, out.stderr
    gu, back, a, b, c = json.loads(out.stdout.strip().splitlines()[-1])
    assert gu.startswith("રાની કી વાવ, પાટન।")              # letters change, the shared danda stays
    assert "જ઼મીન" in gu and "૧૧" in gu                        # dotted letters and digits carry over
    assert back.startswith("रानी की वाव, पाटन।")                 # and back again, unchanged
    assert (a, b, c) == ("hi", "gu", None)


def test_reading_accuracy_results_are_published_with_their_test_pages(client):
    import json
    from pathlib import Path

    frontend = Path(__file__).resolve().parents[1] / "frontend"
    data = json.loads((frontend / "assets" / "ocr_accuracy.json").read_text(encoding="utf-8"))
    assert {r["language"] for r in data["results"]} == {"Hindi", "Gujarati", "English"}
    assert {r["condition_key"] for r in data["results"]} == {"clean", "aged", "tilted", "lowres"}
    for row in data["results"]:
        assert 0 <= row["character_accuracy"] <= 100 and 0 <= row["word_accuracy"] <= 100
        assert (frontend / row["image"].lstrip("/")).exists()          # every number comes with the page it was measured on
    assert "Not handwritten" in data["note"]                             # the page says what was and was not tested
    assert client.get("/accuracy.html").status_code == 200


def test_reading_accuracy_scoring_counts_errors_correctly():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("measure_ocr", Path(__file__).resolve().parents[1] / "scripts" / "measure_ocr.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.score("रानी की वाव", "रानी की वाव") == {"character_accuracy": 100.0, "word_accuracy": 100.0}
    one_wrong = module.score("abcdefghij", "abcdefghiX")
    assert one_wrong["character_accuracy"] == 90.0 and one_wrong["word_accuracy"] == 0.0
    assert module.edit_distance("kitten", "sitting") == 3


def test_wikipedia_descriptions_are_credited_and_matched_to_the_right_article():
    import json
    from pathlib import Path

    rows = json.loads((Path(__file__).resolve().parents[1] / "scripts" / "data" / "wikipedia_descriptions.json").read_text(encoding="utf-8"))
    assert len(rows) >= 90
    by_name = {row["name"]: row for row in rows}
    for row in rows:
        assert "CC BY-SA 4.0" in row["source"] and row["url"].startswith("https://en.wikipedia.org/")
        assert "not yet reviewed" in row["source"] and 80 <= len(row["description"]) <= 520
        assert "ː" not in row["description"] and "Hindustani:" not in row["description"]     # pronunciations removed
    assert by_name["Taj Mahal"]["title"] == "Taj Mahal"                                    # not "Black Taj Mahal"
    assert by_name["Agra Fort"]["title"] == "Agra Fort"                                    # not the city of Agra
    assert by_name["Mecca Masjid"]["title"].startswith("Makkah Masjid")
    assert "Patan Patola Weaving" not in by_name                                           # no article: no guess


def test_wikipedia_matching_rejects_town_articles_and_compares_spellings():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("wiki", Path(__file__).resolve().parents[1] / "scripts" / "import_wikipedia_descriptions.py")
    wiki = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wiki)
    assert wiki.spelling("Jama Masjid, Mumbai") == wiki.spelling("Jama Mosque, Mumbai")
    assert wiki.TOWN_ARTICLE.search("Modhera is a village in Mehsana district")
    assert not wiki.TOWN_ARTICLE.search("The Sun Temple is a Hindu temple")
    assert wiki.trim("The Taj Mahal ( TAHJ mə-HAHL; Hindustani: [t̪ɑːd͡ʒ]) is a mausoleum.") == "The Taj Mahal is a mausoleum."


def test_every_library_the_app_imports_is_in_requirements():
    """A library installed on a laptop but missing from requirements.txt makes the live deploy fail to start."""
    import ast
    import re
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    listed = {re.split(r"[<>=\[ ;]", line.strip(), maxsplit=1)[0].lower().replace("_", "-")
              for line in (root / "requirements.txt").read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")}
    pip_name = {"PIL": "pillow", "sklearn": "scikit-learn", "pydantic_settings": "pydantic-settings", "jose": "python-jose",
                "multipart": "python-multipart", "dotenv": "python-dotenv", "jwt": "pyjwt", "yaml": "pyyaml"}
    optional = {"sentence_transformers", "h2", "adaption"}  # imported only when present or configured
    pip_name.update({"numpy": "scikit-learn", "starlette": "fastapi"})   # installed with the library they belong to
    missing = set()
    for path in (root / "app").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else []
            for name in names:
                top = name.split(".")[0]
                if top == "app" or top in sys.stdlib_module_names or top in optional:
                    continue
                if pip_name.get(top, top).lower().replace("_", "-") not in listed:
                    missing.add(f"{top} ({path.relative_to(root)})")
    assert not missing, f"add these to requirements.txt: {sorted(missing)}"


def test_ask_page_explains_when_the_archive_has_no_answer(client):
    page = client.get("/ask.html").text
    assert 'id="ask-none"' in page and "The archive has no record that answers this." in page
    assert "showNearest" in client.get("/ask.js").text          # and offers the closest places it does know


def test_360_viewer_lets_visitors_move_between_spots():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "frontend" / "heritage.js").read_text(encoding="utf-8")
    assert "stepControls(mode)" in js and "hx-step-" in js and "hx-plan" in js          # arrows and the plan of spots
    assert "ArrowRight" in js                                                            # keyboard too
    import json
    views = json.loads((Path(__file__).resolve().parents[1] / "frontend" / "assets" / "heritage_views.json").read_text(encoding="utf-8"))
    assert len(views["Adalaj Stepwell"]["street_views"]) >= 4


def test_aerial_view_links_to_the_360_spots():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "frontend" / "heritage.js").read_text(encoding="utf-8")
    assert "spotMarkers()" in js and "Tour the spots" in js and "Fly around" in js     # fly between the spots from above
    assert "show('360', true)" in js and "Fly up" in js                                 # land in 360°, and go back up


def test_story_player_is_built_from_the_monuments_own_records(client):
    page = client.get("/story.html")
    assert page.status_code == 200 and 'id="st-stage"' in page.text
    js = client.get("/story.js").text
    for source in ("/images", "/timeline", "/claims?site_id=", "SpeechSynthesisUtterance"):
        assert source in js                                  # photos, dates, approved facts, and the browser's own voice
    assert "Approved fact" in js and "see the page" in js    # facts say where they come from
    assert "/story.html?site=" in (__import__("pathlib").Path(__file__).resolve().parents[1] / "frontend" / "app.js").read_text(encoding="utf-8")


def test_story_script_comes_from_the_records_and_uses_matching_recordings_only(client, auth_headers, monkeypatch, tmp_path):
    import json

    from app.routes import story as story_route

    created = client.post(f"{API}/sites", json={**RANI_KI_VAV, "name": "Story Test Vav",
                          "description": "A stepwell built in 1063. It has seven levels of carvings."}, headers=auth_headers).json()
    monkeypatch.setattr(story_route, "NARRATION", tmp_path)
    story = client.get(f"{API}/story/story-test-vav").json()
    kinds = [s["kind"] for s in story["scenes"]]
    assert kinds[0] == "title" and story["scenes"][0]["say"].startswith("Story Test Vav")
    assert [s["say"] for s in story["scenes"][1:3]] == ["A stepwell built in 1063.", "It has seven levels of carvings."]
    assert all(s["audio"] is None for s in story["scenes"]) and story["voice"] is None      # nothing recorded yet

    # a recording made from the same words is used; one made from different words is not
    second = story["scenes"][1]
    (tmp_path / "story-test-vav").mkdir()
    (tmp_path / "story-test-vav" / "01.mp3").write_bytes(b"ID3fake")
    (tmp_path / "story-test-vav" / "02.mp3").write_bytes(b"ID3fake")
    (tmp_path / "manifest.json").write_text(json.dumps({"story-test-vav": {"voice": "Test voice", "scenes": [
        {"key": second["key"], "file": "01.mp3"}, {"key": "0000000000000000", "file": "02.mp3"}]}}), encoding="utf-8")
    story = client.get(f"{API}/story/{created['id']}").json()
    assert story["scenes"][1]["audio"] == "/assets/narration/story-test-vav/01.mp3" and story["voice"] == "Test voice"
    assert [s["audio"] for s in story["scenes"]].count(None) == len(story["scenes"]) - 1
    assert client.get(f"{API}/story/no-such-monument").status_code == 404


def test_story_fills_to_about_a_minute_and_a_half_from_credited_article_text():
    from types import SimpleNamespace
    from app.routes import story as story_route
    site = SimpleNamespace(name="Test Vav", district="Patan", state="Gujarat", century=11, era="Solanki",
                           description="A stepwell built in 1063. It has seven levels of carvings.", description_source=None, folklore=None)
    fact = SimpleNamespace(id=1, statement="दीवारों पर मूर्तियाँ हैं।", unit_kind="page", unit_number=2)
    more = {"source": 'Wikipedia, "Test Vav", CC BY-SA 4.0', "url": "https://en.wikipedia.org/wiki/Test_Vav",
            "sentences": [" ".join(f"w{i}x{j}" for j in range(12)) + "." for i in range(30)]}
    scenes = story_route.build_scenes(site, [], [fact], more)
    words = sum(len(s["say"].split()) for s in scenes)
    assert story_route.MIN_WORDS <= words <= story_route.MAX_WORDS
    assert all(story_route.english(s["say"]) for s in scenes)                  # the Hindi fact is not read in the English story
    extra = [s for s in scenes if s["chapter"] == "More of the story"]
    assert extra and all(s["source"].endswith("CC BY-SA 4.0") and s["link"] == more["url"] for s in extra)
    assert len(story_route.build_scenes(site, [], [], None)) == 3                # no article: the story stays short, nothing invented


def test_sites_list_is_paged(client):
    first = client.get(f"{API}/sites?limit=2").json()
    assert len(first["items"]) <= 2 and first["limit"] == 2 and first["offset"] == 0
    if first["total"] > 2:
        second = client.get(f"{API}/sites?limit=2&offset=2").json()
        assert second["total"] == first["total"] and {s["id"] for s in second["items"]}.isdisjoint({s["id"] for s in first["items"]})
    assert client.get(f"{API}/sites?limit=501").status_code == 422


def test_login_is_rate_limited_per_visitor(client, monkeypatch):
    from app.core import rate_limit
    monkeypatch.setattr(rate_limit, "ENABLED", True)
    rate_limit.reset()
    try:
        wrong = {"email": "nobody@example.com", "password": "wrong-password"}
        codes = [client.post(f"{API}/auth/login", json=wrong, headers={"CF-Connecting-IP": "203.0.113.9"}).status_code for _ in range(7)]
        assert codes[:5] == [401] * 5 and codes[5:] == [429, 429]
        blocked = client.post(f"{API}/auth/login", json=wrong, headers={"CF-Connecting-IP": "203.0.113.9"})
        assert blocked.json()["error"]["code"] == "TOO_MANY_REQUESTS" and int(blocked.headers["Retry-After"]) >= 1
        # another visitor, or another account from the same address (people on one Wi-Fi), is not affected
        assert client.post(f"{API}/auth/login", json=wrong, headers={"CF-Connecting-IP": "203.0.113.10"}).status_code == 401
        other = {"email": "someone-else@example.com", "password": "wrong-password"}
        assert client.post(f"{API}/auth/login", json=other, headers={"CF-Connecting-IP": "203.0.113.9"}).status_code == 401
    finally:
        rate_limit.reset()


def test_security_headers_and_csp_allow_only_known_inline_scripts(client):
    import base64, hashlib, re
    response = client.get("/landmarks.html")
    csp = response.headers["Content-Security-Policy"]
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN" and response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "object-src 'none'" in csp and "frame-src https://www.google.com" in csp and "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    importmap = re.search(r"<script type=\"importmap\">(.*?)</script>", response.text, re.S).group(1)
    assert "'sha256-" + base64.b64encode(hashlib.sha256(importmap.encode()).digest()).decode() + "'" in csp
    assert "Content-Security-Policy" not in client.get("/docs").headers                     # FastAPI's own docs page
    pages = (__import__("pathlib").Path(__file__).resolve().parents[1] / "frontend").glob("*.html")
    assert not [p.name for p in pages if re.search(r"\son(click|load|error|change|submit)=", p.read_text(encoding="utf-8"))]


def test_tour_cards_never_show_an_empty_box(client):
    js = client.get("/tours.js").text
    assert "tr-ph-mark" in js and "360°" in js


def test_story_sentences_never_break_inside_numbers_or_abbreviations():
    from app.routes.story import sentences
    assert sentences("It lies 7 kilometres (4.3 mi) south-west of Ahmedabad. It was built in 1451.") == [
        "It lies 7 kilometres (4.3 mi) south-west of Ahmedabad.", "It was built in 1451."]
    assert sentences("Compare the Minaret of Jam, of c. 1190, built earlier. Shah Jahan (r. 1628–1658) built it.") == [
        "Compare the Minaret of Jam, of c. 1190, built earlier.", "Shah Jahan (r. 1628–1658) built it."]
    assert len(sentences("सोलंकी काल की यह वाव सात मंज़िला है। यहाँ पानी का संग्रह होता था।")) == 2


def test_ask_about_one_monument_uses_only_its_records(client, monkeypatch):
    from app.services import ask as ask_service, gemini_client
    seen = {}

    async def fake_generate(parts, **_):
        seen["prompt"] = parts[0]["text"]
        return "It is a stepwell in Gujarat [1]."
    monkeypatch.setattr(gemini_client, "generate", fake_generate)
    ask_service._cache.clear()
    sites = client.get(f"{API}/sites?limit=500").json()["items"]
    target, other = sites[0], sites[1]
    r = client.post(f"{API}/ask", json={"question": "Who built it?", "site": target["id"]}).json()
    assert r["grounded"] and r["site"]["name"] == target["name"] and r["citations"][0]["title"] == target["name"]
    assert f"about the monument {target['name']}" in seen["prompt"] and f"{other['name']}:" not in seen["prompt"]
    assert client.post(f"{API}/ask", json={"question": "Who built it?", "site": "no-such-monument"}).status_code == 404
    assert "askBox" in (__import__("pathlib").Path(__file__).resolve().parents[1] / "frontend" / "app.js").read_text(encoding="utf-8")


def test_dashboard_views_are_plain_sql_without_secrets():
    from app.db import dashboard_views as d
    assert set(d.VIEWS) == set(d.VIEW_NOTES) and "live_activity" in d.VIEWS and "summary" in d.VIEWS
    for name, sql in d.VIEWS.items():
        assert "{" not in sql, name                                  # every placeholder was filled in
        shown = sql.replace("octet_length(i.data)", "")               # the size of a file is fine, its contents are not
        assert "hashed_password" not in sql and ".data" not in shown and "original" not in sql.replace("public_original", ""), name
    assert d.quote("it's") == "'it''s'"


def test_sign_in_ignores_capitals_in_the_email(client):
    creds = {"name": "Case Test", "email": "case.test@example.com", "password": "case-test-password"}
    assert client.post(f"{API}/auth/register", json=creds).status_code == 201
    assert client.post(f"{API}/auth/register", json={**creds, "email": "Case.Test@example.com"}).status_code == 409
    login = client.post(f"{API}/auth/login", json={"email": "Case.Test@Example.com", "password": "case-test-password"})
    assert login.status_code == 200 and login.json()["access_token"]
    assert client.post(f"{API}/auth/login", json={"email": "case.test@example.com", "password": "wrong-password"}).status_code == 401
