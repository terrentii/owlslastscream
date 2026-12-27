"""Звуки пролога: речь на выдуманном языке (<кадр>_<номер>.wav) и эффекты.

Герой говорит горлом и носом (формантный синтез), компьютер пищит. Каждой букве свой звук,
поэтому одни и те же слова звучат похоже, а речь идёт ровно под печатающуюся строчку.

Запуск из корня проекта: .venv/bin/python -m scripts.make_voice
"""
import math
import os
import random
import struct
import wave

from src.prologue import COMPUTER, CPS, SCRIPT, runs, timings

OUT = "resources/audio/prologue/"
RATE = 22050
# настройки голоса героя
PITCH = 136      # основной тон, Гц: ниже — басовитее
THROAT = 0.93    # форманты: меньше 1 — горло крупнее, голос мужественнее
RASP = 1.0       # хрипотца: 0 — чистый голос
FRAME = 64  # как часто пересчитываются фильтры, в отсчётах
# рот и нос существа: (первая, вторая форманты, насколько открыт нос 0..1)
VOWELS = {"а": (620, 1050, .65), "о": (430, 1500, .7), "у": (300, 1150, .8), "э": (700, 1900, .45),
          "ы": (330, 750, .75), "и": (520, 2400, .5), "е": (360, 1700, .7), "ё": (800, 1400, .55),
          "ю": (250, 1900, .85), "я": (560, 800, .75)}
NASALS = {"м": (270, 900), "н": (280, 1600), "л": (360, 1300), "в": (320, 1000), "р": (450, 1300),
          "й": (280, 2100), "б": (250, 800), "д": (260, 1650), "г": (270, 1900), "ж": (300, 1500)}
CLICKS = {"п": 700, "т": 1900, "к": 1200, "ц": 2600, "ч": 2200}
HISS = {"с": 3800, "ш": 2300, "щ": 2900, "ф": 1600, "х": 1100, "з": 3200}


def cipher():
    """Какой звук стоит за буквой: гласные и согласные перемешаны внутри своих групп."""
    table = {}
    for group in ("".join(VOWELS), "".join([*NASALS, *CLICKS, *HISS])):
        shuffled = list(group)
        random.Random(3).shuffle(shuffled)
        table.update(zip(shuffled, shuffled[1:] + shuffled[:1]))  # ни одна буква не звучит собой
    return table


CIPHER = cipher()


def coefficients(frequency, width):
    """Резонанс горла или носа (фильтр из синтезатора Клатта)."""
    c = -math.exp(-math.tau * width / RATE)
    b = 2 * math.exp(-math.pi * width / RATE) * math.cos(math.tau * frequency / RATE)
    return 1 - b - c, b, c


def tone(out, start, length, voice, volume):
    """Добавляет в дорожку один звук."""
    first, count = int(start * RATE), int(length * RATE)
    for i in range(count):
        if first + i >= len(out):
            break
        k = i / count
        envelope = min(1.0, k * 8, (1 - k) * 5)
        out[first + i] += volume * envelope * voice(i / RATE, k)


def sound(char):
    """Буква -> (F1, F2, нос, голос, шум, частота шума)."""
    if char in VOWELS:
        f1, f2, nose = VOWELS[char]
        return f1, f2, nose, 1.0, 0.03, 1500
    if char in NASALS:
        return (*NASALS[char], 1.0, 0.75, 0.02, 1000)
    if char in CLICKS:
        return 300, 1400, 0.4, 0.0, 0.9, CLICKS[char]
    if char in HISS:
        return 350, 1500, 0.5, 0.15, 0.5, HISS[char]
    if char == " ":
        return 320, 1100, 0.8, 0.2, 0.0, 1000
    return 280, 1000, 0.8, 0.0, 0.0, 1000  # знаки препинания: пауза


