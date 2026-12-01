# ONVIF Image Control

Companion custom integration for Home Assistant's built-in ONVIF integration. Read and adjust brightness, contrast, color saturation and sharpness through the existing local ONVIF connection. No additional camera credentials, vendor API, browser sessions or YAML configuration.

**Version 0.2.0.** Designed against Home Assistant Core 2026.11.3. ONVIF reading was verified on seven real Vatilon and Intelbras cameras; writing and read-back were confirmed on two Vatilon H43 cameras in version 0.1.0. The new scheduling interface requires real-instance validation. This integration uses the internal ONVIF runtime object, which may change in future Core updates.

## Why this project exists

Some Chinese ONVIF IP cameras in our installation repeatedly increased their brightness, contrast, saturation and sharpness settings without an intentional manual adjustment. Over time the image became excessively bright, washed out or overexposed, making details difficult to see. We had to log into each camera's web interface one by one to restore acceptable settings. The exact cause of this observed behavior has not been established, and not every camera or firmware is affected.

ONVIF Image Control was created to correct this recurring image-setting drift directly from Home Assistant. It restores only the selected imaging parameters to your chosen baseline, using the standard ONVIF Imaging protocol, with independent schedules for each camera. It does not require manufacturer-specific HTTP APIs, additional logins, firmware changes, YAML, scripts or external automations.

## Install using HACS / Marketplace

1. Open HACS / Marketplace and select **Custom repositories**.
2. Add `https://github.com/darrudanoo/ha-onvif-image-control` as **Integration**.
3. Download ONVIF Image Control from the default branch.
4. Restart Home Assistant in a safe maintenance window.
5. Open Settings → Devices & services → Add integration → **ONVIF Image Control**.

Keep the built-in ONVIF integration and your existing cameras. Installing this companion does not change camera settings.

## Automatic image restoration (no scripts or automations)

After installation or updating, open **Settings → Devices & services → ONVIF Image Control → Configure**.

1. Select any camera in the list. Each loaded ONVIF video source is shown once, even when it provides multiple stream profiles. Previously configured sources remain listed if temporarily unavailable.
2. Choose **Disabled**, **Hourly**, **Daily** or **Weekly**.
3. Confirm or edit the supported imaging target values. The form reads current values and camera-reported bounds. It suggests the rounded midpoint (e.g. 128 for 0–255 and 50 for 0–100); this is a suggestion, **not a universal factory default**.
4. Submit the camera form; configure other cameras as needed. Select **Save and finish** in the camera list to apply the changes.

All cameras start disabled, including when upgrading from 0.1.0. The integration checks for due schedules every minute. A newly enabled or changed schedule runs on the next available check; successful checks schedule the next check after 1 hour, 24 hours or 7 days. Times are elapsed intervals, not fixed local clock times. Last successful checks and next due times persist across HA restarts. Unavailable cameras retry after 5, 10, 20, 40 and then 60 minutes; failures are logged without blocking the other cameras. The integration sends no write when values already match. Disabling prevents future checks; a request already in flight may finish.

No separate scripts or automations are created. Existing manual actions remain available.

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

### Por que criamos esta integração

Algumas câmeras IP chinesas ONVIF da nossa instalação aumentavam repetidamente os valores de brilho, contraste, saturação e nitidez, sem ajuste manual intencional. Com o passar do tempo a imagem ficava clara demais, lavada, com a luz estourada, dificultando a visualização dos detalhes. Era necessário acessar a interface web de cada câmera, uma a uma, para corrigir esses parâmetros. A causa exata desse comportamento observado ainda não foi identificada; nem todas as câmeras ou firmwares são afetados.

O ONVIF Image Control foi criado para resolver essa alteração recorrente dos parâmetros de imagem diretamente pelo Home Assistant. Ele restaura os parâmetros desejados aos valores configurados pelo usuário, usando o protocolo padrão ONVIF Imaging. Cada câmera pode ter a sua frequência de restauração, sem APIs proprietárias, novos logins, atualização de firmware, YAML, scripts ou automações externas.

Adicione a URL do repositório aos repositórios personalizados do Marketplace/HACS, categoria Integração. Baixe a integração, reinicie o HA e adicione **ONVIF Image Control** em Dispositivos e serviços. Não remova a integração ONVIF existente.

As ações são `onvif_imagem.consultar` e `onvif_imagem.ajustar`. Consulte primeiro os limites e valores da câmera. Informe apenas os parâmetros que deseja alterar. A instalação não muda nenhuma configuração; não há necessidade de cadastrar senhas novamente, editar YAML ou trocar firmware. A escala ONVIF pode ser diferente da interface web da câmera; o valor padrão precisa ser confirmado por modelo.

### Restauração automática

Acesse **Configurações → Dispositivos e serviços → ONVIF Image Control → Configurar**. A interface lista as câmeras ONVIF carregadas (uma vez por fonte de vídeo, sem duplicar os streams) e as fontes anteriormente configuradas que estejam indisponíveis.

Escolha uma câmera e a frequência: **Desativado, A cada hora, Diário ou Semanal**. Confirme ou ajuste os valores de brilho, contraste, saturação e nitidez, conforme os limites reais da câmera. A sugestão inicial é o centro arredondado da faixa (128 em 0–255; 50 em 0–100), e não um padrão de fábrica garantido. Repita para as demais câmeras e selecione **Salvar e concluir**.

Todas começam desativadas, inclusive após atualizar da versão 0.1.0. Uma programação nova ou alterada é verificada no próximo ciclo, normalmente em até um minuto. Após sucesso, a próxima verificação ocorre após 1 hora, 24 horas ou 7 dias, respectivamente. São intervalos decorridos, não horários fixos do relógio. O agendamento é preservado após reinícios; falhas são registradas e tentadas novamente com intervalos de 5 a 60 minutos. Se os valores já estiverem corretos, não há gravação. Desativar interrompe verificações futuras; uma requisição que já estiver em execução pode terminar.

A versão 0.1.0 teve leitura validada em sete câmeras reais Vatilon e Intelbras e escrita confirmada em duas H43. A programação da versão 0.2.0 ainda precisa de validação no HA real. Para remover, remova a entrada ONVIF Image Control e desinstale pelo Marketplace/HACS; a integração ONVIF original continua intacta.

## Support

Open an issue with your Home Assistant version, camera model and firmware version, and a redacted error message. Never share camera credentials, authentication headers, IP addresses or private diagnostic data.
