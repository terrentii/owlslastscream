"""Экран магазина: тот же вид и ходьба, что снаружи, только комнаты в разрезе. Правила — `src/shop.py`."""
import arcade

from src import help
from src.dialogue import Dialogue
from src.pixel import draw_texture
from src.shop import BASE, DRESS, DRESS_TIME, ITEMS, PROPS, SCRIPT, WARDROBE, WIDTH, Shop
from src.ui import ACCENT, EDGE, PANEL, TEXT, pixel_panel, pixel_text

ART, PERSONS = "resources/shop/", "resources/persons/"
FRONT = {"urk": "alien_urk/small/suit_idle0", "sor": "alien_sor/sor_light", "ness": "alien_ness/ness_small",
         "hero": "steady_alien_spacesuit_right-export"}
BOTTOM, TOP = -110, 340


def load(path):
    return arcade.load_texture(f"{PERSONS}{path}.png")


def outfit(name, dressed):
    """Виды персонажа в скафандре или в людском: front, left, right, back, walk_left, walk_right."""
    if name == "hero":
        if dressed:
            run = {way: [load(f"disguise/hero_{way}{n}") for n in range(18)] for way in ("left", "right")}
            front = load("disguise/hero_idle")
        else:
            run = {way: [load(f"alien_in_spacesuit/light/{kind}{n}") for n in range(1, 19)]
                   for way, kind in (("left", "left"), ("right", "run"))}
            front = load(FRONT[name])
        return {"front": front, "walk_left": run["left"], "walk_right": run["right"]}
    count = 18 if name == "urk" else 8
    views = {view: load(f"disguise/{name}_{view}" if dressed else f"turn/{name}_{view}")
             for view in ("left", "right", "back")}
    views["front"] = load(f"disguise/{name}_idle" if dressed else FRONT[name])
    prefix = f"disguise/{name}_walk_" if dressed else f"walk/{name}_"
    for way in ("left", "right"):
        views[f"walk_{way}"] = [load(f"{prefix}{way}{n}") for n in range(count)]
    return views


