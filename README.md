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
Detection_AI_HAT/
├── object_detection_location.py    
├── object_detection_trigger.py
src/
├── fruit_detector.py           # Optimalisert YOLO-deteksjon med bounding box-caching
├── fruit_tracker.py            # YOLO-deteksjon med stabil frukt-tracking og telling
├── vibration_controller.py     # GPIO-oppsett for vibrasjonsmotorer - prototype -> lgpio BIB
└── web_stream.py               # Flask-basert webstream av deteksjon

archive/                # Gamle testfiler
```


## Git kommandoer for flow
```
                                Ved start:
-------------------------------------------------------------------------
git status                          #For å sjekke status

git pull                            #For å oppdatere til siste versjon
-------------------------------------------------------------------------


                                Ved slutt:
-------------------------------------------------------------------------
git add .                           #For å stage alle filene:

git commit -m "Skriv melding"       #For å commite med melding

git push                            #For å pushe endringene
-------------------------------------------------------------------------
```
## Alias bash
```
yolo                #Åpner yolo venv
blindeprosjekt      #Navigerer til Documents/Blindeprosjekt
tailscale_run       #Kjører tailscale
tailscale_status    #Sjekke tailscale statur
```


## Kom i gang
```bash
pip install -r requirements.txt
python src/fruit_detector.py
```
