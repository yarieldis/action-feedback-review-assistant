# Action Feedback Review Assistant v0.3.0

Asistente para identificar candidatos a incumplimientos de WCAG 4.1.3 (Status Messages). No sustituye la validación manual con NVDA.

## Inicio rápido

En macOS, desde la carpeta del proyecto:

```bash
chmod +x iniciar.command
./iniciar.command
```

En Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe scan.py --headed
```

## Configuración y revisión

`cases.json` contiene dos demostraciones públicas ya utilizadas. Para otras pruebas, crear `cases.private.json` con la misma estructura y ejecutar `./iniciar.command --config cases.private.json` (o añadir `--config cases.private.json` al comando de Windows). Usar únicamente acciones de demostración autorizadas; no automatizar transacciones reales. Los selectores deben identificar un único control. `setup` permite acciones previas y `message_selector` delimita los mensajes observados. `polls` controla el número de observaciones. Para excluir URLs, crear `excluded_urls.local.json` con un array JSON de URLs exactas.

Los resultados se guardan en `results/`, con capturas, vídeo (salvo `--no-video`), JSON y una interfaz HTML de revisión. Validar manualmente con NVDA y Chrome antes de aprobar cada hallazgo. Exportar `approved_with_evidence.json` para compartir los hallazgos aprobados con capturas; `decisions.json` conserva las decisiones. No detectar un mensaje no demuestra cumplimiento. El vídeo automatizado no demuestra por sí solo el anuncio de NVDA.

## Laboratorio local

```bash
./iniciar.command --config cases.local.json --no-video --no-open
```

## Privacidad

No publicar evidencias, resultados, datos de clientes ni configuraciones privadas. El archivo `.gitignore` excluye los resultados y configuraciones privadas habituales; revisar los archivos antes de subirlos manualmente.
