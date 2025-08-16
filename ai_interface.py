#!/usr/bin/env python3
"""
ai_interface.py - Інтерфейс для комунікації з ШІ
"""

import socket
import json
import logging
import numpy as np
from typing import Dict, Tuple, Callable

logger = logging.getLogger(__name__)


class AIInterface:
    """Інтерфейс для прийому команд від ШІ"""
    
    def __init__(self, port: int = 5555):
        """
        Ініціалізація інтерфейсу
        
        Args:
            port: UDP порт для прийому команд
        """
        self.port = port
        self.socket = None
        self.running = False
        
        # Колбеки для обробки команд
        self.on_target_detected = None
        self.on_target_lost = None
        self.on_action_command = None
        self.on_tracking_toggle = None
    
    def start(self):
        """Запуск прослуховування порту"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("0.0.0.0", self.port))
        self.socket.settimeout(1.0)
        self.running = True
        logger.info(f"AI interface listening on port {self.port}")
    
    def stop(self):
        """Зупинка інтерфейсу"""
        self.running = False
        if self.socket:
            self.socket.close()
            self.socket = None
    
    def receive_command(self) -> Dict:
        """
        Отримати команду від ШІ
        
        Returns:
            Dict з командою або None якщо timeout
        """
        if not self.socket or not self.running:
            return None
        
        try:
            data, addr = self.socket.recvfrom(4096)
            return self._parse_data(data)
        except socket.timeout:
            return None
        except Exception as e:
            logger.error(f"Error receiving command: {e}")
            return None
    
    def _parse_data(self, data: bytes) -> Dict:
        """
        Парсинг даних від ШІ
        
        Args:
            data: Сирі байти
            
        Returns:
            Dict з розпарсеною командою
        """
        try:
            # Спробуємо JSON
            try:
                return json.loads(data.decode('utf-8'))
            except json.JSONDecodeError:
                # Можливо це текстова команда
                return self._parse_text_command(data.decode('utf-8').strip())
        except Exception as e:
            logger.error(f"Error parsing data: {e}")
            return None
    
    def _parse_text_command(self, text: str) -> Dict:
        """
        Парсинг текстових команд (TARGET, AA_SYS, etc)
        
        Args:
            text: Текстова команда
            
        Returns:
            Dict з розпарсеною командою
        """
        parts = text.split()
        if not parts:
            return None
        
        cmd_type = parts[0].upper()
        
        if cmd_type == "TARGET" and len(parts) >= 3:
            try:
                x, y = int(parts[1]), int(parts[2])
                if x >= 0 and y >= 0:
                    return {
                        'target_x': x,
                        'target_y': y,
                        'detected': True,
                        'confidence': 0.9
                    }
                else:
                    return {'detected': False}
            except ValueError:
                pass
        
        elif cmd_type == "AA_SYS" and len(parts) >= 2:
            try:
                enabled = int(parts[1]) == 1
                return {'tracking_enabled': enabled}
            except ValueError:
                pass
        
        elif cmd_type in ["ARM", "DISARM", "TAKEOFF", "LAND"]:
            return {'action': cmd_type}
        
        return None
    
    def process_command(self, command: Dict):
        """
        Обробка команди через відповідні колбеки
        
        Args:
            command: Розпарсена команда
        """
        if not command:
            return
        
        # Обробка виявлень від SegmentationEngine
        if 'detections' in command:
            self._process_detections(command['detections'])
        
        # Проста позиція цілі
        elif 'target_x' in command and 'target_y' in command:
            if command.get('detected', False):
                if self.on_target_detected:
                    self.on_target_detected(
                        command['target_x'],
                        command['target_y'],
                        command.get('confidence', 0.5)
                    )
            else:
                if self.on_target_lost:
                    self.on_target_lost()
        
        # Втрата цілі
        elif 'detected' in command and not command['detected']:
            if self.on_target_lost:
                self.on_target_lost()
        
        # Перемикання слідкування
        elif 'tracking_enabled' in command:
            if self.on_tracking_toggle:
                self.on_tracking_toggle(command['tracking_enabled'])
        
        # Команди дій
        elif 'action' in command:
            if self.on_action_command:
                self.on_action_command(command['action'])
    
    def _process_detections(self, detections: list):
        """
        Обробка списку виявлень
        
        Args:
            detections: Список виявлених об'єктів
        """
        if not detections:
            if self.on_target_lost:
                self.on_target_lost()
            return
        
        # Знаходимо найближчу ціль до центру
        # Припускаємо центр екрану 320x320 для 640x640
        screen_center = (320, 320)
        
        best_target = min(
            detections,
            key=lambda d: np.linalg.norm([
                d['center'][0] - screen_center[0],
                d['center'][1] - screen_center[1]
            ])
        )
        
        if self.on_target_detected:
            self.on_target_detected(
                best_target['center'][0],
                best_target['center'][1],
                best_target.get('confidence', 0.5)
            )
    
    def set_callbacks(self,
                      on_target_detected: Callable = None,
                      on_target_lost: Callable = None,
                      on_action_command: Callable = None,
                      on_tracking_toggle: Callable = None):
        """
        Встановлення колбеків для обробки команд
        
        Args:
            on_target_detected: Функція (x, y, confidence)
            on_target_lost: Функція ()
            on_action_command: Функція (action)
            on_tracking_toggle: Функція (enabled)
        """
        self.on_target_detected = on_target_detected
        self.on_target_lost = on_target_lost
        self.on_action_command = on_action_command
        self.on_tracking_toggle = on_tracking_toggle