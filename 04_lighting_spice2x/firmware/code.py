"""IIDX 侧翼 WS2815 幻彩灯带灯控固件（兼容 YD-RP2040 / Raspberry Pi Pico · CircuitPython）。

硬件接线（共仅 3 根信号/地线直连主控）：
  - Pin4 (GP2) -> 左翼 12V WS2815 数据输入 DI
  - Pin5 (GP3) -> 右翼 12V WS2815 数据输入 DI
  - Pin3 (GND) -> 12V 电源负极汇流排（共地，严禁将 +12V 接到 RP2040 任何引脚！）
  - WS2815 首端 BI（备用信号）需与同侧 GND 拧在一起接地；使用 built-in neopixel_write 无需额外库。

板载操作（无需改代码即可单机测灯）：
  - USR 键短按（<0.7s）：在 HID 正常模式 <-> 8 档自检预设之间循环切换
  - USR 键长按（>=0.7s）：立即熄灯并回到 HID 正常模式
  - GP25 蓝灯：开机快闪 3 下；HID 待机每 1.5s 短闪心跳，收帧快闪；自检档常亮
"""
import board
import digitalio
import neopixel_write
import supervisor
import time
import usb_hid

# ===================== 用户可调参数区 =====================
# 单翼灯珠数量：
# - R6 方案 A（双面纯直对折中脊，单程 0.906 m、双面折返总长 1.822 m）：
#   96 灯/米 WS2815 实装约 175 颗（设 180 留足 5 颗余量；若用 144 灯/米请改为 270）
NUM_LEDS_LEFT = 180
NUM_LEDS_RIGHT = 180

# 颜色字节顺序（WS2815/WS2812 绝大多数为 "GRB"；若红绿灯色互换改为 "RGB" 保存即可，支持 R/G/B 任意排列）
LEFT_COLOR_ORDER = "GRB"
RIGHT_COLOR_ORDER = "GRB"

# 全局最大亮度比例（0.0 ~ 1.0）：
# R6 双面折返 175 颗/翼全白 1.0 约 2.75A；设为 0.68 将每翼峰值电流控在 ~1.85A（安全匹配每路 2A 保险丝及 12V 5A 电源）
BRIGHTNESS_SCALE = 0.68

# 上电后是否自动按 30% 亮度依次点亮 左R->左G->左B->右R->右G->右B（各 0.22s）
BOOT_SELF_TEST = True

# 电脑关机或 USB 断开后，处于 HID 模式时自动熄灯
USB_DISCONNECT_AUTO_OFF = True
# ==========================================================

MODES = (
    ("HID 正常模式 (spice2x)", None),
    ("1/8 左翼 纯红 50%", ((128, 0, 0), (0, 0, 0))),
    ("2/8 左翼 纯绿 50%", ((0, 128, 0), (0, 0, 0))),
    ("3/8 左翼 纯蓝 50%", ((0, 0, 128), (0, 0, 0))),
    ("4/8 右翼 纯红 50%", ((0, 0, 0), (128, 0, 0))),
    ("5/8 右翼 纯绿 50%", ((0, 0, 0), (0, 128, 0))),
    ("6/8 右翼 纯蓝 50%", ((0, 0, 0), (0, 0, 128))),
    ("7/8 双翼 IIDX 闪电青 (试样片推荐)", ((0, 215, 255), (0, 215, 255))),
    ("8/8 双翼 100% 满载全白 (测温验收)", ((255, 255, 255), (255, 255, 255))),
)

pin_left = digitalio.DigitalInOut(board.GP2)
pin_left.direction = digitalio.Direction.OUTPUT

pin_right = digitalio.DigitalInOut(board.GP3)
pin_right.direction = digitalio.Direction.OUTPUT

led = None
for _led_attr in ("LED", "GP25"):
    if hasattr(board, _led_attr):
        try:
            _led_pin = digitalio.DigitalInOut(getattr(board, _led_attr))
            _led_pin.direction = digitalio.Direction.OUTPUT
            _led_pin.value = False
            led = _led_pin
            break
        except Exception:
            led = None

btn = None
btn_enabled = False
for _btn_attr in ("BUTTON", "GP24"):
    if hasattr(board, _btn_attr):
        try:
            _btn_pin = digitalio.DigitalInOut(getattr(board, _btn_attr))
            _btn_pin.direction = digitalio.Direction.INPUT
            _btn_pin.pull = digitalio.Pull.UP
            btn = _btn_pin
            # 启动瞬间测得高电平才启用按键：YD-RP2040 常态拉高，原版 Pico 若断 USB 不会误触发
            btn_enabled = bool(btn.value)
            break
        except Exception:
            btn = None
            btn_enabled = False


def set_led(state):
    if led is not None:
        led.value = bool(state)


def _scale_byte(val):
    v = int(val * BRIGHTNESS_SCALE)
    if v < 0:
        return 0
    if v > 255:
        return 255
    return v


def _parse_order(order):
    idx_map = {"R": 0, "G": 1, "B": 2}
    up = order.upper()
    if len(up) != 3 or set(up) != {"R", "G", "B"}:
        return (1, 0, 2)  # fallback GRB
    return (idx_map[up[0]], idx_map[up[1]], idx_map[up[2]])


LEFT_IDX = _parse_order(LEFT_COLOR_ORDER)
RIGHT_IDX = _parse_order(RIGHT_COLOR_ORDER)


