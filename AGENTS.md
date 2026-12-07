# Project guidance

## Scope and current milestone

- `EZS-00-Projekt.pdf` is the authoritative project scope. Use `README.md` as the implementation overview and `docs/` for concepts, timing requirements, and measurements.
- The team is at the **end of sprint 2**. Treat the existing sprint-2 implementation as the baseline; do not implement sprint-3 work unless requested.
- This is the Echtzeitsysteme semester project, group F: sensorless BLDC motor control on a NUCLEO-F446RE with an X-NUCLEO-IHM11M1 (STSPIN230), an ST7735 display, and a rotary push encoder.
- Sprint 2 covers timed, open-loop six-step commutation, measurement of all six drive signals, an updated UI, and justification of the division between hardware, ISRs, and regular code.
- Sprint 3 requires meaningful FreeRTOS use, a justified division of concurrent work, smooth restart after stop or direction reversal, and UI updates. Rotor-position-dependent commutation using back EMF is optional.
- Overall requirements also include motor temperature monitoring with shutdown, configurable motor parameters, and graph display. Do not confuse planned features with implemented behavior.

## Existing implementation

- `Core/Src/motor.c`: six-step sequence, alignment/startup ramp to the set speed, PWM, commutation ISR, settings (speed 100–600 rpm, direction, duty 20–80 %), stop reason, and driver-fault shutdown. TIM2 triggers commutation in hardware. After reset: 5 ms step period (about 286 rpm for seven pole pairs), forward, 45 % duty.
- `Core/Src/motor_task.c`: `motorTask` with the command queue; the only task that changes the motor (start/stop, settings, direction reversal with coast-down wait).
- `Core/Src/rotary_encoder.c`: `inputTask` every 5 ms: debounced button (short press start/stop, long press selects the setting) and TIM4 encoder rotation.
- `Core/Src/ui.c`: LVGL status, rotating-field speed, and five-second speed graph. Displayed rpm is calculated from commutation timing; it is not measured rotor speed.
- `Core/Src/display.c`: SPI display driver. `Core/Inc/lv_conf.h` configures LVGL.
- `Core/Src/main.c`, `Core/Src/stm32f4xx_it.c`, and `Core/Inc/main.h`: initialization, pin assignments, and interrupt integration; inspect these alongside the relevant module before hardware changes.
- B1 emergency stop, driver fault, and HardFault shut down the motor. Preserve shutdown behavior and interrupt/concurrency invariants.

## Editing boundaries

- Keep application changes focused on `Core/`, project build configuration, tests, and documentation as needed.
- `Drivers/` contains vendor HAL/LL and CMSIS code. `Middlewares/Third_Party/lvgl` is the LVGL v9.2.2 submodule. Avoid editing vendor or submodule code.
- Preserve CubeMX `USER CODE` regions. The `.ioc` display pin assignments currently differ from the manually adjusted firmware; consult the wiring table and open issues in `README.md` before regenerating code. Do not regenerate blindly.
- Keep timing-sensitive ISR work bounded; inspect hardware timer and interrupt interactions before changing commutation or shutdown behavior.
- Existing project documentation is mainly German; follow the surrounding language when updating it.

## Build and verification

- On NixOS, enter the development environment with `nix develop`. `flake.nix` provides the ARM compiler, CMake, Ninja, OpenOCD, and related tools; `just` and Python must also be available for their respective commands.
- Prefer `just build`, which configures and builds the Debug preset. Equivalent commands are `cmake --preset Debug` and `cmake --build --preset Debug`. Output: `build/Debug/EZS-2026-F.elf`.
- `just flash` builds and flashes through OpenOCD. Flashing changes the attached board; perform it only as part of requested hardware work.
- `python3 tests/hil_test.py` runs hardware tests through OpenOCD. It requires the flashed board, connected motor, and 5 V motor supply, and physically spins the motor.
- `python3 tests/logic_analyzer.py` also spins the motor and writes measurement plots under `docs/messungen/`. Run hardware scripts only when hardware testing is authorized and the setup is ready. Neither script is a host-only unit test.
- For firmware changes, run the build when the toolchain is available. Report hardware behavior as unverified unless actually tested. Documentation-only changes need a focused content/link check, not a firmware build.
- Recorded timing results use the board's own clock; an independent external measurement remains outstanding. A simulated driver fault does not establish verification of a real driver fault.

## Project deliverables

- Keep the solution concept, real-time requirements with justified deadlines, module diagram, and README consistent with changes. Relevant files include `docs/Motoransteuerung.md`, `docs/Echtzeitanforderungen.md`, and `docs/paketdiagramm.puml`.
- Follow `docs/Definition-of-Done.md`: testable acceptance criteria, verification, repository delivery, issue-board updates, and team review where applicable. Do not claim external workflow steps were completed without evidence.
- The scope calls for sprint reviews with runnable prototypes, effort tracking, retrospective results, and increment tags `review1`, `review2`, `review3`, and `final`. Create tags or update remote project management only when requested.
