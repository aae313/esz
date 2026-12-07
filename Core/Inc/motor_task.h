#ifndef MOTOR_TASK_H
#define MOTOR_TASK_H

#include <stdint.h>

enum motor_command_type {
  MOTOR_COMMAND_START_STOP,
  MOTOR_COMMAND_SET_SPEED,     // Wert: U/min
  MOTOR_COMMAND_SET_DIRECTION, // Wert: 1 vorwärts, 0 rückwärts
  MOTOR_COMMAND_SET_POWER,     // Wert: Tastgrad in %
};

void motor_task_init(void);
void motor_task_send(enum motor_command_type type, int32_t value);

#endif
