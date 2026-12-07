# Wie wir die Hardware nutzen

Übersicht über Boards, Pins, Takte und Peripherie des STM32F446RE und wofür die Firmware und die Tests sie einsetzen. Die Motoransteuerung im Detail steht in [Motor.md](Motor.md), die Tasks in [FreeRTOS.md](FreeRTOS.md), Abkürzungen in [Abkuerzungen.md](Abkuerzungen.md).

## Aufbau

```
            USB (Strom, ST-LINK: Flashen, Debuggen, Tests)
                 │
┌────────────────┴───────────────┐      SPI3 + 4 GPIO     ┌──────────────────┐
│  NUCLEO-F446RE (STM32F446RE)   │───────────────────────▶│ Display ST7735   │
│                                │                        │ 128×160, 3V3     │
│  B1 (Notaus)   LD2 (Messpin)   │◀───────────────────────│ Dreh-Drücksteller│
└────────────────┬───────────────┘   TIM4 A/B + Taster    └──────────────────┘
                 │ Morpho-Leisten (gesteckt)
┌────────────────┴───────────────┐
│ X-NUCLEO-IHM11M1 (STSPIN230)   │◀── Netzgerät an Vin/GND (5 V, Strombegrenzung)
│ 6 Gate-Eingänge, EN/FAULT      │
└────────────────┬───────────────┘
                 │ U, V, W
             BLDC-Motor (7 Polpaare, keine Sensoren)
```

| Baugruppe | Aufgabe |
|---|---|
| **NUCLEO-F446RE** | Mikrocontroller STM32F446RE (Cortex-M4), ST-LINK für Flashen, Debuggen und HIL-Tests, Taste B1, LED LD2 |
| **X-NUCLEO-IHM11M1** | Treiberboard mit dem STSPIN230: drei Halbbrücken für U, V, W, Überstrom- und Übertemperaturabschaltung, BEMF-Spannungsteiler |
| **ST7735-Display** | 1,8", 128×160, Farbe, SPI |
| **Dreh-Drücksteller** | Inkrementalgeber mit zwei Spuren (A/B) und Taster |
| **Netzgerät** | Motorspannung an Vin des IHM11M1. Das Board verträgt 1,8–10 V und bis 1,3 A je Phase. Wir nutzen 5 V mit Strombegrenzung |

Das Nucleo wird über USB versorgt. Display und Dreh-Drücksteller hängen an **3V3** und GND des Nucleo (nicht an AVDD).

## Pinbelegung

| Pin | Funktion | Richtung | Peripherie | Nutzung |
|---|---|---|---|---|
| PA8 / PA9 / PA10 | UH / VH / WH | Ausgang | TIM1 CH1–CH3 (AF1) | High-Side der Phasen |
| PB13 / PB14 / PB1 | UL / VL / WL | Ausgang | TIM1 CH1N–CH3N (AF1) | Low-Side der Phasen |
| PB5 | MOTOR_EN | Ausgang | GPIO | Treiber freigeben (EN/FAULT) |
| PB4 | MOTOR_FAULT | Eingang | GPIO + EXTI4 | Treiberfehler erkennen (dieselbe Leitung EN/FAULT) |
| PC7 | MOTOR_RESET | Ausgang | GPIO | Beim Start auf High gesetzt |
| PC10 | Display SCL | Ausgang | SPI3 SCK (AF6) | Takt zum Display |
| PC12 | Display SDA | Ausgang | SPI3 MOSI (AF6) | Daten zum Display |
| PB8 | Display CS | Ausgang | GPIO | Chip Select, per Software |
| PB9 | Display DC/A0 | Ausgang | GPIO | Low = Befehl, High = Daten |
| PB10 | Display RES | Ausgang | GPIO | Reset beim Start |
| PC11 | Display BLK | Ausgang | GPIO | Hintergrundbeleuchtung an |
| PB6 / PB7 | Encoder A / B | Eingang | TIM4 CH1/CH2 (AF2) | Drehung zählen |
| PC8 | Encoder-Taster | Eingang, Pull-up | GPIO | Gedrückt = Low, wird gepollt |
| PC13 | B1 | Eingang | EXTI13 (BSP) | Notaus |
| PA5 | LD2 | Ausgang | GPIO | Leuchtet während der Schritt-ISR, Messpin |
| PA2 / PA3 | USART2 TX / RX | – | USART2 (AF7) | Über den ST-LINK als virtueller COM-Port, eingerichtet, von der Anwendung derzeit nicht genutzt |
| PA13 / PA14 / PB3 | SWDIO / SWCLK / SWO | – | Debug | Für den ST-LINK reserviert |
| PC3 / PB0 / PA7 | BEMF U / V / W | Eingang | ADC2 IN13/IN8/IN7 | Nur im HIL-Test |
| PC9 | BEMF-Teiler ein | Ausgang | GPIO | Nur im HIL-Test (Low schaltet die Teiler ein) |

