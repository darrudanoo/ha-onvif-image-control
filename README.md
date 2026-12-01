# ONVIF Image Control

Companion custom integration for Home Assistant's built-in ONVIF integration. Read and adjust brightness, contrast, color saturation and sharpness through the existing local ONVIF connection. No additional camera credentials, vendor API, browser sessions or YAML configuration.

**Version 0.1.0 — experimental.** Designed against Home Assistant Core 2026.11.3. Protocol behavior has been tested with simulated responses; real-camera interoperability has not yet been verified. This integration uses the internal ONVIF runtime object, which may change in future Core updates.

## Install using HACS / Marketplace

1. Open HACS / Marketplace and select **Custom repositories**.
2. Add `https://github.com/darrudanoo/ha-onvif-image-control` as **Integration**.
3. Download ONVIF Image Control from the default branch.
4. Restart Home Assistant in a safe maintenance window.
5. Open Settings → Devices & services → Add integration → **ONVIF Image Control**.

Keep the built-in ONVIF integration and your existing cameras. Installing this companion does not change camera settings.

## Actions

In Developer tools → Actions, use `onvif_imagem.consultar` (read only):

```yaml
action: onvif_imagem.consultar
data:
  camera: camera.example
```

The response contains the current value and native minimum/maximum for each supported parameter. Select an actual existing ONVIF camera entity.

Use `onvif_imagem.ajustar` to set only the fields you provide:

```yaml
action: onvif_imagem.ajustar
data:
  camera: camera.example
  brilho: 50
```

**50 is only an example.** First inspect the camera's native range and confirm your desired setting. ONVIF values may differ from the vendor's web UI. The action validates every requested value, requests persistent settings, then reads back the four parameters. It fails if requested values are not confirmed. It does not perform a factory reset or send lamp, focus, WDR, recording, or network changes.

| Field | ONVIF field |
|---|---|
| brilho | Brightness |
| contraste | Contrast |
| saturacao | ColorSaturation |
| nitidez | Sharpness |

A camera must implement ONVIF Imaging, GetImagingSettings, GetOptions and SetImagingSettings correctly. A camera advertising Imaging support is not proof that it supports every parameter. A device may apply settings even when the subsequent read fails; inspect before retrying.

## Português (Brasil)

Adicione a URL do repositório aos repositórios personalizados do Marketplace/HACS, categoria Integração. Baixe a integração, reinicie o HA e adicione **ONVIF Image Control** em Dispositivos e serviços. Não remova a integração ONVIF existente.

As ações são `onvif_imagem.consultar` e `onvif_imagem.ajustar`. Consulte primeiro os limites e valores da câmera. Informe apenas os parâmetros que deseja alterar. A instalação não muda nenhuma configuração; não há necessidade de cadastrar senhas novamente, editar YAML ou trocar firmware. A escala ONVIF pode ser diferente da interface web da câmera; o valor padrão precisa ser confirmado por modelo.

Versão inicial experimental, ainda não validada em câmeras reais. Para remover, remova a entrada ONVIF Image Control e desinstale pelo Marketplace/HACS; a integração ONVIF original continua intacta.

## Support

Open an issue with your Home Assistant version, camera model and firmware version, and a redacted error message. Never share camera credentials, authentication headers, IP addresses or private diagnostic data.
