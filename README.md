# IELS2003 – Blindeprosjekt

Bærbart hjelpemiddel for blinde og svaksynte.
Bruker kamera og YOLO-objektdeteksjon for å identifisere frukt,
og kommuniserer posisjon via lyd og haptisk feedback.

## Gruppe
- Temmam Nabil Altaie
- Jacob F. Hansson
- Erling Kvalø

## Hardware
- Raspberry Pi 5
- RPi-kamera
- ToF-sensor (planlagt)
- Vibrasjonsmotor (planlagt)
- Høyttaler + mikrofon (planlagt)

## Struktur
```
src/
├── fruit_detector.py           # Optimalisert YOLO-deteksjon med bounding box-caching
├── fruit_tracker.py            # YOLO-deteksjon med stabil frukt-tracking og telling
├── vibration_controller.py     # GPIO-oppsett for vibrasjonsmotorer - prototype -> lgpio BIB
└── web_stream.py               # Flask-basert webstream av deteksjon

archive/                # Gamle testfiler
```


## Git kommandoer for flow
```
----------------------------------
For å stage alle filene:
    git add .
For å commite med melding:
    git commit -m "Skriv melding"
For å pushe endringene:
    git push

----------------------------------
For å sjekke status:
    git status
For å oppdatere til siste versjon:
    git pull
```

## Kom i gang
```bash
pip install -r requirements.txt
python src/fruit_detector.py
```
