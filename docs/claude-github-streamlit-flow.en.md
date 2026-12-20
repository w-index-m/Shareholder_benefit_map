# How the Shareholder Benefit Map was built — Claude → GitHub → Streamlit → Browser

A summary of how this app ([yuutai-map.streamlit.app](https://yuutai-map.streamlit.app/)) was built from requests sent from a phone.
Based on PRs #1–#33, `data/companies.csv` and `data/stores/*.csv` as of December 20, 2026.
Slides with the same content: [`docs/slides/claude-github-streamlit-flow.en.pptx`](slides/claude-github-streamlit-flow.en.pptx) (Japanese: [`.ja.pptx`](slides/claude-github-streamlit-flow.ja.pptx); rebuild with [`build_flow_deck.js`](slides/build_flow_deck.js)).

---

## 1. What we built

Type a station name or tap the map; the app draws a 1–20 km circle and lists the stores inside that accept shareholder perks, nearest first.

| | Count | What it means |
|---|---|---|
| 📍 Companies shown as pins | **10 companies, 5,465 stores** | Companies whose store lists may be published |
| 🔗 Link-only companies | **20** | Terms forbid copying; the app links to official store search and Google Maps |
| 🐙 Pull requests | **33** | 31 merged, 1 dropped over terms (#4), 1 waiting (#31) |
| ⏱️ Time | **about 9 hours** | From PR #1 (Dec 20, 2:15 JST) to merging #33 (11:31 JST) |

---

## 2. The loop

```mermaid
flowchart LR
  A["📱 Ask from a phone<br/>“Add company X”"] --> B["🤖 Claude builds<br/>one task per company"]
  B --> C["🐙 Pull request on GitHub<br/>explained as Before / After"]
  C --> D["✅ “Merge #N”<br/>the person decides"]
  D --> E["🚀 Streamlit deploys<br/>automatically in minutes"]
  E --> F["👀 Check in Safari<br/>send a screenshot"]
  F --> A
```

The person only **asks, says “merge”, and looks**. We went around this loop dozens of times in one day.

### Who did what

| | Role |
|---|---|
| 👤 You (phone) | Decide what to build; say “merge #N”; look at the live app and point out issues; delete leftover work branches |
| 🤖 Claude | Run one task per company in parallel; read site terms and decide whether data can be public; write CSV, code and PR text; test that the app does not crash |
| 🐙 GitHub | Keep code and store data; compare changes in pull requests; Actions fetch from store websites; rebuild data every month |
| 🚀 Streamlit Community Cloud | Publish automatically from `main` (no server to set up); Secrets hold private values |

**What the AI does not do on its own:** merging, deleting branches, setting keys or Secrets, and companies whose terms could not be read (e.g. Shimamura) always wait for the person.

---

## 3. Getting store data

Most company sites returned 403 to Claude's sandbox, so GitHub Actions fetched them instead.

```mermaid
flowchart LR
  R["1. Research<br/>perk page, store search, terms"] --> G["2. Fetch in Actions<br/>push to a work branch"]
  G --> X["3. Encrypt it<br/>public key, put on a branch"]
  X --> V["4. Make the CSV<br/>lat/lon, usable or not"]
  V --> P["5. Open a PR"]
```

- **Coordinates:** use official coordinates when the store search has them; otherwise geocode the address with GSI (Japan's geospatial authority) and then OpenStreetMap Nominatim, one request per second. Results are cached in `data/geocode_cache.csv`.
- **Count checks:** compare the number of phone numbers in the PDF with the store count and warn on a mismatch; log the change since the last run.
- **Monthly rebuild:** five workflows re-download official lists every month and commit. Adding a company is one line in `companies.csv` plus a push.

---

## 4. Handling each site's terms

The app is published from a public repository, so we read each company's site terms first.

```mermaid
flowchart LR
  T["Read the company's site terms"] --> Q{"No copying beyond<br/>private use?"}
  Q -- No --> Y["Publish the CSV<br/>→ pins on the map"]
  Q -- Yes --> N["Keep the CSV private<br/>→ links to official search and Google Maps"]
```

| Treatment | Companies |
|---|---|
| 📍 Pins (10 companies, 5,465 stores) | Toridoll 1,231 · Create Restaurants 971 · Skylark 904 (Tokyo & Kanagawa) · Saint Marc 851 · Joyfull 616 · Daisyo 272 · Via 263 · WDI 149 · Kichiri 123 · Asakuma 85 |
| 🔗 Links only (20) | AEON, McDonald's, Yoshinoya, Colowide, Matsuya, Zensho, Honeys, Komeda, Ootoya, Arcland, Bic Camera, Duskin, Doutor, Towa Food Service, Renoir, United & Collective, Yossix, Tsuruha, Hiramatsu, Watami |

### Finding nearby stores even for link-only companies

1. **Official store-search links (#26):** a table under the map. Once a station is set, each company gets the most specific link that works: near the station → prefecture → nationwide.
2. **A Google Maps button (#27–#30, #32):** see “Working with Google Maps” below.
3. **A private view (#13):** read CSVs from a private repository with a read-only token; pins appear only after typing the password in the sidebar.

---

## 5. Working with OpenStreetMap

Free OpenStreetMap is used in three places — the map itself, address positions and station positions. No API key is needed.

```mermaid
flowchart TB
  O(("OpenStreetMap"))
  O --> M["🗺️ Map tiles<br/>folium / Leaflet with pins on top"]
  O --> A["📍 Address → coordinates<br/>Nominatim when GSI finds nothing"]
  O --> S["🚉 Station position check<br/>PR #31"]
```

### Checking station positions (PR #31, awaiting merge)

It started when the owner noticed on the phone that the ★ (circle centre) for Yako station was off. We compared all 103 hand-typed stations with OpenStreetMap.

| | Count |
|---|---|
| Stations checked | 103 |
| Found in OpenStreetMap | 42 |
| Off by 500 m or more (fixed) | 18 (Yako ~2.3 km, Hachioji, Toyoda, Hiroshima, …) |
| Not found, original value kept | 61 (labelled “approximate” on screen) |

---

## 6. Working with Google Maps

We never send store data to Google Maps — only a search phrase such as “station + brand”. The button changed four times while checking on the phone.

```mermaid
flowchart LR
  A["#27 one button per brand"] --> B["#28 search together<br/>joined with OR, 5 per button"]
  B --> C["#29 pick a company = all brands"]
  C --> D["#30 just one button<br/>centred on the station, zoom = radius"]
```

- **Open from a pin:** every pin has “Open in Google Maps” for directions and opening hours.
- **URL format:** `/maps/search/<query>/@lat,lon,<zoom>z`. A 3 km radius → zoom 13, 1 km → 14 (same maths as the app map).
- **Ready to embed:** put a Maps Embed API key in Streamlit Secrets (`[google_maps] embed_key`) and Google Maps appears inside the app as tabs. Today there is no key, so it opens in a new tab.

---

## 7. Seen on the phone, fixed from one message

| Noticed on the phone | PR | Fix |
|---|---|---|
| “The map stays on the old place” | #7 | The map moves to the chosen place and zooms so the circle fits |
| “Choosing Matsuya should pick all its brands” | #29 | Choosing a company selects all of its brands |
| “One button is enough here” | #30 | Brand chips folded away; one button right under the company picker |
| “It doesn't seem centred on Yako station” | #31 | Stations checked against OpenStreetMap, 18 fixed (awaiting merge) |
| “Loading takes a while” | in progress | Show inputs and the map first, heavy parts afterwards |

---

## 8. Timeline (December 20, JST, by PR creation time)

| Time | Phase | PRs | What |
|---|---|---|---|
| 2:15 | Foundation | #1, #3, #7 | Per-company CSV and map pins, rules for non-public companies, map follows the place |
| 2:32– | Add companies | #2, #5–#25, #33 | Skylark, Toridoll, Via, Saint Marc, Asakuma, Joyfull, Daisyo, WDI, Kichiri and the link-only companies |
| 3:19 | Private view | #13 | Pins from private CSVs only with the password |
| 9:52 | Search links | #26–#30, #32 | Official-search table and the Google Maps button |
| 11:14 | Stations | #31 | Stations checked with OpenStreetMap (waiting) |

Merging #33 at 11:31 (Kichiri with 123 stores; Hiramatsu and Watami as links) brought the app to 10 pin companies and 20 link-only companies. Rock Field, Kakiyasu and Hiday Hidaka are being added in parallel.

---

## 9. What went wrong, and what we watched out for

| | What happened | What we did |
|---|---|---|
| 🚨 Store rows in a public log | A public Actions log printed 8 stores of a company that forbids copying | Deleted the log at once; logs now print counts only |
| 🌿 Work branches pile up | The sandbox cannot delete branches (403) | Emptied them and asked the owner to delete about 60 |
| 📍 Station positions were off | Hand-typed station coordinates had not been verified | Spotted on the phone and checked with OpenStreetMap (#31); 61 unmatched stations are labelled “approximate” |
| 🚫 A PR against the terms | The McDonald's store list (#4) cannot be published under its terms | Closed it; replaced by a one-line entry (#6) and a script to build it locally |
| 👀 Screens the AI cannot see | The sandbox cannot reach Google or the live app | The map look and OR search results were checked on the owner's phone |
| 🔀 Edits to the same file | Every PR appended a line to `companies.csv`, so later merges conflicted | Resolved by keeping every company's line |

---

## 10. Not yet checked, and what's next

- How far a Google Maps search with many brands joined by OR actually works (to be tried on the phone)
- No Maps Embed API key yet (with one, maps would appear inside the app)
- Station PR #31 awaits merge; 61 stations not found in OpenStreetMap still use hand-typed values
- The private repository, token and Secrets for the private view (#13) are not set up yet
- Faster loading and three more companies are in progress; Shimamura's site refuses fetching, so the approach is being discussed

---

## References

- Live app: https://yuutai-map.streamlit.app/
- [README.md](../README.md) (Japanese): usage, data format, non-public companies, private view setup
- [data/companies.csv](../data/companies.csv): company list (source, reference date, public or not)
- Maps and positions: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors / [Nominatim](https://nominatim.org/)
- [Google Maps URLs](https://developers.google.com/maps/documentation/urls/get-started) / [Maps Embed API](https://developers.google.com/maps/documentation/embed/get-started)
- [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud)
