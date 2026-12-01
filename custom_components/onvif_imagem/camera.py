"""Locate ONVIF video sources and share one imaging connection/lock per source."""
import asyncio
from collections import Counter, defaultdict
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .imaging import adjust, inspect_settings


@dataclass(frozen=True)
class CameraSource:
    key: str
    name: str
    entity_id: str


def source_key(entry_id, source):
    """Keep the same identity across entity renames and stream profile changes."""
    return f"{entry_id}:{source}"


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



def discover_cameras(hass):
    """List each loaded, enabled ONVIF video source once, not each stream."""
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    result = {}
    for entry in hass.config_entries.async_loaded_entries("onvif"):
        runtime = entry.runtime_data
        if not runtime.capabilities.imaging:
            continue
        # Prefer the first available profile in the ONVIF profile list.
        order = {p.token: i for i, p in enumerate(runtime.profiles)}
        entities = sorted(
            er.async_entries_for_config_entry(registry, entry.entry_id),
            key=lambda e: (order.get(e.unique_id.rsplit("#", 1)[-1], len(order)), e.entity_id),
        )
        for entity in entities:
            if entity.domain != "camera" or entity.platform != "onvif" or entity.disabled_by is not None:
                continue
            try:
                _, _, source = resolve_camera(hass, entity.entity_id)
            except HomeAssistantError:
                continue
            key = source_key(entry.entry_id, source)
            if key in result:
                continue
            device = devices.async_get(entity.device_id) if entity.device_id else None
            name = ((getattr(device, "name_by_user", None) or getattr(device, "name", None))
                    or entity.name or entity.original_name or entry.title)
            result[key] = CameraSource(key, name, entity.entity_id)
    counts = Counter(camera.name for camera in result.values())
    return {
        key: CameraSource(key, camera.name if counts[camera.name] == 1 else
                          f"{camera.name} ({camera.entity_id})", camera.entity_id)
        for key, camera in result.items()
    }


class ImagingController:
    """Serialize scheduled and manual actions affecting the same video source."""

    def __init__(self, hass):
        self.hass = hass
        self.locks = defaultdict(asyncio.Lock)

    async def execute(self, entity_id, requested=None, *, expected_key=None, guard=None):
        entry, _, source = resolve_camera(self.hass, entity_id)
        key = source_key(entry.entry_id, source)
        if expected_key is not None and expected_key != key:
            raise HomeAssistantError("ONVIF video source changed; inspect before retrying.")
        async with self.locks[key]:
            entry, device, source = resolve_camera(self.hass, entity_id)
            if source_key(entry.entry_id, source) != key:
                raise HomeAssistantError("ONVIF video source changed; inspect before retrying.")
            if guard is not None and not guard():
                return None
            try:
                async with asyncio.timeout(35):
                    service = await device.device.create_imaging_service()
                    if requested is None:
                        result = {"parametros": await inspect_settings(service, source)}
                    else:
                        result = await adjust(service, source, requested)
            except ValueError as err:
                raise HomeAssistantError(str(err)) from None
            except Exception as err:
                # Do not expose transport URLs or credentials in traces.
                message = "ONVIF error: " + type(err).__name__
                if requested is not None:
                    message += ". Inspect the camera before retrying."
                raise HomeAssistantError(message) from None
            return {"camera": entity_id, **result}
