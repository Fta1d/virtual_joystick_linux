#!/usr/bin/env python3
"""
pid_controller.py - PID контролер для плавного управління
"""

import time
import numpy as np

class PIDController:
    """PID контролер для плавного управління дроном"""
    
    def __init__(self, kp: float, ki: float, kd: float):
        """
        Ініціалізація PID контролера
        
        Args:
            kp: Пропорційний коефіцієнт
            ki: Інтегральний коефіцієнт
            kd: Диференціальний коефіцієнт
        """
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.last_error = 0
        self.integral = 0
        self.last_time = time.time()
        self.integral_limit = 1.0
    
    def update(self, error: float) -> float:
        """
        Обчислення корекції за PID алгоритмом
        
        Args:
            error: Поточна похибка
            
        Returns:
            float: Значення корекції
        """
        current_time = time.time()
        dt = current_time - self.last_time
        
        if dt > 0:
            # Пропорційна складова
            p = self.kp * error
            
            # Інтегральна складова з обмеженням
            self.integral = np.clip(
                self.integral + error * dt, 
                -self.integral_limit, 
                self.integral_limit
            )
            i = self.ki * self.integral
            
            # Диференціальна складова
            d = self.kd * (error - self.last_error) / dt
            
            # Оновлюємо попередні значення
            self.last_error = error
            self.last_time = current_time
            
            return p + i + d
        return 0
    
    def reset(self):
        """Скидання PID контролера"""
        self.last_error = 0
        self.integral = 0
        self.last_time = time.time()