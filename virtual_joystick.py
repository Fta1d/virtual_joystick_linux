#!/usr/bin/env python3
"""
virtual_joystick.py - Емулятор, замаскований під геймпад Xbox 360 для максимальної сумісності
"""

import time
import logging
import numpy as np

# Припускаємо, що клас DroneCommand існує в іншому файлі
# from drone_command import DroneCommand

# --- Mock DroneCommand for testing if not available ---
class DroneCommand:
    def __init__(self):
        self.roll = 0.0      # -1.0 (left) to 1.0 (right)
        self.pitch = 0.0     # -1.0 (forward) to 1.0 (back)
        self.yaw = 0.0       # -1.0 (left) to 1.0 (right)
        self.throttle = 0.0  # 0.0 (idle) to 1.0 (full)
        self.arm = False
        self.mode = "ACRO"
# --- End Mock ---

# Спробуємо імпортувати evdev
try:
    from evdev import UInput, ecodes, AbsInfo
    UINPUT_AVAILABLE = True
except ImportError:
    UINPUT_AVAILABLE = False
    print("WARNING: python-dev not installed. Install with: pip install evdev")

# Налаштування логування
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class VirtualJoystick:
    """Віртуальний джойстик для Linux через uinput"""

    def __init__(self):
        """Ініціалізація віртуального джойстика"""
        self.device = None
        self.initialized = False

        if not UINPUT_AVAILABLE:
            logger.error("python-evdev not available! Cannot create virtual joystick")
            return

        try:
            # Повна імітація геймпада Xbox 360
            capabilities = {
                ecodes.EV_KEY: [
                    ecodes.BTN_A, ecodes.BTN_B, ecodes.BTN_X, ecodes.BTN_Y,
                    ecodes.BTN_TL, ecodes.BTN_TR, ecodes.BTN_SELECT, 
                    ecodes.BTN_START, ecodes.BTN_MODE, ecodes.BTN_THUMBL, 
                    ecodes.BTN_THUMBR
                ],
                ecodes.EV_ABS: [
                    (ecodes.ABS_X, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=32, resolution=0)),    # Лівий стік X
                    (ecodes.ABS_Y, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=32, resolution=0)),    # Лівий стік Y
                    (ecodes.ABS_Z, AbsInfo(value=0, min=0, max=1023, fuzz=0, flat=0, resolution=0)),           # Лівий тригер
                    (ecodes.ABS_RX, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=32, resolution=0)),   # Правий стік X
                    (ecodes.ABS_RY, AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=32, resolution=0)),   # Правий стік Y
                    (ecodes.ABS_RZ, AbsInfo(value=0, min=0, max=1023, fuzz=0, flat=0, resolution=0)),          # Правий тригер
                    (ecodes.ABS_HAT0X, AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)),         # D-Pad X
                    (ecodes.ABS_HAT0Y, AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)),         # D-Pad Y
                ]
            }

            self.device = UInput(
                capabilities,
                name='Microsoft X-Box 360 pad',
                vendor=0x045e,    # Microsoft
                product=0x028e,   # Xbox 360 Controller
                version=0x0110,
                bustype=ecodes.BUS_USB
            )

            self.initialized = True
            logger.info(f"Virtual joystick created: {self.device.device.path}")
            logger.info("Device spoofed as 'Microsoft X-Box 360 pad' for maximum compatibility.")

        except PermissionError:
            logger.error("Permission denied! Run with sudo or add user to 'input' group.")
        except Exception as e:
            logger.error(f"Failed to create virtual joystick: {e}")

    def update(self, command: DroneCommand):
        """Оновлення стану джойстика з мапінгом під Xbox (Mode 2)"""
        if not self.initialized or not self.device:
            return

        try:
            # Функція для перетворення -1..1 -> -32767..32767
            def to_stick_axis(value):
                return int(value * 32767)
            
            # Функція для перетворення 0..1 -> 0..1023 (для тригерів)
            def to_trigger_axis(value):
                return int(value * 1023)

            # Мапінг Mode 2 на стіки Xbox
            # Лівий стік: Yaw (X), Throttle (Y)
            self.device.write(ecodes.EV_ABS, ecodes.ABS_X, to_stick_axis(command.yaw))
            self.device.write(ecodes.EV_ABS, ecodes.ABS_Y, to_stick_axis(command.throttle * 2 - 1)) # Перетворюємо 0..1 в -1..1
            
            # Правий стік: Roll (X), Pitch (Y)
            self.device.write(ecodes.EV_ABS, ecodes.ABS_RX, to_stick_axis(command.roll))
            self.device.write(ecodes.EV_ABS, ecodes.ABS_RY, to_stick_axis(command.pitch))

            # AUX канали на тригери
            arm_value = 1.0 if command.arm else 0.0
            self.device.write(ecodes.EV_ABS, ecodes.ABS_Z, to_trigger_axis(arm_value)) # Arm на лівий тригер

            mode_map = {"ACRO": 0.0, "ANGLE": 0.5, "HORIZON": 1.0}
            mode_value = mode_map.get(command.mode, 0.0)
            self.device.write(ecodes.EV_ABS, ecodes.ABS_RZ, to_trigger_axis(mode_value)) # Mode на правий тригер

            self.device.syn()

        except Exception as e:
            logger.error(f"Failed to update joystick: {e}")

    def run_calibration_sequence(self):
        """Виконує плавну послідовність рухів для калібрування в симуляторі."""
        if not self.initialized: return
        
        print("\n--- РОЗПОЧАТО ПЛАВНУ ПОСЛІДОВНІСТЬ КАЛІБРУВАННЯ ---")
        print("Перейдіть до симулятора і запустіть калібрування контролера ЗАРАЗ.")
        time.sleep(2)
        
        cmd = DroneCommand()
        steps = 40
        delay = 0.02

        def smooth_move(axis_name, start_val, end_val):
            for val in np.linspace(start_val, end_val, steps):
                setattr(cmd, axis_name, val)
                self.update(cmd)
                time.sleep(delay)

        axes_to_calibrate = ['roll', 'pitch', 'yaw']
        for axis in axes_to_calibrate:
            print(f"Калібрування {axis}...")
            smooth_move(axis, 0, -1.0)
            smooth_move(axis, -1.0, 1.0)
            smooth_move(axis, 1.0, 0)

        print("Калібрування газу (throttle)...")
        smooth_move('throttle', 0.0, 1.0)
        smooth_move('throttle', 1.0, 0.0)
        
        print("Калібрування перемикачів (Arm, Mode)...")
        cmd.arm = True; self.update(cmd); time.sleep(0.4)
        cmd.arm = False; self.update(cmd); time.sleep(0.4)
        
        cmd.mode = "HORIZON"; self.update(cmd); time.sleep(0.4)
        cmd.mode = "ACRO"; self.update(cmd); time.sleep(0.4)
        
        print("--- КАЛІБРУВАННЯ ЗАВЕРШЕНО ---\n")

    def close(self):
        """Закриття віртуального джойстика"""
        if self.device:
            self.device.close()
            self.initialized = False
            logger.info("Virtual joystick closed")

    def is_available(self):
        return UINPUT_AVAILABLE and self.initialized