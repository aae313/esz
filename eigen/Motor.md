# Wie der Motor implementiert ist

Erklärung der Motoransteuerung in `Core/Src/motor.c` und `Core/Inc/motor.h`. Wie die Befehle zum Motor kommen, steht in [FreeRTOS.md](FreeRTOS.md), Abkürzungen in [Abkuerzungen.md](Abkuerzungen.md).

## Überblick

Der Motor wird **gesteuert, ohne Rückkopplung** betrieben (Open-Loop): Die Firmware schaltet die sechs Schaltmuster der 6-Schritt-Kommutierung in fester Zeit weiter und kennt die Lage des Rotors nicht. Der Rotor folgt dem Drehfeld, solange es nicht zu schnell weiterläuft.

Die Arbeit ist so verteilt:

| Wer | Was |
|---|---|
| **TIM1** | Erzeugt die PWM mit 20 kHz und schaltet die sechs Ausgänge UH, VH, WH, UL, VL, WL |
| **TIM2** | Zählt in µs die Dauer eines Schritts. Bei Ablauf löst es in TIM1 den Wechsel zum nächsten Schaltmuster aus, rein in Hardware |
| **Schritt-ISR** (`TIM2_IRQHandler`) | Läuft *nach* dem Wechsel: setzt die Dauer des neuen Schritts, passt die Rampe an und lädt das übernächste Schaltmuster vor |
| **Fehler-ISR** (`EXTI4_IRQHandler`) | Schaltet ab, wenn der Treiber einen Fehler meldet |
| **motorTask** | Startet, stoppt und ändert die Einstellungen (siehe FreeRTOS.md) |

## Hardware: Treiber und Pins

Der Treiber STSPIN230 auf dem X-NUCLEO-IHM11M1 hat für jede Phase eine Halbbrücke mit einem oberen (High-Side) und einem unteren (Low-Side) Schalter. Jeder Schalter hat einen eigenen Eingang:

| Signal | Pin | Timer-Ausgang | Wirkung bei High |
|---|---|---|---|
| UH / VH / WH | PA8 / PA9 / PA10 | TIM1 CH1 / CH2 / CH3 | Phase an Vin |
| UL / VL / WL | PB13 / PB14 / PB1 | TIM1 CH1N / CH2N / CH3N | Phase an GND |
| MOTOR_EN | PB5 | GPIO-Ausgang | Treiber freigegeben |
| MOTOR_FAULT | PB4 | GPIO-Eingang + EXTI4 | Low = Treiberfehler |
| MOTOR_RESET | PC7 | GPIO-Ausgang | Beim Start auf High gesetzt, damit der Treiber aktiv ist |

EN und FAULT sind beim STSPIN230 dieselbe Leitung (EN/FAULT). Die Firmware treibt sie über PB5 und liest sie über PB4. Bei Überstrom oder Übertemperatur (ab 160 °C) zieht der Treiber sie selbst auf Low.

## Die sechs Schritte

```c
static const struct { uint32_t high; uint32_t low; } steps[] = {
    {CH1, CH2N}, // 0: UH PWM, VL an
    {CH1, CH3N}, // 1: UH PWM, WL an
    {CH2, CH3N}, // 2: VH PWM, WL an
    {CH2, CH1N}, // 3: VH PWM, UL an
    {CH3, CH1N}, // 4: WH PWM, UL an
    {CH3, CH2N}, // 5: WH PWM, VL an
};
```

In jedem Schritt gilt:

- **eine Phase** bekommt PWM auf der High-Side (z. B. U),
- **eine Phase** liegt dauerhaft an GND über die Low-Side (z. B. V),
- **die dritte Phase** ist frei (hochohmig, „Z“).

Das entspricht der Tabelle in `docs/Motoransteuerung.md` mit A = U, B = V, C = W. Vorwärts läuft der Index 0 → 1 → … → 5 → 0, rückwärts 5 → 4 → … → 0 → 5.

Der Motor hat 7 Polpaare. Eine mechanische Umdrehung braucht 6 × 7 = **42 Schritte**.

### Wie ein Schritt in TIM1 eingestellt wird (`load_step()`)

