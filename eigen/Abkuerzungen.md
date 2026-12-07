# Abkürzungen im Projekt

Erklärung der Abkürzungen aus README, `docs/`, Firmware (`Core/`) und Tests (`tests/`). Zu jedem Eintrag steht, wo er im Projekt vorkommt. Die Registernamen gehören zum STM32F446 und stehen so im Reference Manual RM0390.

## 1. Boards und Bauteile

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **NUCLEO-F446RE** | Entwicklungsboard von ST. Der Name kodiert den Mikrocontroller STM32**F446RE**: F4 = Serie mit Cortex-M4, 46 = Produktlinie, R = 64 Pins, E = 512 KB Flash | Hauptboard mit dem Mikrocontroller und dem ST-LINK |
| **STM32** | Mikrocontroller-Familie von STMicroelectronics (ST) mit 32-Bit-ARM-Kern | STM32F446RE, 180 MHz maximal, im Projekt mit 84 MHz betrieben |
| **ST** | STMicroelectronics, Hersteller von Mikrocontroller, Treiber und Boards | |
| **ARM Cortex-M4** | Prozessorkern im STM32F4, mit FPU | |
| **MCU** | Microcontroller Unit, Mikrocontroller | |
| **X-NUCLEO-IHM11M1** | Erweiterungsboard von ST für Nucleo-Boards. „IHM“ kennzeichnet bei ST die Motortreiber-Boards | Treiberboard mit dem STSPIN230, wird auf das Nucleo gesteckt |
| **STSPIN230** | Dreiphasiger Motortreiber-IC von ST für niedrige Spannung (1,8–10 V) mit drei integrierten MOSFET-Halbbrücken | Schaltet die Motorphasen U, V, W; meldet Überstrom und Übertemperatur über EN/FAULT |
| **IC** | Integrated Circuit, integrierter Schaltkreis (Chip) | Achtung: bei Timern heißt IC „Input Capture“, siehe Abschnitt 4 |
| **MOSFET** | Metal-Oxide-Semiconductor Field-Effect Transistor, Leistungstransistor | Die Schalter in den Halbbrücken des STSPIN230 |
| **ST7735** | Display-Controller von Sitronix | Steuert das 1,8"-Farbdisplay mit 128×160 Pixeln |
| **LCD** | Liquid Crystal Display, Flüssigkristallanzeige | Das Display; in der Firmware `LCD_*`-Pins |
| **TFT** | Thin-Film Transistor, Bauart des Farb-LCDs | |
| **ST-LINK** | Programmier- und Debug-Adapter von ST, auf dem Nucleo-Board eingebaut | Flashen, Debuggen, HIL-Tests über USB |
| **LD2** | LED 2, die grüne Benutzer-LED des Nucleo an PA5 | Leuchtet während der Schritt-ISR, dient als Messpin |
| **B1** | Button 1, der blaue Benutzer-Taster des Nucleo an PC13 | Notaus |
| **CN7, CN10** | Connector 7 und 10, die beiden Morpho-Stiftleisten des Nucleo | Anschluss von Display und Dreh-Drücksteller |
| **D10** | Digital-Pin 10 der Arduino-kompatiblen Buchsenleiste | Encoder A (PB6) |

## 2. Spannungen und Anschlüsse

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **GND** | Ground, Masse (0 V) | Gemeinsame Masse von Nucleo, Display, Encoder und Netzgerät |
| **Vcc** | Versorgungsspannung eines Bauteils (ursprünglich „Voltage at the Common Collector“) | Display und Encoder an 3V3 |
| **3V3** | 3,3 V (das V ersetzt das Komma) | Versorgung von Display und Encoder |
| **AVDD** | Analog VDD, getrennte Versorgung für den Analogteil des Mikrocontrollers | Nicht als Versorgung für Display oder Encoder benutzen |
| **VDD** | Versorgungsspannung („Voltage at the Drain“) | |
| **Vin** | Voltage in, Eingangsspannung | Motorspannung vom Netzgerät am IHM11M1 (1,8–10 V, getestet mit 5 V) |
| **USB** | Universal Serial Bus | Verbindung PC ↔ ST-LINK |

