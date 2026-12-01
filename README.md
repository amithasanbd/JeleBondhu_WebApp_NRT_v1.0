![JeleBondhu — Friend of Fishermen](docs/assets/cover.png)

# JeleBondhu — NRT Digital Twin Ocean advisory (Bay of Bengal)

**Status: research prototype (version 1.0.0).** It is *not* an official warning service. It never replaces the Bangladesh Meteorological Department (BMD) warnings or Department of Fisheries notices, and it does not promise catch or safety.

Live site (after you enable GitHub Pages): `https://YOUR-GITHUB-USERNAME.github.io/JeleBondhu/`

## What the app does
For each of 2,125 sea cells and three vessel classes (country boat, mechanised boat, trawler) it combines three filters for the next 72 hours:

1. **Filter 1 - PAI-NRT** (potential-fishing-zone index, frozen 1996-2022 equations and thresholds).
2. **Filter 2 - marine safety** (wave, wind, gust, visibility, thunderstorm, current limits; return-time margin; official-warning gate; data confidence).
3. **Filter 3 - sustainability and rules** (closure calendar, protected-area candidates, Industrial-Fishing-Area layer as a *tag*).

The decision engine returns one of six states: `NO_GO`, `NO_ADVISORY`, `UNKNOWN`, `CAUTION`, `LOW_POTENTIAL`, `FAVOURABLE`. There is no state called "safe".

## Rules that are never relaxed
* A missing, unverified, expired or stale official warning is **UNKNOWN**, never "no warning".
* `FAVOURABLE` is blocked until the PAI-NRT calibration and temporal-compatibility gates are set to `true` in `config/release_gates.json`.
* MPA polygons, the IFA project layer and the four fishing grounds are **candidate spatial tags**, not legal exclusions, until a boundary is verified.
* Closure dates are year-specific. If the calendar does not cover the current year, annual closures are `UNKNOWN`.
* Climatology is never shown as a forecast. 24/48/72 h files carry their actual valid times.
* DEMO data are labelled DEMO everywhere and are replaced by the first live run.

## Repository layout
| Path | Content |
|---|---|
| `docs/` | The progressive web app (GitHub Pages root): `index.html` (Fisher Mode, Bangla-first), `scientific.html`, `js/`, `css/`, `translations/`, `assets/` |
| `docs/data/` | Published files rewritten by the workflows (`manifest.json`, warnings, advisory, forecasts) |
| `backend/` | 13 Python modules (`python -m backend.<name>`) |
| `config/`, `models/` | Frozen index files and editable rule files (all versioned) |
| `scientific_data/` | Spatial layers and climatology (parquet, GeoJSON, NetCDF) |
| `tests/` | `pytest` suite (also run before every publication) |
| `.github/workflows/` | Five workflows (ocean, weather, warnings, advisory, deploy) |

## First-time set-up (about 20 minutes)
1. Create an empty GitHub repository named `JeleBondhu` and upload the contents of the generated `JeleBondhu` folder (or `git push` it). Keep the large Excel databases (`excel_database/`) **out** of the repository.
2. *Settings > Secrets and variables > Actions*: add `COPERNICUSMARINE_SERVICE_USERNAME` and `COPERNICUSMARINE_SERVICE_PASSWORD` (free account at marine.copernicus.eu). Nothing secret is stored in any file.
3. *Settings > Pages*: Source = **GitHub Actions**. *Settings > Actions > General*: workflow permissions = **Read and write**.
4. Run the workflows once from the *Actions* tab in this order: *Update ocean forecast*, *Update marine weather*, *Update advisory*, then *Deploy PWA*.
5. Check `docs/data/publication_status.json` and the data-mode banner on the site. Until the first live run it shows **DEMO**.
6. The Copernicus dataset identifiers in `config/source_registry.json` were checked against the product manuals on 30 Nov 2026; confirm them once with `copernicusmarine describe`, and check the Open-Meteo model names on the first live run.

## Day-to-day jobs for the maintainer
* **Official warning:** when BMD issues or lifts a signal, add an entry to `config/bmd_signal.json` (`verified: true` only after you read the official bulletin). Without a fresh verified entry the state is UNKNOWN.
* **Every year:** enter the new official closure dates in the ban calendar (Notebook 2, JB25 / `config/ban_rules_bd.json`) and set `approval_status` and `review_due`. Never copy last year's dates.
* **MPA boundaries:** compare with the gazette, then mark verified in `config/regulatory_rules.json`.
* **Bangla text and audio:** have a native speaker review `config/reason_codes.json`, then set `bangla_native_review` to `true` in `config/release_gates.json`.

## Known limitations (also shown in the app)
Vessel limits are provisional; the weather grid is 0.25 degrees; the PAI is not shown to predict catch (thesis Table 6.4); no species model meets the evidence threshold; landing coordinates are supplied, not field-verified; the GeoAI emulator is not approved for operational decisions.

## Data and attribution
Contains modified Copernicus Marine Service information; weather data by Open-Meteo.com (CC BY 4.0); official warnings: Bangladesh Meteorological Department; GEBCO bathymetry. See `LICENSE` (software) and `CITATION.cff`.

## Cite
Nawshin Alam, Bangladesh Maritime University, Dhaka. JeleBondhu (v1.0.0). See `CITATION.cff`.
