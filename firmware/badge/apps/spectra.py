"""Multi-mode spectrum analyzer by jkunkee"""
"""Inspired by Spectrum Analyzer by blinkingthing"""

"""AI tool usage: spicy autocomplete, Q&A about superclass and other infra"""

# Does the app always have the LVGL objects allocated, or do we give them up?
# Let's implement one and see how much it eats.

import lvgl
from apps.base_app import BaseApp
from ui import styles
import math

_fn_label_style = lvgl.style_t()
_fn_label_style.init()
_fn_label_style.set_text_font(lvgl.font_montserrat_12)
_fn_label_style.set_bg_color(styles.hackaday_grey)
_fn_label_style.set_text_color(styles.hackaday_yellow)
_fn_label_style.set_radius(0)
_fn_label_style.set_border_width(0)
_fn_label_style.set_pad_all(0)

_display_style = lvgl.style_t()
_display_style.init()
_display_style.set_bg_color(lvgl.color_hex(0x000000))
_display_style.set_radius(0)
_display_style.set_border_width(0)
_display_style.set_pad_all(0)

def _fn_label(root: lvgl.obj_class, f_key: int, text: str):
    # Close to but not quite what Display.py does
    label = lvgl.label(root)
    label.set_text(text)
    label.add_style(_fn_label_style, 0) # 0 means this style applies to all states

    alignment = [
        lvgl.ALIGN.BOTTOM_LEFT,
        lvgl.ALIGN.BOTTOM_LEFT,
        lvgl.ALIGN.BOTTOM_LEFT,
        lvgl.ALIGN.BOTTOM_LEFT,
        lvgl.ALIGN.BOTTOM_RIGHT][f_key-1]
    # N.B. get_width relies on this and all parent layouts having run, so it isn't useful here.
    width = lvgl.text_get_width(text, len(text), lvgl.font_montserrat_12, 1)
    # The variations between these pixel values and the ones in display.py are probably within
    # the screen placement tolerance on the badge.
    x = [
        max(12 - width / 2, 0),
        114 - width / 2,
        215 - width / 2,
        315 - width / 2,
        min(-14 + width / 2, 0)
    ][f_key-1]
    print(f"f_key: {f_key}, x: {int(x)}, width: {width}")
    label.align(alignment, int(x), 0)

