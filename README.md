# HA Alplakes

Home Assistant integration that shows the current surface water temperature of lakes in and around the Alps. The data comes from [Alplakes](https://www.alplakes.eawag.ch/), a lake data platform run by Eawag.

Each lake you add gets one temperature sensor in °C. Large lakes are split into several basins, and you add the basin you are interested in.

## About the data

- **Simulated values:** the temperatures are simulated by a lake model, not measured.
- **Accuracy:** model accuracy varies by lake. Alplakes shows the error of its models per lake on its [performance page](https://www.alplakes.eawag.ch/performance); this integration uses the model called Simstrat.
- **Attribution:** Data: Alplakes, Eawag (CC BY 4.0)

This project is not affiliated with Eawag.

## Installation

You need Home Assistant 2026.10.0 or newer. The integration is not in the HACS catalog yet, so you add it as a custom repository.

**Home Assistant 2026.11 or newer** (HACS is built in as the Marketplace):

1. Go to **Settings > Marketplace** and select **Add from link**. Home Assistant may ask you to connect a GitHub account first.
2. Enter `https://github.com/cnb2412/ha_alplakes` and select **Add**.
3. Open **Alplakes** in the list and select **Install**.
4. Restart Home Assistant if it asks you to.

**Home Assistant 2026.10** with [HACS](https://hacs.xyz/):

1. Open HACS, select the three dots in the top right corner, then **Custom repositories**.
2. Enter `https://github.com/cnb2412/ha_alplakes`, select the type **Integration** and add it.
3. Open **Alplakes** in HACS and download it.
4. Restart Home Assistant.

## Add a basin

1. Go to **Settings > Devices & services**, select **Add integration** and search for **Alplakes**.
2. Select your first basin. Loading the list can take several seconds.
3. To add another basin, open the **Alplakes** integration and select **Add basin**.

If Alplakes is unreachable, the dialog says so and you can try again. Basins are shown with their English name, for example "Lake Zurich – Upper Lake". A basin that is new in Alplakes appears with a readable form of its Alplakes identifier until a release adds its name.

## The sensor

- The sensor shows the temperature for the current time. The model has one value every 3 hours.
- The integration retrieves new data every 3 hours. The attribute `last_successful_retrieval` shows when this last worked.
- If Alplakes cannot be reached, the sensor keeps showing values from the last retrieved data. It becomes unavailable 48 hours after the last successful retrieval.
- After a restart of Home Assistant, the sensor is unavailable until the first successful retrieval.
- When you add or remove a basin, the sensors of your other basins are unavailable for a moment.

## Remove a basin

1. Go to **Settings > Devices & services** and open the **Alplakes** integration.
2. Open the menu of the basin and delete it. Its sensor is removed as well.

To remove everything, delete the **Alplakes** integration there, then uninstall it in the Marketplace or in HACS.

## Problems

Please report problems in the [issue tracker](https://github.com/cnb2412/ha_alplakes/issues). The project is maintained on a best-effort basis.
