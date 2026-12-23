"""Data update coordinator for Danish Gas Prices."""

from __future__ import annotations

from datetime import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import GasPriceClient, GasPriceConnectionError
from .const import (
    CONF_MUNICIPALITY,
    CONF_PRODUCT,
    CONF_SUPPLIER,
    DOMAIN,
    MAX_DATA_AGE,
    RETRY_INTERVAL,
    UPDATE_INTERVAL,
)
from .parser import ParseError, PriceList

_LOGGER = logging.getLogger(__name__)

type GasPriceConfigEntry = ConfigEntry[GasPriceCoordinator]


def product_issue_id(entry: ConfigEntry) -> str:
    """Return the ID of the issue raised when the product is gone."""
    return f"product_missing_{entry.entry_id}"


class GasPriceCoordinator(DataUpdateCoordinator[PriceList]):
    """Fetch the price list of one municipality once a day."""

    config_entry: GasPriceConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GasPriceConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self.client = GasPriceClient(async_get_clientsession(hass))
        self._last_fetched: datetime | None = None
        self._failing = False

    def _handle_failure(self, translation_key: str, err: Exception) -> PriceList:
        """Return the last known prices, or raise if they are too old."""
        self.update_interval = RETRY_INTERVAL
        if (
            self._last_fetched is None
            or dt_util.utcnow() - self._last_fetched > MAX_DATA_AGE
        ):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key=translation_key,
                translation_placeholders={"error": str(err)},
            ) from err
        if not self._failing:
            _LOGGER.warning(
                "Could not update the gas prices, using the last known ones: %s", err
            )
        self._failing = True
        return self.data

    async def _async_update_data(self) -> PriceList:
        """Fetch the price list."""
        data = self.config_entry.data
        try:
            price_list = await self.client.async_get_price_list(data[CONF_MUNICIPALITY])
        except GasPriceConnectionError as err:
            return self._handle_failure("cannot_connect", err)
        except ParseError as err:
            return self._handle_failure("invalid_page", err)
        if self._failing:
            _LOGGER.info("Fetching the gas prices works again")
        self._failing = False
        self._last_fetched = dt_util.utcnow()
        self.update_interval = UPDATE_INTERVAL

        issue_id = product_issue_id(self.config_entry)
        if price_list.find(data[CONF_SUPPLIER], data[CONF_PRODUCT]):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        else:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="product_missing",
                translation_placeholders={
                    "name": self.config_entry.title,
                    "product": data[CONF_PRODUCT],
                },
            )
        return price_list
