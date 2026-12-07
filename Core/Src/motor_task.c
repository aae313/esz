#include "motor_task.h"
#include "FreeRTOS.h"
#include "main.h"
#include "motor.h"
#include "queue.h"
#include "task.h"

#define MOTOR_COMMAND_QUEUE_LENGTH 8U

struct motor_command {
  enum motor_command_type type;
  int32_t value;
};

static QueueHandle_t motor_command_queue;

void motor_task_init(void) {
  motor_command_queue =
      xQueueCreate(MOTOR_COMMAND_QUEUE_LENGTH, sizeof(struct motor_command));
}

void motor_task_send(enum motor_command_type type, int32_t value) {
  struct motor_command command = {type, value};
  xQueueSend(motor_command_queue, &command, 0);
}

static void change_direction(bool forward) {
  if (forward == motor_is_forward()) {
    return;
  }
  bool was_running = motor_stop_if_running(MOTOR_STOP_USER);
  if (was_running) {
    vTaskDelay(pdMS_TO_TICKS(1000)); // Rotor ausrollen lassen vor der Umkehr
  }
  motor_set_forward(forward);
  if (was_running) {
    motor_start_if_stopped_by(MOTOR_STOP_USER);
  }
}

void StartMotorTask(void *argument) {
  (void)argument;
  struct motor_command command;
  for (;;) {
    xQueueReceive(motor_command_queue, &command, portMAX_DELAY);
    switch (command.type) {
    case MOTOR_COMMAND_START_STOP:
      if (motor_is_running()) {
        motor_stop(MOTOR_STOP_USER);
      } else {
        motor_start();
      }
      break;
    case MOTOR_COMMAND_SET_SPEED:
      motor_set_speed_rpm(command.value);
      break;
    case MOTOR_COMMAND_SET_DIRECTION:
      change_direction(command.value != 0);
      break;
    case MOTOR_COMMAND_SET_POWER:
      motor_set_duty_percent(command.value);
      break;
    }
  }
}
