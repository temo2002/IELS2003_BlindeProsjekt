# BlindeProsjekt – IELS2003

> Bærbart hjelpemiddel for blinde og svaksynte som bruker AI-objektdeteksjon til å identifisere frukt og formidle posisjon via tale og haptisk vibrasjon.

---

## Systemarkitektur

```
┌──────────────────────────────────────────────────────┐
│                   Raspberry Pi 5                     │
│                                                      │
│  Kamera → YOLOv8 deteksjon → 7-sone kartlegging     │
│                │                      │              │
│         UDP til ESP32            TTS (Piper)         │
│                │                      │              │
│  ┌─────────────┘             AirPods / høyttaler     │
│  │                                                   │
│  │   GPIO 17-knapp → Whisper STT → Claude Haiku API  │
│  │                                       │           │
│  │                               TTS-svar til bruker │
└──┼───────────────────────────────────────────────────┘
   │
   ▼
ESP32 → I2C → PCA9685 → Vibrasjonsmotorer (×7)
```

---

## Hardware

| Komponent           | Beskrivelse                          |
|---------------------|--------------------------------------|
| Raspberry Pi 5      | Hovedprosessor – kjører YOLO og AI   |
| USB-kamera          | Videoinngang (1280×720, MJPG)        |
| ESP32               | Styrer vibrasjonsmotorer via UDP     |
| PCA9685 PWM-driver  | I2C PWM-kontroller for 7 motorer     |
| Vibrasjonsmotorer ×7| Haptisk tilbakemelding til bruker    |
| GPIO 17-knapp       | Aktiverer taleinngang (STT)          |
| Bluetooth-headset   | Mottar TTS-output (AirPods)          |

---

## Programvare

| Modul              | Teknologi                          | Beskrivelse                                     |
|--------------------|------------------------------------|-------------------------------------------------|
| Objektdeteksjon    | YOLOv8n (`yolov8n.pt`)             | Identifiserer frukt i sanntid (COCO-klasser)    |
| Vibrasjonskontroll | UDP → ESP32 → PCA9685              | 7 motorer kartlagt til kamerasoner              |
| TTS                | Piper (`no_NO-talesyntese-medium`) | Offline norsk tekst-til-tale                    |
| STT                | Whisper `base` (faster-whisper)    | Offline norsk tale-til-tekst                    |
| Kommandotolkning   | Claude Haiku API                   | Forstår fri norsk tale, svarer i én setning     |
| Dashboard          | Flask                              | Live videostrøm og systemstatus (port 5000)     |

---

## Mappestruktur

```
BlindeProsjekt/
├── src/
│   ├── UDP_Detection_test.py       # Hovedprogram
│   ├── tts_controller.py           # Piper TTS med kø og cooldown
│   ├── stt_controller.py           # Whisper STT med GPIO-knapp
│   ├── command_handler.py          # Claude API kommandotolkning
│   ├── tts_test.py                 # Isolert TTS-test
│   ├── stt_test.py                 # Isolert STT-test
│   └── models/
│       └── no_NO-talesyntese-medium.onnx.json
├── docs/
│   ├── datasheets/                 # PCA9685, vibmotor, PWM-driver
│   ├── images/                     # Deteksjonsbilder og flowcharts
│   └── setup.md                    # Oppsettsinstruksjoner
├── archive/                        # Tidligere iterasjoner og prototyper
├── requirements.txt
└── README.md
```

---

## Installasjon

### 1. Klon og sett opp virtuelt miljø

```bash
git clone https://github.com/temo2002/IELS2003_BlindeProsjekt.git
cd IELS2003_BlindeProsjekt
python3 -m venv --system-site-packages ~/Documents/ielsvenv
source ~/Documents/ielsvenv/bin/activate
pip install -r requirements.txt
```

### 2. Last ned Piper TTS-modell

```bash
python3 -m piper.download_voices no_NO-talesyntese-medium
mv no_NO-talesyntese-medium.onnx src/models/
```

Whisper-modellen lastes ned automatisk ved første kjøring.

### 3. Sett API-nøkkel

```bash
echo 'export ANTHROPIC_API_KEY="din-nøkkel-her"' >> ~/.bashrc
source ~/.bashrc
```

### 4. Systemavhengigheter

```bash
sudo apt install libportaudio2 liblgpio-dev bluetooth bluez
```

### 5. Par Bluetooth-headset (valgfritt)

```bash
bluetoothctl
  power on && agent on && scan on
  pair XX:XX:XX:XX:XX:XX
  connect XX:XX:XX:XX:XX:XX
  trust XX:XX:XX:XX:XX:XX
```

For auto-connect ved oppstart:
```bash
sudo sed -i 's/#AutoEnable=false/AutoEnable=true/' /etc/bluetooth/main.conf
sudo systemctl restart bluetooth
```

---

## Kjøring

```bash
source ~/Documents/ielsvenv/bin/activate
python3 src/UDP_Detection_test.py
```

Dashboard tilgjengelig på `http://<rpi-ip>:5000` mens systemet kjører.

### Interaksjon

| Modalitet   | Beskrivelse                                                          |
|-------------|----------------------------------------------------------------------|
| Vibrasjon   | Kontinuerlig feedback – motor aktiveres basert på fruktens posisjon  |
| Tale (TTS)  | Systemet sier f.eks. *«eple til venstre»* etter 5 frames            |
| STT         | Hold GPIO 17-knappen, still spørsmål på norsk, slipp – Claude svarer |

---

## Soneinndeling

Kamerabildets bredde (1280 px) deles i 7 segmenter – ett per vibrasjonsmotor:

```
|  0  |  1  |  2  |  3  |  4  |  5  |  6  |
  langt    til    i     til    langt
  venstre venstre midten høyre  høyre
```

---

## Ansvarsfordeling

| Navn                 | Rolle                                          |
|----------------------|------------------------------------------------|
| Temmam Nabil Altaie  | Software, deteksjon, TTS, STT, Claude API      |
| Jacob F. Hansson     | ESP32, PCA9685, vibrasjonsmotorer, batteripakke|
| Erling Kvalø         | Fysisk design, 3D-print, kamerafeste, belte    |
