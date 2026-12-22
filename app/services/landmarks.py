"""Shared landmark manifest, bounded GLB validation and optional catalogue discovery."""
import json
import re
import struct

import httpx
from fastapi import HTTPException

from app.core.config import BASE_DIR, settings

PILOT = json.loads((BASE_DIR / "frontend/assets/landmarks.json").read_text(encoding="utf-8"))["landmarks"]


def validate_glb(data: bytes):
    """Accept self-contained glTF 2 assets only; never fetch a URL embedded in an upload."""
    try:
        magic, version, size = struct.unpack_from("<4sII", data)
        if magic != b"glTF" or version != 2 or size != len(data):
            raise ValueError()
        length, kind = struct.unpack_from("<II", data, 12)
        if kind != 0x4E4F534A or length > 2_000_000 or length % 4 or 20 + length > len(data):
            raise ValueError()
        spec = json.loads(data[20:20 + length])
        if spec.get("asset", {}).get("version") != "2.0" or not spec.get("meshes"):
            raise ValueError()
        # Restrict to portable uncompressed GLBs for the local browser renderer.
        supported = {"KHR_materials_unlit", "KHR_texture_transform", "KHR_materials_pbrSpecularGlossiness"}
        if set(spec.get("extensionsRequired", [])) - supported:
            raise ValueError()
        def check(node):
            if isinstance(node, dict):
                if "uri" in node:  # textures and buffers must be embedded as bufferViews
                    raise ValueError()
                for value in node.values():
                    check(value)
            elif isinstance(node, list):
                for value in node:
                    check(value)
        check(spec)
        if len(spec.get("nodes", [])) > 5000 or len(spec.get("meshes", [])) > 2000:
            raise ValueError()
        if sum(a.get("count", 0) for a in spec.get("accessors", [])) > 6_000_000:
            raise ValueError()
        offset = 20 + length
        if offset < len(data):
            binary_length, binary_type = struct.unpack_from("<II", data, offset)
            if binary_type != 0x004E4942 or binary_length % 4 or offset + 8 + binary_length != len(data):
                raise ValueError()
        return spec
    except (ValueError, TypeError, KeyError, AttributeError, struct.error, RecursionError):
        raise HTTPException(422, "Use a valid, self-contained GLB 2.0 with embedded textures, uncompressed geometry and at most 6 million accessor elements.") from None


async def sketchfab_search(query: str):
    headers = {"User-Agent": "VirasatAtlas-local-pilot/1.0"}
    if token := settings.SKETCHFAB_API_TOKEN.get_secret_value():
        headers["Authorization"] = f"Token {token}"
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            response = await client.get("https://api.sketchfab.com/v3/search", headers=headers,
                params={"type": "models", "q": query, "downloadable": "true", "count": 12})
        response.raise_for_status()
        if len(response.content) > 2_000_000:
            raise ValueError()
        rows = response.json()["results"]
        output = []
        for row in rows[:12]:
            uid = row.get("uid", "")
            if not re.fullmatch(r"[a-f0-9]{32}", uid) or not row.get("isDownloadable"):
                continue
            output.append({"id": uid, "name": str(row.get("name", "Untitled"))[:200],
                "creator": str((row.get("user") or {}).get("displayName", "Unknown"))[:200],
                "license": str((row.get("license") or {}).get("label", "Check source licence"))[:300],
                "url": f"https://sketchfab.com/3d-models/{uid}"})
        return output
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Sketchfab search is unavailable. You can still download on Sketchfab and import a GLB locally.") from None
