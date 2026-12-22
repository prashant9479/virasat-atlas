"""Visitor photo contributions: validation, privacy, limits and review."""
import io
import uuid

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.contribution import PhotoContribution
from app.models.user import User
from app.services import contributions as service

API = "/api/v1"


@pytest.fixture(scope="module")
def reviewer_headers(client):
    email, password = "admin@virasat.local", "reviewer-test-password"   # login only accepts the demo accounts

    async def create():
        async with AsyncSessionLocal() as db:
            db.add(User(name="Reviewer", email=email, hashed_password=hash_password(password), role="admin"))
            await db.commit()

    client.portal.call(create)
    login = client.post(f"{API}/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def site_id(client, auth_headers):
    created = client.post(f"{API}/sites", headers=auth_headers, json={
        "name": "Contribution Test Temple", "site_type": "temple", "lat": 23.0, "lng": 72.5, "description": "Test"})
    assert created.status_code == 201, created.text
    return created.json()["id"]


def photo(color=(120, 90, 60), size=(900, 700), exif=False, fmt="JPEG"):
    image = Image.new("RGB", size, color)
    out = io.BytesIO()
    if exif:
        data = Image.Exif()
        data[0x010F] = "Secret Camera Maker"          # Make
        data[0x8825] = {1: "N", 2: (23.0, 1.0, 0.0)}   # a GPS block
        image.save(out, format=fmt, exif=data)
    else:
        image.save(out, format=fmt)
    return out.getvalue()


def send(client, site_id, data, rights=True, name="", filename="p.jpg", headers=None):
    return client.post(f"{API}/sites/{site_id}/contributions", headers=headers or {},
                       files={"file": (filename, data, "image/jpeg")}, data={"rights": str(rights).lower(), "name": name})


@pytest.fixture(autouse=True)
def fresh_limits():
    service.limiter.reset()
    yield
    service.limiter.reset()


def test_a_photo_needs_the_rights_checkbox_and_a_real_image(client, site_id):
    assert send(client, site_id, photo(), rights=False).status_code == 422
    assert send(client, site_id, b"not an image at all").status_code == 422
    assert send(client, site_id, photo(size=(300, 200))).status_code == 422               # too small to help
    assert send(client, str(uuid.uuid4()), photo()).status_code == 404


def test_a_contribution_is_private_counted_and_stripped_of_metadata(client, site_id, reviewer_headers):
    response = send(client, site_id, photo((10, 20, 30), exif=True), name="  Asha Patel  ")
    assert response.status_code == 201 and response.json()["status"] == "pending"
    count = client.get(f"{API}/sites/{site_id}/contributions/count").json()
    assert count["pending"] >= 1 and count["approved"] == 0 and count["goal"] == 80
    # the public cannot see photos or the list; a researcher can
    assert client.get(f"{API}/contributions").status_code in (401, 403)
    listed = client.get(f"{API}/contributions", headers=reviewer_headers).json()["items"]
    mine = next(item for item in listed if item["site_id"] == site_id and item["contributor"] == "Asha Patel")
    image = client.get(f"{API}/contributions/{mine['id']}/image", headers=reviewer_headers)
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg"
    with Image.open(io.BytesIO(image.content)) as stored:
        assert stored.format == "JPEG" and not stored.getexif()      # camera maker and GPS are gone
    assert client.get(f"{API}/contributions/{mine['id']}/image").status_code in (401, 403)


def test_review_changes_the_public_count_and_duplicates_are_refused(client, site_id, reviewer_headers):
    data = photo((200, 10, 10))
    assert send(client, site_id, data).status_code == 201
    assert send(client, site_id, data).status_code == 409                                  # the same photo twice
    pending = client.get(f"{API}/contributions", headers=reviewer_headers).json()["items"]
    target = next(item for item in pending if item["site_id"] == site_id)
    assert client.post(f"{API}/contributions/{target['id']}/review", json={"status": "approved"}).status_code in (401, 403)
    assert client.post(f"{API}/contributions/{target['id']}/review", headers=reviewer_headers, json={"status": "maybe"}).status_code == 422
    approved = client.post(f"{API}/contributions/{target['id']}/review", headers=reviewer_headers, json={"status": "approved"})
    assert approved.status_code == 200
    assert client.get(f"{API}/sites/{site_id}/contributions/count").json()["approved"] == 1


def test_uploads_are_limited_per_visitor(client, site_id, monkeypatch):
    monkeypatch.setattr(service.settings, "CONTRIBUTIONS_PER_HOUR", 2)
    assert send(client, site_id, photo((1, 2, 3))).status_code == 201
    assert send(client, site_id, photo((4, 5, 6))).status_code == 201
    third = send(client, site_id, photo((7, 8, 9)))
    assert third.status_code == 422 and "hour" in third.json()["error"]["message"].lower()
