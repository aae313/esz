# Wie wir FreeRTOS nutzen

Kurze Erklärung, wofür die Firmware FreeRTOS einsetzt und wie die Teile zusammenspielen. Abkürzungen stehen in [Abkuerzungen.md](Abkuerzungen.md).

## Grundidee

FreeRTOS verteilt die Rechenzeit auf mehrere **Tasks**. Jede Task ist eine Endlosschleife mit eigener Priorität. Die Task mit der höchsten Priorität, die gerade nicht wartet, bekommt die CPU. Sobald eine wichtigere Task bereit wird, unterbricht FreeRTOS die laufende Task sofort (präemptives Scheduling, `configUSE_PREEMPTION 1`).

Nicht alles läuft in Tasks. Die Arbeit ist auf drei Ebenen verteilt:

| Ebene | Was dort läuft | Warum dort |
|---|---|---|
| **Hardware** | PWM (TIM1), Schrittwechsel (TIM2 → TIM1), Encoder zählen (TIM4) | Muss auf die Mikrosekunde genau sein, keine Software dazwischen |
| **ISRs** | Schritt-ISR (TIM2), Treiberfehler (EXTI4), Notaus B1 (EXTI15_10) | Muss sofort reagieren, unabhängig davon, was eine Task gerade tut |
| **FreeRTOS-Tasks** | Motorbefehle, Eingabe, Anzeige | Weiche Zeitvorgaben (ms), darf warten und blockieren |

Der Motor läuft also auch dann weiter, wenn alle Tasks hängen. Die Tasks entscheiden nur, *was* der Motor tun soll, nicht *wann* ein Schritt umschaltet.

## Die drei Tasks

| Task | Priorität | Stack | Datei | Aufgabe |
|---|---|---|---|---|
| `motorTask` | `osPriorityHigh` | 1 KB | `Core/Src/motor_task.c` | Wartet auf Befehle aus der Queue und führt sie aus |
| `inputTask` | `osPriorityAboveNormal` | 1 KB | `Core/Src/rotary_encoder.c` | Liest alle 5 ms den Dreh-Drücksteller |
| `uiTask` | `osPriorityNormal` | 4 KB | `Core/Src/main.c` | Zeichnet die Anzeige mit LVGL |

Angelegt werden die Tasks in CubeMX (`EZS-2026-F.ioc`), erzeugt in `main()` mit `osThreadNew()`. `inputTask` und `motorTask` sind in CubeMX als „As external“ eingetragen, deshalb stehen ihre Funktionen in den Modulen statt in `main.c`.

### motorTask – der einzige, der den Motor steuert

```c
for (;;) {
  xQueueReceive(motor_command_queue, &command, portMAX_DELAY);  // schläft, bis ein Befehl kommt
  switch (command.type) { ... }
}
```

- Die Task verbraucht keine Rechenzeit, solange keine Befehle kommen.
- Nur sie ruft `motor_start()` und die Setter (`motor_set_speed_rpm()`, `motor_set_duty_percent()`, `motor_set_forward()`) auf. Damit gibt es nach dem Start des Schedulers nur einen Schreiber für die Einstellungen, und Tasks können sich beim Ändern nicht gegenseitig stören.
- **Richtungswechsel im Lauf:** Motor stoppen, `vTaskDelay(1000 ms)` warten, bis der Rotor ausgerollt ist, dann in der neuen Richtung starten. Während dieser Sekunde schläft nur `motorTask`. Eingabe und Anzeige laufen weiter.
  Kam in der Wartezeit ein Notaus oder ein Treiberfehler, startet sie nicht neu: `motor_start_if_stopped_by(MOTOR_STOP_USER)` startet nur, wenn der Stoppgrund noch „Benutzer“ ist.

Sie hat die höchste Priorität, damit ein Befehl sofort ausgeführt wird: Sobald `inputTask` einen Befehl in die Queue legt, wird `motorTask` bereit und unterbricht `inputTask` direkt.

### inputTask – Eingabe in festem Takt

```c
TickType_t last_wake = xTaskGetTickCount();
for (;;) {
  vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(5));
  poll_button(HAL_GetTick());
  poll_rotation();
}
```

- `vTaskDelayUntil()` statt `vTaskDelay()`: Die Task wacht in festem 5-ms-Raster auf, egal wie lange ein Durchlauf gedauert hat. So läuft die Entprellung (20 ms) mit gleichmäßigem Takt.
- Taster: kurzer Druck (< 0,7 s, beim Loslassen) → Befehl „Start/Stopp“; langer Druck → nächste Einstellung (nur lokal, kein Befehl).
- Drehung: Differenz des TIM4-Zählers → Befehl „neue Drehzahl / Richtung / Leistung“.
- Die Befehle gehen über `motor_task_send()` in die Queue. Die Task ändert den Motor nie selbst.

Ihre Priorität liegt über der Anzeige: Ein Neuzeichnen des Displays dauert etwa 30 ms, die Eingabe darf in dieser Zeit nicht aussetzen.

### uiTask – Anzeige mit niedrigster Priorität

```c
for (;;) {
  lv_timer_handler();
  vTaskDelay(pdMS_TO_TICKS(5));
}
```

- LVGL ist nicht threadsicher. Deshalb ruft nach dem Start des Schedulers nur diese Task LVGL auf.
- `lv_timer_handler()` führt den LVGL-Timer `refresh_status` aus `ui.c` alle 100 ms aus. Er liest den Motorzustand nur über die Getter (`motor_get_rpm()`, `motor_is_running()`, …).
- Das Display wird per SPI ohne DMA beschrieben, ein volles Bild hält die CPU etwa 30 ms beschäftigt. Weil die Task die niedrigste Priorität hat, unterbrechen Motor- und Eingabe-Task sie dabei jederzeit.

