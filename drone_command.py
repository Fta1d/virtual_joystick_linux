#!/usr/bin/env python3
"""
drone_command.py - Структури даних та команди для дрона
"""

from dataclasses import dataclass

@dataclass
class DroneCommand:
    """Команди управління дроном"""
    throttle: float  # Газ (0-1)
    yaw: float      # Рискання (-1 до 1)
    pitch: float    # Тангаж (-1 до 1)
    roll: float     # Крен (-1 до 1)
    arm: bool       # Озброєння моторів
    mode: str       # Режим польоту (ACRO, ANGLE, HORIZON)