## 3. Mikrocontroller-Peripherie

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **GPIO** | General Purpose Input/Output, frei nutzbarer Ein-/Ausgangspin | Taster, Motorfreigabe, Display-Steuerleitungen |
| **PA5, PB4, PC8, …** | Port A Pin 5, Port B Pin 4 usw. Die Pins sind in Ports A–H zu je 16 Pins gruppiert | Pinbelegung in `Core/Inc/main.h` und README |
| **TIM1, TIM2, …** | Timer 1, Timer 2 usw. | TIM1 = PWM, TIM2 = Schrittzeit, TIM4 = Encoder, TIM6 = HAL-Tick; TIM3/TIM8 nur im HIL-Test |
| **SPI** | Serial Peripheral Interface, synchroner serieller Bus | SPI3 überträgt die Bilddaten zum Display, 10,5 MHz |
| **SCK** | Serial Clock, Taktleitung des SPI | PC10, am Display als „SCL“ beschriftet |
| **MOSI** | Master Out, Slave In, Datenleitung vom Mikrocontroller zum Bauteil | PC12, am Display als „SDA“ beschriftet |
| **MISO** | Master In, Slave Out, Rückleitung | Nicht benutzt, das Display sendet nichts zurück |
| **SCL, SDA** | Serial Clock / Serial Data, eigentlich die Namen der I²C-Leitungen | Beschriftung am Display, obwohl es SPI spricht |
| **USART** | Universal Synchronous/Asynchronous Receiver Transmitter, serielle Schnittstelle | USART2 (PA2/PA3) geht über den ST-LINK als virtueller COM-Port an den PC |
| **UART** | Universal Asynchronous Receiver Transmitter, USART ohne Taktleitung | `MX_USART2_UART_Init` |
| **TX, RX** | Transmit / Receive, Sende- und Empfangsleitung | USART_TX = PA2, USART_RX = PA3 |
| **ADC** | Analog-Digital Converter, Analog-Digital-Umsetzer | ADC2 misst im HIL-Test die BEMF der Phasen |
| **DMA** | Direct Memory Access, kopiert Daten ohne CPU | DMA2 schreibt im HIL-Test Pin- und ADC-Werte ins RAM |
| **EXTI** | Extended Interrupts and Events Controller, Interrupt bei Flanke an einem Pin | EXTI4 = Treiberfehler (PB4), EXTI15_10 = Notaus B1 (Leitung 13) |
| **NVIC** | Nested Vectored Interrupt Controller, verwaltet Interrupts und ihre Prioritäten | TIM2 und EXTI4 mit Priorität 0 (höchste), B1 mit 15 |
| **RCC** | Reset and Clock Control, Takt- und Reset-Steuerung | Takt für jede Peripherie einschalten (`RCC_AHB1ENR` usw.) |
| **PLL** | Phase-Locked Loop, vervielfacht den Takt | 16 MHz / 16 × 336 / 4 = 84 MHz Systemtakt |
| **HSI** | High-Speed Internal, interner 16-MHz-RC-Oszillator | Taktquelle der PLL |
| **HSE** | High-Speed External, externer Quarz- oder Taktgeber | Nicht als Taktquelle benutzt |
| **SYSCLK** | System Clock, Systemtakt | 84 MHz |
| **HCLK** | AHB-Bustakt, Takt von CPU und Speicher | 84 MHz |
| **PCLK1, PCLK2** | Peripheral Clock des APB1 bzw. APB2 | PCLK1 = 42 MHz, PCLK2 = 84 MHz; die Timer laufen mit 84 MHz |
| **AHB** | Advanced High-performance Bus, schneller interner Bus (GPIO, DMA) | |
| **APB1, APB2** | Advanced Peripheral Bus 1 und 2, langsamere Peripheriebusse | TIM2/3/4/6, SPI3, USART2 an APB1; TIM1/8, ADC2 an APB2 |
| **SysTick** | System Tick Timer, 24-Bit-Timer im Cortex-M-Kern | Gehört FreeRTOS (Takt für Wartezeiten der Tasks) |
| **FPU** | Floating Point Unit, Gleitkomma-Einheit | |
| **RAM / SRAM** | Random Access Memory / Static RAM, Arbeitsspeicher | Der HIL-Test benutzt den freien Bereich ab `0x20010000` als Puffer |
| **Flash** | Nichtflüchtiger Programmspeicher | Enthält die Firmware |
| **AF, AF1** | Alternate Function, Pin wird von einer Peripherie statt per GPIO gesteuert | Phasenpins mit AF1 an TIM1 |
| **MODER, IDR, AFR, PUPDR, OTYPER, OSPEEDR** | GPIO-Register: Mode, Input Data, Alternate Function, Pull-up/Pull-down, Output Type, Output Speed | Der HIL-Test liest IDR, um die Pins abzutasten |
| **SWIER** | Software Interrupt Event Register des EXTI | Der HIL-Test löst damit den Notaus aus |

