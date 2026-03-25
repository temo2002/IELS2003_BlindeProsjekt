# BlindeProsjekt – IELS2003

> Bærbart hjelpemiddel for blinde og svaksynte som bruker YOLO-objektdeteksjon
> til å identifisere frukt og kommunisere posisjon via lyd og haptisk feedback.

---

## Gruppe
| Navn | Rolle |
|------|-------|
| Temmam Nabil Altaie | Software, deteksjon, TTS |
| Jacob F. Hansson | ToF-sensor, vibrasjonsmotorer |
| Erling Kvalø | Fysisk design, 3D-print |

---

## Hardware
| Komponent | Status |
|-----------|--------|
| Raspberry Pi 5 | ✅ |
| RPi-kamera | ✅ |
| AI HAT | Planlagt |
| ToF-sensor | Planlagt |
| Vibrasjonsmotorer | Planlagt |
| Høyttaler + mikrofon | Planlagt |

---

## Prosjektstruktur
```
BlindeProsjekt/
├── src/
│   ├── fruit_detector.py           # YOLO-deteksjon med soneinndeling
│   ├── fruit_tracker.py            # YOLO med stabil tracking og telling
│   ├── vibration_controller.py     # GPIO-prototype (lgpio)
│   ├── vibration_controller_pwm.py # PCA9685-basert vibrasjonskontroll
│   └── web_stream.py               # Flask-webstream av deteksjon
├── Detection_AI_HAT/
│   ├── object_detection_location.py
│   └── object_detection_trigger.py
├── archive/                        # Gamle testfiler
└── requirements.txt
```

---

## Kom i gang

```bash
# Aktiver virtuelt miljø
source yolo_venv/bin/activate   # alias: yolo

# Installer avhengigheter
pip install -r requirements.txt

# Kjør deteksjon
python src/fruit_detector.py
```

---

## Git-workflow

```bash
# Ved start
git pull

# Ved slutt
git add .
git commit -m "feat: beskrivelse"
git push
```

---

## RPi5-aliaser

> Disse aliasene kjøres **på RPi5**, ikke på PC.

| Alias | Beskrivelse |
|-------|-------------|
| `yolo` | Aktiverer yolo_venv |
| `blindeprosjekt` | Navigerer til prosjektmappen |
| `tailscale_run` | Starter Tailscale – **må kjøres før SSH fra eksternt nettverk** |
| `tailscale_status` | Sjekker Tailscale-tilkoblingsstatus |

> SSH til RPi5 fungerer fra alle nettverk så lenge `tailscale_run` er kjørt.

+ test