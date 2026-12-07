"""YD-RP2040 / Raspberry Pi Pico (CircuitPython) USB HID 照明描述符配置。"""
import supervisor
import usb_hid

if hasattr(supervisor, "set_usb_identification"):
    supervisor.set_usb_identification(
        manufacturer="BMIIDX DIY",
        product="IIDX Wing RGB",
    )

if hasattr(usb_hid, "set_interface_name"):
    usb_hid.set_interface_name("IIDX Wing RGB")

# 单个 Generic Desktop Gamepad 集合：
# 1 字节占位输入报告（满足 Windows HID 集合规范）+ 6 个独立 8-bit 输出通道（Vendor Page 0xFF00，Usage 1..6）
# Usage 1..3 = 左翼 R/G/B，Usage 4..6 = 右翼 R/G/B，范围 0..255
descriptor = bytearray([
    0x05, 0x01,        # Usage Page (Generic Desktop)
    0x09, 0x05,        # Usage (Game Pad)
    0xA1, 0x01,        # Collection (Application)
    0x85, 0x01,        #   Report ID (1)
    0x05, 0x09,        #   Usage Page (Button)
    0x09, 0x01,        #   Usage (Button 1)
    0x15, 0x00,        #   Logical Minimum (0)
    0x25, 0x01,        #   Logical Maximum (1)
    0x75, 0x01,        #   Report Size (1)
    0x95, 0x01,        #   Report Count (1)
    0x81, 0x02,        #   Input (Data, Var, Abs)
    0x75, 0x07,        #   Report Size (7)
    0x95, 0x01,        #   Report Count (1)
    0x81, 0x03,        #   Input (Const, Var, Abs)
    0x06, 0x00, 0xFF,  #   Usage Page (Vendor Defined 0xFF00)
    0x15, 0x00,        #   Logical Minimum (0)
    0x26, 0xFF, 0x00,  #   Logical Maximum (255)
    0x75, 0x08,        #   Report Size (8)
    0x95, 0x01,        #   Report Count (1)
])
for usage in range(1, 7):
    descriptor.extend((0x09, usage, 0x91, 0x02))  # Usage (1..6), Output (Data, Var, Abs)
descriptor.append(0xC0)  # End Collection

wings = usb_hid.Device(
    report_descriptor=bytes(descriptor),
    usage_page=1,
    usage=5,
    report_ids=(1,),
    in_report_lengths=(1,),
    out_report_lengths=(6,),
)
usb_hid.enable((wings,))