## 4. Timer, PWM und Kommutierung in Hardware

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **PWM** | Pulsweitenmodulation: Ein Ausgang schaltet periodisch ein und aus, das Verhältnis bestimmt die mittlere Spannung | TIM1 mit 20 kHz (Periode 50 µs) auf der High-Side der aktiven Phase |
| **Tastgrad (Duty Cycle)** | Anteil der Einschaltzeit an der PWM-Periode | 20–80 %, nach Reset 45 %, auf dem Display „Leistung“ |
| **CNT** | Counter, aktueller Zählerstand | Der HIL-Test schreibt `TIM4_CNT`, um eine Drehung zu simulieren |
| **PSC** | Prescaler, Vorteiler des Timertakts | TIM2: 84 MHz → 1 MHz, zählt also in µs |
| **ARR** | Auto-Reload Register, Endwert des Zählers (bestimmt die Periode) | TIM1: 4199 (20 kHz); TIM2: Schrittzeit in µs − 1 |
| **CCR1–CCR3** | Capture/Compare Register, Vergleichswert je Kanal (bestimmt die Pulsbreite) | TIM1: Tastgrad × 4200 / 100 |
| **CH1–CH3** | Kanal 1–3 eines Timers | TIM1 CH1/CH2/CH3 = High-Side U/V/W |
| **CH1N–CH3N** | Komplementäre (negierte) Ausgänge der Kanäle von TIM1 | Low-Side U/V/W |
| **OC** | Output Compare, Ausgangsmodus eines Timerkanals | `PWM1` für die aktive Phase, `FORCED_INACTIVE` für die anderen |
| **IC** | Input Capture, Eingangsmodus eines Timerkanals | TIM4 CH1/CH2 lesen die Encoder-Signale A und B |
| **CCMR** | Capture/Compare Mode Register, enthält den OC-Modus | Wird in `load_step()` vorgeladen |
| **CCER** | Capture/Compare Enable Register, schaltet die einzelnen Ausgänge ein | Wird in `load_step()` vorgeladen: drei High-Kanäle + ein Low-Kanal |
| **COM-Event** | Commutation Event: TIM1 übernimmt die vorgeladenen OC-Modi und CCER auf einmal | Wird von TIM2 ausgelöst, dadurch Schrittwechsel ohne ISR-Verzögerung |
| **COMG** | Commutation Generation, Bit zum Auslösen des COM-Events per Software | `LL_TIM_GenerateEvent_COM` beim Start |
| **TRGO** | Trigger Output, Ausgangssignal eines Timers an andere Timer | TIM2 gibt sein Update als TRGO aus |
| **TRGI** | Trigger Input, Eingangssignal eines Timers | TIM1 nimmt TRGI als COM-Auslöser (`CCUPDATESOURCE_COMG_AND_TRGI`) |
| **ITR1** | Internal Trigger 1, interne Verbindung zwischen Timern | Verbindet TIM2-TRGO mit TIM1-TRGI |
| **Update / UEV** | Update Event, Zählerüberlauf beim Erreichen von ARR | TIM2-Update = Schrittwechsel und Auslöser der Schritt-ISR |
| **MOE** | Main Output Enable, Hauptfreigabe aller Ausgänge von TIM1 (im BDTR) | Wird bei jedem Stopp gelöscht |
| **BDTR** | Break and Dead-Time Register von TIM1 | Enthält MOE, OSSI und OSSR |
| **OSSI, OSSR** | Off-State Selection for Idle / Run mode: Pegel der abgeschalteten Ausgänge | Beide aktiv, damit abgeschaltete Ausgänge Low sind |
| **CR1, CR2, DIER, EGR, SMCR** | Timer-Register: Control 1/2, DMA/Interrupt Enable, Event Generation, Slave Mode Control | Im HIL-Test direkt beschrieben |

