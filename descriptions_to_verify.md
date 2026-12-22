# Site descriptions to fact-check

The 15 descriptions in `scripts/data/site_descriptions.json` were written for this archive from widely published sources (UNESCO World Heritage Centre, Archaeological Survey of India, Wikipedia). I could not check them against those sources here, so they are marked unreviewed. Each one is shown in the site panel with a "Source" line saying so.

How to fix one: edit the text in `scripts/data/site_descriptions.json`, then run `python scripts/seed_site_descriptions.py`.

Check these claims first (I am least sure of them):

| Monument | Claim to verify |
|---|---|
| Uparkot Fort | The mosque inside was built by the Ottoman admiral Hadim Suleiman Pasha. "Origins traditionally traced to the Mauryan period." |
| Aina Mahal | Built for Maharao Lakhpatji in the 18th century; the Hall of Mirrors designed by Ram Singh Malam, who learned European techniques abroad. |
| Laxmi Vilas Palace | Completed in 1890; designed by Major Charles Mant and later Robert Fellowes Chisholm. |
| Dwarkadhish Temple | "The present structure dates largely from the 15th to 16th century." |
| Champaner-Pavagadh | The Jama Masjid is described as one of the best-preserved mosques of Gujarat; the city built "in the 15th and 16th century" by Mahmud Begada. |
| Adalaj Stepwell | Queen Rudabai built it in memory of Veer Singh (Vaghela chieftain); completed 1498; five storeys. |
| Lothal | "Bead-making workshops, drains and a brick basin often described as a dock"; excavated in the 1950s; occupied from about 2400 BCE. |
| Dholavira | About 3000 to 1500 BCE; UNESCO 2021; large reservoirs. |

Also check (well known, but verify the exact wording and dates):

- Rani ki Vav: 11th century, Queen Udayamati and Bhimdev I (traditional account), UNESCO 2014.
- Modhera Sun Temple: built 1026 to 1027 under Bhimdev I; the Surya Kund tank.
- Sidi Saiyyed Mosque: built 1573; the stone lattice windows.
- Jama Masjid, Ahmedabad: built 1424 by Ahmad Shah I.
- Bhadra Fort: built 1411; Teen Darwaza.
- Somnath Temple: one of the twelve jyotirlingas; present temple completed 1951.
- Sabarmati Ashram: Gandhi's home from 1917 to 1930; the Dandi March began 12 March 1930.

Not done: other states' monuments still show only the one-line Wikidata description, now labelled as "Source: Wikidata (CC0), not yet reviewed by a researcher" in the panel.
