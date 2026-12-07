#ifndef ROTARY_ENCODER_H
#define ROTARY_ENCODER_H

// Was das Drehen gerade ändert
enum rotary_encoder_setting {
  SETTING_SPEED,
  SETTING_DIRECTION,
  SETTING_POWER,
};

void rotary_encoder_init(void);
enum rotary_encoder_setting rotary_encoder_get_selected_setting(void);

#endif