```c
LL_TIM_OC_SetMode(TIM1, CHx, high == CHx ? PWM1 : FORCED_INACTIVE);  // für CH1, CH2, CH3
TIM1->CCER = CH1 | CH2 | CH3 | steps[step].low;
```

- Der Kanal der PWM-Phase läuft im Modus **PWM1**, die beiden anderen sind **fest inaktiv** (Low).
- In `CCER` sind immer alle drei High-Ausgänge freigegeben, dazu **genau ein** N-Ausgang (der der Low-Phase).

Daraus ergibt sich an den Pins:

| Phase | OC-Modus | Ausgang CHx (High-Side) | Ausgang CHxN (Low-Side) |
|---|---|---|---|
| PWM-Phase | PWM1 | PWM | gesperrt → Low |
| Low-Phase | fest inaktiv | Low | freigegeben, komplementär zu Low → **dauerhaft High** |
| freie Phase | fest inaktiv | Low | gesperrt → Low |

`OSSI` und `OSSR` sind gesetzt, damit gesperrte Ausgänge aktiv Low liegen und nicht floaten.

## PWM und Tastgrad

- TIM1 zählt mit 84 MHz bis `ARR = 4199` → 84 MHz / 4200 = **20 kHz**, Periode 50 µs.
- Der Tastgrad (auf dem Display „Leistung“) steht in den Vergleichsregistern CCR1–CCR3: `CCR = Prozent × 4200 / 100`. Bei 45 % sind das 1890 Takte = 22,5 µs High pro Periode.
- Erlaubt sind 20–80 % (`MOTOR_MIN/MAX_DUTY_PERCENT`), nach dem Reset 45 %. Unter etwa 35 % folgt der Rotor nicht mehr zuverlässig.
- `motor_set_duty_percent()` schreibt die drei CCR direkt, die Änderung wirkt also ab der nächsten PWM-Periode, auch im Lauf.

## Schrittwechsel in Hardware

Der Kern der Implementierung: Der Wechsel zum nächsten Schaltmuster passiert **ohne Software**, deshalb ohne ISR-Latenz und ohne Jitter.

```
TIM2 läuft ab (Update)
   │ TRGO
   ▼ ITR1
TIM1: COM-Event ──▶ übernimmt vorgeladene OC-Modi + CCER  → neues Schaltmuster an den Pins
   │
TIM2-Update-Interrupt ──▶ Schritt-ISR lädt das nächste Muster vor
```

Einstellungen dafür in `motor_init()`:

| Einstellung | Wirkung |
|---|---|
| `LL_TIM_CC_EnablePreload(TIM1)` | OC-Modi und CCER werden erst vorgeladen und beim COM-Event übernommen |
| `LL_TIM_CC_SetUpdate(TIM1, COMG_AND_TRGI)` | COM-Event per Software (COMG) oder per Trigger-Eingang |
| `LL_TIM_SetTriggerInput(TIM1, ITR1)` | Trigger-Eingang von TIM1 = Ausgang von TIM2 |
| `LL_TIM_SetTriggerOutput(TIM2, TRGO_UPDATE)` | TIM2 gibt jedes Update als Trigger aus |
| TIM2-Vorteiler `2 × PCLK1 / 1 MHz − 1` = 83 | TIM2 zählt in µs |

Die Software bestimmt also nur, **was** als Nächstes kommt (vorgeladenes Muster) und **wie lange** ein Schritt dauert (ARR von TIM2), nicht **wann** genau umgeschaltet wird.

## Die Schritt-ISR (`TIM2_IRQHandler`)

Läuft bei jedem Ablauf von TIM2 mit Priorität 0, direkt nachdem TIM1 schon umgeschaltet hat:

```c
LL_GPIO_SetOutputPin(GPIOA, LL_GPIO_PIN_5);           // LD2 an: Messpin
LL_TIM_ClearFlag_UPDATE(TIM2);
if (running) {
  LL_TIM_SetAutoReload(TIM2, step_period_us - 1U);    // 1. Dauer des gerade begonnenen Schritts
  /* Rampe: step_period_us um 500 µs Richtung Sollwert */  // 2.
  step = forward ? step + 1 : step - 1;  (mit Umlauf)  // 3. übernächstes Muster
  load_step();                                         //    vorladen
}
LL_GPIO_ResetOutputPin(GPIOA, LL_GPIO_PIN_5);         // LD2 aus
```

