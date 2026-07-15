# Summit Fire 2026 — a live, pre-outcome building-exposure forecast

## What this is, in plain words

The Summit Fire started on 10 July 2026 in the mountains of northern Los Angeles
County, California. While it was still burning — and **before anyone had
published which buildings burned and which survived** — we used public data and
a physics model to rank the buildings near the fire by how exposed each one is.
This folder is the frozen record of that forecast.

The whole point is *timing*. Anyone can "predict" a fire after the fact. The
value here is proof that this ranking existed **before the outcomes were known**.
That proof is two things anyone can check:

1. the **date on the git commit** that added this folder, and
2. the **data fingerprints** in `MANIFEST.sha256` — a fingerprint is a short
   code computed from a file's exact contents, so it proves precisely which
   bytes went into the forecast and that they have not changed since.

No machine-learning model was trained here, and no language model was asked
anything. This is a deterministic physics calculation: the same inputs always
give the same ranking.

## The fire (from official live feeds, 15 July 2026)

- **Incident:** Summit Fire, Los Angeles County, California.
- **Official id (IRWIN):** `{5A2DB248-4450-48D2-925C-0B1404F927A8}`.
- **Started:** 2026-07-10 19:48 UTC (NIFC WFIGS "fire discovery" time).
- **Ignition location:** longitude -117.68601, latitude 34.45499 (eastern San
  Gabriel Mountains, north of the community of Wrightwood).
- **Size / containment when we drew the study area:** 2,690 acres; the public
  feed reported it growing toward containment over the days after the brief we
  were given (which cited 8% contained on 15 July). The important fact for this
  forecast is that **building damage outcomes were not published** at commit
  time — that is what makes this a real pre-outcome forecast.
- **Perimeter used to define the study area:** NIFC WFIGS Interagency
  Perimeters (current), perimeter timestamp 2026-07-15 03:06 UTC. Its bounding
  box is roughly [-117.70864, 34.40086, -117.67214, 34.45198]. The perimeter is
  used **only** to draw the study area — it is never fed into the physics model.

## The study area and the buildings

We drew a generous threat-area rectangle around and downwind of the fire:
longitude -117.75 to -117.60, latitude 34.35 to 34.48 (about 14 km by 14 km),
extending south-east toward the Wrightwood community and the high-desert edge —
the near-term downwind direction under the weather forecast. Inside that
rectangle there are **5,322 pre-fire buildings**, and those are the buildings the
forecast ranks.

## What data went in, and why each layer is honest

Every layer below was checked by the repository's "temporal-admission law" — an
automatic rule that refuses any file it cannot prove existed **before the fire's
outcomes**. Only layers it labelled `forecast_clean` were allowed into the
physics model.

Included (all `forecast_clean`):

- **Building footprints** — Microsoft US Building Footprints v2, published
  2021-03-27 from 2019–2020 imagery. Strictly pre-fire; these are the things we
  rank. We deliberately did **not** fetch any damage records — those are the
  outcomes the forecast is predicting, and they are not published yet.
- **Fuel** — LANDFIRE LF2024 fire-behaviour fuel model (capability year 2024;
  the LF2024 CONUS rollout dates all fall before the July 2026 ignition). This
  is the most current pre-fire fuel map an operational forecaster would have
  used. It drives the fire-spread physics.
- **Pre-fire vegetation greenness (NDVI)** — Sentinel-2 satellite image from
  2026-07-06 (four days before ignition; 0.04% cloud). Greener/drier vegetation
  changes a building's exposure.

Deliberately left out (honesty over coverage — a smaller honest forecast beats a
bigger tainted one):

- **Tree canopy** — the registered service mixes many years (1985–2024) and the
  deterministic fetcher cannot cleanly pick a single pre-fire edition to prove,
  so we omitted it; the model uses a neutral canopy default.
- **Elevation / terrain** — the only registered elevation source is a live
  service the law cannot prove predates the fire, so we omitted it; the model
  runs flat-terrain (no slope wind-acceleration).

Weather (wind):

- The wind is the **National Weather Service forecast** for the days ahead
  (Los Angeles/Oxnard office gridpoint, issued 2026-07-15 08:33 UTC): light
  winds from the west/west-north-west, backing to south-west later. It enters
  the model as forward-looking wind numbers, **not** as an observed fire-day
  measurement. A weather forecast carries no information about which buildings
  burned, so it is not "cheating" (leakage). Full forecast values are in the
  forecast receipt.

## What the forecast claims (and does not claim)

It claims a **relative ranking**: which buildings in the study area are most vs
least exposed, given only pre-fire information and the fire's ignition point and
forecast wind. It does **not** claim a probability that a specific building will
burn, and it is **not** yet checked against what actually happened — that
comparison is a strictly later, separate step, to be done only once official
damage inspections are released, and it must not peek at those outcomes now.

## How it was made (reproducible)

- Acquisition plan: `PLAN.yaml` in this folder (lists every source, bounding
  box, and expected layer).
- Run the acquisition:
  `.venv/bin/python experiments/summit2026-live-forecast/acquire.py --footprints-zip <local Microsoft California archive>`
  (the plan's reproduction command; the footprint archive is fetched from its
  registered URL — the drill uses parallel range requests for that one 466 MB
  file because the endpoint throttles a single stream).
- Run the forecast:
  `.venv/bin/python experiments/summit2026-live-forecast/forecast_run.py`
- Fingerprints of every acquired file: `MANIFEST.sha256` (this folder).
- The ranked forecast and its full provenance:
  `experiments/summit2026-live-forecast/outputs/`.

## Manifest fingerprint

The pack manifest `MANIFEST.sha256` fingerprints every acquired file. Its own
sha256 at commit time is recorded in the forecast receipt
(`experiments/summit2026-live-forecast/outputs/summit2026_forecast_receipt.json`,
field `pack_manifest_sha256`).