**Sicherer Zustand beim Einschalten:** CubeMX richtet die sechs Phasenpins und EN zuerst als normale GPIO-Ausgänge auf **Low** ein. Erst `motor_init()` übergibt die Phasenpins an TIM1. Bis dahin ist der Treiber gesperrt und alle Schalter sind offen.

**Verkabelung geändert seit Sprint 1:** Das Display hing früher an PB13, PB15, PA8, PA9 und PB4. Diese Pins (außer PB15) braucht das IHM11M1. Deshalb ist das Display auf SPI3 und PB8–PB10/PC11 umgezogen. Mit der alten Verkabelung darf keine Motorspannung anliegen.

## Takt

```
HSI 16 MHz ─▶ PLL (/16 × 336 / 4) ─▶ SYSCLK 84 MHz ─┬─▶ AHB  84 MHz (CPU, GPIO, DMA)
                                                    ├─▶ APB1 42 MHz ─▶ Timer ×2 = 84 MHz (TIM2/3/4/6)
                                                    └─▶ APB2 84 MHz ─▶ Timer 84 MHz (TIM1/8), ADC2
```

- Taktquelle ist der interne Oszillator HSI. Ein externer Quarz wird nicht genutzt.
- Flash mit 2 Wartezyklen.
- Alle Timer bekommen 84 MHz. Darauf beruhen PWM-Periode (4200 Takte = 20 kHz) und der TIM2-Vorteiler (84 → 1 MHz).
- Gemessene Zeiten beziehen sich auf diesen Takt. Eine externe Kontrollmessung steht noch aus.

## Timer

| Timer | Takt / Periode | Aufgabe | Interrupt |
|---|---|---|---|
| **TIM1** | 84 MHz, ARR 4199 → 20 kHz | PWM mit komplementären Ausgängen auf die sechs Phasenpins; übernimmt beim COM-Event das nächste Schaltmuster | keiner |
| **TIM2** | 1 MHz (µs), ARR = Schrittzeit | Zählt die Dauer eines Schritts; Update → TRGO → ITR1 → COM-Event in TIM1 | Update, Priorität 0 (Schritt-ISR) |
| **TIM4** | Encoder-Modus X4, 16 Bit | Zählt die Flanken der Encoder-Spuren A und B in Hardware, auch vorwärts/rückwärts | keiner, `inputTask` liest den Zähler alle 5 ms |
| **TIM6** | 1 kHz | Zeitbasis der HAL (`HAL_GetTick()`, auch Tick von LVGL) | Update, Priorität 15 |
| **SysTick** | 1 kHz | Tick von FreeRTOS | gehört FreeRTOS |
| TIM3 | 10 kHz | Nur HIL-Test: startet die ADC-Wandlungen | – |
| TIM8 | bis 4 MHz | Nur HIL-Test/Logic Analyzer: Takt für das Abtasten der GPIO-Pins per DMA | – |