## Kommunikation: eine Queue

```
inputTask ──motor_task_send()──▶ [ Queue, 8 Befehle ] ──xQueueReceive()──▶ motorTask
```

- Ein Befehl ist `struct motor_command { type; value; }`, z. B. `{MOTOR_COMMAND_SET_SPEED, 320}`.
- Die Queue legt `motor_task_init()` an, bevor die Tasks erzeugt werden.
- `xQueueSend(..., 0)`: Der Sender wartet nicht. Ist die Queue voll, geht der Befehl verloren. Weil `motorTask` höher priorisiert ist und jeden Befehl sofort abholt, läuft die Queue im Normalbetrieb nicht voll.

Mehr gemeinsame Daten gibt es nicht. Mutexe und Semaphoren brauchen wir nicht: Die Einstellungen sind einzelne `volatile`-Variablen mit höchstens 32 Bit, das Lesen und Schreiben einer solchen Variable ist auf dem Cortex-M4 atomar, und es gibt nur einen Schreiber (`motorTask`).

## Interrupts und FreeRTOS

FreeRTOS sperrt in kritischen Abschnitten nur Interrupts mit Priorität 5 bis 15 (`configMAX_SYSCALL_INTERRUPT_PRIORITY`). Interrupts mit Priorität 0 bis 4 sperrt es nie.

| Interrupt | Priorität | Ruft FreeRTOS auf? |
|---|---|---|
| Schritt-ISR (TIM2) | 0 | nein |
| Treiberfehler (EXTI4) | 0 | nein |
| Notaus B1 (EXTI15_10) | 15 | nein |
| HAL-Tick (TIM6) | 15 | nein |
| SysTick, PendSV, SVC | gehören FreeRTOS | – |

- Schritt-ISR und Fehler-ISR laufen mit Priorität 0, FreeRTOS kann sie also nicht verzögern. Deshalb dürfen sie **keine** FreeRTOS-Funktionen aufrufen.
- Der Notaus ruft direkt `motor_stop()` auf, ohne Umweg über eine Task. Er muss auf keine Task warten und hält die 20-ms-Grenze sicher ein (gemessen: 2 µs).
- `motor_start()` und `motor_stop()` sperren kurz alle Interrupts (PRIMASK), damit sie aus jeder Task und jeder ISR sicher aufgerufen werden können.
- `change_direction()` in `motorTask` nutzt `motor_stop_if_running()` und `motor_start_if_stopped_by()`. Beide prüfen und handeln bei gesperrten Interrupts, damit kein Notaus zwischen „läuft der Motor?“ und „stoppen/starten“ fällt.

## Takt: SysTick und TIM6

- **SysTick** gehört FreeRTOS und tickt mit 1 kHz (`configTICK_RATE_HZ 1000`). Darauf beruhen `vTaskDelay()` und `vTaskDelayUntil()`, die Auflösung ist 1 ms.
- Der **HAL-Tick** (`HAL_GetTick()`, auch der Tick von LVGL) kommt deshalb von TIM6. So kommen sich HAL und FreeRTOS nicht in die Quere.

## Absicherung bei Fehlern

| Fehler | Erkennung | Reaktion |
|---|---|---|
| Stacküberlauf einer Task | `configCHECK_FOR_STACK_OVERFLOW 2` → `vApplicationStackOverflowHook()` | `motor_stop(MOTOR_STOP_CRASH)`, danach Endlosschleife |
| Kein Speicher mehr für Task/Queue | `configUSE_MALLOC_FAILED_HOOK 1` → `vApplicationMallocFailedHook()` | wie oben |
| HardFault, MemManage, BusFault, UsageFault | Fault-Handler in `stm32f4xx_it.c` | wie oben |

Die Hooks stehen in `Core/Src/freertos.c`.

## Wichtige Einstellungen (`Core/Inc/FreeRTOSConfig.h`)

| Einstellung | Wert | Bedeutung |
|---|---|---|
| `configUSE_PREEMPTION` | 1 | Höhere Priorität unterbricht sofort |
| `configTICK_RATE_HZ` | 1000 | 1-ms-Tick |
| `configTOTAL_HEAP_SIZE` | 15360 | 15 KB Heap für Tasks und Queue (`heap_4`) |
| `configCHECK_FOR_STACK_OVERFLOW` | 2 | Stacküberlauf wird erkannt |
| `configUSE_MALLOC_FAILED_HOOK` | 1 | Speichermangel wird erkannt |
| `configMAX_SYSCALL_INTERRUPT_PRIORITY` | 5 | ISRs mit Priorität 0–4 sperrt FreeRTOS nie |

Die Datei erzeugt CubeMX. Änderungen gehören in die `.ioc` oder in die `USER CODE`-Bereiche.

## Startablauf in `main()`

1. Takt, GPIO, TIM4, SPI3, USART2 einrichten (CubeMX).
2. `motor_init()`, `rotary_encoder_init()`, `display_init()`, `ui_init()` – noch ohne FreeRTOS.
3. `osKernelInitialize()`.
4. `motor_task_init()` legt die Queue an.
5. `osThreadNew()` für `uiTask`, `inputTask`, `motorTask`.
6. LD2 und B1 (Notaus-Interrupt) einrichten.
7. `osKernelStart()` – ab hier verteilt FreeRTOS die CPU, `main()` kehrt nie zurück.
