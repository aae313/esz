#ifndef MOTOR_H
#define MOTOR_H

#include <stdbool.h>
#include <stdint.h>

// Grenzen der Einstellungen (int, damit negative Werte aufs Minimum gehen)
#define MOTOR_MIN_RPM 100
#define MOTOR_MAX_RPM 600
#define MOTOR_MIN_DUTY_PERCENT 20
#define MOTOR_MAX_DUTY_PERCENT 80

enum motor_stop_reason {
  MOTOR_STOP_USER,
  MOTOR_STOP_EMERGENCY,
  MOTOR_STOP_DRIVER_FAULT,
  MOTOR_STOP_CRASH,
};

void motor_init(void);
void motor_start(void);
void motor_stop(enum motor_stop_reason reason);
// Atomar gegen Notaus/Fault-ISR: true, wenn der Motor lief und jetzt steht
bool motor_stop_if_running(enum motor_stop_reason reason);
// Atomar: startet nur, wenn seit dem Stopp kein anderer Stoppgrund kam
void motor_start_if_stopped_by(enum motor_stop_reason reason);
bool motor_is_running(void);
enum motor_stop_reason motor_get_stop_reason(void);
uint32_t motor_get_rpm(void); // Drehfeld, nicht gemessen

void motor_set_speed_rpm(int32_t rpm);
uint32_t motor_get_speed_rpm(void); // Solldrehzahl
void motor_set_forward(bool forward); // nur im Stillstand
bool motor_is_forward(void);
void motor_set_duty_percent(int32_t percent);
uint32_t motor_get_duty_percent(void);

#endif
