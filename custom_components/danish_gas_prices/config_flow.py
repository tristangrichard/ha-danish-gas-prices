"""Config flow for Danish Gas Prices."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_NAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .api import GasPriceClient, GasPriceConnectionError
from .const import CONF_MUNICIPALITY, CONF_PRODUCT, CONF_SUPPLIER, DOMAIN
from .parser import ParseError, PriceList

_LOGGER = logging.getLogger(__name__)


def _select(options: dict[str, str]) -> SelectSelector:
    """Return a dropdown with the options in the order given."""
    return SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=value, label=label)
                for value, label in options.items()
            ],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


class DanishGasPricesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Choose a municipality, a supplier and a product."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._municipalities: dict[str, str] = {}
        self._prices: PriceList | None = None
        self._data: dict[str, str] = {}

    @property
    def _client(self) -> GasPriceClient:
        return GasPriceClient(async_get_clientsession(self.hass))

    def _suggested(self, key: str) -> str | None:
        """Return the current choice when reconfiguring."""
        if self.source == SOURCE_RECONFIGURE:
            return self._get_reconfigure_entry().data.get(key)
        return None

    def _form(
        self,
        step_id: str,
        key: str,
        options: dict[str, str],
        errors: dict[str, str] | None = None,
    ) -> ConfigFlowResult:
        """Show a form with one dropdown."""
        suggested = self._data.get(key) or self._suggested(key)
        default = suggested if suggested in options else vol.UNDEFINED
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {vol.Required(key, default=default): _select(options)}
            ),
            errors=errors or {},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the municipality."""
        errors: dict[str, str] = {}
        if not self._municipalities:
            try:
                self._municipalities = await self._client.async_get_municipalities()
            except GasPriceConnectionError as err:
                _LOGGER.debug("Cannot fetch the municipalities: %s", err)
                return self.async_abort(reason="cannot_connect")
            except ParseError as err:
                _LOGGER.error("Cannot read the municipalities: %s", err)
                return self.async_abort(reason="invalid_page")

        if user_input is not None:
            self._data = {CONF_MUNICIPALITY: user_input[CONF_MUNICIPALITY]}
            try:
                self._prices = await self._client.async_get_price_list(
                    user_input[CONF_MUNICIPALITY]
                )
            except GasPriceConnectionError as err:
                _LOGGER.debug("Cannot fetch the prices: %s", err)
                errors["base"] = "cannot_connect"
            except ParseError as err:
                _LOGGER.error("Cannot read the prices: %s", err)
                errors["base"] = "invalid_page"
            else:
                return await self.async_step_supplier()

        return self._form("user", CONF_MUNICIPALITY, self._municipalities, errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose again; the entities and their history are kept."""
        return await self.async_step_user()

    async def async_step_supplier(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the supplier."""
        if user_input is not None:
            self._data[CONF_SUPPLIER] = user_input[CONF_SUPPLIER]
            return await self.async_step_product()

        assert self._prices is not None
        suppliers = self._prices.suppliers()
        return self._form(
            "supplier",
            CONF_SUPPLIER,
            dict(sorted(suppliers.items(), key=lambda item: item[1].casefold())),
        )

    async def async_step_product(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the product."""
        if user_input is not None:
            self._data[CONF_PRODUCT] = user_input[CONF_PRODUCT]
            await self.async_set_unique_id(
                "_".join(
                    (
                        self._data[CONF_MUNICIPALITY],
                        self._data[CONF_SUPPLIER],
                        self._data[CONF_PRODUCT].casefold(),
                    )
                )
            )
            if self.source != SOURCE_RECONFIGURE:
                self._abort_if_unique_id_configured()
                return await self.async_step_name()

            entry = self._get_reconfigure_entry()
            other = self.hass.config_entries.async_entry_for_domain_unique_id(
                DOMAIN, self.unique_id or ""
            )
            if other is not None and other.entry_id != entry.entry_id:
                return self.async_abort(reason="already_configured")
            return self.async_update_reload_and_abort(
                entry, unique_id=self.unique_id, data=self._data
            )

        assert self._prices is not None
        products = {
            item.product: (
                item.product
                if item.total_price is None
                else f"{item.product} ({item.total_price:.2f} DKK/m³)"
            )
            for item in self._prices.products
            if item.supplier_id == self._data[CONF_SUPPLIER]
        }
        return self._form("product", CONF_PRODUCT, products)

    async def async_step_name(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name the device, which also decides the entity IDs."""
        default = f"Gaspris {self._data[CONF_PRODUCT]}"
        if user_input is not None:
            return self.async_create_entry(
                title=user_input[CONF_NAME].strip() or default, data=self._data
            )
        return self.async_show_form(
            step_id="name",
            data_schema=vol.Schema(
                {vol.Required(CONF_NAME, default=default): TextSelector()}
            ),
        )