## 5. Motor und Leistungselektronik

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **BLDC** | Brushless DC, bürstenloser Gleichstrommotor. Statt Bürsten schaltet die Elektronik den Strom in den Wicklungen um | Der Projektmotor mit 7 Polpaaren |
| **Sensorless** | Ohne Positionssensoren (z. B. Hall-Sensoren) am Rotor | Die Firmware kennt die Rotorlage nicht, sie steuert ohne Rückkopplung |
| **U, V, W** | Die drei Motorphasen (in `docs/Motoransteuerung.md` A, B, C) | Anschlussklemmen am IHM11M1 |
| **UH, VH, WH** | High-Side-Schalter der Phasen U, V, W (verbindet mit Vin) | PA8, PA9, PA10 = TIM1 CH1–CH3 |
| **UL, VL, WL** | Low-Side-Schalter der Phasen U, V, W (verbindet mit GND) | PB13, PB14, PB1 = TIM1 CH1N–CH3N |
| **High-Side / Low-Side** | Oberer bzw. unterer Transistor einer Halbbrücke | Je Schritt: eine Phase PWM auf der High-Side, eine Phase Low, eine frei |
| **Z** | Hochohmig (floating), Phase nicht angesteuert | Die freie Phase im jeweiligen Schritt |
| **EN/FAULT** | Enable/Fault, gemeinsame Leitung des STSPIN230: Der Mikrocontroller gibt den Treiber frei, der Treiber zieht sie bei einem Fehler auf Low | MOTOR_EN = PB5 (Freigabe), MOTOR_FAULT = PB4 (Fehlererkennung per EXTI4) |
| **BEMF / EMK** | Back Electromotive Force / Gegen-elektromotorische Kraft: Spannung, die der drehende Rotor in den Wicklungen induziert | Spannungsteiler an PC3, PB0, PA7; der HIL-Test misst damit Drehzahl und Richtung des auslaufenden Rotors |
| **Six-Step / 6-Schritt-Kommutierung** | Ansteuerung mit sechs festen Schaltmustern pro elektrischer Umdrehung | Schritte S1–S6, Tabelle in `docs/Motoransteuerung.md` |
| **S1–S6** | Schritt 1 bis 6 der Kommutierung | Messergebnis „S3 → S4 → …“ im README |
| **Open-Loop** | Gesteuert, ohne Rückkopplung der Rotorlage | Aktueller Stand: fester Takt der Schritte |
| **rpm / U/min** | Revolutions per Minute, Umdrehungen pro Minute | 100–600 U/min einstellbar; angezeigt wird die Drehzahl des Drehfelds |
| **p** | Polpaarzahl | p = 7, also 42 Schritte pro mechanischer Umdrehung |
| **T_step** | Schrittzeit, Dauer eines Schaltmusters: `T_step = 10 / (p · n)` s | 5 ms nach Reset ≈ 286 U/min |
| **n** | Drehzahl in U/min | |

## 6. Interrupts und Kern

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **ISR** | Interrupt Service Routine, Funktion, die die Hardware bei einem Interrupt aufruft | Schritt-ISR (`TIM2_IRQHandler`), Fault-ISR (`EXTI4_IRQHandler`), Notaus-ISR |
| **IRQ** | Interrupt Request, Interrupt-Anforderung; `…_IRQn` ist ihre Nummer im NVIC | `TIM2_IRQn`, `EXTI4_IRQn` |
| **PRIMASK** | Priority Mask Register des Cortex-M: sperrt alle maskierbaren Interrupts | `motor_start()`/`motor_stop()` sichern, sperren und stellen ihn wieder her |
| **HardFault** | Schwerer Prozessorfehler (z. B. ungültiger Speicherzugriff) | Handler schaltet den Motor ab (`MOTOR_STOP_CRASH`) |
| **PendSV** | Pendable Service Call, Interrupt mit niedrigster Priorität | FreeRTOS wechselt darin die Tasks |
| **SCB** | System Control Block, Steuerregister des Cortex-M-Kerns | |
| **VTOR** | Vector Table Offset Register, Lage der Interrupt-Vektortabelle | Von CubeMX in `system_stm32f4xx.c` |
| **MSP** | 1. Main Stack Pointer (Stackzeiger für ISRs, `sysmem.c`); 2. MCU Support Package (`stm32f4xx_hal_msp.c`, Pin- und Takt-Init der HAL) | Zwei verschiedene Bedeutungen je nach Datei |

