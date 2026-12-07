# Nebenläufige Aufgaben der Motorsteuerung

## Hardware

- TIM1 erzeugt die PWM mit 20 kHz. Sobald die Zeit, in der ein Schaltmuster der Motorphasen aktiv bleibt abgelaufen ist, löst TIM2 den wechsel zum nächsten Schaltmuster aus. z.b. U=PWM, V=0, W=frei, nach 5 ms → U=PWM, V=frei, W=0
- TIM4 zählt die Impulse des Dreh Drückstellers.
- FreeRTOS nutzt SysTick für die Wartezeiten der Tasks.
- SPI3 überträgt die Bilddaten an das Display.
- GPIO Pins lesen den Taster des Dreh Drückstellers und steuern die Freigabe des Motortreibers.

## Interrupts

- Nach jedem Phasenwechsel passt die TIM2 ISR die Schrittzeit an die gewünschte Drehzahl an und lädt das nächste Schaltmuster.
- Bei Notaus mit der Taste B1 schaltet die Tasten ISR die Motoransteuerung direkt ab, dadurch muss sie für die Abschaltung innerhalb von 20 ms auf keine Task warten.

## FreeRTOS Tasks

| Task und Priorität           | Aufgabe und Grund                                                                                                                                                                                                             |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `motorTask` – hoche prio     | Führt Start, Stop und Änderungen an Drehzahl undRichtung aus. So steuert nur eine Task den Motor. Beim Richtungswechsel wartet sie eine Sekunde vor dem Wiederanlauf. Eingabe und Anzeige laufen dabei weiter.                |
| `inputTask` – mittelere prio | Liest alle 5 ms den Dreh Drücksteller und Filtert kurze Signalschwankungen am Taster. sendet die befehle über eine Queue an die Motor-Task. Die prio der task hält die Abfrage auch bei langsamer Anzeige relativ regelmäßig. |
| `uiTask` – niedrige prio     | Zeigt den Motorzustand, die Einstellungen und den Verlauf der berechneten drehzahl ca. alle 100 ms an. Weil eine kurze Verzögerung  hier unkritisch ist, haben Motorsteuerung und Eingabe Vorrang.                            |
