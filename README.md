# Danish Gas Prices for Home Assistant

<img src="custom_components/danish_gas_prices/brand/icon.png" alt="" width="96">

The current Danish gas price for your municipality (*kommune*), supplier (*leverandør*) and product, from [Gasprisguiden.dk](https://gasprisguiden.dk). Use it as the gas price in the Energy dashboard.

Gasprisguiden is run by the Danish Utility Regulator (Forsyningstilsynet). Suppliers are required by law to report their prices to it. This integration is not affiliated with either.

## Sensors

| Sensor | Gasprisguiden | Unit |
| --- | --- | --- |
| *(the name you choose)* | Samlet pris pr. m³ | DKK/m³ |
| Gas price | Gaspris pr. m³ | DKK/m³ |
| System tariff | Systemtarif pr. år | DKK/year |
| Mandatory fees | Obl. gebyrer pr. md. | DKK/month |
| Subscription | Abonnement pr. år | DKK/year |
| Binding period | Bindingsperiode | |
| Prices published | The date on the page | |

All prices include VAT and apply to a consumption of up to 6,000 m³ a year. The total price (*samlet pris*) is the gas price plus the part of the distribution tariff that depends on consumption, the emergency supply tariff and the CO₂, NOx and energy taxes. The system tariff, fees and subscription are fixed costs and are **not** part of it.

## Installation

You need Home Assistant 2026.3 or later. The integration is installed through the Marketplace, which is built into Home Assistant since 2026.11. On older versions, use [HACS](https://hacs.xyz).

### 1. Add it to the Marketplace

The quickest way is this button, which opens the repository in your own Home Assistant:

[![Open the repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tristangrichard&repository=ha-danish-gas-prices&category=integration)

Or add it by hand:

1. Go to **Settings > Marketplace** and select **Add from link** in the upper-right corner.
2. Under **GitHub link**, enter `https://github.com/tristangrichard/ha-danish-gas-prices` and select **Add**.
3. If Home Assistant asks you to connect a GitHub account, follow the steps shown. It needs this to add repositories by link and keep them up to date.

### 2. Install it

1. Search for **Danish Gas Prices** in the Marketplace, open it and install it.
2. Restart Home Assistant.

<details>
<summary>Home Assistant 2026.3 to 2026.10, with HACS</summary>

1. Open HACS, open the menu with the three dots and choose **Custom repositories**.
2. Enter `https://github.com/tristangrichard/ha-danish-gas-prices`, choose **Integration** as the type and select **Add**.
3. Search for **Danish Gas Prices**, open it and select **Download**.
4. Restart Home Assistant.

</details>

### 3. Set it up

[![Add the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=danish_gas_prices)

1. Go to **Settings > Devices & services > Add integration** and choose **Danish Gas Prices**.
2. Choose your municipality, supplier and product.
3. Choose a name. The total price sensor gets this name, and the names of the other sensors start with it.

To follow several products, add the integration once for each. After changing contract, open the menu of the entry under **Settings > Devices & services > Danish Gas Prices** and choose **Reconfigure** to change the municipality, supplier or product. The entities and their history are kept.

## Energy dashboard

Go to **Settings > Dashboards > Energy**, edit your gas source, choose **Use an entity with current price** and select the total price sensor.

## Updates

The prices are fetched once a day. If that fails, the last known prices are kept and it tries again every hour; after three days without success the sensors become unavailable. Gasprisguiden itself is updated less often; *Prices published* shows when.

If a product disappears from Gasprisguiden, its sensors become unavailable and a repair issue asks you to choose another one.

## Good to know

- Gasprisguiden shows suppliers as logos without a name. The integration knows the current suppliers; a new one is shown by its web address until it is added. Please [open an issue](https://github.com/tristangrichard/ha-danish-gas-prices/issues) if you see one.
- The prices are indicative. Your contract and your supplier's bill decide what you pay.
