"""Companion actions and native schedules for existing HA ONVIF connections."""
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .camera import ImagingController
from .imaging import PARAMETERS
from .scheduler import ImagingScheduler

DOMAIN = "onvif_imagem"
READ_SCHEMA = vol.Schema({vol.Required("camera"): cv.entity_id})
WRITE_SCHEMA = READ_SCHEMA.extend({vol.Optional(name): vol.Coerce(float) for name in PARAMETERS})
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(hass: HomeAssistant, entry):
    controller = ImagingController(hass)
    scheduler = ImagingScheduler(hass, entry, controller)
    entry.runtime_data = scheduler
    await scheduler.start()

    async def execute(call: ServiceCall, write=False):
        entity_id = call.data["camera"]
        if call.context.user_id is not None:
            user = await hass.auth.async_get_user(call.context.user_id)
            permission = "control" if write else "read"
            if user is None or not user.permissions.check_entity(entity_id, permission):
                raise HomeAssistantError("Camera access denied.")
        requested = ({n: call.data[n] for n in PARAMETERS if n in call.data}
                     if write else None)
        return await controller.execute(entity_id, requested)

    async def read(call):
        return await execute(call)

    async def write(call):
        return await execute(call, write=True)

    hass.services.async_register(DOMAIN, "consultar", read, schema=READ_SCHEMA, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "ajustar", write, schema=WRITE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_unload_entry(hass: HomeAssistant, entry):
    await entry.runtime_data.stop()
    hass.services.async_remove(DOMAIN, "consultar")
    hass.services.async_remove(DOMAIN, "ajustar")
    return True


async def async_remove_entry(hass: HomeAssistant, entry):
    await Store(hass, 1, f"onvif_imagem.{entry.entry_id}.schedule").async_remove()
