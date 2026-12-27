"""Пришелец поворачивается к собеседнику по шагам: лицом, вполоборота, боком, спиной."""
import arcade

PATH = "resources/persons/turn/"
STEP = 0.09  # секунд на шаг поворота
# позы по кругу: отрицательные — влево, положительные — вправо, ±3 — спиной
POSES = {-3: "back", -2: "left", -1: "q_left", 1: "q_right", 2: "right", 3: "back"}


def side_of(dx, dy):
    """Куда смотреть, если собеседник смещён на (dx, dy)."""
    if abs(dx) * 1.2 > abs(dy):
        return 2 if dx > 0 else -2
    if dy > 0:
        return 3 if dx > 0 else -3
    return 0


class Turner:
    def __init__(self, sprite, name, fidget):
        self.sprite, self.fidget, self.front = sprite, fidget, fidget.rest
        frames = {key: arcade.load_texture(f"{PATH}{name}_{key}.png") for key in set(POSES.values())}
        self.textures = {step: frames[key] for step, key in POSES.items()} | {0: self.front}
        self.step, self.left = 0, 0.0

    def wear(self, name):
        """Виды поворота в людском."""
        path = f"resources/persons/disguise/{name}_"
        frames = {key: arcade.load_texture(f"{path}{key}.png") for key in set(POSES.values())}
        self.front = self.fidget.rest = arcade.load_texture(f"{path}idle.png")
        self.textures = {step: frames[key] for step, key in POSES.items()} | {0: self.front}
        self.fidget.steps = [(self.front, seconds) for _, seconds in self.fidget.steps]
        self.step = 0

    def update(self, delta_time, look_at=None):
        """look_at — куда смотреть (точка мира); None — отвернуться обратно и заняться своим."""
        target = side_of(look_at[0] - self.sprite.center_x, look_at[1] - self.sprite.center_y) if look_at else 0
        if target == self.step:
            if not self.step:
                self.fidget.update(delta_time)
            return
        self.left -= delta_time
        if self.left <= 0:
            self.step += 1 if target > self.step else -1
            self.sprite.texture, self.left = self.textures[self.step], STEP
