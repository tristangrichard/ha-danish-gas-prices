"""The Danish Gas Prices integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN
from .coordinator import GasPriceConfigEntry, GasPriceCoordinator, product_issue_id

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: GasPriceConfigEntry) -> bool:
    """Set up Danish Gas Prices from a config entry."""
    coordinator = GasPriceCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GasPriceConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: GasPriceConfigEntry) -> None:
    """Clean up when a config entry is removed."""
    ir.async_delete_issue(hass, DOMAIN, product_issue_id(entry))
