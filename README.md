# BMSBattery S-Series Controller Firmware (Modernized Fork)

> **Wichtig / Sicherheitshinweis:** Dies ist ein Open-Source-Hobbyprojekt – jede Nutzung erfolgt auf eigene Gefahr. Verwende beim Testen am Controller immer eine flinke Sicherung in der Stromversorgung!

Open-Source-Firmware für Kunteng-Sinus-Controller (BMSBattery S-Serie, z. B. S06S / KT36 auf Basis des **STM8S105**), ursprünglich von [Casainho](https://github.com/OpenSource-EBike-firmware/BMSBattery_S_controllers_firmware), dem [Forumscontroller](https://github.com/jenkie/Arduino-Pedelec-Controller) und weiterentwickelt von [stancecoke](https://github.com/stancecoke/BMSBattery_S_controllers_firmware).

---

## Schnellstart: Web-Konfigurator

Statt des alten Java-Konfigurators steht eine moderne, abhängigkeitsfreie **Web-UI** zur Verfügung (benötigt nur Python 3):

```bash
python configurator.py
```
*(Unter Windows genügt auch ein Doppelklick auf `Start_Configurator.bat`.)*

Der Browser öffnet automatisch `http://127.0.0.1:8765`:
- Bestehende Profile aus `configs/proven/` und `configs/experimental/` laden, vergleichen (**Profil-Diff**) oder als eigenes Profil speichern
- Alle Parameter übersichtlich in Kategorien bearbeiten (inkl. Plausibilitätsprüfung & Live-Vorschau von `include/config.h`)
- **Direkt aus der UI kompilieren (`make`) inkl. STM8S105-Flash-Auslastung (32 KB), flashen (`make flash`) und `ui16_control_state` dekodieren**
- **Live-Diagnostics-Monitor** (Web Serial API in Chrome/Edge, 9600 Baud) für Live-Werte direkt im Browser

---

## Kompilieren & Flashen per Kommandozeile

Voraussetzungen: **SDCC** (getestet mit 4.0.0), **GNU Make** sowie **STVP_CmdLine** (Windows) oder **stm8flash** (Linux/macOS).

```bash
make          # Kompiliert die Firmware nach build/firmware.hex
make flash    # Flasht build/firmware.hex per ST-LINK (SWIM)
make unlock   # Schreibt Option Bytes (Achtung: löscht Original-Firmware!)
make clean    # Entfernt build/
```

---

## Projektstruktur

```text
├── src/                  # Firmware-Quellcode (*.c)
├── include/              # Header-Dateien (*.h) inkl. aktiver config.h
├── lib/StdPeriphLib/     # STM8S Standard Peripheral Library
├── wavetables/           # Sinus-/SVM-Lookup-Tabellen
├── configs/
│   ├── proven/           # Bewährte Konfigurationsprofile (*.ini)
│   └── experimental/     # Experimentelle & eigene Profile (*.ini)
├── webui/                # Moderne Browser-Oberfläche für den Konfigurator
├── configurator.py       # Lokaler Python-Server für die Web-UI
├── Start_Configurator.bat# Windows-Schnellstarter für die Web-UI
├── scripts/              # Batch-Skripte, optionbytes.hex, factory_defaults.bin
├── docs/                 # Hardware-Doku & Windows-Toolchain-Anleitung
├── test/                 # PC-Testprogramme & Wavetable-Tests
├── tools/                # OpenOCD-Skripte, udev-Regeln, SPWM-Lookup-Tabelle
└── Makefile              # Einheitliches Cross-Platform-Makefile (baut in build/)
```

---

## Weiterführende Links

- [Original-Wiki (stancecoke)](https://github.com/stancecoke/BMSBattery_S_controllers_firmware/wiki)
- [BluOsec Android-App](https://github.com/stancecoke/BMSBattery_S_controllers_firmware/wiki/05-The-BluOSEC-Android-App)
- [Pedelecforum-Thread](https://www.pedelecforum.de/forum/index.php?threads/custom-rom-f%C3%BCr-kunteng-s06s-kt36-controller.50061/)
