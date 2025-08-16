#!/usr/bin/env python3
"""
tx12_emulator.py - Основна логіка емулятора TX12 з фінальним виправленням конфлікту керування
"""

import time
import threading
import logging
import numpy as np
# Імпортуємо реальні класи з вашого проєкту
from drone_command import DroneCommand
from pid_controller import PIDController
from ai_interface import AIInterface
from virtual_joystick import VirtualJoystick

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class TX12VirtualEmulator:
    """Емулятор TX12 з віртуальним джойстиком"""
    
    def __init__(self, 
                 ai_port: int = 5555,
                 screen_width: int = 640,
                 screen_height: int = 640):
        """
        Ініціалізація емулятора
        """
        # Інтерфейси
        self.ai_interface = AIInterface(ai_port)
        self.joystick = VirtualJoystick()
        
        # Поточний стан
        self.current_command = DroneCommand(throttle=0.0, yaw=0.0, pitch=0.0, roll=0.0, arm=False, mode="ACRO")
        
        # Система станів для вирішення конфлікту
        self.control_mode = "MANUAL" 
        self.control_lock = threading.Lock()
        
        # Параметри
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.screen_center = (screen_width // 2, screen_height // 2)
        self.yaw_pid = PIDController(kp=0.6, ki=0.02, kd=0.15)
        self.pitch_pid = PIDController(kp=0.6, ki=0.02, kd=0.15)
        self.deadzone = 30
        self.tracking_enabled = False
        self.last_target_time = 0
        self.target_lost_timeout = 2.0
        self.flight_mode = "STABILIZE"
        self.target_altitude = 0.5
        self.altitude_hold = True
        self.running = False
        
        self._setup_callbacks()
    
    def _setup_callbacks(self):
        """Налаштування колбеків для AI інтерфейсу"""
        self.ai_interface.set_callbacks(
            on_target_detected=self._track_target,
            on_target_lost=self._on_target_lost,
            on_action_command=self._handle_action,
            on_tracking_toggle=self._toggle_tracking
        )
    
    def start(self):
        """Запуск емулятора"""
        if not self.joystick.is_available():
            logger.error("Virtual joystick not available! Aborting.")
            return

        self.running = True
        self.ai_interface.start()
        
        # Запуск потоків
        threading.Thread(target=self._ai_listener, daemon=True).start()
        threading.Thread(target=self._control_loop, daemon=True).start()
        threading.Thread(target=self._behavior_loop, daemon=True).start()
        threading.Thread(target=self._console_listener, daemon=True).start()
        
        logger.info(f"TX12 Virtual Emulator started on port {self.ai_interface.port}")
        logger.info("Virtual joystick active - connect your FPV simulator")
        
        print("\n=== Manual Control ===")
        print("Commands: calibrate, arm, disarm, takeoff, land, track on/off, help, status")
        
        try:
            while self.running:
                time.sleep(0.1)
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self):
        """Зупинка емулятора"""
        logger.info("Stopping TX12 Virtual Emulator...")
        self.running = False
        
        self.current_command = DroneCommand(throttle=0.0, yaw=0.0, pitch=0.0, roll=0.0, arm=False, mode="ACRO")
        
        if self.joystick:
            self.joystick.update(self.current_command)
            time.sleep(0.1)
            self.joystick.close()
        
        self.ai_interface.stop()
    
    def _ai_listener(self):
        """Прийом команд від ШІ"""
        while self.running:
            try:
                command = self.ai_interface.receive_command()
                if command:
                    self.ai_interface.process_command(command)
            except Exception as e:
                logger.error(f"Error in AI listener: {e}")
    
    def _track_target(self, x: int, y: int, confidence: float):
        """Слідкування за ціллю"""
        with self.control_lock:
            if self.control_mode != "AUTONOMOUS": return

        self.last_target_time = time.time()
        
        if self.tracking_enabled:
            self.flight_mode = "FOLLOW"
        
        error_x = x - self.screen_center[0]
        error_y = y - self.screen_center[1]
        
        if abs(error_x) < self.deadzone: error_x = 0
        if abs(error_y) < self.deadzone: error_y = 0
        
        norm_error_x = error_x / (self.screen_width / 2)
        norm_error_y = error_y / (self.screen_height / 2)
        
        yaw_correction = self.yaw_pid.update(norm_error_x)
        pitch_correction = self.pitch_pid.update(norm_error_y)
        
        self.current_command.yaw = np.clip(yaw_correction * confidence, -1, 1)
        self.current_command.pitch = np.clip(-pitch_correction * confidence, -1, 1)
        
        distance = np.sqrt(error_x**2 + error_y**2)
        self.current_command.roll = 0.3 * confidence if distance < self.deadzone * 2 else 0
    
    def _on_target_lost(self):
        """Втрата цілі"""
        with self.control_lock:
            if self.control_mode != "AUTONOMOUS": return

        if time.time() - self.last_target_time > self.target_lost_timeout:
            if self.flight_mode != "SEARCH":
                self.flight_mode = "SEARCH"
                logger.info("Target lost, entering search mode")
    
    def _toggle_tracking(self, enabled: bool):
        """Перемикання режиму слідкування"""
        self.tracking_enabled = enabled
        with self.control_lock:
            if enabled:
                self.control_mode = "AUTONOMOUS"
                self.flight_mode = "FOLLOW"
            else:
                self.control_mode = "MANUAL"
                self.flight_mode = "STABILIZE"
        logger.info(f"Tracking {'enabled' if enabled else 'disabled'}. Control mode set to: {self.control_mode}")
    
    def _handle_action(self, action: str):
        """Обробка команд дій"""
        action = action.upper()
        
        if action == "ARM":
            self.current_command.arm = True
            self.current_command.throttle = 0
            logger.info("Motors ARMED")
        elif action == "DISARM":
            self.current_command.arm = False
            self.current_command.throttle = 0
            logger.info("Motors DISARMED")
        elif action == "TAKEOFF":
            if self.current_command.arm:
                self.target_altitude = 0.6
                self.altitude_hold = True
                logger.info("Taking off...")
        elif action == "LAND":
            self.target_altitude = 0.2
            logger.info("Landing...")
            threading.Timer(3.0, lambda: setattr(self.current_command, 'arm', False)).start()
    
    def _behavior_loop(self):
        """Автономна поведінка"""
        while self.running:
            try:
                with self.control_lock:
                    if self.control_mode != "AUTONOMOUS":
                        time.sleep(0.1)
                        continue

                if not self.current_command.arm:
                    time.sleep(0.1)
                    continue
                
                if self.flight_mode == "SEARCH":
                    self.current_command.yaw = 0.2
                    self.current_command.pitch = 0
                    self.current_command.roll = 0
                elif self.flight_mode == "STABILIZE":
                    self.current_command.yaw *= 0.95
                    self.current_command.pitch *= 0.95
                    self.current_command.roll *= 0.95
                
                if self.altitude_hold and self.current_command.arm:
                    self.current_command.throttle = self.target_altitude
                
                time.sleep(0.05)
            except Exception as e:
                logger.error(f"Behavior error: {e}")
    
    def _control_loop(self):
        """Оновлення віртуального джойстика"""
        while self.running:
            try:
                # --- ГОЛОВНЕ ВИПРАВЛЕННЯ ---
                # Блокуємо цей потік, якщо йде калібрування,
                # щоб уникнути конфлікту команд.
                with self.control_lock:
                    if self.control_mode != "CALIBRATING":
                        self.joystick.update(self.current_command)
                
                time.sleep(0.02) # 50Hz
            except Exception as e:
                logger.error(f"Control loop error: {e}")
    
    def _console_listener(self):
        """Читання команд з консолі"""
        import sys
        
        while self.running:
            try:
                line = sys.stdin.readline().strip().lower()
                if not line: continue
                parts = line.split()
                if not parts: continue
                cmd = parts[0]
                
                if cmd == "calibrate":
                    with self.control_lock:
                        self.control_mode = "CALIBRATING"
                    self.joystick.run_calibration_sequence()
                    with self.control_lock:
                        self.control_mode = "MANUAL"
                    print("✓ Calibration finished. Control returned to MANUAL.")

                elif cmd in ["arm", "disarm", "takeoff", "land"]:
                    self._handle_action(cmd.upper())
                
                elif cmd == "track":
                    if len(parts) > 1:
                        enabled = parts[1] in ["on", "1", "true"]
                        self._toggle_tracking(enabled)
                    else:
                        print("Usage: track on/off")
                
                elif cmd in ["yaw", "pitch", "roll", "throttle"]:
                    with self.control_lock:
                        self.control_mode = "MANUAL"
                    if len(parts) > 1:
                        try:
                            value = float(parts[1])
                            if cmd == "throttle": setattr(self.current_command, cmd, max(0, min(1, value)))
                            else: setattr(self.current_command, cmd, max(-1, min(1, value)))
                            print(f"✓ Manual Control: {cmd.capitalize()} set to {value:.2f}")
                        except ValueError:
                            print(f"Invalid value for {cmd}.")
                    else:
                        print(f"Usage: {cmd} <value>")
                
                elif cmd == "mode":
                    if len(parts) > 1:
                        mode = parts[1].upper()
                        if mode in ["STABILIZE", "FOLLOW", "SEARCH"]:
                            self.flight_mode = mode
                            print(f"✓ Flight mode set to: {mode}")
                        else:
                            print("Available modes: stabilize, follow, search")
                    else:
                        print(f"Current flight mode: {self.flight_mode}")
                
                elif cmd in ["center", "reset"]:
                    with self.control_lock:
                        self.control_mode = "MANUAL"
                    self.current_command.yaw = 0
                    self.current_command.pitch = 0
                    self.current_command.roll = 0
                    print("✓ Sticks centered")
                
                elif cmd == "status":
                    print(f"Control Mode: {self.control_mode}")
                    print(f"Armed: {self.current_command.arm}, Flight Mode: {self.flight_mode}, Tracking: {self.tracking_enabled}")
                    print(f"T:{self.current_command.throttle:.2f} Y:{self.current_command.yaw:.2f} P:{self.current_command.pitch:.2f} R:{self.current_command.roll:.2f}")
                
                elif cmd == "help":
                    print("\n=== Commands ===")
                    print("  calibrate      - Run joystick calibration sequence for simulator")
                    print("  arm/disarm     - Arm/disarm motors")
                    print("  takeoff/land   - Auto takeoff/landing")
                    print("  track on/off   - Enable/disable AI tracking (sets control to AUTONOMOUS)")
                    print("  yaw/pitch/roll <-1..1>, throttle <0..1> (sets control to MANUAL)")
                    print("  center/reset   - Center all sticks (sets control to MANUAL)")
                    print("  mode <name>    - Set flight mode (stabilize, follow, search)")
                    print("  status         - Show current state")
                    print("  help           - Show this help\n")
                
                elif cmd in ["exit", "quit"]:
                    print("Use Ctrl+C to exit")
                else:
                    print(f"Unknown command: {cmd}. Type 'help' for commands")
                    
            except EOFError:
                break
            except Exception as e:
                logger.error(f"Console error: {e}")
