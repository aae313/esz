#include "motor.h"
#include "main.h"

#define MOTOR_TIMER_HZ 1000000U
#define MOTOR_ALIGNMENT_US 200000U
#define MOTOR_START_STEP_US 50000U
#define MOTOR_DEFAULT_STEP_US 5000U // 5 ms pro Schritt = 286 U/min
#define MOTOR_RAMP_STEP_US 500U
#define MOTOR_STEPS_PER_TURN 42U       // 6 Schritte x 7 Polpaare
#define MOTOR_PWM_PERIOD 4200U         // 20 kHz PWM
#define MOTOR_DEFAULT_DUTY_PERCENT 45U // Rotor folgt ab 35 %

#define MOTOR_HIGH_CHANNELS                                                    \
  (LL_TIM_CHANNEL_CH1 | LL_TIM_CHANNEL_CH2 | LL_TIM_CHANNEL_CH3)

// Pro Schritt: welche Phase PWM bekommt und welche an GND liegt
static const struct {
  uint32_t high;
  uint32_t low;
} steps[] = {
    {LL_TIM_CHANNEL_CH1, LL_TIM_CHANNEL_CH2N}, // UH, VL
    {LL_TIM_CHANNEL_CH1, LL_TIM_CHANNEL_CH3N}, // UH, WL
    {LL_TIM_CHANNEL_CH2, LL_TIM_CHANNEL_CH3N}, // VH, WL
    {LL_TIM_CHANNEL_CH2, LL_TIM_CHANNEL_CH1N}, // VH, UL
    {LL_TIM_CHANNEL_CH3, LL_TIM_CHANNEL_CH1N}, // WH, UL
    {LL_TIM_CHANNEL_CH3, LL_TIM_CHANNEL_CH2N}, // WH, VL
};

static volatile bool running;
static volatile enum motor_stop_reason stop_reason = MOTOR_STOP_USER;
static uint32_t step;
static volatile uint32_t step_period_us;
// nur motorTask schreibt
static volatile uint32_t target_step_period_us = MOTOR_DEFAULT_STEP_US;
static volatile bool forward = true; // nur im Stillstand ändern
static volatile uint32_t duty_percent = MOTOR_DEFAULT_DUTY_PERCENT;

static uint32_t rpm_from_step_period(uint32_t period_us) {
  uint32_t turn_us = MOTOR_STEPS_PER_TURN * period_us;
  return (60U * MOTOR_TIMER_HZ + turn_us / 2U) / turn_us;
}

// Nächsten Schritt vorbereiten, TIM1 schaltet ihn selbst um
static void load_step(void) {
  uint32_t high = steps[step].high;
  LL_TIM_OC_SetMode(TIM1, LL_TIM_CHANNEL_CH1,
                    high == LL_TIM_CHANNEL_CH1 ? LL_TIM_OCMODE_PWM1
                                               : LL_TIM_OCMODE_FORCED_INACTIVE);
  LL_TIM_OC_SetMode(TIM1, LL_TIM_CHANNEL_CH2,
                    high == LL_TIM_CHANNEL_CH2 ? LL_TIM_OCMODE_PWM1
                                               : LL_TIM_OCMODE_FORCED_INACTIVE);
  LL_TIM_OC_SetMode(TIM1, LL_TIM_CHANNEL_CH3,
                    high == LL_TIM_CHANNEL_CH3 ? LL_TIM_OCMODE_PWM1
                                               : LL_TIM_OCMODE_FORCED_INACTIVE);
  TIM1->CCER = MOTOR_HIGH_CHANNELS | steps[step].low;
}

void motor_stop(enum motor_stop_reason reason) {
  uint32_t mask = __get_PRIMASK();
  __disable_irq();
  LL_GPIO_ResetOutputPin(MOTOR_EN_GPIO_Port, MOTOR_EN_Pin);
  LL_TIM_DisableAllOutputs(TIM1);
  LL_TIM_DisableCounter(TIM2);
  running = false;
  stop_reason = reason;
  __set_PRIMASK(mask);
}

bool motor_stop_if_running(enum motor_stop_reason reason) {
  uint32_t mask = __get_PRIMASK();
  __disable_irq();
  bool was_running = running;
  if (was_running) {
    motor_stop(reason);
  }
  __set_PRIMASK(mask);
  return was_running;
}

void motor_init(void) {
  LL_GPIO_InitTypeDef gpio = {0};

  LL_APB2_GRP1_EnableClock(LL_APB2_GRP1_PERIPH_TIM1);
  LL_APB1_GRP1_EnableClock(LL_APB1_GRP1_PERIPH_TIM2);

  // TIM1 = PWM, TIM2 = Schrittzeit
  LL_TIM_SetAutoReload(TIM1, MOTOR_PWM_PERIOD - 1U);
  motor_set_duty_percent(MOTOR_DEFAULT_DUTY_PERCENT);
  LL_TIM_CC_EnablePreload(TIM1);
  LL_TIM_CC_SetUpdate(TIM1, LL_TIM_CCUPDATESOURCE_COMG_AND_TRGI);
  LL_TIM_SetTriggerInput(TIM1, LL_TIM_TS_ITR1);
  // aus = Low
  LL_TIM_SetOffStates(TIM1, LL_TIM_OSSI_ENABLE, LL_TIM_OSSR_ENABLE);
  load_step();
  LL_TIM_GenerateEvent_COM(TIM1);
  LL_TIM_EnableCounter(TIM1);

  // TIM2 zählt in µs
  LL_TIM_SetPrescaler(TIM2,
                      (2U * HAL_RCC_GetPCLK1Freq()) / MOTOR_TIMER_HZ - 1U);
  LL_TIM_GenerateEvent_UPDATE(TIM2);
  LL_TIM_ClearFlag_UPDATE(TIM2);
  LL_TIM_SetTriggerOutput(TIM2, LL_TIM_TRGO_UPDATE);
  LL_TIM_EnableIT_UPDATE(TIM2);
  NVIC_EnableIRQ(TIM2_IRQn);

  // Phasenpins an TIM1 übergeben
  gpio.Mode = LL_GPIO_MODE_ALTERNATE;
  gpio.Alternate = LL_GPIO_AF_1;
  gpio.Pin = MOTOR_UH_Pin | MOTOR_VH_Pin | MOTOR_WH_Pin;
  LL_GPIO_Init(GPIOA, &gpio);
  gpio.Pin = MOTOR_UL_Pin | MOTOR_VL_Pin | MOTOR_WL_Pin;
  LL_GPIO_Init(GPIOB, &gpio);

  // Treiberfehler an PB4 -> Interrupt
  LL_SYSCFG_SetEXTISource(LL_SYSCFG_EXTI_PORTB, LL_SYSCFG_EXTI_LINE4);
  LL_EXTI_EnableFallingTrig_0_31(LL_EXTI_LINE_4);
  LL_EXTI_ClearFlag_0_31(LL_EXTI_LINE_4);
  LL_EXTI_EnableIT_0_31(LL_EXTI_LINE_4);
  NVIC_EnableIRQ(EXTI4_IRQn);
}

