#!/usr/bin/env python3
"""
utils.py - Допоміжні функції та перевірка системи
"""

import subprocess
import os
import logging

logger = logging.getLogger(__name__)


def check_requirements():
    """Перевірка системних вимог"""
    print("\n=== Checking System Requirements ===\n")
    
    results = {
        'root': check_root_access(),
        'uinput': check_uinput_module(),
        'evdev': check_evdev_installed(),
        'jstest': check_jstest_installed()
    }
    
    print("\n" + "="*40 + "\n")
    
    return all(results.values())


def check_root_access():
    """Перевірка прав root"""
    if os.geteuid() != 0:
        print("   Not running as root. You might need sudo for virtual joystick")
        print("   Or add your user to 'input' group:")
        print("   sudo usermod -a -G input $USER")
        print("   Then logout and login again")
        return False
    else:
        print("✓ Running with root privileges")
        return True


def check_uinput_module():
    """Перевірка модуля uinput"""
    try:
        subprocess.run(['modinfo', 'uinput'], capture_output=True, check=True)
        print("uinput kernel module found")
        return True
    except:
        print("uinput module not found. Load it with:")
        print("  sudo modprobe uinput")
        return False


def check_evdev_installed():
    """Перевірка встановлення python-evdev"""
    try:
        import evdev
        print("python-evdev installed")
        return True
    except ImportError:
        print(" python-evdev not installed. Install with:")
        print("  pip install evdev")
        return False


def check_jstest_installed():
    """Перевірка встановлення jstest"""
    try:
        subprocess.run(['which', 'jstest'], capture_output=True, check=True)
        print("jstest found (for testing)")
        return True
    except:
        print("jstest not found (optional). Install with:")
        print("  sudo apt-get install joystick")
        return False


def setup_logging(debug: bool = False):
    """
    Налаштування логування
    
    Args:
        debug: Чи включити debug режим
    """
    level = logging.DEBUG if debug else logging.INFO
    
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )


def print_banner():
    """Вивід банера програми"""
    print("""
    ╔══════════════════════════════════════════╗
    ║     TX12 Virtual Joystick Emulator       ║
    ║         for FPV Drone Control            ║
    ╚══════════════════════════════════════════╝
    """)


def print_help():
    """Вивід довідки"""
    print("""
    FPV Simulator Setup:
    --------------------
    1. Start your FPV simulator (Liftoff, Velocidrone, etc)
    2. Go to Controller Settings
    3. Select 'TX12-Virtual-Controller'
    4. Calibrate the controller
    
    Testing:
    --------
    - Test joystick: jstest /dev/input/js0
    - GUI test: jstest-gtk
    
    Commands from AI:
    -----------------
    - TARGET x y    : Track target at position
    - AA_SYS 1/0    : Enable/disable tracking
    - ARM/DISARM    : Arm/disarm motors
    - TAKEOFF/LAND  : Auto takeoff/landing
    
    Troubleshooting:
    ---------------
    - Permission denied: Run with sudo or add user to 'input' group
    - Module not found: sudo modprobe uinput
    - No joystick device: Check dmesg for errors
    """)


def test_virtual_joystick():
    """Тест віртуального джойстика"""
    try:
        from virtual_joystick import VirtualJoystick
        from drone_command import DroneCommand
        import time
        
        print("Testing virtual joystick...")
        
        # Створюємо джойстик
        js = VirtualJoystick()
        if not js.is_available():
            print("Virtual joystick not available")
            return False
        
        print("✓ Virtual joystick created")
        
        # Тестові команди
        test_command = DroneCommand(
            throttle=0.5,
            yaw=0.0,
            pitch=0.0,
            roll=0.0,
            arm=True,
            mode="ANGLE"
        )
        
        print("Testing controls...")
        
        # Тест throttle
        for i in range(10):
            test_command.throttle = i / 10.0
            js.update(test_command)
            time.sleep(0.1)
        
        # Тест yaw
        for i in range(-10, 11):
            test_command.yaw = i / 10.0
            js.update(test_command)
            time.sleep(0.05)
        
        print(" Joystick test completed")
        print("Run 'jstest /dev/input/js0' in another terminal to see values")
        
        js.close()
        return True
        
    except Exception as e:
        print(f" Joystick test failed: {e}")
        return False


def send_test_command(host: str = "localhost", port: int = 5555, 
                      command_type: str = "target"):
    """
    Відправка тестової команди на емулятор
    
    Args:
        host: Хост емулятора
        port: Порт емулятора
        command_type: Тип команди (target, arm, takeoff, etc)
    """
    import socket
    import json
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    commands = {
        "target": json.dumps({
            "target_x": 320,
            "target_y": 320,
            "detected": True,
            "confidence": 0.95
        }),
        "arm": json.dumps({"action": "ARM"}),
        "disarm": json.dumps({"action": "DISARM"}),
        "takeoff": json.dumps({"action": "TAKEOFF"}),
        "land": json.dumps({"action": "LAND"}),
        "track_on": "AA_SYS 1",
        "track_off": "AA_SYS 0",
        "lost": json.dumps({"detected": False})
    }
    
    if command_type.lower() in commands:
        data = commands[command_type.lower()]
        if isinstance(data, str):
            data = data.encode('utf-8')
        else:
            data = data.encode('utf-8')
        
        sock.sendto(data, (host, port))
        print(f"Sent {command_type} command to {host}:{port}")
    else:
        print(f"Unknown command type: {command_type}")
        print(f"Available: {', '.join(commands.keys())}")
    
    sock.close()


def simulate_moving_target(host: str = "localhost", port: int = 5555, 
                           duration: int = 30):
    """
    Симуляція рухомої цілі для тестування
    
    Args:
        host: Хост емулятора
        port: Порт емулятора
        duration: Тривалість симуляції в секундах
    """
    import socket
    import json
    import time
    import math
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    print(f"Simulating moving target for {duration} seconds...")
    print("Press Ctrl+C to stop")
    
    start_time = time.time()
    
    try:
        while time.time() - start_time < duration:
            t = time.time() - start_time
            
            # Рух по колу
            x = 320 + int(150 * math.sin(t * 0.5))
            y = 320 + int(150 * math.cos(t * 0.5))
            
            command = {
                "target_x": x,
                "target_y": y,
                "detected": True,
                "confidence": 0.9
            }
            
            data = json.dumps(command).encode('utf-8')
            sock.sendto(data, (host, port))
            
            print(f"\rTarget at ({x:3d}, {y:3d})", end="")
            
            time.sleep(0.05)  # 20Hz update
            
    except KeyboardInterrupt:
        print("\nSimulation stopped")
    
    # Відправляємо сигнал втрати цілі
    lost_command = json.dumps({"detected": False}).encode('utf-8')
    sock.sendto(lost_command, (host, port))
    
    sock.close()
    print("Target simulation completed")