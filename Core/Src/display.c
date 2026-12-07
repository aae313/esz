#include "display.h"
#include "main.h"
#include "src/drivers/display/st7735/lv_st7735.h"

#define LCD_WIDTH  128
#define LCD_HEIGHT 160

static void spi_write(const uint8_t *data, size_t len) {
  while (len--) {
    while (!LL_SPI_IsActiveFlag_TXE(SPI3)) {}
    LL_SPI_TransmitData8(SPI3, *data++);
  }
  while (!LL_SPI_IsActiveFlag_TXE(SPI3)) {}
  while (LL_SPI_IsActiveFlag_BSY(SPI3)) {}
}

static void lcd_send_cmd(lv_display_t *disp, const uint8_t *cmd, size_t cmd_size, const uint8_t *param, size_t param_size) {
  (void)disp;
  LL_GPIO_ResetOutputPin(LCD_CS_GPIO_Port, LCD_CS_Pin);
  LL_GPIO_ResetOutputPin(LCD_DC_GPIO_Port, LCD_DC_Pin);
  spi_write(cmd, cmd_size);
  LL_GPIO_SetOutputPin(LCD_DC_GPIO_Port, LCD_DC_Pin);
  spi_write(param, param_size);
  LL_GPIO_SetOutputPin(LCD_CS_GPIO_Port, LCD_CS_Pin);
}

static void lcd_send_color(lv_display_t *disp, const uint8_t *cmd, size_t cmd_size, uint8_t *param, size_t param_size) {
  lv_draw_sw_rgb565_swap(param, param_size / 2); // Display will High-Byte zuerst
  lcd_send_cmd(disp, cmd, cmd_size, param, param_size);
  lv_display_flush_ready(disp);
}

void display_init(void) {
  static uint8_t buf[LCD_WIDTH * LCD_HEIGHT / 4 * 2];

  lv_init();
  lv_tick_set_cb(HAL_GetTick);

  LL_GPIO_ResetOutputPin(LCD_RST_GPIO_Port, LCD_RST_Pin);
  HAL_Delay(10);
  LL_GPIO_SetOutputPin(LCD_RST_GPIO_Port, LCD_RST_Pin);
  HAL_Delay(120);

  lv_display_t *disp = lv_st7735_create(LCD_WIDTH, LCD_HEIGHT, LV_LCD_FLAG_NONE, lcd_send_cmd, lcd_send_color);
  lv_display_set_rotation(disp, LV_DISPLAY_ROTATION_90);
  lv_st7735_set_gap(disp, 1, 2); // sichtbarer Bereich ist versetzt
  lv_display_set_buffers(disp, buf, NULL, sizeof(buf), LV_DISPLAY_RENDER_MODE_PARTIAL);
  LL_GPIO_SetOutputPin(LCD_BLK_GPIO_Port, LCD_BLK_Pin);
}
