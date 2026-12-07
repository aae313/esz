# Zusammenfassung: Projektvorgaben und unsere Umsetzung

Gegenüberstellung der Vorgaben aus `EZS-00-Projekt.pdf` mit dem aktuellen Stand im Repository (Branch `review3-ali`). Details stehen in [Motor.md](Motor.md), [FreeRTOS.md](FreeRTOS.md) und [Abkuerzungen.md](Abkuerzungen.md).

Legende: ✅ umgesetzt · ◐ teilweise · ✗ nicht umgesetzt · – optional bzw. nicht verlangt

## Kurzfassung

Ein NUCLEO-F446RE steuert über das Treiberboard X-NUCLEO-IHM11M1 (STSPIN230) einen sensorlosen BLDC-Motor mit 7 Polpaaren. Er läuft **gesteuert ohne Rückkopplung** mit 6-Schritt-Kommutierung: erst 200 ms Ausrichten, dann eine Rampe von 50 ms auf die eingestellte Schrittzeit.

- Den **Schrittwechsel** erledigt die Hardware: TIM2 löst ihn in TIM1 aus. Eine kurze ISR bereitet nur den nächsten Schritt vor.
- **Bedient** wird mit einem Dreh-Drücksteller. Einstellbar sind Drehzahl (100–600 U/min), Drehrichtung und Leistung (Tastgrad 20–80 %).
- Ein **ST7735-Display** zeigt mit LVGL den Zustand, die Einstellungen und einen Drehzahlgraphen über 5 s.
- **FreeRTOS** verteilt die Arbeit auf drei Tasks (Motor, Eingabe, Anzeige), die über eine Queue kommunizieren.
- **Notaus** (B1), **Treiberfehler** und **Abstürze** schalten den Motor sofort per ISR ab.

## Aufgabenstellung

| Vorgabe | Stand | Umsetzung |
|---|---|---|
| Ansteuerung eines Sensorless-BLDC-Motors | ✅ | `motor.c`: TIM1 erzeugt 20-kHz-PWM mit komplementären Ausgängen auf die sechs Treibereingänge UH…WL |
| Gesteuerter Anlauf mit 6-Step-Kommutierung für eine vorgegebene Drehzahl | ✅ | 200 ms Ausrichten auf Schritt 0, dann verkürzt sich die Schrittzeit pro Schritt um 0,5 ms bis zur Solldrehzahl (von 50 ms auf 5 ms in etwa 2,5 s) |
| Optional: Kommutierung abhängig von der Rotorposition (BEMF an der freien Spule) | ✗ (optional) | Nicht in der Firmware. Die BEMF wird nur im HIL-Test gemessen (ADC2 am auslaufenden Rotor) |
| Nicht verlangt: PWM innerhalb eines Schritts variieren (Sinus) | – | Konstanter Tastgrad je Schritt |
| Temperaturüberwachung des Motors in jeder Betriebsart → Abschaltung | ◐ | Der STSPIN230 schaltet ab 160 °C Sperrschichttemperatur und bei Überstrom selbst ab und zieht EN/FAULT auf Low. Die EXTI4-ISR erkennt das und hält den Motor aus („DRIVER FAULT“). **Überwacht wird der Treiber, nicht der Motor**: Am Motor gibt es keinen Sensor. Getestet nur mit simulierter Fault-Leitung |
| Parameter auf dem Display anzeigen und mit dem Dreh-Drücksteller einstellen: Notaus, Drehrichtung, Drehzahl, Leistung | ✅ / ◐ | Langer Druck wählt die Einstellung, Drehen ändert sie, ein kurzer Druck startet oder stoppt. **Notaus** liegt auf der blauen Taste B1 und nicht auf dem Dreh-Drücksteller. Der Zustand „EMERGENCY STOP“ erscheint auf dem Display. Weitere Parameter gibt es nicht |
| Display zeigt Graphen | ✅ | `ui.c`: LVGL-Chart mit 50 Punkten alle 100 ms = Drehzahl der letzten 5 s. Angezeigt wird die Drehzahl des Drehfelds, gemessen wird der Rotor nicht |
| Nach Stopp/Umkehr automatischer Anlauf bis zu den Sollwerten | ✅ | Umkehr im Lauf: Stopp, 1 s auslaufen, dann selbständiger Start in die neue Richtung über Ausrichten und Rampe. Nach einem Stopp startet ein kurzer Druck neu, mit derselben Rampe bis zu den gespeicherten Sollwerten. Nach Notaus und Treiberfehler bleibt der Motor bewusst aus, bis jemand neu startet |

## Sprint 1

| Vorgabe | Stand | Umsetzung |
|---|---|---|
| Theorie der Motoransteuerung dokumentieren | ✅ | `docs/Motoransteuerung.md` (Motoraufbau, 6-Schritt-Tabelle, Open-Loop-Anlauf) |
| Diagramm zum Zeitverhalten der 6 Schritte | ✅ | `docs/blcd-zeitverhalten.png` |
| Echtzeitanforderungen mit Begründung | ✅ | `docs/Echtzeitanforderungen.md`: Kommutierung (hart, `T_step = 10 / (p · n)`), Notaus < 20 ms (hart), Temperatur (hart), Encoder < 50 ms (weich), Display ca. 100 ms (weich) |
| GitLab-Projektmanagement, grobe Planung | nicht im Repo prüfbar | Issue-Board und Planung liegen im GitLab |
| Modulstruktur (Paketdiagramm) | ✅ | `docs/paketdiagramm.puml` / `.svg`, auf dem Stand mit FreeRTOS |
| Display und Drehencoder mit Demo (LVGL) | ✅ | `display.c` (ST7735 über SPI3), LVGL v9.2.2, TIM4 im Encoder-Modus |
| Definition of Done | ✅ | `docs/Definition-of-Done.md`, Checkliste auch im README |