## 7. Software und Bibliotheken

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **RTOS** | Real-Time Operating System, Echtzeitbetriebssystem | FreeRTOS V10.3.1 |
| **FreeRTOS** | Quelloffenes RTOS | Tasks `motorTask`, `inputTask`, `uiTask`, Queue für Motorbefehle |
| **CMSIS** | Common Microcontroller Software Interface Standard von ARM: Registerdefinitionen und Kernfunktionen | `Drivers/CMSIS` |
| **CMSIS-RTOS2** | Einheitliche RTOS-Schnittstelle von ARM (`osThreadNew`, `osPriorityHigh`, …) | CubeMX legt sie über FreeRTOS |
| **HAL** | Hardware Abstraction Layer, komfortable Treiberbibliothek von ST | Nur noch für den Tick (`HAL_GetTick`, TIM6) und einzelne Hilfsfunktionen |
| **LL** | Low-Layer, registernahe Treiberbibliothek von ST | Fast die ganze Peripherie-Ansteuerung (`LL_TIM_*`, `LL_GPIO_*`) |
| **CubeMX** | STM32CubeMX, Konfigurations- und Codegenerator von ST | Erzeugt `main.c`, `freertos.c` usw. aus `EZS-2026-F.ioc` |
| **.ioc** | Projektdatei von CubeMX | `EZS-2026-F.ioc` |
| **MX_…** | Präfix der von CubeMX erzeugten Init-Funktionen | `MX_SPI3_Init`, `MX_USART2_UART_Init` |
| **IDE** | Integrated Development Environment | STM32CubeIDE (alternativ zu CMake) |
| **LVGL** | Light and Versatile Graphics Library | Grafik auf dem Display, v9.2.2 als Submodul |
| **UI** | User Interface, Benutzeroberfläche | `ui.c`, `uiTask` |
| **API** | Application Programming Interface | |

## 8. Werkzeuge, Build und Test

| Abkürzung | Bedeutung | Im Projekt |
|---|---|---|
| **HIL** | Hardware-in-the-Loop: Test auf der echten Hardware | `tests/hil_test.py`, der Motor dreht sich dabei |
| **OpenOCD** | Open On-Chip Debugger, spricht mit dem ST-LINK | Flashen und Speicherzugriff während des Laufs |
| **Tcl** | Tool Command Language, Skriptsprache von OpenOCD | Der HIL-Test schickt Befehle an den Tcl-Port 6666 |
| **SWD** | Serial Wire Debug, Zweidraht-Debugschnittstelle von ARM | Verbindung ST-LINK ↔ Mikrocontroller |
| **TMS, TCK** | Test Mode Select / Test Clock (aus JTAG); bei SWD als SWDIO/SWCLK genutzt | PA13, PA14, für das Debuggen reserviert |
| **SWO** | Serial Wire Output, Trace-Ausgang | PB3, nicht benutzt |
| **JTAG** | Joint Test Action Group, ältere Debugschnittstelle | |
| **ELF** | Executable and Linkable Format, Format der Firmware-Datei | `build/Debug/EZS-2026-F.elf` |
| **GCC** | GNU Compiler Collection; `arm-none-eabi-gcc` ist der Cross-Compiler für ARM ohne Betriebssystem | |
| **EABI** | Embedded Application Binary Interface | Teil von `arm-none-eabi` |
| **CMake** | Cross-platform Make, Build-Konfiguration | `CMakeLists.txt`, Presets Debug und Release |
| **SVG** | Scalable Vector Graphics | Messbilder in `docs/messungen/` |

## 9. Projektorganisation

| Abkürzung | Bedeutung |
|---|---|
| **EZS** | Echtzeitsysteme, das Fach (Projektname EZS-2026-F, Gruppe F) |
| **DoD** | Definition of Done, `docs/Definition-of-Done.md` |
| **WS** | Wintersemester |
