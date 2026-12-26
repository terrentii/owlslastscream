import os

import arcade

from src.window import GameWindow

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    """Запуск игры"""
    os.chdir(ROOT)  # все пути к ресурсам заданы от корня проекта
    window = GameWindow()
    window.switch_view("intro")
    arcade.run()


if __name__ == "__main__":
    main()