class SpectraMode:
    """Base class for mode implementations."""

    name: str
    page: lvgl.obj_class

    def __init__(self, badge):
        # Need to be able to interrogate band plan settings
        self.badge = badge
        self.instantiate_page()

    def instantiate_page(self):
        self.page = lvgl.obj()
        #self.page.remove_style_all() # so, that's load-bearing! neat!
        self.page.set_style_bg_color(lvgl.color_hex(0x000000), 0)

        # This UI needs much higher information density than the Page infra
        # allows for, so much of this design is copy-pasted from spectrum.py
        # that already solved that problem. (So, not spicy autocomplete.)

        # Create title label
        self.title_label = lvgl.label(self.page)
        self.title_label.set_text(self.get_title())
        self.title_label.set_style_text_color(styles.hackaday_yellow, 0)
        self.title_label.set_style_text_font(lvgl.font_montserrat_12, 0)
        self.title_label.set_pos(10, 2)
        self.title_label.align(lvgl.ALIGN.TOP_LEFT, 5, 0)

        # Create status label
        self.status_label = lvgl.label(self.page)
        self.status_label.set_text("Ready.")
        self.status_label.set_style_text_color(lvgl.color_hex(0x00FF00), 0)
        self.status_label.set_style_text_font(lvgl.font_montserrat_12, 0)
        self.status_label.align(lvgl.ALIGN.TOP_RIGHT, -5, 0)

        # Create info label (shows peak and current info)
        self.info_label = lvgl.label(self.page)
        self.info_label.set_text("Peak: --- dBm")
        self.info_label.set_style_text_color(lvgl.color_hex(0xFFFFFF), 0)
        self.info_label.set_style_text_font(lvgl.font_montserrat_12, 0)
        self.info_label.align(lvgl.ALIGN.TOP_MID, 0, 0)

        # Function key labels
        _fn_label(self.page, 1, "Hold")
        _fn_label(self.page, 2, "Recal")
        _fn_label(self.page, 3, "Mode")
        _fn_label(self.page, 4, "Settings")
        _fn_label(self.page, 5, "Exit")

        # Set up area for displaying data
        self.display_area = lvgl.obj(self.page)
        self.display_area.set_size(428, 114)
        self.display_area.set_pos(0, 16)
        self.display_area.add_style(_display_style, 0)

        # Instantaneous chart
        self.chart_data: int[10] = [-102] * 10

        self.chart = lvgl.chart(self.display_area)
        self.chart.add_style(_display_style, 0)
        self.chart.set_size(lvgl.pct(92), lvgl.pct(85))
        self.chart.align(lvgl.ALIGN.TOP_RIGHT, 0, 0)
        self.chart.set_type(lvgl.chart.TYPE.BAR)
        self.chart.set_point_count(len(self.chart_data))
        self.chart_series = self.chart.add_series(lvgl.color_hex(0xFF0000), lvgl.chart.AXIS.PRIMARY_Y)
        self.chart.set_series_values(self.chart_series, self.chart_data, len(self.chart_data))
        self.chart.set_axis_range(lvgl.chart.AXIS.PRIMARY_Y, -220, 0)
        self.chart.set_div_line_count(0, 6)
        self.chart.set_style_pad_column(1, lvgl.PART.MAIN) # ensure at least one pixel between bars

        self.chart_scale_y = lvgl.scale(self.display_area)
        self.chart_scale_y.set_width(lvgl.pct(8))
        self.chart_scale_y.set_height(lvgl.pct(85))
        self.chart_scale_y.align(lvgl.ALIGN.TOP_LEFT, 0, 0)
        self.chart_scale_y.set_mode(lvgl.scale.MODE.VERTICAL_LEFT)
        self.chart_scale_y.set_total_tick_count(5)
        self.chart_scale_y.set_major_tick_every(2) # redundant?
        self.chart_scale_y.set_range(-220, 0)
        self.chart_scale_y.set_style_line_width(0, lvgl.PART.MAIN)
        self.chart_scale_y.set_style_length(0, lvgl.PART.INDICATOR)
        self.chart_scale_y.set_style_length(0, lvgl.PART.ITEMS)
        self.chart_scale_y.set_style_pad_ver(8, 0) # half-line of font
        self.chart_scale_y.set_label_show(True)

        self.chart_scale_x = lvgl.scale(self.display_area)
        self.chart_scale_x.set_width(lvgl.pct(92))
        self.chart_scale_x.set_height(lvgl.pct(15))
        self.chart_scale_x.set_mode(lvgl.scale.MODE.HORIZONTAL_BOTTOM)
        self.chart_scale_x.align(lvgl.ALIGN.BOTTOM_RIGHT, 0, 0)
        self.chart_scale_x.set_total_tick_count(10)
        self.chart_scale_x.set_major_tick_every(math.ceil(10 / 5))
        self.chart_scale_x.set_range(1, 10)
        self.chart_scale_x.set_style_line_width(0, lvgl.PART.MAIN)
        self.chart_scale_x.set_style_length(0, lvgl.PART.INDICATOR)
        self.chart_scale_x.set_style_length(0, lvgl.PART.ITEMS)
        self.chart_scale_x.set_style_pad_hor(int(428 * 0.92 / 10 / 2), 0) # needs to be dynamic to align with bars?!
        self.chart_scale_x.set_label_show(True)

    def get_title(self) -> str:
        """Override with constructed title string, typically with current freq range"""
        return self.name

class LoRa(SpectraMode):
    """LoRa band scanning using the SX1262."""

    name = "LoRa"

    def __init__(self, badge):
        super().__init__(badge)
    def get_title(self) -> str:
        return self.name + " Hello World"

class WiFi(SpectraMode):
    """WiFi band scanning using the ESP32."""

    name = "WiFi"

    def __init__(self, badge):
        super().__init__(badge)
    def get_title(self) -> str:
        return self.name + " Hello Cruel World"

class Spectra(BaseApp):
    """Multi-mode spectrum analyzer app."""

    old_screen: lvgl.obj_class = None

    def __init__(self, name: str, badge):
        super().__init__(name, badge)

        self.foreground_sleep_ms = 10 # Reasonable minimum to ensure asyncio runs other apps
        #self.background_sleep_ms = 10 # no background work, but first run_foreground after resume waits for it

        self.current_mode : int = 0
        self.modes : list[SpectraMode] = [
            LoRa(badge),
            WiFi(badge),
        ]

    def switch_to_background(self):
        if self.old_screen is None:
            self.old_screen = lvgl.obj()
        lvgl.screen_load(self.old_screen)
        return super().switch_to_background()

    def switch_to_foreground(self):
        super().switch_to_foreground()

        #self.badge.display.clear() # comes in pre-cleared
        # Not using Page.py infra, so need to do this manually
        self.old_screen = lvgl.screen_active()
        lvgl.screen_load(self.modes[self.current_mode].page)

    def run_foreground(self):
        if self.badge.keyboard.f1():
            self.current_mode = (self.current_mode + 1) % len(self.modes)
            lvgl.screen_load(self.modes[self.current_mode].page)
            print(f"spectra: switched to {self.modes[self.current_mode].name}")
        if self.badge.keyboard.f2():
            """self.recalibrate()"""
        if self.badge.keyboard.f3():
            """self.switch_to_next_band()"""
        if self.badge.keyboard.f4():
            """self.switch_to_settings()"""
        if self.badge.keyboard.f5():
            self.switch_to_background()

    def run_background(self):
        # No background work to do.
        pass
