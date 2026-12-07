# EZS-2026-F – Sensorless BLDC Motor

Semesterprojekt im Fach Echtzeitsysteme (Ostfalia, WS 2026/27, Gruppe F).

Ziel: Ein bürstenloser Motor ohne Sensoren (Sensorless BLDC) wird mit einem STM32 angesteuert. Der Motor läuft mit 6-Schritt-Kommutierung an. Drehzahl, Drehrichtung und weitere Werte stellt man mit einem Dreh-Drücksteller ein und sieht sie auf einem Display.

## Stand

**Sprint 3:** Der Motor läuft gesteuert mit 6-Schritt-Kommutierung ohne Rückkopplung. Drehzahl, Drehrichtung und Leistung sind einstellbar. Die Firmware nutzt FreeRTOS.

Bedienung mit dem Dreh-Drücksteller:

- **Kurz drücken** (unter 0,7 s, wirkt beim Loslassen): Motor starten oder stoppen.
- **Lang drücken**: nächste Einstellung wählen (Drehzahl → Drehrichtung → Leistung). Das Display markiert sie mit `>`.
- **Drehen**: gewählte Einstellung ändern. Drehzahl 100 bis 600 U/min in Schritten von 20, Leistung (Tastgrad) 20 bis 80 % in Schritten von 5, Drehrichtung vorwärts/rückwärts.
- Die blaue Taste B1 ist der **Notaus**. Der Motor bleibt aus, bis ein kurzer Druck ihn neu startet.

Verhalten:

- Start: 200 ms Ausrichten, dann ändert sich jeder Schritt um 0,5 ms, von 50 ms bis zur eingestellten Drehzahl. Eine neue Drehzahl erreicht der Motor über dieselbe Rampe.
- Umkehr der Drehrichtung im Lauf: Motor aus, 1 s auslaufen lassen, dann startet er selbständig in die andere Richtung bis zur eingestellten Drehzahl.
- Nach dem Reset: 286 U/min, vorwärts, 45 %.
- Das Display zeigt den Zustand (Running, Stopped, EMERGENCY STOP, DRIVER FAULT), die Drehzahl des Drehfelds, die Einstellungen und den Verlauf der Drehzahl über 5 s.
- Meldet der Treiber einen Fehler (Überstrom oder Übertemperatur ab 160 °C, Fault-Leitung an PB4), schaltet die Firmware ab und zeigt „DRIVER FAULT“. Das ist die Temperaturüberwachung: Einen anderen Temperatursensor hat das Board nicht.
- Ein Absturz der Firmware (HardFault, Stacküberlauf) schaltet den Motor ab.
- Die angezeigte Drehzahl ist die des Drehfelds. Die Firmware misst den Rotor nicht.
- LD2 (PA5) leuchtet, solange die Schritt-ISR läuft. Damit misst man ihre Laufzeit.
- Die Aufteilung auf Hardware, ISRs und FreeRTOS-Tasks steht in [Konzept](docs/Konzept-Nebenläufigkeit.md).

## Hardware

- Board: NUCLEO-F446RE
- LC-Display mit ST7735-Treiber: 1,8", 128×160 (Anschlüsse: SPI, Backlight, 3V3)
- Dreh-Drücksteller (Anschlüsse: 2× Encoder, 1× Press, Vcc, GND)

### Verkabelung

| Bauteil | Pin am Bauteil | Pin am STM32 | Stecker am Nucleo |
|---|---|---|---|
| Display | SCL | PC10 (SPI3 SCK) | CN7 Pin 1 |
| Display | SDA | PC12 (SPI3 MOSI) | CN7 Pin 3 |
| Display | CS | PB8 | CN10 Pin 3 |
| Display | DC / A0 | PB9 | CN10 Pin 5 |
| Display | RES | PB10 | CN10 Pin 25 |
| Display | BLK | PC11 | CN7 Pin 2 |
| Dreh-Drücksteller | Encoder A | PB6 (TIM4 CH1) | D10 |
| Dreh-Drücksteller | Encoder B | PB7 (TIM4 CH2) | CN7 Pin 21 |
| Dreh-Drücksteller | Press | PC8 | CN10 Pin 2 |

Vcc und GND von Display und Dreh-Drücksteller an **3V3** und **GND** (nicht AVDD verwenden).

Das Display hing in Sprint 1 an PB13, PB15, PA8, PA9 und PB4. PB13, PA8, PA9 und PB4 braucht das Treiber-Board X-NUCLEO-IHM11M1 für die Ansteuerung. Mit der alten Verkabelung keine Motorspannung anlegen.

### Motor

