"""Constants for the Danish Gas Prices integration."""

from datetime import timedelta

DOMAIN = "danish_gas_prices"

CONF_MUNICIPALITY = "municipality"
CONF_SUPPLIER = "supplier"
CONF_PRODUCT = "product"

BASE_URL = "https://gasprisguiden.dk"

UPDATE_INTERVAL = timedelta(days=1)
# After a failed update, do not wait a whole day before trying again.
RETRY_INTERVAL = timedelta(hours=1)
