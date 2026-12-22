# Virasat Atlas: application structure

What opens after what, what the visitor chooses at each step, and how each screen looks.
Screens marked **(exists)** are built today; **(new)** are proposed.

## 1. Who uses it

| Visitor | Wants | Starts at |
|---|---|---|
| Explorer (public) | Find a monument, see where it is, read about it, view it in 3D | Map `/` |
| Curious (public) | Ask a question, identify a photo, see connections | Map `/`, then a tool |
| Researcher (login) | Upload manuscripts and photos, read them with OCR, correct, approve claims | Preserve `/preserve.html` |

## 2. Screen map (what opens after what)

```
                          ┌──────────────────────────┐
                          │  1. MAP  /  (exists)     │  ← the front door
                          │  search + map + trails   │
                          └──────────┬───────────────┘
       ┌───────────┬────────────┬────┴───────┬──────────────┬───────────────┐
       ▼           ▼            ▼            ▼              ▼               ▼
  2. SITE      3. ASK       4. IDENTIFY   5. GRAPH      6. EXPLORE 3D   7. PRESERVE
  DRAWER       the archive  from a photo  connections   (pilot scene)   (researcher)
  (exists)     (exists)     (exists)      (exists)      (exists)        (exists, login)
     │            │            │             │                              │
     │            └─ citation ─┴─► back to the site drawer                    ▼
     ▼                                                                8. SOURCE PAGE
  ┌──────────────────────────┐                                        upload → read →
  │ 9. 3D VIEWER /model.html │◄── "View in 3D" from drawer            correct → claims
  │  real embed / generic /  │                                              │
  │  footprint (exists)      │◄── "Make 3D from photo" (NEW, task 2)        ▼
  └──────────────────────────┘                                        10. CLAIM REVIEW
                                                                      approve → appears in
                                                                      drawer, Ask and graph
```

Rule: every screen has a "back to map" link, and the map links to every tool. Today the nav
differs per page; the new version uses one shared top bar (section 5).

## 3. The journeys

**A. Find and learn (most visitors, 30 seconds)**
1. Open `/`: the map fills the screen, a search box sits on top.
2. Type a name ("taj mahal") or pick a trail/state filter.
3. Click a pin or a result: the **site drawer** slides in (photo, era, type, state, approved
   claims with sources, field notes, translate button).
4. Choose **View in 3D**: opens the 3D viewer for that site.

**B. Ask**
Map, then **Ask the archive**, type a question, get an answer with numbered citations.
Click a citation: back to the map with that site's drawer open.
If the archive has no answer, it says so and does not guess.

**C. Identify**
Map, then **Identify from a photo**, tick the consent box, upload, get the matching site
with a confidence and reasons. A low-confidence result is shown as "not sure", never as a match.
Click the match: its drawer opens.

**D. Researcher**
Login, then **Preserve**: upload (choose OCR engine: Tesseract or Gemini AI, record rights,
tick AI consent if Gemini), then process, then read the page text with per-line confidence,
correct it, translate it, then create claims, then approve. Approved claims appear publicly.

**E. 3D (task 2)**
Site drawer, then **View in 3D**. The viewer picks the best available model in this order:
real scan (Sketchfab) → photo-generated model (new) → real footprint extrusion → generic.
A badge always names the source, so nothing is passed off as real.

## 4. What the visitor chooses, and the default

| Screen | Choices | Default |
|---|---|---|
| Map | search text, state, era, type, trail | all sites, India view |
| Drawer | translate (free / Gemini), View in 3D, ask about this site | English |
| Ask | question; "this site only" toggle | whole archive |
| Identify | consent tick, photo | consent unticked, upload disabled |
| Preserve upload | OCR engine, language (hin/guj/eng), rights, AI consent | Tesseract, hin+eng |
| 3D viewer | model source tab (Real / Photo-AI / Footprint / Generic), walk mode | best available |

## 5. Navigation and look

One top bar on every page: **Atlas (map) · Ask · Identify · Graph · 3D · Preserve (login)**,
the current page highlighted. On a phone it collapses to a menu button.

### Visual direction (checked against generic "heritage site" defaults)

The usual heritage look is cream paper, a serif headline and a terracotta accent. Every
archive project looks like that, so we avoid it. The look comes from Gujarat's own material
instead: lime-washed walls, indigo dye and the turmeric yellow of Indian ink labels.

