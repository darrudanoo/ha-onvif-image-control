"""Companion services for the ONVIF connections already managed by HA."""
import asyncio
from collections import defaultdict

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, entity_registry as er

from .imaging import PARAMETERS, adjust, inspect_settings

DOMAIN = "onvif_imagem"
READ_SCHEMA = vol.Schema({vol.Required("camera"): cv.entity_id})
WRITE_SCHEMA = READ_SCHEMA.extend({vol.Optional(name): vol.Coerce(float) for name in PARAMETERS})
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def resolve_camera(hass, entity_id):
    entity = er.async_get(hass).async_get(entity_id)
    if entity is None or entity.domain != "camera" or entity.platform != "onvif":
        raise HomeAssistantError("Select a camera entity from the ONVIF integration.")
    entry = hass.config_entries.async_get_entry(entity.config_entry_id)
    if entry is None or entry.domain != "onvif" or entry.state is not ConfigEntryState.LOADED:
        raise HomeAssistantError("The camera's ONVIF integration must be loaded.")
    device = entry.runtime_data
    if not device.capabilities.imaging:
        raise HomeAssistantError("The camera does not advertise ONVIF Imaging support.")
    # HA 2026.11 identifies camera profiles as MAC-or-serial#profile-token.
    # Match exactly; never select a different video source by guessing.
    if "#" not in entity.unique_id:
        raise HomeAssistantError("ONVIF profile could not be identified.")
    token = entity.unique_id.rsplit("#", 1)[1]
    profile = next((p for p in device.profiles if p.token == token), None)
    if profile is None or not profile.video_source_token:
        raise HomeAssistantError("ONVIF video source could not be identified.")
    return entry, device, profile.video_source_token


async def async_setup_entry(hass: HomeAssistant, entry):
    locks = defaultdict(asyncio.Lock)

    async def execute(call: ServiceCall, write=False):
        entity_id = call.data["camera"]
        # Respect the caller's camera permissions for direct user requests.
        if call.context.user_id is not None:
            user = await hass.auth.async_get_user(call.context.user_id)
            permission = "control" if write else "read"
            if user is None or not user.permissions.check_entity(entity_id, permission):
                raise HomeAssistantError("Camera access denied.")
        config, _, source = resolve_camera(hass, entity_id)
        async with locks[(config.entry_id, source)]:
            # Resolve again after waiting for a preceding call, in case HA reloaded the entry.
            config, device, source = resolve_camera(hass, entity_id)
            try:
                async with asyncio.timeout(35):
                    service = await device.device.create_imaging_service()
                    if write:
                        result = await adjust(service, source, {n: call.data[n] for n in PARAMETERS if n in call.data})
                    else:
                        result = {"parametros": await inspect_settings(service, source)}
            except ValueError as err:
                raise HomeAssistantError(str(err)) from None
            except Exception as err:
                # Avoid disclosing authentication or transport details in traces.
                message = "ONVIF error: " + type(err).__name__
                if write:
                    message += ". Inspect the camera before retrying."
                raise HomeAssistantError(message) from None
            return {"camera": entity_id, **result}

    async def read(call):
        return await execute(call)

    async def write(call):
        return await execute(call, write=True)

    hass.services.async_register(DOMAIN, "consultar", read, schema=READ_SCHEMA, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN, "ajustar", write, schema=WRITE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_unload_entry(hass: HomeAssistant, entry):
    hass.services.async_remove(DOMAIN, "consultar")
    hass.services.async_remove(DOMAIN, "ajustar")
    return True
