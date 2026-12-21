# Product Brief: HA Alplakes

Status: Approved | Date: 2026-12-21

## Problem statement
Home Assistant users who live near or swim in Swiss and Alpine lakes have no easy way to see the lake's water temperature in their smart home. Alplakes (Eawag) publishes this data on its website. The values are computed by lake models; they are not readings from measuring stations. Getting it into Home Assistant today means building it by hand (REST/scrape templates), which is fragile and out of reach for most users. So the water temperature can't be put on dashboards or used in automations or notifications, for example "the lake is above 20 °C".

## Target users
- **Lake swimmer / outdoor enthusiast**: lives near a lake covered by Alplakes. Wants to see at a glance on the dashboard whether swimming is pleasant today. Not a developer, installs integrations through HACS and the UI.
- **Automation tinkerer**: uses the temperature as an input for automations and notifications (e.g. a "lake reached 18 °C" push message, seasonal reminders). Cares about reliable entities with stable IDs.
- **Maintainer (owner)**: uses the integration personally and maintains it on a best-effort basis. Needs it to be low-effort to run and keep compatible.

## Value proposition
- Installs in a few clicks through HACS and is set up in the UI by picking a lake. No YAML, no hand-made API calls.
- Gives a regular Home Assistant sensor, so it works with dashboards, history, statistics and automations out of the box.
- Each lake has one well-defined value, plus when it was last updated, so users can judge how fresh it is.

## Goals
- G-01: A user can add the integration and get a temperature sensor for a chosen Alplakes lake through the UI only, in under 5 minutes.
- G-02: Every configured lake gets one sensor with the current surface water temperature (°C) and the time the data was last updated.
- G-03: The integration runs for a full swimming season (May–September) on the owner's system without manual fixes.
- G-04: The integration meets the requirements for, and is accepted into, the HACS default store.
- G-05: Several lakes can be configured at the same time.

## Non-goals
- NG-01: Integration into Home Assistant Core.
- NG-02: Forecasts, depth profiles, time series or historical data import.
- NG-03: Other variables (currents, oxygen, chlorophyll, etc.).
- NG-04: Arbitrary coordinates / custom points within a lake.
- NG-05: Showing model metadata or uncertainty in the UI (origin documented only).
- NG-06: Custom dashboard cards, maps or visualisations.
- NG-07: Lakes or data sources outside Alplakes.
- NG-08: Guaranteed support, SLAs or a fixed release cadence.

## Constraints & assumptions
- Distributed as a HACS custom integration in a public repository.
- Maintenance is best effort; no deadline.
- **The data is simulated, not measured.** Alplakes serves model output (3D models for some lakes, a 1D model for about 140 lakes) and satellite products. It does not serve direct in-situ measurements. The temperature is a model estimate for the lake, not a reading at a beach. Users must be told this in the documentation.
- **Accuracy varies by lake and model.** Alplakes checks its models against measuring stations at about 30 lakes. Its website shows the error (RMSE) per lake and model, rated good below 1 °C, moderate from 1 to 2 °C and poor from 2 °C. For lakes without a reference station, accuracy is unknown. Forecast uncertainty grows with lead time (not relevant while only the current value is in scope). The documentation should state this; specific per-lake figures were not gathered (2026-12-21).
- **License: CC BY 4.0.** Use and redistribution are allowed, including commercially, with credit to Alplakes. Suggested attribution: "Data: Alplakes, Eawag (CC BY 4.0)". The integration must show this attribution. Alplakes explicitly welcomes third-party applications built on the data.
- **Fair use and rate limits.** The public API needs no account or key. It is rate limited per client and answers HTTP 429 when requests come too often. Clients must:
  - request only the data they need,
  - cache responses,
  - not poll more often than the data is updated,
  - identify themselves with a descriptive User-Agent that names the app and a contact. The contact is the project's public repository URL. Clients with generic User-Agents may be blocked without notice.
- **Update frequency.** The models run once each morning, so one useful update per day is expected.
- **No availability guarantee.** Alplakes provides the API "as is" and warns about intermittent downtime. The integration has to cope with outages.
- API changes are announced on an Eawag mailing list; the maintainer should subscribe.
- Must comply with HACS default-store requirements and Home Assistant integration conventions.

## Success metrics
- The owner's instance runs a full season (May–Sept 2027 or later) with no unplanned breakage.
- The PR to the HACS default store is accepted.
- Setup through the UI works without YAML (tested on a fresh HA instance).
- Sensor availability ≥ 99 % across a season, as long as Alplakes itself is available.

## Open questions
- What does "representative value for a lake" mean when Alplakes offers several (lake-wide mean, a specific reference point, multiple basins, different models for the same lake)? Resolve this in the spec.
- Which model should be used when a lake is covered by more than one?
- How should the integration behave out of season, or when no current data is available?
- Should the per-lake model accuracy be shown in the documentation, and can it be obtained in a stable way?

Resolved on 2026-12-21 from the Alplakes downloads page and API description: data origin (simulated), license (CC BY 4.0), rate limits and API key (no key, rate limited, User-Agent required), contacting Eawag (not required for use; joining the mailing list is recommended).