def creature(text):
    """Речь героя: связки с дрожью -> нос -> горло и рот. Звуки перетекают друг в друга."""
    when, total = timings(text)
    letters = [(t + 0.1, char.lower()) for (char, _, _), t in zip(runs(text), when)]
    letters = [(t, CIPHER.get(c, c)) for t, c in letters if c not in "ъь"]
    rnd = random.Random(text)
    out = [0.0] * int((total + 0.4) * RATE)
    now = list(sound(" ")[:4]) + [0.0, 1000.0]  # то, что звучит сейчас: тянется к цели
    memory = [[0.0, 0.0] for _ in range(6)]
    index, phase, jitter, level = -1, 0.0, 0.0, 0.0
    loud, period = 1.0, 0  # сила очередного смыкания связок
    for start in range(0, len(out), FRAME):
        t = start / RATE
        while index + 1 < len(letters) and letters[index + 1][0] <= t:
            index += 1
        char = letters[index][1] if index >= 0 else " "
        age = t - letters[index][0] if index >= 0 else 0.0
        goal = list(sound(char))
        if char in CLICKS and age < 0.035:
            goal[4] = 0.0  # смычка перед щелчком
        elif char in CLICKS and age > 0.06 or char in ".,!?:;—" and age > 0.08:
            goal[3:5] = 0.0, 0.0
        for i, target in enumerate(goal):
            now[i] += (target - now[i]) * (0.55 if i in (3, 4) else 0.28)
        f1, f2, nose, voiced, breath, hiss = now
        jitter = 0.9 * jitter + rnd.uniform(-1.6, 1.6)
        # интонация: фраза понемногу опускается, слоги ходят вверх и вниз, в конце зевок вниз
        k = t / total
        pitch = (PITCH - 22 * k + 14 * math.sin(math.tau * 1.7 * t + 1.3 * math.sin(2.9 * t))
                 + 3 * math.sin(math.tau * 6.5 * t) + jitter * (1 + RASP) - 24 * max(0.0, k - 0.85) / 0.15)
        trill = 0.55 + 0.45 * math.sin(math.tau * 26 * t) if char == "р" else 1.0
        filters = [coefficients(270 * THROAT, 90), coefficients((270 + 420 * nose) * THROAT, 90),
                   coefficients(f1 * THROAT, 80 + 60 * nose), coefficients(f2 * THROAT, 110),
                   coefficients(2900 * THROAT, 260),
                   coefficients(hiss, hiss * 0.25)]
        for i in range(start, min(start + FRAME, len(out))):
            phase += pitch / RATE
            if phase >= 1.0:  # хрип: связки смыкаются неровно, через раз слабее
                phase -= 1.0
                period += 1
                loud = 1.0 - RASP * (0.22 * (period % 2) + 0.3 * rnd.random())
            level += 0.02 * (voiced - level)
            # импульс связок: мягкое открытие, резкое закрытие, чуть воздуха
            glottis = (3 * phase ** 2 - 2 * phase ** 3 if phase < 0.6 else max(0.0, 1 - (phase - 0.6) / 0.1)) - 0.33
            air = 0.05 + 0.22 * RASP * (phase < 0.6)  # шум воздуха, пока связки приоткрыты
            x = level * trill * (loud * glottis + air * rnd.uniform(-1, 1))
            # носовой резонанс и «провал»: вместе дают гнусавость
            a, b, c = filters[0]
            m = memory[0]
            x = a * x + b * m[0] + c * m[1]
            m[0], m[1] = x, m[0]
            a, b, c = filters[1]
            m = memory[1]
            x, m[0], m[1] = (x - b * m[0] - c * m[1]) / a, x, m[0]
            for n in (2, 3, 4):
                a, b, c = filters[n]
                m = memory[n]
                x = a * x + b * m[0] + c * m[1]
                m[0], m[1] = x, m[0]
            a, b, c = filters[5]
            m = memory[5]
            noise = a * rnd.uniform(-1, 1) + b * m[0] + c * m[1]
            m[0], m[1] = noise, m[0]
            out[i] = x + breath * noise * 0.6
    peak = max(map(abs, out)) or 1.0
    return [0.7 * v / peak for v in out]


def computer_letter(out, t, char):
    if not char.isalpha():
        return
    step = random.Random(ord(char)).choice((0, 3, 5, 7, 10, 12))
    pitch = 420 * 2 ** (step / 12)
    tone(out, t, 0.8 / CPS, lambda s, k: (1.0 if math.sin(math.tau * pitch * s) > 0 else -1.0), 0.13)


def save(path, samples):
    with wave.open(path, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32000)) for v in samples))


