"""Sensors for Danish Gas Prices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import municipality_url
from .const import CONF_MUNICIPALITY, CONF_PRODUCT, CONF_SUPPLIER, DOMAIN
from .coordinator import GasPriceConfigEntry, GasPriceCoordinator
from .parser import SUPPLIER_NAMES, GasProduct, PriceList

PARALLEL_UPDATES = 0

# The Energy dashboard needs the price in "<currency>/m³".
DKK_PER_M3 = "DKK/m³"
DKK_PER_MONTH = "DKK/month"
DKK_PER_YEAR = "DKK/year"


@dataclass(frozen=True, kw_only=True)
class GasPriceSensorDescription(SensorEntityDescription):
    """Describe a gas price sensor."""

    value_fn: Callable[[PriceList, GasProduct], StateType | date]


SENSORS = (
    # The main entity: it takes the name of the device.
    GasPriceSensorDescription(
        key="total_price",
        translation_key="total_price",
        name=None,
        native_unit_of_measurement=DKK_PER_M3,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda _, product: product.total_price,
    ),
    GasPriceSensorDescription(
        key="gas_price",
        translation_key="gas_price",
        native_unit_of_measurement=DKK_PER_M3,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda _, product: product.gas_price,
    ),
    GasPriceSensorDescription(
        key="system_tariff",
        translation_key="system_tariff",
        native_unit_of_measurement=DKK_PER_YEAR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda _, product: product.system_tariff,
    ),
    GasPriceSensorDescription(
        key="mandatory_fees",
        translation_key="mandatory_fees",
        native_unit_of_measurement=DKK_PER_MONTH,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda _, product: product.mandatory_fees,
    ),
    GasPriceSensorDescription(
        key="subscription",
        translation_key="subscription",
        native_unit_of_measurement=DKK_PER_YEAR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda _, product: product.subscription,
    ),
    GasPriceSensorDescription(
        key="binding_period",
        translation_key="binding_period",
        value_fn=lambda _, product: product.binding_period,
    ),
    GasPriceSensorDescription(
        key="published",
        translation_key="published",
        device_class=SensorDeviceClass.DATE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda price_list, _: price_list.published,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GasPriceConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        GasPriceSensor(entry.runtime_data, description) for description in SENSORS
    )


class GasPriceSensor(CoordinatorEntity[GasPriceCoordinator], SensorEntity):
    """One value of the chosen gas product."""

    _attr_attribution = "Data from Forsyningstilsynet (gasprisguiden.dk)"
    _attr_has_entity_name = True
    entity_description: GasPriceSensorDescription

    def __init__(
        self, coordinator: GasPriceCoordinator, description: GasPriceSensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        supplier_id = entry.data[CONF_SUPPLIER]
        self.entity_description = description
        # Based on the entry, so the history survives a change of product.
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=entry.title,
            manufacturer=SUPPLIER_NAMES.get(supplier_id, supplier_id),
            model=entry.data[CONF_PRODUCT],
            configuration_url=municipality_url(entry.data[CONF_MUNICIPALITY]),
        )

    @property
    def _product(self) -> GasProduct | None:
        data = self.coordinator.config_entry.data
        return self.coordinator.data.find(data[CONF_SUPPLIER], data[CONF_PRODUCT])

    @property
    def available(self) -> bool:
        """Return if the product is still in the price list."""
        return super().available and self._product is not None

    @property
    def native_value(self) -> StateType | date:
        """Return the value."""
        if (product := self._product) is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data, product)