Warum zwei Timer für den Motor: TIM1 kann PWM mit komplementären Ausgängen und Schaltmuster-Umschaltung per COM-Event. Die Schrittzeit ist aber viel länger als die PWM-Periode und braucht einen eigenen Zähler. TIM2 löst den COM-Event in TIM1 aus. Dadurch passiert der Schrittwechsel ohne Software und ohne ISR-Latenz.

## Interrupts

| Quelle | Pin / Ereignis | NVIC-Priorität | Handler | Wirkung |
|---|---|---|---|---|
| TIM2 Update | Ende eines Schritts | 0 | `TIM2_IRQHandler` (`motor.c`) | Schrittzeit, Rampe, nächstes Schaltmuster vorladen |
| EXTI4 | PB4, fallende Flanke | 0 | `EXTI4_IRQHandler` (`motor.c`) | Treiberfehler → `motor_stop(MOTOR_STOP_DRIVER_FAULT)` |
| EXTI15_10 | PC13 (B1), fallende Flanke | 15 | `EXTI15_10_IRQHandler` (`stm32f4xx_it.c`) | Notaus → `motor_stop(MOTOR_STOP_EMERGENCY)` |
| TIM6 | 1 kHz | 15 | `TIM6_DAC_IRQHandler` | `HAL_IncTick()` |
| HardFault, MemManage, BusFault, UsageFault | Prozessorfehler | fest | `stm32f4xx_it.c` | `motor_stop(MOTOR_STOP_CRASH)` |
| SysTick, PendSV, SVC | – | FreeRTOS | FreeRTOS-Port | Taskwechsel |

Priorität 0 ist die höchste. FreeRTOS sperrt nur Priorität 5–15, Schritt- und Fehler-ISR kann es also nie verzögern. Dafür dürfen sie keine FreeRTOS-Funktionen aufrufen.

## Display (SPI3)

| Einstellung | Wert |
|---|---|
| Modus | Master, nur Senden genutzt, 8 Bit, MSB zuerst |
| SPI-Modus | 0 (Takt in Ruhe Low, Übernahme bei der ersten Flanke) |
| Takt | APB1 42 MHz / 4 = **10,5 MHz** |
| Chip Select | per Software über PB8 |
| Übertragung | gepollt (`spi_write()` wartet auf TXE/BSY), **ohne DMA** |

Ablauf in `display.c`:

1. Reset: RES 10 ms auf Low, dann 120 ms warten.
2. LVGL-Treiber für den ST7735 anlegen, Bild um 90° drehen, Versatz (1, 2) des sichtbaren Bereichs ausgleichen.
3. Zeichenpuffer: ein Viertel des Bildschirms (128 × 160 / 4 × 2 Byte = 10 KB), LVGL zeichnet in Teilen.
4. Farben im Format RGB565; die zwei Bytes jedes Pixels werden getauscht, weil das Display das High-Byte zuerst erwartet.
5. Hintergrundbeleuchtung (PC11) an.

Ein Befehl geht mit DC = Low, die Parameter bzw. Pixeldaten mit DC = High. Ein volles Bild (40 KB) dauert bei 10,5 MHz rund 30 ms, in denen die CPU wartet. Deshalb läuft die Anzeige in der Task mit der niedrigsten Priorität.

## Dreh-Drücksteller

- **Drehung:** TIM4 im Encoder-Modus X4 zählt jede Flanke beider Spuren, also 4 Zählschritte pro Raste (Annahme, am Board noch zu prüfen). Die Richtung erkennt der Timer selbst. Kein Eingangsfilter, keine internen Pull-ups. `inputTask` bildet alle 5 ms die Differenz des 16-Bit-Zählers; ein Überlauf ist durch die vorzeichenbehaftete 16-Bit-Differenz abgedeckt.
- **Taster (PC8):** Eingang mit internem Pull-up, gedrückt = Low. Kein Interrupt, `inputTask` fragt ihn alle 5 ms ab und entprellt in Software (20 ms). Kurzer Druck (< 0,7 s) beim Loslassen = Start/Stopp, langer Druck = nächste Einstellung.