def fill_strip(pin_io, num_leds, rgb, order_idx):
    """Build pixel buffer in target channel order and push over single-wire WS2815 protocol."""
    scaled = (_scale_byte(rgb[0]), _scale_byte(rgb[1]), _scale_byte(rgb[2]))
    pixel = bytes((scaled[order_idx[0]], scaled[order_idx[1]], scaled[order_idx[2]]))
    neopixel_write.neopixel_write(pin_io, bytearray(pixel * num_leds))


def apply_rgb(left_rgb, right_rgb):
    fill_strip(pin_left, NUM_LEDS_LEFT, left_rgb, LEFT_IDX)
    fill_strip(pin_right, NUM_LEDS_RIGHT, right_rgb, RIGHT_IDX)


def blink_boot():
    for _ in range(3):
        set_led(True)
        time.sleep(0.08)
        set_led(False)
        time.sleep(0.08)


def run_boot_self_test():
    seq = (
        ((77, 0, 0), (0, 0, 0)),
        ((0, 77, 0), (0, 0, 0)),
        ((0, 0, 77), (0, 0, 0)),
        ((0, 0, 0), (77, 0, 0)),
        ((0, 0, 0), (0, 77, 0)),
        ((0, 0, 0), (0, 0, 77)),
    )
    for l_rgb, r_rgb in seq:
        apply_rgb(l_rgb, r_rgb)
        time.sleep(0.22)
    apply_rgb((0, 0, 0), (0, 0, 0))


def find_hid_device():
    for dev in usb_hid.devices:
        if dev.usage_page == 1 and dev.usage == 5:
            return dev
    return None


device = find_hid_device()
if device is None:
    print("[WARN] 未检测到 IIDX Wing RGB HID 设备，请检查 boot.py 是否在根目录并完整重插 USB。")

blink_boot()
if BOOT_SELF_TEST:
    run_boot_self_test()

mode = 0
last_hid_rgb = ((0, 0, 0), (0, 0, 0))
last_applied_rgb = ((-1, -1, -1), (-1, -1, -1))
last_print_rgb = last_applied_rgb
last_print_t = -1.0
frame_flash_until = 0.0

# 按键消抖与长短按状态
DEBOUNCE_S = 0.03
LONG_PRESS_S = 0.70
raw_prev = True
stable_pressed = False
debounce_t0 = 0.0
press_t0 = 0.0
long_handled = False

print("[READY] 模式:", MODES[mode][0])

try:
    while True:
        now = time.monotonic()

        # 1. 板载 USR 按键扫描（消抖 + 短按切换 / 长按复位）
        if btn_enabled and btn is not None:
            raw_now = bool(btn.value)
            if raw_now != raw_prev:
                raw_prev = raw_now
                debounce_t0 = now
            elif (now - debounce_t0) >= DEBOUNCE_S:
                pressed_now = not raw_now
                if pressed_now and not stable_pressed:
                    stable_pressed = True
                    press_t0 = now
                    long_handled = False
                elif pressed_now and stable_pressed:
                    if not long_handled and (now - press_t0) >= LONG_PRESS_S:
                        long_handled = True
                        if mode != 0:
                            mode = 0
                            last_hid_rgb = ((0, 0, 0), (0, 0, 0))
                            print("[BTN] 长按 -> 复位并切回:", MODES[mode][0])
                elif not pressed_now and stable_pressed:
                    stable_pressed = False
                    if not long_handled:
                        mode = (mode + 1) % len(MODES)
                        print("[BTN] 短按 -> 切换为:", MODES[mode][0])

        # 2. 计算当前目标六路亮度
        if mode == 0:
            usb_ok = bool(supervisor.runtime.usb_connected)
            if USB_DISCONNECT_AUTO_OFF and not usb_ok:
                last_hid_rgb = ((0, 0, 0), (0, 0, 0))
                target_rgb = last_hid_rgb
            else:
                if device is None:
                    device = find_hid_device()
                if device is not None:
                    values = device.get_last_received_report(1)
                    if values is not None and len(values) == 6:
                        new_hid = (
                            (values[0], values[1], values[2]),
                            (values[3], values[4], values[5]),
                        )
                        if new_hid != last_hid_rgb:
                            frame_flash_until = now + 0.06
                        last_hid_rgb = new_hid
                target_rgb = last_hid_rgb
        else:
            target_rgb = MODES[mode][1]

        # 3. 刷新 WS2815 与串口日志
        if target_rgb != last_applied_rgb:
            apply_rgb(target_rgb[0], target_rgb[1])
            last_applied_rgb = target_rgb

        if target_rgb != last_print_rgb and (now - last_print_t) >= 0.10:
            print(f"[RGB] L={target_rgb[0]} R={target_rgb[1]} ({MODES[mode][0]})")
            last_print_rgb = target_rgb
            last_print_t = now

        # 4. 板载 LED 状态指示
        if mode != 0:
            set_led(True)
        elif now < frame_flash_until:
            set_led(True)
        else:
            set_led((now % 1.5) < 0.08)

        time.sleep(0.004)
finally:
    apply_rgb((0, 0, 0), (0, 0, 0))
    pin_left.deinit()
    pin_right.deinit()
    if led is not None:
        led.deinit()
    if btn is not None:
        btn.deinit()