class ShopView(arcade.View):
    def __init__(self, window, game):
        super().__init__(window)
        self.game = game
        saved = game.story_phases.get("shop", {})
        self.shop = Shop(saved.get("dressed", False), saved.get("found", ()))
        self.dialogue = Dialogue(window)
        self.level = arcade.load_texture(f"{ART}level.png")
        self.dark = arcade.load_texture(f"{ART}dark.png")
        self.items = {name: arcade.load_texture(f"{ART}{name}.png") for name in ITEMS}
        self.furniture = {name: arcade.load_texture(f"{ART}{name}.png") for name, *_ in PROPS}
        self.looks = {(name, dressed): outfit(name, dressed)
                      for name in ("hero", "urk", "sor", "ness") for dressed in (False, True)}
        self.keys = set()
        self.time, self.walked, self.paused = 0.0, 0.0, False
        self.eye = None  # куда смотрит камера: догоняет героя плавно

    def on_show_view(self):
        self.keys = set()

    def talk(self, key):
        self.dialogue.above = self.shop.position()[1] < 80  # внизу панель не должна закрывать героя
        self.dialogue.open(SCRIPT[key][0][0], SCRIPT[key])

    def remember(self):
        self.game.story_phases["shop"] = {"dressed": self.shop.dressed, "found": sorted(self.shop.found)}
        self.game.save_game()

    def on_update(self, delta_time):
        if self.paused:
            return
        self.time += delta_time
        shop, k, held = self.shop, arcade.key, self.keys
        mx = bool(held & {k.D, k.RIGHT}) - bool(held & {k.A, k.LEFT})
        my = bool(held & {k.W, k.UP}) - bool(held & {k.S, k.DOWN})
        was = shop.dressed
        said = shop.update(delta_time, mx, my)
        if shop.dressed != was:
            self.remember()
        if said:
            self.talk(said)
        self.walked += delta_time
        x, y = shop.position()
        eye = self.eye or (x, y)
        k_ = min(1.0, delta_time * 8)
        self.eye = eye[0] + (x - eye[0]) * k_, eye[1] + (y - eye[1]) * k_
        self.dialogue.update(delta_time)

    def interact(self):
        if self.dialogue.who:
            self.dialogue.advance()
            return
        if self.shop.dressing is not None:  # пропустить до следующего
            self.shop.dressing = (int(self.shop.dressing / DRESS_TIME) + 1) * DRESS_TIME
            return
        found = len(self.shop.found)
        result = self.shop.use()
        if len(self.shop.found) != found:
            self.remember()
        if result == "leave_early":
            self.talk("leave_early")
        elif result == "leave":
            self.remember()
            self.game.leave_shop()

    def on_key_press(self, key, modifiers):
        if self.paused:
            if key == arcade.key.ESCAPE:
                self.paused = False
            elif key == arcade.key.Q:
                self.remember()
                self.window.switch_view("menu")
        elif key == arcade.key.ESCAPE:
            self.paused = True
        elif key == arcade.key.E:
            self.interact()
        else:
            self.keys.add(key)

    def on_key_release(self, key, modifiers):
        self.keys.discard(key)

    def camera(self, w, h):
        x, y = self.eye or self.shop.position()
        left = max(0.0, min(WIDTH - w, x - w / 2)) if w < WIDTH else (WIDTH - w) / 2
        bottom = max(BOTTOM, min(TOP - h, y - h * 0.34))
        return round(left), round(bottom)

    # ---------- кто и что стоит на полу ----------
    def mate_look(self, mate):
        """(картинка, насколько приподнят) для позы спутника."""
        views = self.looks[mate.name, self.shop.dressed]
        if mate.walking:
            frames = views["walk_right" if mate.facing > 0 else "walk_left"]
            return frames[int(self.walked * len(frames) * 0.8) % len(frames)], 0
        if mate.pose == "rummage":    # роется: спиной к нам, то наклонится, то выпрямится
            return views["back"], -2 if int(self.walked * 3 + len(mate.name)) % 3 == 0 else 0
        if mate.pose == "sit":        # сидит на ящике: ноги не видны
            front = views["front"]
            return front.crop(0, 0, front.width, front.height - 9), 17
        return views[mate.pose if mate.pose in ("left", "right") else "front"], 0

    def hero_look(self):
        views = self.looks["hero", self.shop.dressed]
        if not self.shop.moving:
            return views["front"]
        frames = views["walk_right" if self.shop.facing > 0 else "walk_left"]
        return frames[int(self.walked * 24) % len(frames)]

    def on_draw(self):
        canvas = self.window.pixels
        with canvas.frame():
            w, h = canvas.size
            cx, cy = self.camera(w, h)
            shop = self.shop
            arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (20, 16, 26, 255))
            draw_texture(self.level, WIDTH // 2 - cx, (BOTTOM + TOP) // 2 - cy)

            def stand(texture, x, y, lift=0):
                arcade.draw_texture_rect(texture, arcade.LBWH(round(x - cx) - texture.width // 2,
                                                              round(y + lift - cy), texture.width,
                                                              texture.height), pixelated=True)

            def shadow(x, y, wide):
                arcade.draw_ellipse_filled(round(x - cx), round(y - cy) + 1, wide, 5, (10, 8, 20, 110))

            things = []  # (высота подножия, что сделать): дальнее рисуется раньше
            for name, floor, x, d in PROPS:
                things.append((BASE[floor] + d, lambda t=self.furniture[name], x=x, y=BASE[floor] + d:
                               (shadow(x, y, t.width), stand(t, x, y))))
            for mate in shop.mates:
                texture, lift = self.mate_look(mate)
                things.append((mate.y - 0.5, lambda t=texture, x=mate.x, y=mate.y, lift=lift:
                               (shadow(x, y, 18), stand(t, x, y, lift))))
            x, y = shop.position()
            things.append((y - 1, lambda x=x, y=y: (shadow(x, y, 18), stand(self.hero_look(), x, y))))
            for _, draw in sorted(things, key=lambda item: -item[0]):
                draw()
            for name, (floor, x, up, _) in ITEMS.items():
                if name not in shop.found:
                    y = BASE[floor] + up + (2 if int(self.time * 2) % 2 else 0)
                    stand(self.items[name], x, y + 4)
                    draw_texture(self.items[name], x - cx, y + 12 - cy)
            draw_texture(self.dark, WIDTH // 2 - cx, (BOTTOM + TOP) // 2 - cy)
            self.draw_hud(w, h, cx, cy)
            if shop.dressing is not None:
                self.draw_dressing(w, h)
            if self.paused:
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (0, 0, 0, 160))
                pixel_text("Esc — продолжить   ·   Q — в меню", w // 2, h // 2, TEXT).draw()
            if help.KEY in self.keys:
                help.draw(w, h)
            self.window.draw_fps()
        if not self.paused and help.KEY not in self.keys:
            self.dialogue.draw()

    def draw_hud(self, w, h, cx, cy):
        shop = self.shop
        goal = "Найти, где переодеться" if not shop.dressed else \
            f"Собрать записи: {len(shop.found)}/{len(ITEMS)}" if len(shop.found) < len(ITEMS) else "Уходим: дверь в зале"
        pixel_panel(w // 2, h - 10, 160, 14, PANEL, EDGE)
        pixel_text(goal, w // 2, h - 10, ACCENT).draw()
        action, stair = shop.action(), shop.stair_here()
        text = None
        if action and not self.dialogue.who:
            text = {"dress": "E — переодеться", "leave": "E — уходим"}.get(action[0]) \
                or f"E — взять: {ITEMS[action[1]][3]}"
        elif stair and not self.dialogue.who:
            text = "S — спуститься по лестнице" if stair[1] == "down" else "W — подняться по лестнице"
        if text:
            pixel_panel(w // 2, 10, len(text) * 5 + 16, 14, PANEL, EDGE)
            pixel_text(text, w // 2, 10, TEXT).draw()
        elif self.time < 12:
            pixel_text("WASD — ходить · S/W у лестницы — вниз и вверх · E — действие", w // 2, 8, EDGE).draw()
        floor, x = WARDROBE
        if not shop.dressed and shop.near(floor, x, 110):
            pixel_text("▼", x - cx, BASE[floor] + 82 - cy, ACCENT).draw()

    def draw_dressing(self, w, h):
        """Кат-сцена: по очереди крупно, со вспышкой в момент смены одежды."""
        n = min(len(DRESS) - 1, int(self.shop.dressing / DRESS_TIME))
        name, caption = DRESS[n]
        part = (self.shop.dressing - n * DRESS_TIME) / DRESS_TIME
        arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (6, 8, 16, 235))
        front = self.looks[name, part > 0.4]["front"]
        arcade.draw_texture_rect(front, arcade.LBWH(w // 2 - front.width, h // 2 - front.height + 8,
                                                    front.width * 2, front.height * 2), pixelated=True)
        if 0.3 < part < 0.55:
            arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (230, 240, 255, int(220 * (1 - abs(part - 0.4) / 0.15))))
        pixel_panel(w // 2, 26, 220, 18, PANEL, EDGE, cut=4)
        pixel_text(caption, w // 2, 26, TEXT).draw()
        pixel_text("E — дальше", w - 34, 8, EDGE).draw()