## Motortreiber

Die Ansteuerung der sechs Gate-Eingänge über TIM1/TIM2 steht in [Motor.md](Motor.md). Hier nur die Hardwareseite:

- Der STSPIN230 hat für jeden der sechs Schalter einen eigenen Logikeingang. TIM1 treibt sie direkt.
- **EN/FAULT** ist eine gemeinsame Leitung: Die Firmware legt sie über PB5 auf High (Freigabe) und liest sie über PB4. Bei Überstrom oder Übertemperatur (ab 160 °C) zieht der Treiber sie auf Low. EXTI4 erkennt die fallende Flanke.
- Der Treiber braucht bei jedem Start eine neue steigende Flanke an EN. `motor_start()` setzt EN daher jedes Mal neu.
- Weil EN und FAULT verbunden sind, erzeugt auch ein normaler Stopp eine fallende Flanke an PB4. Die Fehler-ISR prüft deshalb, ob der Motor noch lief und die Leitung noch Low ist.
- Die Temperaturüberwachung ist die des Treibers. Am Motor gibt es keinen Temperatursensor.

## Taste B1 und LED LD2

- **B1** (PC13) richtet das BSP von ST als Interrupt bei fallender Flanke ein (`BSP_PB_Init`, Priorität 15). Die ISR ruft direkt `motor_stop()` auf. Gemessen: Ausgänge 2 µs nach der Flanke aus (Vorgabe < 20 ms).
- **LD2** (PA5) setzt die Schritt-ISR am Anfang auf High und am Ende auf Low. Die Pulsbreite ist die ISR-Laufzeit (gemessen 6,5–7,0 µs), der Abstand der Pulse die Schrittzeit.

## Debugger und Tests

Der ST-LINK auf dem Nucleo ist über SWD mit dem Mikrocontroller verbunden. OpenOCD nutzt ihn zum Flashen (`just flash`) und für die Tests.

`tests/hil_test.py` und `tests/logic_analyzer.py` greifen über OpenOCD (Tcl-Port 6666) auf den Speicher zu, **während die Firmware läuft**. Sie richten dabei Peripherie ein, die die Firmware nicht benutzt:

| Peripherie | Nutzung im Test |
|---|---|
| TIM8 + DMA2 | Tastet die GPIO-Eingangsregister (IDR) mit bis zu 4 MHz ab und schreibt sie ins RAM. Nur DMA2 erreicht die GPIO-Register |
| TIM3 + ADC2 + DMA2 | Misst mit 10 kHz die BEMF an PC3, PB0, PA7 (Drehzahl und Richtung des auslaufenden Rotors) |
| PC9 | Auf Low schaltet die BEMF-Spannungsteiler des IHM11M1 ein |
| RAM ab `0x20010000` | Puffer für die Messwerte, zwischen Heap und Stack |
| EXTI SWIER | Löst den Notaus per Software aus |
| GPIO-Register PB4, PC8 | Simulieren Treiberfehler und Tastendruck |
| TIM4 CNT | Simuliert eine Drehung |

Die Firmware enthält dadurch keinen Testcode. Benutzt die Firmware später TIM3, TIM8, ADC2, DMA2 oder diesen RAM-Bereich, funktionieren die Tests nicht mehr.

## Nicht genutzte bzw. offene Punkte

- **USART2** ist eingerichtet, die Anwendung gibt darüber aber nichts aus.
- **HSE** (externer Takt) wird nicht genutzt.
- **DMA** wird in der Firmware nicht genutzt, nur im Test. Mit DMA für SPI3 würde die CPU beim Neuzeichnen nicht mehr warten.
- **BEMF-Messung** ist nur im Test vorhanden, nicht für die Kommutierung (optionaler Teil der Aufgabe).
- Am Board noch zu prüfen: Zählschritte je Raste, höchste Drehzahl an 5 V, Grenzen des Tastgrads.
- Treiberfehler nur mit simulierter Fault-Leitung getestet.
