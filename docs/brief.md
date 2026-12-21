# Product Brief: HA Alplakes

## Problem statement
Home Assistant users who live near or swim in Swiss and Alpine lakes have no easy way to see the lake's water temperature in their smart home. Alplakes (Eawag) publishes this data on its website. Getting it into Home Assistant today means building it by hand (REST/scrape templates), which is fragile and out of reach for most users. So the water temperature can't be put on dashboards or used in automations or notifications, for example "the lake is above 20 °C".

## Target users
- **Lake swimmer / outdoor enthusiast**: lives near a lake covered by Alplakes. Wants to see at a glance on the dashboard whether swimming is pleasant today. Not a developer, installs integrations through HACS and the UI.
- **Automation tinkerer**: uses the temperature as an input for automations and notifications (e.g. a "lake reached 18 °C" push message, seasonal reminders). Cares about reliable entities with stable IDs.
- **Maintainer (owner)**: uses the integration personally and maintains it on a best-effort basis. Needs it to be low-effort to run and keep compatible.

## Value proposition
- Installs in a few clicks through HACS and is set up in the UI by picking a lake. No YAML, no hand-made API calls.
- Gives a regular Home Assistant sensor, so it works with dashboards, history, statistics and automations out of the box.
- Each lake has one well-defined value, plus when it was last updated, so users can judge how fresh it is.

## Goals
1. A user can add the integration and get a temperature sensor for a chosen Alplakes lake through the UI only, in under 5 minutes.
2. Every configured lake gets one sensor with the current surface water temperature (°C) and the time the data was last updated.
3. The integration runs for a full swimming season (May–September) on the owner's system without manual fixes.
4. The integration meets the requirements for, and is accepted into, the HACS default store.
5. Several lakes can be configured at the same time.

## Non-goals
- Integration into Home Assistant Core.
- Forecasts, depth profiles, time series or historical data import.
- Other variables (currents, oxygen, chlorophyll, etc.).
- Arbitrary coordinates / custom points within a lake.
- Showing model metadata or uncertainty in the UI (origin documented only).
- Custom dashboard cards, maps or visualisations.
- Lakes or data sources outside Alplakes.
- Guaranteed support, SLAs or a fixed release cadence.

## Constraints & assumptions
- Distributed as a HACS custom integration in a public repository.
- Maintenance is best effort; no deadline.
- Must stay within Alplakes' terms of use and give whatever attribution they require. *(Not checked yet.)*
- Assumption: Alplakes provides a free, publicly reachable programmatic interface without user accounts. *(Not checked yet: the API docs host did not resolve on 2026-12-21.)*
- Assumption: the temperature values are mostly model-based (simulation) rather than measured. *(Not checked yet.)*
- Assumption: data updates no more than a few times a day, so polling more often adds no value and puts load on a public research service.
- Must comply with HACS default-store requirements and Home Assistant integration conventions.

## Success metrics
- The owner's instance runs a full season (May–Sept 2027 or later) with no unplanned breakage.
- The PR to the HACS default store is accepted.
- Setup through the UI works without YAML (tested on a fresh HA instance).
- Sensor availability ≥ 99 % across a season, as long as Alplakes itself is available.

## Open questions
- Is the data modelled or measured, and should the sensor name or documentation say so?
- What do the license and attribution requirements say about redistributing the data through a third-party integration?
- Are there rate limits, and is an API key needed?
- What does "representative value for a lake" mean when Alplakes offers several (lake-wide mean, a specific reference point, multiple basins)? Resolve this in the spec.
- How should the integration behave out of season, or when no current data is available?
- Should the project contact Eawag/Alplakes, for courtesy or permission?
