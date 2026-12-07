/* LVGL configuration. Everything not set here uses the default from lv_conf_internal.h */
#ifndef LV_CONF_H
#define LV_CONF_H

#define LV_COLOR_DEPTH 16
#define LV_MEM_SIZE (24 * 1024U)

/* Display refresh and input read period in ms (see docs/Echtzeitanforderungen.md) */
#define LV_DEF_REFR_PERIOD 33

#define LV_USE_ST7735 1

#define LV_FONT_MONTSERRAT_12 1
#define LV_FONT_DEFAULT &lv_font_montserrat_12

/* Flat look: dark mode, no grow effect on focus, no transition animations */
#define LV_THEME_DEFAULT_DARK 1
#define LV_THEME_DEFAULT_GROW 0
#define LV_THEME_DEFAULT_TRANSITION_TIME 0

#endif /* LV_CONF_H */
