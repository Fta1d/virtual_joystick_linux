#!/usr/bin/env python3
"""
main.py - Головний файл для запуску TX12 емулятора
"""

import argparse
import sys
from tx12_emulator import TX12VirtualEmulator
from utils import (
    check_requirements, 
    setup_logging, 
    print_banner,
    print_help,
    test_virtual_joystick,
    send_test_command,
    simulate_moving_target
)


def main():
    """Головна функція"""
    parser = argparse.ArgumentParser(
        description="TX12 Virtual Joystick for FPV Simulators",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # Основні параметри
    parser.add_argument("--ai-port", type=int, default=5555,
                       help="Port for AI commands (default: 5555)")
    parser.add_argument("--screen-width", type=int, default=640,
                       help="Camera screen width (default: 640)")
    parser.add_argument("--screen-height", type=int, default=640,
                       help="Camera screen height (default: 640)")
    
    # Режими роботи
    parser.add_argument("--debug", action="store_true",
                       help="Enable debug logging")
    parser.add_argument("--check", action="store_true",
                       help="Check system requirements and exit")
    parser.add_argument("--help-full", action="store_true",
                       help="Show full help with examples")
    parser.add_argument("--test-joystick", action="store_true",
                       help="Test virtual joystick")
    
    # Тестові команди
    parser.add_argument("--send", type=str, metavar="CMD",
                       help="Send test command (arm, takeoff, land, target, etc)")
    parser.add_argument("--simulate", action="store_true",
                       help="Simulate moving target")
    parser.add_argument("--simulate-duration", type=int, default=30,
                       help="Duration of target simulation in seconds (default: 30)")
    
    args = parser.parse_args()
    
    # Налаштування логування
    setup_logging(args.debug)
    
    # Вивід банера
    print_banner()
    
    # Перевірка системи
    if args.check:
        sys.exit(0 if check_requirements() else 1)
    
    # Повна довідка
    if args.help_full:
        print_help()
        sys.exit(0)
    
    # Тест джойстика
    if args.test_joystick:
        success = test_virtual_joystick()
        sys.exit(0 if success else 1)
    
    # Відправка тестової команди
    if args.send:
        send_test_command(command_type=args.send)
        sys.exit(0)
    
    # Симуляція рухомої цілі
    if args.simulate:
        simulate_moving_target(duration=args.simulate_duration)
        sys.exit(0)
    
    # Запуск емулятора
    try:
        # Створюємо емулятор
        emulator = TX12VirtualEmulator(
            ai_port=args.ai_port,
            screen_width=args.screen_width,
            screen_height=args.screen_height
        )
        
        print(f"""
    Configuration:
    --------------
    AI Port: {args.ai_port}
    Screen: {args.screen_width}x{args.screen_height}
    Debug: {args.debug}
    
    Status:
    -------
    Starting emulator...
    Press Ctrl+C to stop
        """)
        
        # Запускаємо емулятор
        emulator.start()
        
    except KeyboardInterrupt:
        print("\n\nShutting down gracefully...")
        if 'emulator' in locals():
            emulator.stop()
        sys.exit(0)
    except Exception as e:
        print(f"\n Fatal error: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()