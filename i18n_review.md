# Hindi and Gujarati strings that need a native-speaker check

All interface translations were written without a native-speaker review. Please read these and correct anything that sounds wrong. Fix them in `frontend/i18n.js`; the search names are in `app/services/search_rank.py` (`ALIASES`).

## Highest priority (shown to every visitor)
| Where | What to check |
|---|---|
| `frontend/i18n.js`, `STATES` | The 20 state names in Hindi and Gujarati. |
| `frontend/i18n.js`, `ORD` and `century()` | Century labels: "पहली सदी", "20वीं सदी", "ईसा पूर्व 30वीं सदी"; "પહેલી સદી", "20મી સદી", "ઈ.સ. પૂર્વે 30મી સદી". Ordinals for 1 to 6 are written out; the rest use "वीं" / "મી". |
| `frontend/i18n.js`, rules in `rulesFor()` | "43 में से 43 स्थल दिखाए गए" and "43 માંથી 43 સ્થળો બતાવ્યાં"; the tours line "N में से M स्मारकों में 360° दृश्य". |
| `frontend/i18n.js`, `MORE` blocks | Buttons and notes: "गूगल अर्थ में उड़ें" / "ગૂગલ અર્થમાં ઉડો" (Fly in Google Earth), "सबसे सटीक" / "શ્રેષ્ઠ મેળ" (Best match), the walking and satellite messages, the demo researcher button. |
| `frontend/i18n.js`, `MORE` blocks | The long help sentences on the 360° Tours, Ask, Identify and Connections pages. |
| `frontend/i18n.js`, `MORE` blocks | The example Ask questions: "रानी की वाव में कितनी मंज़िलें हैं?", "રાણકી વાવમાં કેટલા માળ છે?". |

## Monument names used by search (`ALIASES`)
Hindi and Gujarati spellings for 18 well-known monuments (Rani ki Vav, Adalaj, Modhera, Dholavira, Lothal, Somnath, Dwarkadhish, Sabarmati Ashram, Sidi Saiyyed, Jama Masjid Ahmedabad, Bhadra, Laxmi Vilas, Aina Mahal, Uparkot, Champaner-Pavagadh, Taj Mahal, Qutb Minar, Charminar). Search finds the monument by these names, so a wrong spelling means a missed search. Add other common spellings as extra entries.

## Left in English on purpose
- Monument names, descriptions, field notes and claims, as stored in the archive.
- Page titles in the browser tab.
- The Preserve researcher workflow, the Demo guide, 3D viewer pages and the Old Ahmedabad pilot (about 90, 38 and 100 strings). Say if you want these translated too.
- Numbers use Latin digits with Indian grouping (for example 1,24,000). Switch `fmt()` in `i18n.js` to `hi-IN-u-nu-deva` or `gu-IN-u-nu-gujr` for native digits.