- Treiber-Board X-NUCLEO-IHM11M1 (STSPIN230) auf das Nucleo stecken.
- Die drei Motorkabel an **U**, **V** und **W**. Die Reihenfolge bestimmt nur die Drehrichtung.
- Netzgerät an **Vin** und **GND** mit Strombegrenzung. Das Board verträgt nur **1,8 bis 10 V** und bis 1,3 A je Phase. Das Board hat keinen Spannungswandler, ohne Netzgerät dreht der Motor nicht.

## Bauen und Flashen

1. Repository mit Submodul (LVGL) holen:
   ```bash
   git clone --recurse-submodules https://gitlab-fi.ostfalia.de/id033681/ezs-2026-f.git
   ```
   Schon geklont? Dann: `git submodule update --init`
2. In STM32CubeIDE: *File → Import → Existing Projects into Workspace* und den Projektordner wählen.
3. Bauen (Hammer-Symbol) und mit *Run → Debug* über den ST-Link auf das Board laden.

Ohne IDE baut CMake mit `arm-none-eabi-gcc` und Ninja, OpenOCD lädt die Firmware auf das Board. Die vier Werkzeuge müssen im Pfad liegen:

```bash
cmake --preset Debug
cmake --build --preset Debug
openocd -f board/st_nucleo_f4.cfg -c 'program build/Debug/EZS-2026-F.elf verify reset exit'
```