## Sprint 2

| Vorgabe | Stand | Umsetzung |
|---|---|---|
| Zeitkritische Parameter und Zyklen | ✅ | PWM 50 µs, Schritt 2,4–14,3 ms (Hardware), Schritt-ISR einmal pro Schritt, Eingabe alle 5 ms, Anzeige alle 100 ms |
| Aufteilung Hardware / ISRs / regulärer Code | ✅ | Schrittwechsel und PWM in Hardware (TIM2 → TIM1 per COM-Event), Rampe und Vorladen in der TIM2-ISR, Abschaltung in den EXTI-ISRs, alles andere in Tasks |
| Open-Loop-Motoransteuerung mit zeitgesteuerter Kommutierung | ✅ | siehe Aufgabenstellung |
| Sechs Ansteuersignale über die Zeit messen | ✅ / ◐ | Ein eigener Logic Analyzer (`tests/logic_analyzer.py`): Freie Timer und DMA des Boards tasten die Pins mit bis zu 4 MHz ab, der Debugger liest sie aus. Ergebnisse und Bilder in `docs/messungen/` und im README (Schrittzeit 4,998–5,005 ms, PWM 50,00 µs, Tastgrad 45,0 %, ISR 6,5–7,0 µs, Notaus 2 µs). **Gemessen mit dem Takt des Boards**, die Kontrolle mit einem externen Oszilloskop oder Logic Analyzer steht noch aus |
| UI aktualisieren | ✅ | Zustand, Drehzahl, Richtung, Leistung, Auswahlmarker `>`, Graph |

## Sprint 3

| Vorgabe | Stand | Umsetzung |
|---|---|---|
| Nebenläufige Aufgaben und ihre Aufteilung begründen | ✅ | `docs/Konzept-Aufgabenverteilung-Motorsteuerung.md`, ausführlicher in [FreeRTOS.md](FreeRTOS.md) |
| Sinnvolle FreeRTOS-Nutzung | ✅ | `motorTask` (hoch, einziger Schreiber der Motoreinstellungen, blockiert auf der Queue), `inputTask` (mittel, `vTaskDelayUntil` 5 ms), `uiTask` (niedrig, einziger LVGL-Nutzer). Queue für Befehle; Hooks für Stacküberlauf und Speichermangel schalten den Motor ab |
| Optional: positionsabhängige Kommutierung (BEMF-Schwelle, 30° + 30°) | ✗ (optional) | nicht umgesetzt |
| Sanfter Anlauf nach Stopp oder Richtungsumkehr | ✅ | Ausrichten + Rampe bei jedem Start; Umkehr mit 1 s Auslauf und anschließendem Selbststart, außer es kam inzwischen ein Notaus oder Fehler |
| UI aktualisieren | ✅ | Stoppgründe EMERGENCY STOP / DRIVER FAULT, Auswahl der Einstellung |

## Sicherheit und Tests (über die Vorgaben hinaus)

- **Abschaltwege:** B1-Notaus (EXTI15_10), Treiberfehler (EXTI4), HardFault/Bus-/Usage-/MemManage-Fault, `Error_Handler` und FreeRTOS-Hooks rufen `motor_stop()` auf. Das sperrt den Treiber (EN), schaltet die TIM1-Ausgänge ab (MOE) und hält TIM2 an.
- **HIL-Test** `tests/hil_test.py`: Acht Tests auf dem echten Board mit Motor, bedient über den Debugger. Sie prüfen Ausgänge nach Reset, Ausrichten und Lauf, Stopp, Notaus, Treiberfehler, Absturz, Drehzahländerung und Umkehr. Der Test liest keine Variablen der Firmware, die Firmware enthält also keinen Testcode.

## Deliverables

| Vorgabe | Stand | Anmerkung |
|---|---|---|
| GitLab-Repository `EZS-2026-F` | ✅ | `gitlab-fi.ostfalia.de/id033681/ezs-2026-f` |
| README als Einstieg mit Konzept, Diagrammen, Links | ✅ / ◐ | Vorhanden. Zwei Links zeigen auf `docs/Konzept-Nebenläufigkeit.md`, die Datei heißt aber `Konzept-Aufgabenverteilung-Motorsteuerung.md` |
| Konzepte, DoD im Repo | ✅ | `docs/` |
| Teamuhr, Arbeitsstunden im Repo | ✗ / nicht gefunden | Keine entsprechenden Dateien im Repository |
| Tags `review1`, `review2`, `review3`, `final` | ◐ | `review1` und `review2` vorhanden; `review3` und `final` noch nicht |
| Abschlusspräsentation über Moodle | offen | Außerhalb des Repos |

## Offene Punkte

- Am Board einstellen und bestätigen: Zählschritte je Raste (Annahme 4), höchste Drehzahl, der der Rotor an 5 V folgt (Annahme 600 U/min), Grenzen des Tastgrads und Auslaufzeit (1 s).
- Treiberfehler nur mit simulierter Fault-Leitung getestet.
- Temperaturüberwachung betrifft den Treiber, nicht den Motor.
- Externe Kontrollmessung der Zeiten.
- Optional: BEMF-basierte Kommutierung (geschlossener Regelkreis).
- Teamuhr und Arbeitsstunden ins Repo, Tags `review3`/`final`, README-Links korrigieren.
