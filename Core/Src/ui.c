#include "ui.h"
#include "lvgl.h"
#include "motor.h"
#include "rotary_encoder.h"

static lv_obj_t *status_label;
static lv_obj_t *chart;
static lv_chart_series_t *series;

static const char *status_text(void) {
  if (motor_is_running()) {
    return "Running";
  }
  switch (motor_get_stop_reason()) {
  case MOTOR_STOP_EMERGENCY:
    return "EMERGENCY STOP";
  case MOTOR_STOP_DRIVER_FAULT:
    return "DRIVER FAULT"; // Überstrom oder Übertemperatur
  default: // Absturz: Anzeige läuft dann nicht mehr
    return "Stopped";
  }
}

static const char *marker(enum rotary_encoder_setting setting) {
  return rotary_encoder_get_selected_setting() == setting ? ">" : "  ";
}

static void refresh_status(lv_timer_t *timer) {
  (void)timer;
  uint32_t rpm = motor_get_rpm();
  lv_label_set_text_fmt(status_label, "%s\nField %lu rpm\n%s Speed %lu rpm\n%s Direction %s\n%s Power %lu %%",
                        status_text(), (unsigned long)rpm,
                        marker(SETTING_SPEED), (unsigned long)motor_get_speed_rpm(),
                        marker(SETTING_DIRECTION), motor_is_forward() ? "forward" : "reverse",
                        marker(SETTING_POWER), (unsigned long)motor_get_duty_percent());
  lv_chart_set_next_value(chart, series, (int32_t)rpm);
}

void ui_init(void) {
  status_label = lv_label_create(lv_screen_active());
  lv_obj_align(status_label, LV_ALIGN_TOP_LEFT, 6, 2);

  // Drehzahl der letzten 5 s
  chart = lv_chart_create(lv_screen_active());
  lv_obj_set_size(chart, 148, 44);
  lv_obj_align(chart, LV_ALIGN_BOTTOM_MID, 0, -2);
  lv_obj_set_style_size(chart, 0, 0, LV_PART_INDICATOR); // nur Linie
  lv_chart_set_range(chart, LV_CHART_AXIS_PRIMARY_Y, 0, MOTOR_MAX_RPM);
  lv_chart_set_point_count(chart, 50);
  series = lv_chart_add_series(chart, lv_palette_main(LV_PALETTE_ORANGE), LV_CHART_AXIS_PRIMARY_Y);

  refresh_status(NULL);
  lv_timer_create(refresh_status, 100, NULL);
}
