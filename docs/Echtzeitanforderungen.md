| Funktion                            | Zeitvorgabe                                                                  | Begründung                                                                                        | Art       |
| ----------------------------------- | ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | --------- |
| **Motoransteuerung in 6 Schritten** | Abhängig von Schrittzeit `T_step`. `T_step = 10 / (p · n)`                   | Ein zu später bzw. zu früher Wechsel verändert das Drehfeld und können den Motorlauf stören.      | **Hart**  |
| **Notaus**                          | Motoransteuerung innerhalb von 20 ms nach Betätigung abschalten .s           | Der Motor soll nach einem Notaus möglichst schnell nicht mehr bestromt werden.                    | **Hart**  |
| **Temperaturüberwachung**           | Der Treiber STSPIN230 überwacht seine Temperatur selbst in Hardware: Ab 160 °C Sperrschichttemperatur schaltet er ab und zieht EN/FAULT auf Low (Datenblatt STSPIN230, Kap. 6.4). Die EXTI4-ISR hält den Motor danach aus (µs). | Überhitzung muss schnell erkannt werden, um Schäden zu vermeiden. Das Board hat keinen anderen Temperatursensor; gemessen wird der Treiber, nicht der Motor. | **Hart**  |
| **Drehencoder**                     | Eingaben innerhalb von 50 ms übernehmen. `inputTask` fragt alle 5 ms ab, Entprellung 20 ms. | Die Bedienung soll schnell verarbeitet werden.                                                    | **Weich** |
| **Display**                         | Etwa alle **100 ms** aktualisieren.                                          | Zehn Bilder pro Sekunde sollten hier ausreichen, um die Werte regelmäßig genug zu aktuallisieren. | **Weich** |
|                                     |                                                                              |                                                                                                   |           |
### Schrittzeit berechnen

Die Schrittzeit bei der 6 schritt Kommutierung berechnet sich mit:

`T_step = 60 / (6 · p · n) = 10 / (p · n)` Sekunden

wobei:
- `p`: Polpaarzahl
- `n`: Drehzahl in U/min

Beispiel:
- Polpaarzahl: `p = 7`
- Drehzahl: `n = 3000 U/min`
- Schrittzeit: `T_step = 10 / (7 · 3000) s = ~476 µs`

**Quelle für die Formel:** [STMicroelectronics – UM2124, Seite 13](https://www.st.com/resource/en/user_manual/dm00334922-getting-started-with-the-six-step-firmware-library-for-stm32-nucleo-boards-based-on-stm32f-microcontrollers-stmicroelectronics.pdf)