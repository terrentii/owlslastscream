import arcade
from src.dialogue import LINES, TALK_RANGE, Dialogue
from src.camps import MISSION, TECH, URK_PLACE, Camps
from src.forest import Forest
from src.hub import Hub
from src.idle import Fidget
from src.lamps import make_lamps, positions
from src.light import Light
from src.minimap import Minimap
from src.pixel import WORLD_SCALE
from src.quest import SIGNAL_PLACE, MapQuest
from src.ui import EDGE, PANEL, TEXT, pixel_panel, pixel_text
from src.turn import Turner
from src.settings import settings
from src.windows.world_view import WorldView
from src.animations.RunningAlien import RunningAlien
import random
import math
import json
import os
import time

class GameView(WorldView):
    def __init__(self, window, player_position=None):
        super().__init__()
        self.window = window
        self.save_file = "saves/forest_save.json"
        self.last_save_time = 0
        self.save_interval = 20  # seconds
        self.dialogue_active = False
        self.dialogue_text = ""
        
        # Позиция игрока
        self.player_position = player_position or self.load_save() or {'x': settings.width // 2, 'y': settings.height // 2}
        
        # Сюжетные фазы
        self.story_phases = self.load_story_phases()

        self.paused = False
        self.quest = MapQuest(self)
        self.dialogue = Dialogue(window)
        self.hub = Hub(window, self.quest)

        tile = arcade.load_texture('resources/pixel/snow.png')
        self.bg_list = arcade.SpriteList()
        step = tile.width * WORLD_SCALE
        for i in range(-5, 5):
            for j in range(-5, 5):
                snow = arcade.Sprite(tile, scale=WORLD_SCALE)
                snow.center_x, snow.center_y = 639 + (i + 0.5) * step, 360 + (j + 0.5) * step
                self.bg_list.append(snow)

        # Настройка камеры
        self.camera = arcade.camera.Camera2D()
        self.camera.use()
        self.camera.zoom = 0.75

        # Настройка пришельца
        self.alien_list = arcade.SpriteList()
        self.alien = RunningAlien(scale=WORLD_SCALE)
        self.alien.center_x = self.player_position['x']
        self.alien.center_y = self.player_position['y']
        self.alien_list.append(self.alien)
        
        # Стрелка
        self.arrow_list = arcade.SpriteList()
        self.arrow = arcade.Sprite('resources/pixel/arrow.png')
        self.arrow.scale = WORLD_SCALE
        self.arrow.center_x = self.alien.center_x
        self.arrow.center_y = self.alien.center_y + 400
        self.arrow.alpha = 0
        self.arrow_list.append(self.arrow)
        
        # Флаг для отображения стрелки
        self.show_arrow = self.story_phases.get("map") == "scout"
        self.arrow.alpha = 255 if self.show_arrow else 0

        # Настройки spaceship
        spaceship_texture = arcade.load_texture('resources/pixel/spaceship.png')
        self.spaceship = arcade.Sprite(scale=WORLD_SCALE)
        self.buildings_list = arcade.SpriteList()
        self.spaceship.texture = spaceship_texture
        self.spaceship.center_x = 0
        self.spaceship.center_y = 0
        self.buildings_list.append(self.spaceship)

        # Настройка Ness
        self.ness = arcade.Sprite('resources/persons/alien_ness/ness_small.png', scale=WORLD_SCALE)
        ness_center_x = settings.width // 2 + 100
        ness_center_y = settings.height // 4

        self.ness.center_x = ness_center_x
        self.ness.center_y = ness_center_y
        self.npc_list = arcade.SpriteList()
        self.npc_list.append(self.ness)

        # Настройка пришельца sor
        self.sor = arcade.Sprite('resources/persons/alien_sor/sor_light.png', scale=WORLD_SCALE)
        self.sor.center_x = settings.width // 2 - 150
        self.sor.center_y = settings.height // 4 + 500
        self.npc_list.append(self.sor)

        # Урк, охрана: стоит в лагере миссии
        self.urk = arcade.Sprite('resources/persons/alien_urk/small/suit_idle0.png', scale=WORLD_SCALE)
        self.urk.position = URK_PLACE[0], URK_PLACE[1] + 72
        self.npc_list.append(self.urk)
        self.turners = {name: Turner(sprite, name, Fidget(sprite, name))
                        for name, sprite in (("urk", self.urk), ("sor", self.sor), ("ness", self.ness))}

        # Фонарики
        keep_clear = [(0, 0), (-240, 0), (240, 0), self.ness.position, self.sor.position, (settings.width // 2, settings.height // 2)]
        spots = positions((settings.width // 2, settings.height // 2), keep_clear)
        # у лагерей свой свет: общие фонарики не ставим рядом
        self.torch_list = make_lamps([p for p in spots if min(math.dist(p, TECH), math.dist(p, MISSION)) > 700])
        # Знак у выхода в город и лес вокруг
        self.sign = arcade.Sprite('resources/pixel/sign.png', scale=WORLD_SCALE)
        self.sign.center_x, self.sign.center_y = 5190, 480
        keep = [(0, 0, 500), (*self.ness.position, 300), (*self.sor.position, 300), (*self.urk.position, 300), (*TECH, 600), (*MISSION, 600),
                (settings.width // 2, settings.height // 2, 300),
                *((lamp.center_x, lamp.bottom, 220) for lamp in self.torch_list)]
        self.forest = Forest(keep)

        self.camps = Camps()
        self.minimap = Minimap(window.ctx, [("ship", (0, 0)), ("tech", TECH), ("mission", MISSION),
                                        ("signal", SIGNAL_PLACE)])
        self.clock = 0.0
        self.torch_lights = [Light(lamp.center_x, lamp.bottom, lamp.height * 0.85) for lamp in self.torch_list]
        self.lighting.lights = [*self.torch_lights, *self.camps.lights]
        # корабль, стойки и лагеря заслоняют луну и свет
        self.lighting.casters = [self.spaceship, self.sign, *self.torch_list, *self.camps.props.values()]
        self.lighting.solids = [self.spaceship, *self.camps.solids]

        # коллизия для spaceship
        self.spaceship.width = spaceship_texture.width * WORLD_SCALE
        self.spaceship.height = spaceship_texture.height * WORLD_SCALE


        # сохранение могло остаться в чаще или внутри корабля: вывести игрока на открытое место
        if not self.walkable(self.alien.center_x, self.alien.bottom):
            self.alien.position = settings.width // 2, settings.height // 2
        while arcade.check_for_collision_with_list(self.alien, self.buildings_list):
            self.alien.center_x += 32

        # Управление
        self.left_pressed = False
        self.right_pressed = False
        self.up_pressed = False
        self.down_pressed = False

    def draw_world(self):
        canvas = self.window.pixels
        self.bg_list.draw(pixelated=True)
        self.camps.ground.draw(pixelated=True)
        (left, bottom), (width, height) = self._frame()
        right, top = left + width * WORLD_SCALE, bottom + height * WORLD_SCALE
        trees = self.forest.visible(left, bottom, right, top)
        self.draw_night(self.ness, self.sor, self.urk, *(tree for tree in trees if tree.shadow))
        # всё стоящее по порядку от дальнего к ближнему; кто ниже героя, тот перед ним
        things = [t for t in (self.spaceship, self.ness, self.sor, self.urk, self.sign, *self.torch_list,
                              *self.camps.props.values())
                  if left - 500 < t.center_x < right + 500 and bottom - 500 < t.center_y < top + 500]
        things = sorted(trees + things, key=lambda t: -t.bottom)
        feet = self.alien.bottom
        self.draw_figures(*(t for t in things if t.bottom >= feet))
        canvas.layer("front")
        hero = ((self.alien.center_x - left) / WORLD_SCALE, (self.alien.center_y - bottom) / WORLD_SCALE, 34.0)
        self.draw_figures(*(t for t in things if t.bottom < feet), fade=(self.spaceship,), hole=hero)

    def partner(self):
        """Кто из команды стоит рядом (или None)."""
        distance, name = min((arcade.get_distance_between_sprites(self.alien, turner.sprite), name)
                             for name, turner in self.turners.items())
        return name if distance < TALK_RANGE else None

    def interact(self):
        """E: вести разговор дальше, начать его или сесть за компьютер."""
        if self.dialogue.who:
            self.dialogue.advance()
            if not self.dialogue.who:
                self.after_talk("ness")
        elif who := self.partner():
            lines = [("ness", line) for line in self.quest.talk()] if who == "ness" else LINES[who]
            self.dialogue.above = self.turners[who].sprite.center_y < self.alien.center_y - 40
            self.dialogue.open(who, lines)
        elif self.quest.near(self.alien.position):
            self.hub.show()
            self.left_pressed = self.right_pressed = self.up_pressed = self.down_pressed = False

    def after_talk(self, who):
        if who == "ness" and self.quest.stage == "scout":  # Несс отправил к сигналу
            self.show_arrow = True
            self.arrow.alpha = 255

    def update_talk(self, delta_time):
        """Отошёл — разговор окончен."""
        if self.dialogue.who and self.partner() != self.dialogue.who:
            self.after_talk(self.dialogue.who)
            self.dialogue.close()
        self.dialogue.update(delta_time)

    def on_mouse_motion(self, x, y, dx, dy):
        if self.hub.open and not self.paused:
            self.hub.mouse(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        if self.hub.open and not self.paused and button == arcade.MOUSE_BUTTON_LEFT:
            self.hub.mouse(x, y, pressed=True)

    def walkable(self, x, y):
        return self.forest.free(x, y) and self.camps.free(x, y)

    def draw_hud(self, w, h):
        if self.quest.mapped:
            self.minimap.frame(w, h)
        self.quest.draw(w, h, self.alien.position)
        prompt = None
        if not (self.dialogue.who or self.hub.open or self.quest.notice):
            prompt = "E — поговорить" if self.partner() else \
                "E — компьютер" if self.quest.near(self.alien.position) else None
        if prompt:
            pixel_panel(w // 2, 24, 100, 15, PANEL, EDGE)
            pixel_text(prompt, w // 2, 24, TEXT).draw()

    def draw_overlay(self, canvas):
        if self.paused:
            return
        if self.hub.open:
            self.hub.draw()
            return
        if self.quest.mapped:
            self.minimap.draw(canvas, self.alien.position, self.clock)
        self.dialogue.draw()

    def on_update(self, delta_time):
        if self.paused:
            return
            
        # Обновление снежинок
        
        # Автоматическое сохранение
        self.auto_save(delta_time)

        # скорость по оси X
        self.alien.change_x = 0
        if self.left_pressed and not self.right_pressed:
            self.alien.change_x = -settings.PLAYER_SPEED
        elif self.right_pressed and not self.left_pressed:
            self.alien.change_x = settings.PLAYER_SPEED

        # скорость по оси Y
        self.alien.change_y = 0
        if self.up_pressed and not self.down_pressed:
            self.alien.change_y = settings.PLAYER_SPEED
        elif self.down_pressed and not self.up_pressed:
            self.alien.change_y = -settings.PLAYER_SPEED

        self.quest.update(delta_time)
        if self.hub.open or self.quest.busy:  # за компьютером герой стоит
            self.alien.change_x = self.alien.change_y = 0

        # Обновление позиций
        self.clock += delta_time
        self.camps.update(delta_time, self.alien.position)
        self.lighting.lights = [*self.torch_lights, *self.camps.lights]
        for name, turner in self.turners.items():  # собеседник смотрит на героя
            turner.update(delta_time, self.alien.position if self.dialogue.who == name else None)
        start_x, start_y = self.alien.position
        self.alien_list.update()
        self.alien.update_animation(delta_time)
        # лес и стволы: по осям порознь, чтобы вдоль кромки скользить, а не застревать
        feet = self.alien.bottom - self.alien.center_y + 4
        x, y = self.alien.position
        if not self.walkable(x, y + feet):
            if self.walkable(x, start_y + feet):
                self.alien.center_y = start_y
            elif self.walkable(start_x, y + feet):
                self.alien.center_x = start_x
            else:
                self.alien.position = start_x, start_y
        
        # Проверка перехода в городскую локацию
        if self.alien.center_x > 5230 and 110 <= self.alien.center_y <= 420:
            self.window.switch_view("city")

        self.update_talk(delta_time)

        # коллизия с spaceship
        if arcade.check_for_collision_with_list(self.alien, self.buildings_list):
            self.alien.center_x -= self.alien.change_x
            self.alien.center_y -= self.alien.change_y

        # коллизия с Ness
        if arcade.check_for_collision(self.alien, self.ness):
            self.alien.center_x -= self.alien.change_x
            self.alien.center_y -= self.alien.change_y

        if arcade.check_for_collision(self.alien, self.urk):
            self.alien.center_x -= self.alien.change_x
            self.alien.center_y -= self.alien.change_y

        if arcade.check_for_collision(self.alien, self.sor):
            self.alien.center_x -= self.alien.change_x
            self.alien.center_y -= self.alien.change_y
        self.window.snow.update(delta_time, self.alien.position, 1 / WORLD_SCALE)

        # обновляем позицию стрелки над головой пришельца
        if self.show_arrow:
            self.arrow.center_x = self.alien.center_x
            self.arrow.center_y = self.alien.center_y + 70

        target_x = 5580
        target_y = 385
        
        # угол между текущей позицией пришельца и целью
        dx = target_x - self.alien.center_x
        dy = target_y - self.alien.center_y
        angle = math.degrees(math.atan2(dy, dx))

        self.arrow.angle = -angle + 90

    def on_key_press(self, key, modifiers):
        """Обработка нажатия клавиш"""
        if key == arcade.key.Q and self.paused:
            self.save_game()
            self.window.switch_view("menu")
        elif self.hub.open and not self.paused:
            self.hub.key(key)
        elif key == arcade.key.ESCAPE:
            self.paused = not self.paused


        elif key == arcade.key.P:
            self.delete_save()
        elif key == arcade.key.E and not self.paused:
            self.interact()

        elif key == arcade.key.LEFT or key == arcade.key.A:
            self.left_pressed = True
        elif key == arcade.key.RIGHT or key == arcade.key.D:
            self.right_pressed = True
        elif key == arcade.key.UP or key == arcade.key.W:
            self.up_pressed = True
        elif key == arcade.key.DOWN or key == arcade.key.S:
            self.down_pressed = True

    def on_key_release(self, key, modifiers):
        """Обработка отпускания клавиш"""
        if key == arcade.key.LEFT or key == arcade.key.A:
            self.left_pressed = False
        elif key == arcade.key.RIGHT or key == arcade.key.D:
            self.right_pressed = False
        elif key == arcade.key.UP or key == arcade.key.W:
            self.up_pressed = False
        elif key == arcade.key.DOWN or key == arcade.key.S:
            self.down_pressed = False
        elif key == arcade.key.P:
            self.delete_save()

    def save_game(self):
        save_data = {
            'player_position': {
                'x': self.alien.center_x,
                'y': self.alien.center_y
            },
            'story_phases': self.story_phases,
            'timestamp': time.time()
        }
        os.makedirs(os.path.dirname(self.save_file), exist_ok=True)
        with open(self.save_file, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)
        print(f"Сохранение создано: X={self.alien.center_x}, Y={self.alien.center_y}")

    def load_save(self):
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    save_data = json.load(f)
                    return save_data.get('player_position')
        except Exception as e:
            print(f"Failed to load save: {e}")
        return None
        
    def load_story_phases(self):
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    save_data = json.load(f)
                    return save_data.get('story_phases', {})
        except Exception as e:
            print(f"Failed to load story phases: {e}")
        return {}

    def auto_save(self, delta_time):
        self.last_save_time += delta_time
        if self.last_save_time >= self.save_interval:
            self.save_game()
            self.last_save_time = 0

    def delete_save(self):
        if os.path.exists(self.save_file):
            os.remove(self.save_file)

            self.story_phases = {}

            self.alien.center_x = settings.width // 2
            self.alien.center_y = settings.height // 2
