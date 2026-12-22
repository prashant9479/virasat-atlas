# Heritage Explorer coverage

The Heritage Explorer (`/heritage.html?site=<id>`) offers **Map**, **360° View** and **Street Walk** for a monument from official
Google share-generated embeds. Google gives no free way to list or find these automatically, and scraping is not allowed, so
each embed is added by hand and checked by script. Monuments without one still show a map (OpenStreetMap), and the
explorer button on the monument panel only appears where a verified 360° view exists.

Besides Google embeds, a viewpoint can be a street-level photo from **Mapillary** (volunteer-made, CC BY-SA, with an official
embed viewer). Those are recorded by photo id and the position the photo was taken, and must be within 1 km of the monument.
Jama Masjid, Ahmedabad is the first example.

Status words: **360 + walk** (arrows confirmed by hand), **360** (panorama verified, walking not checked or not available),
**map only** (nothing verified yet).

## Adding one (about two minutes each)

1. Open the monument's "Find on Google Maps" link below. If Street View is available at the monument, enter it (people icon or
   the blue lines), move to a good viewpoint, and click a few arrows to see whether you can walk.
2. Press **Share**, choose **Embed a map**, and copy the `<iframe ...>` text.
3. Many at once: paste each block into `heritage_inbox.txt` (format in `scripts/import_heritage_batch.py`) and run
   `python scripts/import_heritage_batch.py heritage_inbox.txt`. One at a time: run `python scripts/add_heritage_view.py "<exact site name>" --street-view '<paste>' --walk yes` (use `--walk no` if there were no arrows, and leave it out if you did not try).
   Several viewpoints (entrance, steps, inside) can sit side by side: add `--label "Entrance"` to each run, and visitors get buttons to switch.
4. For a Google map embed instead of the default OpenStreetMap, use `--map '<paste>'` from the normal map's Share > Embed.
5. Run `python scripts/check_heritage_views.py`, open `/heritage.html?site=<id>` and look at it. Commit `frontend/assets/heritage_views.json`.

The checker refuses anything that is not an official `https://www.google.com/maps/embed?pb=...` URL or whose coordinates are
more than 1 km from the monument, so one monument's panorama cannot sit under another. Never edit the `pb` value by hand.

Limits to know: the embed is cross-origin, so the app cannot tell whether Google's arrows exist or whether the frame loaded
correctly (it can only notice a very slow load). Panoramas can be retired or replaced; recheck occasionally. Embeds include
Google's own "View larger map" links and attribution, which the app does not remove, so those links leave the app.


## Summary

124 monuments: 1 with 360 + walk, 27 with 360 only, 96 map only.

