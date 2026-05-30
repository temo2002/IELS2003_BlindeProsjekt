# BlindeProsjekt – IELS2003

> Bærbart hjelpemiddel for blinde og svaksynte som bruker AI-objektdeteksjon til å identifisere frukt og kommunisere posisjon via tale og haptisk vibrasjon.

---

## Systemarkitektur

```
┌─────────────────────────────────────────────────────┐
│                  Raspberry Pi 5                     │
│                                                     │
│  Kamera → YOLO-deteksjon → Soneinndeling            │
│               │                    │                │
│         UDP til ESP32          TTS (Piper)          │
│               │                    │                │
│  ┌────────────┘             AirPods / høyttaler     │
│  │                                                  │
│  │   GPIO 17-knapp → Whisper STT → Claude API       │
│  │                                    │             │
│  │                              TTS-svar            │
└──┼──────────────────────────────────────────────────┘
   │
   ▼
ESP32 → I2C → PCA9685 → Vibrasjonsmotorer (×7)
```

---

## Hardware

| Komponent | Status |
|-----------|--------|
| Raspberry Pi 5 | ✅ |
| USB-kamera med mikrofon | ✅ |
| ESP32 | ✅ |
| PCA9685 PWM-driver | ✅ |
| Vibrasjonsmotorer ×7 | ✅ |
| GPIO-knapp (GPIO 17) | ✅ |
| Bluetooth-headset (AirPods) | ✅ |
| AI HAT | Planlagt |
| ToF/LiDAR-sensor | Planlagt |

---

## Programvare

| Modul | Teknologi | Beskrivelse |
|-------|-----------|-------------|
| Objektdeteksjon | YOLOv8 (`yolov8n.pt`) | Identifiserer frukt i sanntid |
| Vibrasjonskontroll | UDP → ESP32 → PCA9685 | 7 motorer mappes til kamerasoner |
| Tale-output (TTS) | Piper (`no_NO-talesyntese-medium`) | Offline norsk tekst-til-tale |
| Tale-input (STT) | Whisper `base` (faster-whisper) | Offline norsk tale-til-tekst |
| Kommandotolkning | Claude Haiku API | Forstår fri norsk tale og svarer naturlig |

---

## Mappestruktur

```
BlindeProsjekt/
├── src/
│   ├── UDP_Detection_test.py   # Hovedprogram – deteksjon, vibrasjon, TTS, STT
│   ├── tts_controller.py       # Piper TTS med kø og cooldown
│   ├── stt_controller.py       # Whisper STT med GPIO-knapp
│   ├── command_handler.py      # Claude API kommandotolkning
│   ├── tts_test.py             # Isolert TTS-test
│   ├── stt_test.py             # Isolert STT-test
│   └── models/
│       └── no_NO-talesyntese-medium.onnx.json
├── docs/
│   ├── datasheets/             # PCA9685, vibmotor, PWM-driver
│   ├── images/                 # Deteksjonsbilder og flowcharts
│   └── setup.md                # Oppsettsinstruksjoner
├── archive/                    # Tidligere iterasjoner og prototyper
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

### 2. Last ned modeller

```bash
# Piper TTS-modell (norsk)
python3 -m piper.download_voices no_NO-talesyntese-medium
mv no_NO-talesyntese-medium.onnx src/models/

# Whisper STT-modell lastes ned automatisk ved første kjøring
```

### 3. Sett API-nøkkel

```bash
echo 'export ANTHROPIC_API_KEY="din-nøkkel-her"' >> ~/.bashrc
source ~/.bashrc
```

### 4. Systemavhengigheter

```bash
sudo apt install libportaudio2 liblgpio-dev
sudo apt install bluetooth bluez
```

### 5. Par Bluetooth-headset

```bash
bluetoothctl
  power on
  agent on
  scan on
  pair XX:XX:XX:XX:XX:XX
  connect XX:XX:XX:XX:XX:XX
  trust XX:XX:XX:XX:XX:XX
  exit
```

For auto-connect ved oppstart:
```bash
sudo sed -i 's/#AutoEnable=false/AutoEnable=true/' /etc/bluetooth/main.conf
sudo systemctl restart bluetooth
```

---

## Bruk

```bash
# Aktiver miljø og gå til prosjekt
blindestart   # alias: source ~/Documents/ielsvenv/bin/activate && cd ~/Documents/IELS2003_BlindeProsjekt

# Kjør hovedprogrammet
python3 src/UDP_Detection_test.py
```

### Interaksjon

- **Vibrasjon** – kontinuerlig feedback basert på fruktens posisjon i bildet
- **TTS** – systemet sier f.eks. *"eple til venstre"* etter 5 frames med deteksjon
- **STT** – hold GPIO 17-knappen, still et spørsmål, slipp. Claude svarer via TTS

---

## Soneinndeling

Kamerabildets bredde (640px) deles i 7 segmenter, ett per vibrasjonsmotor:

```
| 0 | 1 | 2 | 3 | 4 | 5 | 6 |
  venstre   midt    høyre
```

---

## Ansvarsfordeling

| Navn | Rolle |
|------|-------|
| Temmam Nabil Altaie | Software, deteksjon, TTS, STT, Claude API |
| Jacob F. Hansson | ESP32, PCA9685, vibrasjonsmotorer, batteripakke |
| Erling Kvalø | Fysisk design, 3D-print, kamerafeste, belte |

---

## Git-workflow

```bash
git pull                        # hent siste endringer
# ... kode ...
git add src/filnavn.py
git commit -m "feat: beskrivelse"
git push
```

Kode skrives på PC, pushes til GitHub, og pulles til RPi5 for testing.
