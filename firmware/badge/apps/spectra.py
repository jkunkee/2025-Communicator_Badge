"""Multi-mode spectrum analyzer by jkunkee"""
"""Inspired by Spectrum Analyzer by blinkingthing"""

"""AI tool usage: spicy autocomplete, Q&A about superclass and other infra"""

# Does the app always have the LVGL objects allocated, or do we give them up?
# Let's implement one and see how much it eats.

from array import array
import math
import random

import lvgl
from apps.base_app import BaseApp
from ui import styles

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
    label.align(alignment, int(x), 0)

class SpectraMode:
    """Base class for mode implementations."""

    name: str
    page: lvgl.obj_class

    lower_freq: float = 2400.0
    upper_freq: float = 2500.0
    channel_width: float = 100.0

    data_grid: list[array[float]]
    peaks: array[float]

    lower_rssi_limit: float = -220
    upper_rssi_limit: float = -190

    calibrating: bool = False

    def __init__(self, badge):
        # Need to be able to interrogate band plan settings
        self.badge = badge

        self.instantiate_page()

        self.set_initial_band_shape()
        self.set_up_data()

        self.apply_shape_and_bind_data()

    def apply_shape_and_bind_data(self):
        chart_data_point_count: int = self.get_channel_count()
        self.chart.set_axis_range(lvgl.chart.AXIS.PRIMARY_Y, self.lower_rssi_limit * 10, self.upper_rssi_limit * 10)
        self.chart.set_point_count(chart_data_point_count)
        self.chart.set_series_values(self.chart_series, self.read_data_row_as_scaled_int(0), chart_data_point_count)
        self.chart_scale_x.set_total_tick_count(chart_data_point_count)
        self.chart_scale_x.set_major_tick_every(math.ceil(chart_data_point_count / 5))
        self.chart_scale_x.set_range(1, chart_data_point_count)
        self.chart_scale_x.set_style_pad_hor(int(428 * 0.92 / chart_data_point_count / 2), 0)
        self.chart_scale_y.set_range(self.lower_rssi_limit, self.upper_rssi_limit)

    def set_initial_band_shape(self):
        """Override with band-specific initialization logic"""
        # Default to current region
        self.set_band_shape_by_region(self.badge.lora.region)

    def set_band_shape_by_region(self, region: str):
        """Override or ignore with band-specific data"""
        if region == "US":
            self.set_band_shape(5150.0, 5895.0, 20.0)
        elif region == "EU":
            self.set_band_shape(5150.0, 5875.0, 20.0)
        else:
            raise ValueError(f"Unsupported region: {region}")

    def set_band_shape(self, lower_freq: float, upper_freq: float, channel_width: float):
        self.lower_freq = lower_freq
        self.upper_freq = upper_freq
        self.channel_width = channel_width

    def read_data_row_as_scaled_int(self, row: int) -> array[int]:
        """Override with band-specific logic to read a row of data as scaled integers"""
        # max(value, 500) takes care of -Inf 'empty' values
        return array('i', [int(max(value, -500) * 10) for value in self.data_grid[row]])

    def set_up_data(self):
        filler_data = [(random.random() * (self.upper_rssi_limit - self.lower_rssi_limit) + self.lower_rssi_limit) for _ in range(self.get_channel_count())]
        self.data_grid = [
            array('f', filler_data)
            #for _ in range(self.get_channel_count()) # TODO: decide on history storage depth
        ]
        self.peaks = array('f', filler_data)

    def get_channel_count(self) -> int:
        return math.ceil((self.upper_freq - self.lower_freq) / self.channel_width)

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
        chart_data_point_count: int = 10
        chart_data: int[chart_data_point_count] = [-102] * chart_data_point_count

        self.chart = lvgl.chart(self.display_area)
        self.chart.add_style(_display_style, 0)
        self.chart.set_size(lvgl.pct(92), lvgl.pct(85))
        self.chart.align(lvgl.ALIGN.TOP_RIGHT, 0, 0)
        self.chart.set_type(lvgl.chart.TYPE.BAR)
        self.chart.set_point_count(chart_data_point_count) # TODO: this can come out because it will be overridden later
        self.chart_series = self.chart.add_series(lvgl.color_hex(0xFF0000), lvgl.chart.AXIS.PRIMARY_Y)
        self.chart.set_series_values(self.chart_series, chart_data, chart_data_point_count)
        self.chart.set_axis_range(lvgl.chart.AXIS.PRIMARY_Y, self.lower_rssi_limit, self.upper_rssi_limit)
        self.chart.set_div_line_count(0, 6)
        self.chart.set_style_pad_column(1, lvgl.PART.MAIN) # ensure at least one pixel between bars
        # colorize bars
        self.chart.add_event_cb(self.colorize_bar, lvgl.EVENT.DRAW_TASK_ADDED, None)
        self.chart.add_flag(lvgl.obj.FLAG.SEND_DRAW_TASK_EVENTS)

        self.chart_scale_y = lvgl.scale(self.display_area)
        self.chart_scale_y.set_width(lvgl.pct(8))
        self.chart_scale_y.set_height(lvgl.pct(85))
        self.chart_scale_y.align(lvgl.ALIGN.TOP_LEFT, 0, 0)
        self.chart_scale_y.set_mode(lvgl.scale.MODE.VERTICAL_LEFT)
        self.chart_scale_y.set_total_tick_count(5)
        self.chart_scale_y.set_major_tick_every(2) # redundant?
        self.chart_scale_y.set_range(self.lower_rssi_limit, self.upper_rssi_limit)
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
        self.chart_scale_x.set_total_tick_count(chart_data_point_count)
        self.chart_scale_x.set_major_tick_every(math.ceil(chart_data_point_count / 5))
        self.chart_scale_x.set_range(1, chart_data_point_count)
        self.chart_scale_x.set_style_line_width(0, lvgl.PART.MAIN)
        self.chart_scale_x.set_style_length(0, lvgl.PART.INDICATOR)
        self.chart_scale_x.set_style_length(0, lvgl.PART.ITEMS)
        self.chart_scale_x.set_style_pad_hor(int(428 * 0.92 / chart_data_point_count / 2), 0) # needs to be dynamic to align with bars?!
        self.chart_scale_x.set_label_show(True)

    def get_title(self) -> str:
        """Override with constructed title string, typically with current freq range"""
        return self.name

    # This annotation doesn't help much, but this function is so hot that anything helps.
    @micropython.native
    def colorize_bar(self, event):
        # print(dir(event))['__class__', '__cast__', '__cast_instance__', '__dereference__', 'get_code', 'get_cover_area', 'get_current_target', 'get_current_target_obj', 'get_draw_task', 'get_hit_test_info', 'get_indev', 'get_invalidated_area', 'get_key', 'get_layer', 'get_old_size', 'get_param', 'get_rotary_diff', 'get_scroll_anim', 'get_self_size_info', 'get_target', 'get_target_obj', 'get_user_data', 'set_cover_res', 'set_ext_draw_size', 'stop_bubbling', 'stop_processing']
        task = event.get_draw_task()
        #print(dir(task))['__class__', '__cast__', '__cast_instance__', '__dereference__', 'get_arc_dsc', 'get_area', 'get_border_dsc', 'get_box_shadow_dsc', 'get_dependent_count', 'get_draw_dsc', 'get_fill_dsc', 'get_image_dsc', 'get_label_dsc', 'get_line_dsc', 'get_triangle_dsc', 'get_type', 'label_iterate_characters', 'unit_draw_letter']
        base_dsc_void = task.get_draw_dsc()
        base_dsc = lvgl.draw_dsc_base_t.__cast__(base_dsc_void)
        if base_dsc.part != lvgl.PART.ITEMS:
            return
        fill_task = task.get_fill_dsc()
        if (fill_task is not None):
            index = base_dsc.id2
            
            #chart = event.get_target_obj()
            # TODO: this data fetch is probably wrong for my design, a it returns float bit patterns as ints
            #data_array = chart.get_series_y_array(chart.get_series_next(None))

            # lovingly cribbed from spectrum.py
            rssi = self.data_grid[0][index] # TODO: dynamically select current row
            dynamic_range = max(20, self.upper_rssi_limit - self.lower_rssi_limit)
            rssi_above_baseline = rssi - self.lower_rssi_limit

            if self.calibrating:
                color = 0xffffff
            elif rssi_above_baseline > dynamic_range * 0.8:
                color = 0xFF0000  # Red - very strong (top 20%)
            elif rssi_above_baseline > dynamic_range * 0.6:
                color = 0xFF8000  # Orange - strong (60-80%)
            elif rssi_above_baseline > dynamic_range * 0.4:
                color = 0xFFFF00  # Yellow - moderate (40-60%)
            elif rssi_above_baseline > dynamic_range * 0.2:
                color = 0x00FF00  # Green - weak signal (20-40%)
            else:
                color = 0x0088FF  # Blue - near baseline (bottom 20%)

            fill_task.color = lvgl.color_hex(color)

    # TODO under construction
    def capture_radio(self):
        pass
    def release_radio(self):
        pass
    def sweep(self):
        for idx, _ in enumerate(self.data_grid[0]):
            self.data_grid[0][idx] = random.random() * (self.upper_rssi_limit - self.lower_rssi_limit) + self.lower_rssi_limit
    # These always point at the next place to write
    row: int = 0
    channel: int = 0
    def read_one(self) -> float:
        # TODO track column and row
        self.data_grid[self.row][self.channel] = random.random() * (self.upper_rssi_limit - self.lower_rssi_limit) + self.lower_rssi_limit
        self.channel += 1
        if self.channel >= len(self.data_grid[self.row]):
            self.channel = 0
            self.row += 1
            if self.row >= len(self.data_grid):
                self.row = 0

