# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Project scope, milestone, editing boundaries, and verification rules live in AGENTS.md and apply here:

@AGENTS.md

## Commands

Run inside `nix develop`.

| Task | Command |
|---|---|
| Build (Debug) | `just build` → `build/Debug/EZS-2026-F.elf` |
| Release build | `cmake --preset Release && cmake --build --preset Release` |
| Flash (changes the board) | `just flash` |
| Serial monitor | `just monitor` (picocom, 115200, `/dev/ttyACM0`) |
| All HIL tests (spins the motor) | `python3 tests/hil_test.py` |
| Single HIL test | `python3 tests/hil_test.py MotorTest.test_button_stops_the_running_motor` |
| Measurements → `docs/messungen/` | `python3 tests/logic_analyzer.py` |

The HIL scripts start `openocd` from `PATH`; override with `OPENOCD="<binary> -s <scripts>"`. There are no host-side unit tests and no linter configured. The build is the only offline check.

New `Core/Src/*.c` files must be added to `target_sources` in the top-level `CMakeLists.txt`. CubeMX-generated sources are listed in `cmake/stm32cubemx/CMakeLists.txt`.

## Architecture

### Execution contexts

FreeRTOS (CubeMX, CMSIS-RTOS2 wrapper) owns SysTick; the HAL tick (`HAL_GetTick`, also LVGL's tick) comes from TIM6. Tasks are defined in the `.ioc`; `inputTask` and `motorTask` are "As external", so their functions live in the modules.
- **`uiTask`** (`main.c`, osPriorityNormal): `lv_timer_handler()` every 5 ms. The only caller of LVGL after the scheduler starts. LVGL flushes over polled SPI3 (10.5 MHz) without DMA, so a full-screen redraw (128×160×2 bytes) keeps the CPU busy for roughly 30 ms. Every other task preempts it.
- **`inputTask`** (`rotary_encoder.c`, osPriorityAboveNormal): every 5 ms (`vTaskDelayUntil`) debounces the button (short press on release = start/stop, long press = next setting) and reads the TIM4 encoder count. Sends commands to `motorTask`.
- **`motorTask`** (`motor_task.c`, osPriorityHigh): blocks on the command queue and is the only caller of the motor setters and `motor_start()`. A direction change while running stops, waits 1000 ms (hardcoded in `change_direction`), and restarts unless an emergency stop or fault happened meanwhile.
- **TIM2 update ISR** (`motor.c`, priority 0): runs after the hardware has already switched TIM1 to the preloaded step. It sets the duration of the step that just started, moves the step time one ramp step towards the set speed, and preloads the next step in the set direction. It sets LD2/PA5 high for its duration, and the measurements rely on that.
- **EXTI4** (PB4 driver EN/FAULT, falling edge, priority 0) and **EXTI15_10** (B1, line 13, priority 15 from the BSP) call `motor_stop()` with a stop reason. The HardFault and other fault handlers, `Error_Handler`, and the FreeRTOS stack-overflow/malloc hooks call `motor_stop(MOTOR_STOP_CRASH)`. ISRs at priority 0 must never call FreeRTOS functions.
- Settings (`target_step_period_us`, `forward`, `duty_percent`) are single word-sized or smaller volatiles, so each read and write is atomic. After the scheduler starts, `motorTask` is their only writer. `forward` changes only while the motor is stopped. `motor_set_duty_percent()` also writes the TIM1 compare registers directly. `ui.c` reads the motor state only through the `motor_get_*`/`motor_is_*` getters.

### Commutation is hardware-driven

TIM1 generates 20 kHz PWM with complementary outputs. TIM2 at 1 MHz counts the step period, and its TRGO (update) goes to TIM1 through ITR1 as the COM event (`CCUPDATESOURCE_COMG_AND_TRGI`). As a result, the step change happens in hardware with no ISR latency. The ISR only refills the TIM1 preload registers (`load_step()`: OC mode plus `CCER`). Changing the step order, speed, or direction therefore means changing what is preloaded and the TIM2 ARR, not when the switch occurs.

`motor_start()` and `motor_stop()` are wrapped in PRIMASK save/disable/restore and are safe to call from any context. A stop drops MOTOR_EN (PB5), disables TIM1 MOE, and stops TIM2. The driver needs a fresh rising edge on EN for every start. Disabling EN also produces a falling edge on PB4, so the fault ISR checks `running` and the pin level before it treats an edge as a fault.

### HIL test approach

`tests/hil_test.py` talks to OpenOCD's Tcl port (6666) while the CPU runs. Through the debugger it configures peripherals the firmware leaves unused (TIM3, TIM8, ADC2, DMA2, and a RAM buffer at `0x20010000`) to sample the six gate pins and the BEMF dividers. It drives the inputs by writing GPIO/EXTI registers and the TIM4 encoder counter. It never reads firmware variables, so the firmware contains no test hooks. If firmware changes start using TIM3, TIM8, ADC2, DMA2, or that RAM region, the tests break. The firmware constants at the top of `hil_test.py` (step time, ramp, duty, step table, speed step, counts per detent, coast time) must match `motor.c`, `rotary_encoder.c` and `motor_task.c`. `logic_analyzer.py` imports these constants from `hil_test.py`.
