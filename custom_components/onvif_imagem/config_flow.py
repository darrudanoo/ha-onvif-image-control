"""Single integration entry; configure each camera from its native options dialog."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector, NumberSelectorConfig, NumberSelectorMode,
    SelectSelector, SelectSelectorConfig, SelectSelectorMode,
)

from .camera import discover_cameras
from .imaging import PARAMETERS, finite
from .schedule import FREQUENCIES, SCHEDULES, build_rule, suggested_value

DOMAIN = "onvif_imagem"
SAVE = "__save__"


class OnvifImagemConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="ONVIF Image Control", data={})
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ImagingOptionsFlow()


class ImagingOptionsFlow(config_entries.OptionsFlow):
    """Edit one or many cameras, then save all changes together."""

    def __init__(self):
        self._changes = {}
        self._key = None
        self._camera_name = ""
        self._bounds = {}

    def _rules(self):
        rules = dict(self.config_entry.options.get(SCHEDULES, {}))
        for key, rule in self._changes.items():
            if rule is None:
                rules.pop(key, None)
            else:
                rules[key] = rule
        return rules

    def _pt(self):
        return str(self.hass.config.language).lower().startswith("pt")

    async def async_step_init(self, user_input=None):
        cameras = discover_cameras(self.hass)
        rules = self._rules()
        choices = set(cameras) | set(rules)
        if user_input is not None:
            key = user_input["camera"]
            if key == SAVE:
                return self.async_create_entry(
                    title="", data={**self.config_entry.options, SCHEDULES: rules}
                )
            if key in choices:
                self._key = key
                camera = cameras.get(key)
                self._camera_name = camera.name if camera else rules[key].get("name", key)
                self._bounds = {}
                if camera is not None:
                    try:
                        result = await self.config_entry.runtime_data.controller.execute(
                            camera.entity_id, expected_key=key,
                        )
                        self._bounds = {n: b for n, b in result["parametros"].items()
                                        if b["ajustavel"]}
                    except Exception:
                        # An unavailable camera can still be disabled.
                        self._bounds = {}
                return await self.async_step_camera()

        labels = ({"disabled": "Desativado", "hourly": "A cada hora", "daily": "Diário", "weekly": "Semanal"}
                  if self._pt() else
                  {"disabled": "Disabled", "hourly": "Hourly", "daily": "Daily", "weekly": "Weekly"})
        offline = " — indisponível" if self._pt() else " — unavailable"
        options = []
        for key in choices:
            camera = cameras.get(key)
            name = camera.name if camera else rules[key].get("name", key)
            freq = rules.get(key, {}).get("frequency", "disabled")
            label = f"{name} — {labels.get(freq, freq)}"
            if camera is None:
                label += offline
            options.append({"value": key, "label": label})
        options.sort(key=lambda item: item["label"].casefold())
        options.append({"value": SAVE, "label": "Salvar e concluir" if self._pt() else "Save and finish"})
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("camera"): SelectSelector(SelectSelectorConfig(
                    options=options, mode=SelectSelectorMode.LIST,
                ))
            }),
        )

    async def async_step_camera(self, user_input=None):
        previous = self._rules().get(self._key, {})
        errors = {}
        if user_input is not None:
            frequency = user_input["frequency"]
            if frequency == "disabled":
                self._changes[self._key] = None
                return await self.async_step_init()
            targets = {}
            if self._bounds:
                for name, bounds in self._bounds.items():
                    value = finite(user_input.get(name))
                    if value is None or not bounds["minimo"] <= value <= bounds["maximo"]:
                        errors[name] = "invalid_value"
                    else:
                        targets[name] = value
            else:
                targets = dict(previous.get("targets", {}))
            if not targets and not errors:
                errors["base"] = "camera_unavailable"
            if not errors:
                self._changes[self._key] = build_rule(previous, frequency, targets, self._camera_name)
                return await self.async_step_init()

        default_frequency = (user_input or {}).get("frequency", previous.get("frequency", "disabled"))
        schema = {
            vol.Required("frequency", default=default_frequency): SelectSelector(SelectSelectorConfig(
                options=list(FREQUENCIES), translation_key="frequency", mode=SelectSelectorMode.DROPDOWN,
            )),
        }
        details = []
        names = ({"brilho": "Brilho", "contraste": "Contraste", "saturacao": "Saturação", "nitidez": "Nitidez"}
                 if self._pt() else
                 {"brilho": "Brightness", "contraste": "Contrast", "saturacao": "Saturation", "nitidez": "Sharpness"})
        for name in PARAMETERS:
            if name not in self._bounds:
                continue
            bounds = self._bounds[name]
            default = previous.get("targets", {}).get(name, suggested_value(bounds))
            default = (user_input or {}).get(name, default)
            if finite(default) is None or not bounds["minimo"] <= float(default) <= bounds["maximo"]:
                default = suggested_value(bounds)
            schema[vol.Required(name, default=default)] = NumberSelector(NumberSelectorConfig(
                min=bounds["minimo"], max=bounds["maximo"], step="any", mode=NumberSelectorMode.BOX,
            ))
            details.append(f"{names[name]}: {bounds['valor']:g} ({bounds['minimo']:g}–{bounds['maximo']:g})")
        if not details:
            details = ["Câmera sem resposta. Você pode desativar ou manter os valores salvos."
                       if self._pt() else "Camera unavailable. You can disable it or keep saved values."]
        return self.async_show_form(
            step_id="camera", data_schema=vol.Schema(schema), errors=errors,
            description_placeholders={"camera": self._camera_name, "details": " · ".join(details)},
        )
