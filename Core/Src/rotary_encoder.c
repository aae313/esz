#include "rotary_encoder.h"
#include "FreeRTOS.h"
#include "main.h"
#include "motor.h"
#include "motor_task.h"
#include "task.h"

#define INPUT_PERIOD_MS 5U
#define BUTTON_DEBOUNCE_MS 20U
#define LONG_PRESS_MS 700U
#define ENCODER_COUNTS_PER_DETENT 4 // am Board prüfen
#define SPEED_STEP_RPM 20
#define POWER_STEP_PERCENT 5

static bool button_pressed;
static bool button_sample;
static uint32_t button_changed_ms;
static uint32_t button_pressed_ms;
static uint16_t encoder_last_count;
static volatile enum rotary_encoder_setting selected_setting = SETTING_SPEED;

void rotary_encoder_init(void) {
  button_pressed = !LL_GPIO_IsInputPinSet(ENCODER_SW_GPIO_Port, ENCODER_SW_Pin);
  button_sample = button_pressed;
  button_changed_ms = HAL_GetTick();
  encoder_last_count = (uint16_t)LL_TIM_GetCounter(TIM4);
}

enum rotary_encoder_setting rotary_encoder_get_selected_setting(void) {
  return selected_setting;
}

// Beim Loslassen: kurz = Start/Stopp, lang = nächste Einstellung
static void poll_button(uint32_t now) {
  bool pressed = !LL_GPIO_IsInputPinSet(ENCODER_SW_GPIO_Port, ENCODER_SW_Pin);
  if (pressed != button_sample) {
    button_sample = pressed;
    button_changed_ms = now;
  }
  if (pressed != button_pressed && now - button_changed_ms >= BUTTON_DEBOUNCE_MS) {
    button_pressed = pressed;
    if (pressed) {
      button_pressed_ms = now;
    } else if (now - button_pressed_ms < LONG_PRESS_MS) {
      motor_task_send(MOTOR_COMMAND_START_STOP, 0);
    } else if (selected_setting == SETTING_POWER) {
      selected_setting = SETTING_SPEED;
    } else {
      selected_setting++;
    }
  }
}

// Pro Raste ein Schritt
static void poll_rotation(void) {
  uint16_t count = (uint16_t)LL_TIM_GetCounter(TIM4);
  int32_t steps = (int16_t)(count - encoder_last_count) / ENCODER_COUNTS_PER_DETENT;
  if (steps == 0) {
    return;
  }
  encoder_last_count += (uint16_t)(steps * ENCODER_COUNTS_PER_DETENT);

  switch (selected_setting) {
  case SETTING_SPEED:
    motor_task_send(MOTOR_COMMAND_SET_SPEED, (int32_t)motor_get_speed_rpm() + steps * SPEED_STEP_RPM);
    break;
  case SETTING_DIRECTION:
    motor_task_send(MOTOR_COMMAND_SET_DIRECTION, motor_is_forward() ? 0 : 1);
    break;
  case SETTING_POWER:
    motor_task_send(MOTOR_COMMAND_SET_POWER, (int32_t)motor_get_duty_percent() + steps * POWER_STEP_PERCENT);
    break;
  }
}

// Alle 5 ms, höhere Priorität als die Anzeige
void StartInputTask(void *argument) {
  (void)argument;
  TickType_t last_wake = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(INPUT_PERIOD_MS));
    poll_button(HAL_GetTick());
    poll_rotation();
  }
}
