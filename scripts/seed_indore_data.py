"""Seed Indore test field entries (Rajwada Palace and hidden heritage places of Indore).

Safe to re-run: entries with the same (site_id, title) are skipped.
Runs after scripts/load_bundled_sites.py and scripts/seed_site_descriptions.py.
"""
import asyncio
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.models.entry import Entry  # noqa: E402
from app.models.site import Site  # noqa: E402
from scripts.seed import _tag  # noqa: E402

INDORE_ENTRIES: list[dict[str, Any]] = [
    {
        "site": "Rajwada Palace",
        "title": "Seven-storey timber and stone facade at dawn",
        "kind": "journal",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0002,
        "dlng": 0.0001,
        "body": (
            "Visited Rajwada Palace early before the Sarafa and Rajwada chowk traffic picked up. "
            "The lower stone bastion levels transition cleanly into carved teakwood jharokhas on the upper storeys, "
            "a clear example of Maratha timber work meeting Mughal arches and European facade details. "
            "Inside the central courtyard, stone colonnades surround the garden where Devi Ahilyabai Holkar's "
            "statue faces the old palace gateway."
        ),
    },
    {
        "site": "Rajwada Palace",
        "title": "राजवाड़ा महल और अहिल्याबाई होलकर की विरासत",
        "kind": "journal",
        "language": "hi",
        "author": "Demo Fellow Indore",
        "dlat": -0.0002,
        "dlng": 0.0002,
        "body": (
            "इंदौर के हृदय में स्थित राजवाड़ा महल होलकर राजवंश की प्रमुख ऐतिहासिक धरोहर है। "
            "सात मंज़िला प्रवेश द्वार में पत्थर और लकड़ी के झरोखों की बारीक नक्काशी दिखाई देती है। "
            "स्थानीय लोगों के अनुसार देवी अहिल्याबाई होलकर के समय यहाँ जन-दरबार लगता था और पास ही "
            "गोपाल मंदिर आज भी पुरानी मराठा वास्तुकला की याद दिलाता है।"
        ),
    },
    {
        "site": "Phooti Kothi",
        "title": "Roofless sandstone arches of Indore's unfinished palace",
        "kind": "photo",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0003,
        "dlng": -0.0002,
        "body": (
            "Hidden away behind the busy Phooti Kothi junction near Sirpur, the incomplete red sandstone "
            "palace stands completely open to the sky. The colonnades and wide arches built under Maharaja "
            "Shivaji Rao Holkar still show crisp masonry joints even though the roof was never laid."
        ),
    },
    {
        "site": "Phooti Kothi",
        "title": "फूटी कोठी से जुड़ी स्थानीय लोककथा",
        "kind": "folklore",
        "language": "hi",
        "author": "Demo Fellow Indore",
        "dlat": -0.0003,
        "dlng": 0.0002,
        "body": (
            "फूटी कोठी के बारे में इंदौर में कई लोककथाएँ प्रचलित हैं। कहा जाता है कि 1886 के आसपास "
            "होलकर शासकों ने इसे एक भव्य महल के रूप में बनवाना शुरू किया था, लेकिन छत डलने से पहले "
            "ही 1902 के आसपास काम रुक गया और यह अधूरा महल आज भी बिना छत के खड़ा है।"
        ),
    },
    {
        "site": "Sukhniwas Palace",
        "title": "Lakeside verandahs and tunnel lore at Sukhniwas",
        "kind": "folklore",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0002,
        "dlng": 0.0003,
        "body": (
            "Tucked along Sukhniwas Lake on Indore's western edge, this 1893 Holkar summer retreat stays "
            "quiet and breezy beneath tall trees. Caretakers and older residents still repeat the story "
            "of a secret underground passage running from Sukhniwas Palace all the way to Rajwada."
        ),
    },
    {
        "site": "Deoguradia Shiva Temple",
        "title": "Perennial Gomukh spring in the sunken sanctum",
        "kind": "journal",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0003,
        "dlng": 0.0002,
        "body": (
            "Descended the stone steps into the sunken garbhagriha of Gutkeshwar Mahadev at Deoguradia. "
            "A steady trickle of cool water issues from a carved stone Gomukh over the linga even outside "
            "peak monsoon, feeding the stepped tank outside. The stone paving and pillars reflect Devi "
            "Ahilyabai Holkar's 18th-century restoration over older Paramara foundations."
        ),
    },
    {
        "site": "Chhatri Bagh",
        "title": "Quiet riverside cenotaphs on the Saraswati bank",
        "kind": "journal",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0002,
        "dlng": -0.0002,
        "body": (
            "Unlike the crowded markets around Rajwada, Chhatri Bagh feels almost hidden behind its "
            "perimeter wall along the Saraswati river. Malhar Rao Holkar's stone chhatri and the surrounding "
            "pavilions retain delicate lotus medallions and Maratha shikharas in quiet shade."
        ),
    },
    {
        "site": "Kajligarh Fort",
        "title": "Overgrown forest watchpost above the Simrol ghat",
        "kind": "journal",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0004,
        "dlng": 0.0003,
        "body": (
            "Walked the forest track to Kajligarh Fort south of Indore. The weathered stone gateway and "
            "moss-covered bastions sit above steep Vindhya ravines where Holkar sentries once watched the "
            "caravan road. Just below the ramparts, a narrow path drops to the Kajligarh Mahadev cave shrine."
        ),
    },
    {
        "site": "Ralamandal Hunting Lodge",
        "title": "Ridge-top Shikargah overlooking Indore",
        "kind": "photo",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0002,
        "dlng": 0.0002,
        "body": (
            "Climbed the sanctuary ridge to the 1905 Holkar hunting pavilion at Ralamandal. Its stone "
            "arches and terrace look across the Malwa plains toward Indore city and the surrounding hills."
        ),
    },
    {
        "site": "Kanch Mandir",
        "title": "Mirror-inlaid murals in Itwaria Bazaar",
        "kind": "journal",
        "language": "en",
        "author": "Demo Fellow Indore",
        "dlat": 0.0002,
        "dlng": 0.0001,
        "body": (
            "Stepping inside Kanch Mandir from narrow Hukumchand Marg reveals floor-to-ceiling mirrorwork, "
            "Belgian stained glass and cut-glass chandeliers. Around fifty glass-inlaid panels narrate Jain "
            "tales and cosmic maps with remarkable colour depth."
        ),
    },
]


