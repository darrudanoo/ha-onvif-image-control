"""Read, validate and adjust only the four requested imaging parameters."""
from collections.abc import Mapping
import math

PARAMETERS = {
    "brilho": "Brightness",
    "contraste": "Contrast",
    "saturacao": "ColorSaturation",
    "nitidez": "Sharpness",
}


def field(obj, key):
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def finite(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


async def invoke(service, method, token, **kwargs):
    request = service.create_type(method)
    request.VideoSourceToken = token
    for key, value in kwargs.items():
        setattr(request, key, value)
    return await getattr(service, method)(request)


async def read_settings(service, token):
    settings = await invoke(service, "GetImagingSettings", token)
    if field(settings, "ImagingSettings") is not None:
        settings = field(settings, "ImagingSettings")
    return {name: finite(field(settings, key)) for name, key in PARAMETERS.items()}


async def inspect_settings(service, token):
    current = await read_settings(service, token)
    options = await invoke(service, "GetOptions", token)
    if field(options, "ImagingOptions") is not None:
        options = field(options, "ImagingOptions")
    result = {}
    for name, key in PARAMETERS.items():
        bounds = field(options, key)
        low = finite(field(bounds, "Min"))
        high = finite(field(bounds, "Max"))
        result[name] = {
            "valor": current[name],
            "minimo": low,
            "maximo": high,
            "ajustavel": current[name] is not None and low is not None
            and high is not None and low < high,
        }
    return result


async def adjust(service, token, requested):
    if not requested or any(name not in PARAMETERS for name in requested):
        raise ValueError("Provide at least one of the four imaging parameters.")
    before = await inspect_settings(service, token)
    values = {}
    for name, value in requested.items():
        bounds = before[name]
        number = finite(value)
        if not bounds["ajustavel"]:
            raise ValueError(f"{name}: camera did not report an adjustable value and range.")
        if number is None or not bounds["minimo"] <= number <= bounds["maximo"]:
            raise ValueError(f"{name}: value outside native range {bounds['minimo']} to {bounds['maximo']}.")
        values[PARAMETERS[name]] = number
    # ONVIF optional fields: do not include exposure, IR, focus, WDR, etc.
    changed = any(not math.isclose(before[name]["valor"], float(value), abs_tol=0.001, rel_tol=0) for name, value in requested.items())
    if changed:
        await invoke(service, "SetImagingSettings", token, ImagingSettings=values, ForcePersistence=True)
    after = await read_settings(service, token)
    mismatches = [name for name, value in requested.items() if after[name] is None or not math.isclose(after[name], float(value), abs_tol=0.001, rel_tol=0)]
    if mismatches:
        raise ValueError("Camera did not confirm requested values: " + ", ".join(mismatches))
    return {"confirmado": True, "alterado": changed, "antes": {n: v["valor"] for n,v in before.items()}, "depois": after}