class LoRa(SpectraMode):
    """LoRa band scanning using the SX1262."""

    name: str = "LoRa"

    def __init__(self, badge):
        self.set_band_shape_by_region(badge.lora.region)
        super().__init__(badge)

    def set_band_shape_by_region(self, region: str):
        # TODO pull from config?
        if region == "US":
            self.set_band_shape(902.0, 928.0, 0.5)
        elif region == "EU":
            self.set_band_shape(863.0, 870.0, 0.5) # need to check these values
        else:
            raise ValueError(f"Unsupported region: {region}")

    def get_title(self) -> str:
        return f"{self.name} {self.lower_freq}-{self.upper_freq}MHz"

class WiFi(SpectraMode):
    """WiFi band scanning using the ESP32."""

    name = "WiFi"

    def __init__(self, badge):
        super().__init__(badge)
    def set_band_shape_by_region(self, region: str):
        """Override or ignore with band-specific data"""
        if region == "US":
            self.set_band_shape(2401.0, 2473.0, 5.0)
        elif region == "EU":
            self.set_band_shape(2401.0, 2483.0, 5.0)
        else:
            raise ValueError(f"Unsupported region: {region}")
    def get_title(self) -> str:
        return f"{self.name} {self.lower_freq}-{self.upper_freq}MHz"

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
            """self.hold()"""
        if self.badge.keyboard.f2():
            """self.recalibrate()"""
        if self.badge.keyboard.f3():
            self.current_mode = (self.current_mode + 1) % len(self.modes)
            lvgl.screen_load(self.modes[self.current_mode].page)
            print(f"spectra: switched to {self.modes[self.current_mode].name}")
        if self.badge.keyboard.f4():
            """self.switch_to_settings()"""
        if self.badge.keyboard.f5():
            self.switch_to_background()

    def run_background(self):
        # No background work to do.
        pass
