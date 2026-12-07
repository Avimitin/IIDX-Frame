"""IIDX 侧翼六路 RGB COB 灯控固件（兼容 YD-RP2040 / Raspberry Pi Pico · CircuitPython）。

控制信号接线：
  左翼 R/G/B = GP2 / GP3 / GP4  ->  D4184 #1/#2/#3 PWM（+ GND）
  右翼 R/G/B = GP5 / GP6 / GP7  ->  D4184 #4/#5/#6 PWM（+ GND）

板载操作（无需改代码即可单机测灯）：
  - USR 键短按（<0.7s）：在 HID正常模式 <-> 8 档自检预设之间循环切换
  - USR 键长按（>=0.7s）：立即熄灯并回到 HID 正常模式
  - GP25 蓝灯：开机快闪 3 下；HID 待机每 1.5s 短闪心跳，收帧快闪；自检档常亮
"""
import board
import digitalio
import pwmio
import supervisor
import time
import usb_hid

# ===================== 用户可调参数区 =====================
# 针对 D4184 + PC817 光耦（约 25us 关断拖尾），600Hz 兼顾零频闪（50/60Hz 公倍数）与低亮线性度；
# 若换用无光耦直驱 MOS 模块可改回 2000。
PWM_FREQUENCY_HZ = 600

# 通道顺序映射：(0, 1, 2) = 正常 (R, G, B)。
# 若装好后发现某侧颜色接反（例如红绿对调），直接改成 (1, 0, 2) 保存即可免拆线对调！
LEFT_RGB_ORDER = (0, 1, 2)
RIGHT_RGB_ORDER = (0, 1, 2)

# 全局最大亮度比例（0.0 ~ 1.0），感觉刺眼可调低至 0.6 ~ 0.8
BRIGHTNESS_SCALE = 1.0

# 上电后是否自动按 30% 亮度依次点亮 左R->左G->左B->右R->右G->右B（各 0.22s）
BOOT_SELF_TEST = True

# 电脑关机或 USB 断开后，处于 HID 模式时自动关闭灯带输出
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

PINS = (board.GP2, board.GP3, board.GP4, board.GP5, board.GP6, board.GP7)
outputs = [pwmio.PWMOut(pin, frequency=PWM_FREQUENCY_HZ, duty_cycle=0) for pin in PINS]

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


def _to_duty(val):
    scaled = int(val * BRIGHTNESS_SCALE * 257)
    if scaled < 0:
        return 0
    if scaled > 65535:
        return 65535
    return scaled


def apply_rgb(left_rgb, right_rgb):
    for i in range(3):
        outputs[i].duty_cycle = _to_duty(left_rgb[LEFT_RGB_ORDER[i]])
        outputs[3 + i].duty_cycle = _to_duty(right_rgb[RIGHT_RGB_ORDER[i]])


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

        # 3. 刷新 PWM 与串口日志（限频不阻塞 4ms 循环）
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
    for pwm in outputs:
        pwm.deinit()
    if led is not None:
        led.deinit()
    if btn is not None:
        btn.deinit()
