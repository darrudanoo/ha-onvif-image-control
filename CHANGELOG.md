# Changelog

## 0.2.0

- Document why the project exists in English and Brazilian Portuguese.
- Native integration options: list ONVIF video sources and configure each camera independently.
- Disabled, hourly, daily and weekly schedules with editable imaging baselines and range validation.
- Persist successful checks and due times across restarts; isolate camera failures and retry with bounded backoff.
- Reuse the existing ONVIF connection and serialize manual/scheduled changes.
- No generated HA automations, scripts, YAML or new credentials. All schedules default to disabled.
- Preserve existing manual actions and config entry.

## 0.1.0

- Initial experimental companion integration.
- Inspect native ONVIF values and bounds.
- Validate adjustments and read back requested settings.
- UI configuration flow; reuse existing ONVIF connections.
- English and Brazilian Portuguese setup translations.