async def main() -> None:
    await init_db()
    added = skipped = missing = 0
    async with AsyncSessionLocal() as db:
        sites_by_name = {
            s.name: s for s in (await db.scalars(select(Site))).all()
        }
        existing = {
            (e.site_id, e.title)
            for e in (await db.scalars(select(Entry))).all()
        }
        for item in INDORE_ENTRIES:
            site = sites_by_name.get(item["site"])
            if site is None:
                missing += 1
                print(f"missing site: {item['site']}")
                continue
            if (site.id, item["title"]) in existing:
                skipped += 1
                continue
            tags = await _tag(item["body"], item["language"])
            db.add(Entry(
                site_id=site.id,
                state=site.state,
                title=item["title"],
                body=item["body"],
                kind=item["kind"],
                language=item["language"],
                author=item["author"],
                lat=round(site.lat + item["dlat"], 6),
                lng=round(site.lng + item["dlng"], 6),
                tags=tags,
            ))
            existing.add((site.id, item["title"]))
            added += 1
        await db.commit()
        try:
            from app.services.search_index import rebuild_from_db

            await rebuild_from_db(db)
        except Exception:
            pass
    await engine.dispose()
    print(f"Indore entries: added {added}, already present {skipped}, missing site {missing}.")


if __name__ == "__main__":
    asyncio.run(main())