void motor_start(void) {
  uint32_t mask = __get_PRIMASK();
  __disable_irq();
  running = true;
  step_period_us = MOTOR_START_STEP_US;
  // Rotor ausrichten: 200 ms Schritt 0
  step = 0;
  load_step();
  LL_TIM_GenerateEvent_COM(TIM1);
  step = forward ? 1U : 5U;
  load_step();
  LL_TIM_SetAutoReload(TIM2, MOTOR_ALIGNMENT_US - 1U);
  LL_TIM_SetCounter(TIM2, 0);
  // Treiber braucht bei jedem Start eine Flanke an EN
  LL_GPIO_SetOutputPin(MOTOR_EN_GPIO_Port, MOTOR_EN_Pin);
  LL_TIM_EnableAllOutputs(TIM1);
  LL_TIM_EnableCounter(TIM2);
  __set_PRIMASK(mask);
}

void motor_start_if_stopped_by(enum motor_stop_reason reason) {
  uint32_t mask = __get_PRIMASK();
  __disable_irq();
  if (!running && stop_reason == reason) {
    motor_start();
  }
  __set_PRIMASK(mask);
}

bool motor_is_running(void) { return running; }

enum motor_stop_reason motor_get_stop_reason(void) { return stop_reason; }

uint32_t motor_get_rpm(void) {
  return running ? rpm_from_step_period(step_period_us) : 0U;
}

void motor_set_speed_rpm(int32_t rpm) {
  if (rpm < MOTOR_MIN_RPM) {
    rpm = MOTOR_MIN_RPM;
  }
  if (rpm > MOTOR_MAX_RPM) {
    rpm = MOTOR_MAX_RPM;
  }
  target_step_period_us = 60U * MOTOR_TIMER_HZ / (MOTOR_STEPS_PER_TURN * rpm);
}

uint32_t motor_get_speed_rpm(void) {
  return rpm_from_step_period(target_step_period_us);
}

void motor_set_forward(bool new_forward) { forward = new_forward; }

bool motor_is_forward(void) { return forward; }

// Tastgrad = Leistung
void motor_set_duty_percent(int32_t percent) {
  if (percent < MOTOR_MIN_DUTY_PERCENT) {
    percent = MOTOR_MIN_DUTY_PERCENT;
  }
  if (percent > MOTOR_MAX_DUTY_PERCENT) {
    percent = MOTOR_MAX_DUTY_PERCENT;
  }
  duty_percent = percent;
  uint32_t compare = percent * MOTOR_PWM_PERIOD / 100U;
  LL_TIM_OC_SetCompareCH1(TIM1, compare);
  LL_TIM_OC_SetCompareCH2(TIM1, compare);
  LL_TIM_OC_SetCompareCH3(TIM1, compare);
}

uint32_t motor_get_duty_percent(void) { return duty_percent; }

void EXTI4_IRQHandler(void) {
  if (LL_EXTI_IsActiveFlag_0_31(LL_EXTI_LINE_4)) {
    LL_EXTI_ClearFlag_0_31(LL_EXTI_LINE_4);
    // Abschalten von EN erzeugt auch eine Flanke
    if (running &&
        !LL_GPIO_IsInputPinSet(MOTOR_FAULT_GPIO_Port, MOTOR_FAULT_Pin)) {
      motor_stop(MOTOR_STOP_DRIVER_FAULT);
    }
  }
}

// Schritt ISR: Dauer setzen, nächsten Schritt laden (LD2 = Messpin)
void TIM2_IRQHandler(void) {
  LL_GPIO_SetOutputPin(GPIOA, LL_GPIO_PIN_5);
  LL_TIM_ClearFlag_UPDATE(TIM2);
  if (running) {
    LL_TIM_SetAutoReload(TIM2, step_period_us - 1U);
    uint32_t target_us = target_step_period_us;
    if (step_period_us > target_us + MOTOR_RAMP_STEP_US) {
      step_period_us -= MOTOR_RAMP_STEP_US;
    } else if (step_period_us + MOTOR_RAMP_STEP_US < target_us) {
      step_period_us += MOTOR_RAMP_STEP_US;
    } else {
      step_period_us = target_us;
    }
    if (forward) {
      step = (step == 5U) ? 0U : step + 1U;
    } else {
      step = (step == 0U) ? 5U : step - 1U;
    }
    load_step();
  }
  LL_GPIO_ResetOutputPin(GPIOA, LL_GPIO_PIN_5);
}