## Gujarat

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Adalaj Stepwell | stepwell | 360 + walk | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.1664,72.5805) · [Map](https://www.google.com/maps/search/?api=1&query=23.1664,72.5805) |
| Adi Kadi Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.5266,70.4713) · [Map](https://www.google.com/maps/search/?api=1&query=21.5266,70.4713) |
| Aina Mahal | palace | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.2553,69.6688) · [Map](https://www.google.com/maps/search/?api=1&query=23.2553,69.6688) |
| Ambapur Stepwell | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.15203,72.61096) · [Map](https://www.google.com/maps/search/?api=1&query=23.15203,72.61096) |
| Amritavarshini Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.02495,72.5972) · [Map](https://www.google.com/maps/search/?api=1&query=23.02495,72.5972) |
| Bai Harir Stepwell | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0407,72.605442) · [Map](https://www.google.com/maps/search/?api=1&query=23.0407,72.605442) |
| Bhadra Fort | fort | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0236,72.5811) · [Map](https://www.google.com/maps/search/?api=1&query=23.0236,72.5811) |
| Borsad Stepwell | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.411111,72.901111) · [Map](https://www.google.com/maps/search/?api=1&query=22.411111,72.901111) |
| Boter Kothani Vav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.603431,72.401489) · [Map](https://www.google.com/maps/search/?api=1&query=23.603431,72.401489) |
| Brahma Vav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.038611,73.048056) · [Map](https://www.google.com/maps/search/?api=1&query=24.038611,73.048056) |
| Champaner-Pavagadh Archaeological Park | fort | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.4833,73.5333) · [Map](https://www.google.com/maps/search/?api=1&query=22.4833,73.5333) |
| Dada Harir Vav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0588,72.6143) · [Map](https://www.google.com/maps/search/?api=1&query=23.0588,72.6143) |
| Dholavira | harappan-site | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.8886,70.2136) · [Map](https://www.google.com/maps/search/?api=1&query=23.8886,70.2136) |
| Dwarkadhish Temple | temple | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.2379,68.9676) · [Map](https://www.google.com/maps/search/?api=1&query=22.2379,68.9676) |
| Hampar Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.907222,71.57) · [Map](https://www.google.com/maps/search/?api=1&query=22.907222,71.57) |
| Jama Masjid, Ahmedabad | mosque | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0238,72.5872) · [Map](https://www.google.com/maps/search/?api=1&query=23.0238,72.5872) |
| Jama Masjid, Champaner | mosque | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.4859,73.5371) · [Map](https://www.google.com/maps/search/?api=1&query=22.4859,73.5371) |
| Jethabhai's Stepwell | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.9745,72.6034) · [Map](https://www.google.com/maps/search/?api=1&query=22.9745,72.6034) |
| Laxmi Vilas Palace | palace | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.2939,73.1914) · [Map](https://www.google.com/maps/search/?api=1&query=22.2939,73.1914) |
| Lothal | harappan-site | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.5214,72.2494) · [Map](https://www.google.com/maps/search/?api=1&query=22.5214,72.2494) |
| Madhavav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.709364,71.674411) · [Map](https://www.google.com/maps/search/?api=1&query=22.709364,71.674411) |
| Mahabat Maqbara | mausoleum | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.5272,70.46) · [Map](https://www.google.com/maps/search/?api=1&query=21.5272,70.46) |
| Mata Bhavani's Stepwell | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0443,72.6068) · [Map](https://www.google.com/maps/search/?api=1&query=23.0443,72.6068) |
| Matri Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.072222,71.354167) · [Map](https://www.google.com/maps/search/?api=1&query=23.072222,71.354167) |
| Mithi Vav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.16881,72.44352) · [Map](https://www.google.com/maps/search/?api=1&query=24.16881,72.44352) |
| Modhera Sun Temple | temple | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.5838,72.1327) · [Map](https://www.google.com/maps/search/?api=1&query=23.5838,72.1327) |
| Navghan Kuvo | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.523889,70.469167) · [Map](https://www.google.com/maps/search/?api=1&query=21.523889,70.469167) |
| Nirona Rogan Art | craft | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.52,69.43) · [Map](https://www.google.com/maps/search/?api=1&query=23.52,69.43) |
| Palitana Shatrunjaya Temples | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.4683,71.8) · [Map](https://www.google.com/maps/search/?api=1&query=21.4683,71.8) |
| Patan Patola Weaving | craft | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.8493,72.1266) · [Map](https://www.google.com/maps/search/?api=1&query=23.8493,72.1266) |
| Polo Forest Temples | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.9851,73.2688) · [Map](https://www.google.com/maps/search/?api=1&query=23.9851,73.2688) |
| Prag Mahal | palace | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.2548,69.6683) · [Map](https://www.google.com/maps/search/?api=1&query=23.2548,69.6683) |
| Ra Khengar Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.491745,70.383308) · [Map](https://www.google.com/maps/search/?api=1&query=21.491745,70.383308) |
| Rani ki Vav | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.8589,72.1017) · [Map](https://www.google.com/maps/search/?api=1&query=23.8589,72.1017) |
| Rudra Mahalaya | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.9192,72.3792) · [Map](https://www.google.com/maps/search/?api=1&query=23.9192,72.3792) |
| Sabarmati Ashram | memorial | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0607,72.5807) · [Map](https://www.google.com/maps/search/?api=1&query=23.0607,72.5807) |
| Sarkhej Roza | mosque | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.992136,72.504573) · [Map](https://www.google.com/maps/search/?api=1&query=22.992136,72.504573) |
| Sidi Bashir Mosque | mosque | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0277,72.6012) · [Map](https://www.google.com/maps/search/?api=1&query=23.0277,72.6012) |
| Sidi Saiyyed Mosque | mosque | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.0269,72.5811) · [Map](https://www.google.com/maps/search/?api=1&query=23.0269,72.5811) |
| Somnath Temple | temple | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=20.888,70.4014) · [Map](https://www.google.com/maps/search/?api=1&query=20.888,70.4014) |
| Uparkot Fort | fort | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.5237,70.4695) · [Map](https://www.google.com/maps/search/?api=1&query=21.5237,70.4695) |
| Vanarashi Vav | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=21.543883,72.124233) · [Map](https://www.google.com/maps/search/?api=1&query=21.543883,72.124233) |
| Vav, Modhera | stepwell | 360 | 2026-11-11 | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.582622,72.136998) · [Map](https://www.google.com/maps/search/?api=1&query=23.582622,72.136998) |

## Andhra Pradesh

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Shahi jamia masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=15.625556,77.272222) · [Map](https://www.google.com/maps/search/?api=1&query=15.625556,77.272222) |

## Assam

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Panbari Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.155153,90.054756) · [Map](https://www.google.com/maps/search/?api=1&query=26.155153,90.054756) |

## Bihar

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Pathar ki Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.611,85.144) · [Map](https://www.google.com/maps/search/?api=1&query=25.611,85.144) |
| Sher Shah Suri Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.611,85.144) · [Map](https://www.google.com/maps/search/?api=1&query=25.611,85.144) |

## Delhi

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Humayun's Tomb | mausoleum | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.593264,77.250602) · [Map](https://www.google.com/maps/search/?api=1&query=28.593264,77.250602) |
| India Gate | memorial | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.612864,77.229306) · [Map](https://www.google.com/maps/search/?api=1&query=28.612864,77.229306) |
| Jama Masjid, Delhi | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.650833,77.233056) · [Map](https://www.google.com/maps/search/?api=1&query=28.650833,77.233056) |
| Lotus Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.553325,77.2586) · [Map](https://www.google.com/maps/search/?api=1&query=28.553325,77.2586) |
| Qutb Minar | memorial | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.524355,77.185248) · [Map](https://www.google.com/maps/search/?api=1&query=28.524355,77.185248) |
| Raj Ghat | memorial | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.64055,77.249433) · [Map](https://www.google.com/maps/search/?api=1&query=28.64055,77.249433) |

## Goa

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Safa Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=15.406316,74.00012) · [Map](https://www.google.com/maps/search/?api=1&query=15.406316,74.00012) |

## Haryana

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Baoli Ghaus Ali Shah | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.450183,76.826) · [Map](https://www.google.com/maps/search/?api=1&query=28.450183,76.826) |
| Choron ki Baoli | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=28.959833,76.297433) · [Map](https://www.google.com/maps/search/?api=1&query=28.959833,76.297433) |
| Kabuli Bagh Mosque with enclosure wall | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=29.396033,76.989366) · [Map](https://www.google.com/maps/search/?api=1&query=29.396033,76.989366) |

## Himachal Pradesh

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Kangra Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=32.087556,76.256278) · [Map](https://www.google.com/maps/search/?api=1&query=32.087556,76.256278) |

## Karnataka

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Jama Masjid Gulbarga | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.3405,76.831111) · [Map](https://www.google.com/maps/search/?api=1&query=17.3405,76.831111) |
| Jama Masjid, Bijapur | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=16.822,75.729) · [Map](https://www.google.com/maps/search/?api=1&query=16.822,75.729) |
| Masjid-i-Ala | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=12.422425,76.688952) · [Map](https://www.google.com/maps/search/?api=1&query=12.422425,76.688952) |

## Kerala

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Cheraman Juma Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=10.212854,76.202091) · [Map](https://www.google.com/maps/search/?api=1&query=10.212854,76.202091) |
| Malik Dinar Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=12.4849,74.989) · [Map](https://www.google.com/maps/search/?api=1&query=12.4849,74.989) |
| Palayam Juma Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=8.503592,76.950547) · [Map](https://www.google.com/maps/search/?api=1&query=8.503592,76.950547) |
| Shahre Mubarak Grand Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=11.235,75.805) · [Map](https://www.google.com/maps/search/?api=1&query=11.235,75.805) |

## Madhya Pradesh

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Gwalior Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.21251,78.16314) · [Map](https://www.google.com/maps/search/?api=1&query=26.21251,78.16314) |
| Kandariya Mahadeva Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.852972,79.91956) · [Map](https://www.google.com/maps/search/?api=1&query=24.852972,79.91956) |
| Taj-ul-Masajid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=23.2629,77.3928) · [Map](https://www.google.com/maps/search/?api=1&query=23.2629,77.3928) |

## Maharashtra

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Baramotichi Vihir | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.772627,74.007559) · [Map](https://www.google.com/maps/search/?api=1&query=17.772627,74.007559) |
| Bibi Ka Maqbara | mausoleum | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=19.901389,75.320833) · [Map](https://www.google.com/maps/search/?api=1&query=19.901389,75.320833) |
| Daulatabad Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=19.944543,75.217187) · [Map](https://www.google.com/maps/search/?api=1&query=19.944543,75.217187) |
| Gateway of India | memorial | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=18.921836,72.834705) · [Map](https://www.google.com/maps/search/?api=1&query=18.921836,72.834705) |
| Jama Masjid, Mumbai | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=18.9491,72.8322) · [Map](https://www.google.com/maps/search/?api=1&query=18.9491,72.8322) |
| Raigad Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=18.235352,73.445463) · [Map](https://www.google.com/maps/search/?api=1&query=18.235352,73.445463) |

## Meghalaya

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Madina Mosque, Shillong | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.567083,91.877917) · [Map](https://www.google.com/maps/search/?api=1&query=25.567083,91.877917) |

## Odisha

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Konark Sun Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=19.887444,86.094596) · [Map](https://www.google.com/maps/search/?api=1&query=19.887444,86.094596) |
| Lingaraja Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=20.238333,85.833611) · [Map](https://www.google.com/maps/search/?api=1&query=20.238333,85.833611) |

## Punjab

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Harmandir Sahib | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=31.62,74.876667) · [Map](https://www.google.com/maps/search/?api=1&query=31.62,74.876667) |
| Moorish Mosque, Kapurthala | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=31.369,75.381) · [Map](https://www.google.com/maps/search/?api=1&query=31.369,75.381) |
| Mubarak Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=31.818303,75.377011) · [Map](https://www.google.com/maps/search/?api=1&query=31.818303,75.377011) |

## Rajasthan

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Adhai Din Ka Jhonpra | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.455167,74.625033) · [Map](https://www.google.com/maps/search/?api=1&query=26.455167,74.625033) |
| Amber Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.9859,75.8507) · [Map](https://www.google.com/maps/search/?api=1&query=26.9859,75.8507) |
| Birkha Bawari | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.280036,73.051864) · [Map](https://www.google.com/maps/search/?api=1&query=26.280036,73.051864) |
| Chand Baori | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.007292,76.606392) · [Map](https://www.google.com/maps/search/?api=1&query=27.007292,76.606392) |
| Chittorgarh Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.887222,74.646944) · [Map](https://www.google.com/maps/search/?api=1&query=24.887222,74.646944) |
| Dilwara Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.609306,72.723056) · [Map](https://www.google.com/maps/search/?api=1&query=24.609306,72.723056) |
| Hadi Rani Ki Baori | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.020386,75.478697) · [Map](https://www.google.com/maps/search/?api=1&query=26.020386,75.478697) |
| Jaisalmer Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.9127,70.9126) · [Map](https://www.google.com/maps/search/?api=1&query=26.9127,70.9126) |
| Kumbhalgarh | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.149167,73.581111) · [Map](https://www.google.com/maps/search/?api=1&query=25.149167,73.581111) |
| Lake Palace | palace | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=24.57507,73.68022) · [Map](https://www.google.com/maps/search/?api=1&query=24.57507,73.68022) |
| Nagar Sagar Kund | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.442197,75.639764) · [Map](https://www.google.com/maps/search/?api=1&query=25.442197,75.639764) |
| Raniji ki Baori | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.440194,75.639444) · [Map](https://www.google.com/maps/search/?api=1&query=25.440194,75.639444) |
| Toor Ji Ka Jhalra | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.297028,73.023056) · [Map](https://www.google.com/maps/search/?api=1&query=26.297028,73.023056) |

## Tamil Nadu

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Begumpur Mosque, Dindigul | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=10.356709,77.965461) · [Map](https://www.google.com/maps/search/?api=1&query=10.356709,77.965461) |
| Kazimar Big Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=9.91275,78.1142) · [Map](https://www.google.com/maps/search/?api=1&query=9.91275,78.1142) |
| Meenakshi Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=9.919722,78.119444) · [Map](https://www.google.com/maps/search/?api=1&query=9.919722,78.119444) |
| Padmanabhapuram Palace | palace | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=8.250916,77.326702) · [Map](https://www.google.com/maps/search/?api=1&query=8.250916,77.326702) |
| Ramanathaswamy Temple | temple | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=9.288106,79.317282) · [Map](https://www.google.com/maps/search/?api=1&query=9.288106,79.317282) |
| Thousand Lights Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=13.055,80.255) · [Map](https://www.google.com/maps/search/?api=1&query=13.055,80.255) |

## Telangana

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Bansilalpet Stepwell | stepwell | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.430613,78.493153) · [Map](https://www.google.com/maps/search/?api=1&query=17.430613,78.493153) |
| Charminar | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.361607,78.474657) · [Map](https://www.google.com/maps/search/?api=1&query=17.361607,78.474657) |
| Golconda Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.383309,78.401053) · [Map](https://www.google.com/maps/search/?api=1&query=17.383309,78.401053) |
| Hayat Bakshi Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.395,78.396111) · [Map](https://www.google.com/maps/search/?api=1&query=17.395,78.396111) |
| Kulsum Begum Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.375204,78.443318) · [Map](https://www.google.com/maps/search/?api=1&query=17.375204,78.443318) |
| Mecca Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.360556,78.473333) · [Map](https://www.google.com/maps/search/?api=1&query=17.360556,78.473333) |
| Spanish Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=17.443811,78.472616) · [Map](https://www.google.com/maps/search/?api=1&query=17.443811,78.472616) |

## Uttar Pradesh

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Agra Fort | fort | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.179583,78.021297) · [Map](https://www.google.com/maps/search/?api=1&query=27.179583,78.021297) |
| Akbar's Tomb | mausoleum | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.220556,77.950556) · [Map](https://www.google.com/maps/search/?api=1&query=27.220556,77.950556) |
| Alamgir Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.31527,83.01774) · [Map](https://www.google.com/maps/search/?api=1&query=25.31527,83.01774) |
| Atala Masjid, Jaunpur | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.7525,82.690278) · [Map](https://www.google.com/maps/search/?api=1&query=25.7525,82.690278) |
| Babri Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=26.795556,82.194444) · [Map](https://www.google.com/maps/search/?api=1&query=26.795556,82.194444) |
| Buland Darwaza | memorial | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.09419,77.66285) · [Map](https://www.google.com/maps/search/?api=1&query=27.09419,77.66285) |
| Fatehpur Sikri | palace | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.091111,77.661111) · [Map](https://www.google.com/maps/search/?api=1&query=27.091111,77.661111) |
| Gyanvapi Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.31125,83.01043) · [Map](https://www.google.com/maps/search/?api=1&query=25.31125,83.01043) |
| Jama Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.181944,78.016111) · [Map](https://www.google.com/maps/search/?api=1&query=27.181944,78.016111) |
| Jama Masjid, Fatehpur Sikri | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.09461,77.66207) · [Map](https://www.google.com/maps/search/?api=1&query=27.09461,77.66207) |
| Jama Masjid, Jaunpur | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.759072,82.685022) · [Map](https://www.google.com/maps/search/?api=1&query=25.759072,82.685022) |
| Moti Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.18034,78.02169) · [Map](https://www.google.com/maps/search/?api=1&query=27.18034,78.02169) |
| Nagina Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.17938,78.02258) · [Map](https://www.google.com/maps/search/?api=1&query=27.17938,78.02258) |
| Taj Mahal | mausoleum | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=27.175,78.041944) · [Map](https://www.google.com/maps/search/?api=1&query=27.175,78.041944) |

## West Bengal

| Monument | Type | View | Verified | Links |
|---|---|---|---|---|
| Adina Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=25.152557,88.164238) · [Map](https://www.google.com/maps/search/?api=1&query=25.152557,88.164238) |
| Nakhoda Masjid | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.576389,88.355833) · [Map](https://www.google.com/maps/search/?api=1&query=22.576389,88.355833) |
| Sayyid Jamaluddin Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.960417,88.369797) · [Map](https://www.google.com/maps/search/?api=1&query=22.960417,88.369797) |
| Tipu Sultan Mosque | mosque | map only |  | [Open Street View](https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=22.565518,88.352093) · [Map](https://www.google.com/maps/search/?api=1&query=22.565518,88.352093) |