- Das ARR von TIM2 hat keinen Preload, der neue Wert gilt daher schon für den laufenden Schritt.
- Die ISR ruft keine FreeRTOS-Funktion auf und hat keine Schleifen, ihre Laufzeit ist konstant (gemessen 6,5–7,0 µs bei 5 ms Schrittzeit).
- LD2 (PA5) ist während der ISR High. Darüber messen `tests/logic_analyzer.py` und der HIL-Test die Laufzeit.

## Drehzahl und Rampe

Die Drehzahl wird über die Schrittzeit eingestellt:

```
Schrittzeit [µs] = 60 000 000 / (42 × Drehzahl [U/min])
```

| Drehzahl | Schrittzeit |
|---|---|
| 100 U/min (Minimum) | 14 285 µs |
| 286 U/min (nach Reset) | 5 000 µs |
| 600 U/min (Maximum) | 2 380 µs |

- `motor_set_speed_rpm()` begrenzt auf 100–600 U/min und schreibt nur die **Soll**-Schrittzeit `target_step_period_us`.
- Die **Ist**-Schrittzeit `step_period_us` ändert nur die Schritt-ISR: pro Schritt um höchstens 500 µs (`MOTOR_RAMP_STEP_US`) in Richtung Sollwert. Eine neue Drehzahl wird dadurch sanft angefahren, nicht sprunghaft. Ein Sprung würde den Rotor abhängen.
- `motor_get_rpm()` rechnet aus der Ist-Schrittzeit zurück. Das ist die Drehzahl des **Drehfelds**, nicht gemessen am Rotor.

## Start (`motor_start()`)

1. **Ausrichten:** Schritt 0 laden und per Software-COM-Event (`LL_TIM_GenerateEvent_COM`) sofort aktivieren. TIM2 bekommt 200 ms (`MOTOR_ALIGNMENT_US`). Der Rotor dreht sich in eine bekannte Lage.
2. Den ersten echten Schritt vorladen: Schritt 1 vorwärts bzw. Schritt 5 rückwärts.
3. Start-Schrittzeit 50 ms (`MOTOR_START_STEP_US`).
4. EN auf High (der Treiber braucht bei jedem Start eine neue steigende Flanke), TIM1-Ausgänge freigeben (MOE), TIM2 starten.
5. Nach 200 ms schaltet TIM2 auf Schritt 1. Ab dann verkürzt die Rampe die Schrittzeit pro Schritt um 0,5 ms: von 50 ms auf 5 ms sind das 90 Schritte in etwa 2,5 s.

```
 Ausrichten        Rampe                              Solldrehzahl
|── 200 ms ──|50 ms|49,5 ms|49 ms| … |5,5 ms|5 ms|5 ms|5 ms| …
   Schritt 0   S1    S2     S3         …
```

## Stopp (`motor_stop(reason)`)

```c
LL_GPIO_ResetOutputPin(MOTOR_EN_GPIO_Port, MOTOR_EN_Pin);  // Treiber sperren
LL_TIM_DisableAllOutputs(TIM1);                            // MOE aus → alle sechs Ausgänge Low
LL_TIM_DisableCounter(TIM2);                               // keine Schrittwechsel mehr
running = false;
stop_reason = reason;
```

Drei unabhängige Wege schalten ab: Treiber gesperrt, Timer-Ausgänge aus, Schritttakt angehalten. Der Grund wird gespeichert und auf dem Display angezeigt:

| `motor_stop_reason` | Auslöser | Anzeige |
|---|---|---|
| `MOTOR_STOP_USER` | Kurzer Druck am Dreh-Drücksteller, Richtungswechsel | Stopped |
| `MOTOR_STOP_EMERGENCY` | Taste B1 (EXTI15_10) | EMERGENCY STOP |
| `MOTOR_STOP_DRIVER_FAULT` | Treiber zieht EN/FAULT auf Low (EXTI4) | DRIVER FAULT |
| `MOTOR_STOP_CRASH` | HardFault & Co., `Error_Handler`, Stacküberlauf, Speichermangel | Stopped (Anzeige läuft dann nicht mehr) |