| Token | Value | Used for |
|---|---|---|
| Lime wash | `#F2F4F1` | page background (cool chalk, not cream) |
| Slate ink | `#1B2230` | text |
| Indigo | `#26357F` | the one accent: links, active nav, selected pin, primary button |
| Stone | `#C9CEC8` | borders, dividers, quiet map overlays |
| Turmeric | `#E2A400` | only for "needs checking" labels (low OCR confidence, machine translation) |

Dark mode: slate `#12161F` background, same indigo lightened to `#8C9BFF`, text `#E8EBF2`.

- **Type:** one sans family, Hind for Latin and Devanagari and Hind Vadodara for Gujarati,
  so Hindi and Gujarati text looks as native as English. Headings 600 weight, body 400,
  line length under 70 characters. No serif, no all-caps labels.
- **Shape:** one rule: 8 px corners on panels and inputs, full pill only for status labels.
- **The one memorable thing:** the map is the front page and fills the window. The site
  drawer is styled as an archive record: each fact shows its evidence label (site record,
  approved claim, computed from coordinates), so trust is visible. Everything else stays quiet.
- **Status labels** appear on every machine-made result: Real scan, Generated, OCR,
  AI reading, Machine translation. Turmeric means "check this". Indigo means verified.
- **Motion:** only the drawer sliding in and the 3D viewer fading from a loading skeleton.
  Both respect reduced motion. No scroll effects, no animated backgrounds.
- **Icons:** one library (Phosphor), no emoji, no hand-drawn icons.
- **Copy:** plain verbs, sentence case. Buttons name what happens: "View in 3D", "Ask about
  this site", "Read page with AI". Errors say what failed and what to do next.
- **Empty and loading states:** every list has one, for example "No exact match. Showing 3
  similar sites." and shaped skeletons instead of spinners.
- **Mobile:** the drawer becomes a bottom sheet, the filters collapse into one button, and
  the top bar becomes a menu.

### Screen 1: Map (front door)
```
┌────────────────────────────────────────────────────────────┐
│ ATLAS   Ask  Identify  Graph  3D  Preserve        [Login]  │
├────────────────────────────────────────────────────────────┤
│ [ Search a monument, place or era…           ] [State ▾][Era ▾][Type ▾] │
│ ┌─────────────────────────────────────────────┐ ┌────────┐ │
│ │                                             │ │ Trails │ │
│ │        full-screen map with pins            │ │ • Indus│ │
│ │                                             │ │ • Step-│ │
│ │                                             │ │  wells │ │
│ └─────────────────────────────────────────────┘ └────────┘ │
│ "No exact match · 3 similar" notice appears under the search│
└────────────────────────────────────────────────────────────┘
```

### Screen 2: Site drawer (slides in over the map)
```
┌─────────────────────────┐
│ Taj Mahal           [✕] │
│ Mausoleum · 1653 · UP   │
│ [photo]                 │
│ [View in 3D] [Ask about this]
│ Approved facts          │
│  • …  (source, status)  │
│ Field notes (hi/gu)     │
│  [Translate ▾]          │
└─────────────────────────┘
```

### Screen 9: 3D viewer
```
┌────────────────────────────────────────────────────────────┐
│ ← Back to map        Taj Mahal               [Walk mode]  │
│ ┌────────────────────────────────────────────────────────┐ │
│ │                  3D canvas                             │ │
│ └────────────────────────────────────────────────────────┘ │
│ Source: [Real scan] [Photo-AI] [Footprint] [Generic]        │
│ Badge: "Real 3D scan by <author>, licence" or "Generated"   │
└────────────────────────────────────────────────────────────┘
```

### Screen 8: Preserve page
```
┌────────────────────────────────────────────────────────────┐
│ Sources (list)   │  Page 1 of 4                             │
│  ▸ Folio.png     │  ┌ original image ┐ ┌ extracted text  ┐  │
│  ▸ Notebook.pdf  │  │                │ │ line (low=amber)│  │
│  [+ Upload]      │  └────────────────┘ └─────────────────┘  │
│                  │  [Edit] [Re-read with AI] [Translate ▾]   │
│                  │  Claims: [+ add from selected text]       │
└────────────────────────────────────────────────────────────┘
```

## 6. Gaps in the current build against this structure
1. Each page has its own nav; replace with the shared top bar.
2. Ask, Identify and Graph citations/matches should always open the map drawer for that site.
3. The 3D viewer has no "Photo-AI" tab yet (task 2).
4. No loading or empty states are consistent across pages (use one pattern).
5. Mobile layout of the drawer and the Preserve page is untested.
6. No guided first-visit hint on the map (for judges): one dismissible line "Try: search Taj Mahal, then View in 3D".