Mit [just](https://just.systems) genügt `just flash`. Die Befehle stehen im `justfile`.

## Tests

`tests/hil_test.py` prüft die Firmware auf dem echten Board mit Motor. Der Test bedient sie über den Debugger wie ein Benutzer: Er drückt den Dreh-Drücksteller, löst den Notaus aus und zieht die Fault-Leitung des Treibers auf Low. Danach misst er die Ergebnisse von außen. Er liest keine Variablen der Firmware.

- **Ansteuersignale:** Freie Timer und DMA des Boards zeichnen die sechs Pins UH, UL, VH, VL, WH und WL auf. Daraus berechnet der Test Schrittfolge, Drehzahl des Drehfelds und Tastgrad.
- **Rotor:** Nach dem Abschalten erzeugt der auslaufende Rotor eine Spannung in den Phasen. Der Test misst sie mit dem ADC. Ihre Höhe ergibt die Drehzahl, ihre Reihenfolge die Drehrichtung.

| Test | Prüft |
|---|---|
| `outputs_are_off_after_reset` | Nach dem Reset sind alle sechs Signale aus. |
| `button_aligns_then_runs_the_field` | Der Tastendruck richtet mit festem Schritt aus. Danach läuft das Drehfeld mit 286 U/min und 45 % Tastgrad. Der Rotor folgt. |
| `button_stops_the_running_motor` | Der zweite Tastendruck schaltet alle Signale aus, der Rotor steht. |
| `emergency_stop_holds_until_the_button_starts_again` | B1 schaltet ab. Der Motor bleibt aus, bis die Taste ihn neu startet. |
| `driver_fault_switches_off_and_holds` | Die Fault-Leitung des Treibers schaltet ab. Der Motor bleibt aus, auch wenn die Leitung wieder High ist. |
| `firmware_crash_switches_off` | Ein Absturz der Firmware (HardFault) schaltet alle sechs Signale aus. |
| `turning_changes_the_speed` | Eine Raste weiter erhöht die Drehzahl des Drehfelds um 20 U/min. |
| `reversal_restarts_the_other_way` | Die Umkehr im Lauf stoppt den Motor, danach läuft das Drehfeld selbständig rückwärts. |

Voraussetzungen: Firmware geflasht, Motor angeschlossen, 5 V an Vin, Python 3 und OpenOCD. **Der Motor dreht sich während des Tests.** Der Lauf dauert etwa 1 Minute.

```bash
python3 tests/hil_test.py
```

Liegt OpenOCD nicht im Pfad, gibt man es an: `OPENOCD="<Pfad>/openocd -s <Pfad>/scripts" python3 tests/hil_test.py`

### Logic Analyzer

`tests/logic_analyzer.py` misst die sechs Ansteuersignale, die Laufzeit der Schritt-ISR und den Notaus. Das Skript nutzt dieselbe Technik wie der Test: Ein freier Timer und DMA des Boards tasten die Pins mit bis zu 4 MHz ab, der Debugger liest die Werte aus. Es gibt die Messwerte aus und schreibt die Bilder nach `docs/messungen/`.

Die Voraussetzungen sind dieselben wie für den Test. **Der Motor dreht sich während der Messung.** Der Lauf dauert etwa 1 Minute.

```bash
python3 tests/logic_analyzer.py
```

Ergebnisse an 5 V bei 286 U/min:

| Messung | Erwartung | Ergebnis |
|---|---|---|
| Schaltmuster | Schritt 1 bis 6 wie in [Motoransteuerung.md](docs/Motoransteuerung.md) | S3 → S4 → S5 → S6 → S1 → S2 → S3 → S4 |
| Schrittzeit | 5,000 ms | 4,998 bis 5,005 ms |
| PWM-Periode | 50 µs | 50,00 µs |
| Tastgrad | 45 % | 45,0 % |
| Laufzeit der Schritt-ISR | unter 20 µs | 6,5 bis 7,0 µs (20 Aufrufe) |
| Notaus | Ausgänge aus in unter 20 ms | 2 µs nach der Flanke von B1 |

Alle Zeiten sind gegen den Takt des Boards gemessen. Eine Kontrollmessung mit einem externen Gerät steht noch aus.

![Schaltmuster bei 286 U/min](docs/messungen/schaltmuster.svg)

![PWM am High-Side-Signal](docs/messungen/pwm.svg)

![Schrittwechsel und Schritt-ISR](docs/messungen/schritt-isr.svg)

![Notaus](docs/messungen/notaus.svg)

## Projektstruktur

| Ordner / Datei | Inhalt |
|---|---|
| `Core/Src/motor.c` | Motoransteuerung: Schaltmuster, Start und Stopp, Schritt-ISR mit Rampe, Einstellungen, Fault-ISR |
| `Core/Src/motor_task.c` | `motorTask`: führt die Befehle aus der Queue aus, Umkehr der Drehrichtung |
| `Core/Src/display.c` | Display über SPI ansteuern |
| `Core/Src/rotary_encoder.c` | `inputTask`: Taste entprellen, Drehung lesen, Befehle an `motorTask` |
| `Core/Src/ui.c` | Anzeige: Zustand, Einstellungen, Drehzahl des Drehfelds, Graph |
| `Core/Inc/lv_conf.h` | Einstellungen für LVGL |
| `Core/Src/main.c` | Start, Takt, Pins und Tasks (von CubeMX erzeugt), `uiTask` |
| `Core/Src/freertos.c`, `Core/Inc/FreeRTOSConfig.h` | FreeRTOS-Hooks und -Einstellungen (von CubeMX erzeugt) |
| `EZS-2026-F.ioc` | CubeMX-Konfiguration |
| `Drivers/` | Treiber von ST (HAL/LL, CMSIS) |
| `Middlewares/Third_Party/lvgl` | Grafikbibliothek [LVGL](https://lvgl.io) v9.2.2 (Submodul) |
| `Middlewares/Third_Party/FreeRTOS` | Echtzeitbetriebssystem FreeRTOS V10.3.1 (von CubeMX kopiert) |
| `CMakeLists.txt`, `cmake/`, `justfile` | Build ohne IDE |
| `tests/hil_test.py` | Test auf dem Board mit Motor |
| `tests/logic_analyzer.py` | Logic Analyzer über den Debugger, erzeugt die Bilder in `docs/messungen/` |
| `docs/` | Dokumentation |

## Offene Punkte

- Am Board noch zu prüfen und einzustellen: Zählschritte je Raste des Encoders (Annahme 4), die höchste Drehzahl, der der Rotor an 5 V folgt (Annahme 600 U/min), die Grenzen des Tastgrads und die Auslaufzeit vor der Umkehr (1 s). Eine höhere Drehzahl braucht einen höheren Tastgrad.
- Die Abschaltung bei einem Treiberfehler ist nur mit einer simulierten Fault-Leitung getestet.
- Die Temperaturüberwachung ist die des Treibers, nicht die des Motors (kein Sensor am Motor).

## Definition of Done Checkliste

- [ ] Aufgabe und Akzeptanzkriterien erfüllt.
- [ ] Ergebnis getestet oder überprüft.
- [ ] Code und/oder Dokumentation im GitLab.
- [ ] Issue-Board aktualisiert.
- [ ] Ergebnis ggf. von einem anderen Teammitglied geprüft.

## Dokumentation

- [Konzept: Timer, ISRs und FreeRTOS-Tasks](docs/Konzept-Nebenläufigkeit.md)
- [Echtzeitanforderungen](docs/Echtzeitanforderungen.md)
- [Zeitverhalten der 6-Schritt-Ansteuerung](docs/blcd-zeitverhalten.png)
- [Messung der Ansteuersignale mit dem Logic Analyzer](#logic-analyzer)