Nach jedem Stopp bleibt der Motor aus, bis `motorTask` ihn neu startet. Es gibt keinen automatischen Wiederanlauf, außer beim Richtungswechsel, und dort auch nur, wenn der Grund `MOTOR_STOP_USER` geblieben ist.

## Treiberfehler (`EXTI4_IRQHandler`)

```c
if (running && !LL_GPIO_IsInputPinSet(MOTOR_FAULT_GPIO_Port, MOTOR_FAULT_Pin)) {
  motor_stop(MOTOR_STOP_DRIVER_FAULT);
}
```

Die ISR löst bei fallender Flanke an PB4 aus. Weil EN und FAULT dieselbe Leitung sind, erzeugt auch jeder normale Stopp (EN auf Low) diese Flanke. Deshalb prüft die ISR zwei Dinge:

- `running`: Bei einem gewollten Stopp ist es schon `false`.
- Pegel noch Low: Eine kurze Störung wird so nicht als Fehler gewertet.

Die Temperaturüberwachung des Projekts ist genau dieser Weg: Der STSPIN230 schaltet ab 160 °C selbst ab und meldet es über die Leitung. Einen Sensor am Motor gibt es nicht.

## Nebenläufigkeit

- `motor_start()` und `motor_stop()` sperren während ihrer Arbeit alle Interrupts (PRIMASK sichern, `__disable_irq()`, PRIMASK wiederherstellen). Sie sind damit aus jeder Task und jeder ISR aufrufbar, und die Schritt-ISR sieht nie einen halb gestarteten Motor.
- Für den Richtungswechsel gibt es zwei Funktionen, die Prüfen und Handeln ebenfalls bei gesperrten Interrupts erledigen:
  - `motor_stop_if_running(reason)` stoppt nur, wenn der Motor läuft, und meldet zurück, ob er lief.
  - `motor_start_if_stopped_by(reason)` startet nur, wenn der Motor steht und der Stoppgrund noch `reason` ist. Kam in der Auslaufzeit ein Notaus oder Treiberfehler, bleibt der Motor aus.
- Die Einstellungen `target_step_period_us`, `forward` und `duty_percent` sind einzelne `volatile`-Variablen mit höchstens 32 Bit, jeder Zugriff ist atomar. Nach dem Start des Schedulers schreibt nur `motorTask` sie.
- `forward` wird nur im Stillstand geändert. Die Schritt-ISR liest es bei jedem Schritt, eine Änderung im Lauf würde das Drehfeld ruckartig umkehren.
- Die Anzeige liest den Motorzustand nur über die Getter (`motor_is_running()`, `motor_get_rpm()`, …).

## Konstanten (`motor.c`)

| Konstante | Wert | Bedeutung |
|---|---|---|
| `MOTOR_TIMER_HZ` | 1 000 000 | TIM2 zählt in µs |
| `MOTOR_ALIGNMENT_US` | 200 000 | Ausrichten beim Start: 200 ms |
| `MOTOR_START_STEP_US` | 50 000 | Erste Schrittzeit nach dem Ausrichten: 50 ms |
| `MOTOR_DEFAULT_STEP_US` | 5 000 | Schrittzeit nach Reset: 5 ms ≈ 286 U/min |
| `MOTOR_RAMP_STEP_US` | 500 | Änderung der Schrittzeit pro Schritt: 0,5 ms |
| `MOTOR_STEPS_PER_TURN` | 42 | 6 Schritte × 7 Polpaare |
| `MOTOR_PWM_PERIOD` | 4 200 | TIM1-Takte pro PWM-Periode → 20 kHz |
| `MOTOR_DEFAULT_DUTY_PERCENT` | 45 | Tastgrad nach Reset |

Ändert man eine dieser Konstanten, müssen die Werte oben in `tests/hil_test.py` angepasst werden, sonst schlagen die HIL-Tests fehl.