def alarm():
    out = [0.0] * int(0.75 * RATE)
    for n in range(3):
        tone(out, n * 0.24, 0.13, lambda s, k: 1.0 if math.sin(math.tau * 1180 * s) > 0 else -1.0, 0.16)
    return out


def hum():
    """Гул корабля: колеблющийся «терменвокс». Частоты кратны длине, петля без щелчка."""
    seconds, out = 4, []
    for i in range(seconds * RATE):
        s = i / RATE
        wander = 30 / (math.tau * 0.5) * math.sin(math.tau * 0.5 * s)   # медленное плавание тона
        vibrato = 6 / (math.tau * 6) * math.sin(math.tau * 6 * s)       # дрожь поля
        phase = math.tau * (220 * s + wander + vibrato)
        swell = 0.75 + 0.25 * math.sin(math.tau * 0.75 * s)
        out.append(swell * (0.13 * math.sin(phase) + 0.05 * math.sin(phase * 1.5) + 0.03 * math.sin(phase * 2))
                   + 0.07 * math.sin(math.tau * 55 * s))
    return out


def effect(seconds, voice):
    """voice(время, шум, приглушённый шум) -> отсчёт; в конце плавно затухает."""
    noise, soft, out = random.Random(5), 0.0, []
    for i in range(int(seconds * RATE)):
        s = i / RATE
        white = noise.uniform(-1, 1)
        soft += 0.08 * (white - soft)
        out.append(voice(s, white, soft) * min(1.0, (seconds - s) * 6))
    return out


def thud(s, pitch=60):
    return math.sin(math.tau * pitch * s * (1 - 0.3 * s)) * math.exp(-s * 6)


def spruce_hit(s, white, soft):
    crack = sum(white * math.exp(-(s - t) * 45) for t in (0.0, 0.07, 0.19) if s >= t)
    branches = soft * 2.5 * math.exp(-(s - 0.15) * 4) if s > 0.15 else 0.0
    return 0.45 * crack + 0.5 * thud(s, 90) + 0.5 * branches


def tower_hit(s, white, soft):
    ring = sum(math.sin(math.tau * f * s) * math.exp(-s * d)  # негармоничные призвуки металла
               for f, d in ((211, 2.2), (587, 3.0), (932, 3.6), (1409, 5.0), (2153, 7.0)))
    return 0.09 * ring + 0.3 * thud(s, 70) + 0.25 * white * math.exp(-s * 30)


def landing(s, white, soft):
    slide = soft * 3.0 * min(1.0, s * 8) * max(0.0, 1 - s / 2.4)  # снег под брюхом
    return 0.8 * thud(s, 48) + 0.35 * slide * (0.8 + 0.2 * math.sin(math.tau * 9 * s))


def hatch(s, white, soft):
    """Замок щёлкает, воздух выходит с шипением, дверца мягко ложится в снег. Без тона."""
    clicks = sum(white * math.exp(-(s - t) * 90) for t in (0.0, 0.16) if s >= t)
    air = (white - soft) * min(1.0, s * 12) * math.exp(-s * 2.2)
    flump = soft * 3.0 * math.exp(-(s - 1.7) * 9) if s > 1.7 else 0.0
    return 0.35 * clicks + 0.16 * air + 0.5 * flump


def main():
    os.makedirs(OUT, exist_ok=True)
    for shot, (_, lines) in SCRIPT.items():
        for n, (who, text) in enumerate(lines):
            if who == COMPUTER:
                when, total = timings(text)
                out = [0.0] * int((total + 0.3) * RATE)
                for (char, _, _), t in zip(runs(text), when):
                    computer_letter(out, t, char.lower())
            else:  # перед фразой героя компьютер тихо подсказывает
                out = creature(text)
                tone(out, 0.0, 0.05, lambda s, k: math.sin(math.tau * 1700 * s), 0.08)
            save(f"{OUT}{shot}_{n}.wav", out)
    save(OUT + "alarm.wav", alarm())
    save(OUT + "hum.wav", hum())
    for name, seconds, voice in (("spruce", 1.2, spruce_hit), ("tower", 2.0, tower_hit),
                                 ("land", 2.4, landing), ("hatch", 2.4, hatch)):
        save(f"{OUT}{name}.wav", effect(seconds, voice))


if __name__ == "__main__":
    main()
