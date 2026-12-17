import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.beacon_access.const import DOMAIN


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations):
    yield


@pytest.fixture
async def setup(hass, hass_client_no_auth):
    """Set the integration up on a hass with the http server running."""
    hass.config.time_zone = "Africa/Johannesburg"
    from homeassistant.util import dt as dt_util
    dt_util.set_default_time_zone(dt_util.get_time_zone("Africa/Johannesburg"))
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return hass.data[DOMAIN]["manager"]
