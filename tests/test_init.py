"""Tests for setup, updates and the sensors."""

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.danish_gas_prices.const import DOMAIN

from .conftest import PAGE_URL, PRODUCT

TOTAL = "sensor.gaspris"


async def _setup(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _later(hass, freezer, **delta):
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_sensors(hass, entry, aioclient_mock, page_html):
    aioclient_mock.get(PAGE_URL, text=page_html)
    await _setup(hass, entry)

    states = {
        entity.entity_id: hass.states.get(entity.entity_id)
        for entity in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    }
    assert {key: state.state for key, state in states.items()} == {
        TOTAL: "15.22",
        f"{TOTAL}_gas_price": "10.81",
        f"{TOTAL}_system_tariff": "2051.44",
        f"{TOTAL}_mandatory_fees": "0.0",
        f"{TOTAL}_subscription": "150.0",
        f"{TOTAL}_binding_period": "5 måneder",
        f"{TOTAL}_prices_published": "2026-12-11",
    }
    attributes = states[TOTAL].attributes
    assert attributes["unit_of_measurement"] == "DKK/m³"
    assert attributes["state_class"] == "measurement"
    assert attributes["friendly_name"] == "Gaspris"

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_daily_update(hass, entry, aioclient_mock, page_html, freezer):
    aioclient_mock.get(PAGE_URL, text=page_html, headers={"ETag": '"one"'})
    await _setup(hass, entry)
    assert aioclient_mock.call_count == 1

    # Unchanged page.
    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, status=304)
    await _later(hass, freezer, hours=23)
    assert aioclient_mock.call_count == 0
    await _later(hass, freezer, hours=1, minutes=1)
    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][3]["If-None-Match"] == '"one"'
    assert hass.states.get(TOTAL).state == "15.22"

    # New prices.
    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, text=page_html.replace("15,22 kr.", "13,5 kr."))
    await _later(hass, freezer, days=1, minutes=1)
    assert hass.states.get(TOTAL).state == "13.5"


@pytest.mark.parametrize("response", [{"status": 500}, {"text": "<html></html>"}])
async def test_failure_keeps_last_price(
    hass, entry, aioclient_mock, page_html, freezer, caplog, response
):
    aioclient_mock.get(PAGE_URL, text=page_html)
    await _setup(hass, entry)

    # The last known price is kept, with a retry every hour and one warning.
    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, **response)
    await _later(hass, freezer, days=1, minutes=1)
    await _later(hass, freezer, hours=1, minutes=1)
    assert aioclient_mock.call_count == 2
    assert hass.states.get(TOTAL).state == "15.22"
    assert caplog.text.count("using the last known ones") == 1

    # New prices are picked up by the next retry, then daily updates resume.
    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, text=page_html.replace("15,22 kr.", "13,5 kr."))
    await _later(hass, freezer, hours=1, minutes=1)
    assert hass.states.get(TOTAL).state == "13.5"
    assert entry.runtime_data.update_interval == timedelta(days=1)


async def test_long_failure(hass, entry, aioclient_mock, page_html, freezer):
    aioclient_mock.get(PAGE_URL, text=page_html)
    await _setup(hass, entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, status=500)
    await _later(hass, freezer, days=2, hours=23)
    assert hass.states.get(TOTAL).state == "15.22"
    await _later(hass, freezer, hours=2)
    assert hass.states.get(TOTAL).state == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, text=page_html)
    await _later(hass, freezer, hours=1, minutes=1)
    assert hass.states.get(TOTAL).state == "15.22"


async def test_setup_retry(hass, entry, aioclient_mock):
    aioclient_mock.get(PAGE_URL, exc=TimeoutError)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_changed_page(hass, entry, aioclient_mock):
    aioclient_mock.get(PAGE_URL, text="<html></html>")
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_missing_product(hass, entry, aioclient_mock, page_html, freezer):
    aioclient_mock.get(PAGE_URL, text=page_html.replace(PRODUCT, "Nyt navn"))
    await _setup(hass, entry)
    issue = (DOMAIN, f"product_missing_{entry.entry_id}")
    assert issue in ir.async_get(hass).issues
    assert hass.states.get(TOTAL).state == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(PAGE_URL, text=page_html)
    await _later(hass, freezer, days=1, minutes=1)
    assert issue not in ir.async_get(hass).issues
    assert hass.states.get(TOTAL).state == "15.22"


async def test_remove_clears_issue(hass, entry, aioclient_mock, page_html):
    aioclient_mock.get(PAGE_URL, text=page_html.replace(PRODUCT, "Nyt navn"))
    await _setup(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    assert not [i for i in ir.async_get(hass).issues if i[0] == DOMAIN]
