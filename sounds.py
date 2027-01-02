"""Every sound in the game, worked out in code instead of loaded from files."""
import array
import random

import pygame

RATE = 22050

# Each sound is a few notes that slide from one pitch to another, as (from Hz, to Hz, milliseconds),
# mixed with some hiss from 0 to 1. A note at 0 Hz is a pause.
RECIPES = {
    'pistol': ([(420, 70, 160)], 0.7, 0.5),
    'shotgun': ([(190, 35, 380)], 0.8, 0.8),
    'reload': ([(900, 500, 50), (0, 0, 180), (600, 1100, 70)], 0.5, 0.25),
    'step': ([(90, 45, 80)], 0.4, 0.16),
    'growl': ([(85, 60, 260), (70, 42, 380)], 0.25, 0.55),
    'spit': ([(260, 620, 220)], 0.5, 0.45),
    'hit': ([(240, 130, 90)], 0.3, 0.4),
    'death': ([(300, 40, 480)], 0.35, 0.6),
    'hurt': ([(170, 80, 180)], 0.3, 0.5),
    'pickup': ([(520, 520, 70), (780, 780, 130)], 0, 0.25),
    'clear': ([(392, 392, 120), (523, 523, 120), (659, 659, 120), (784, 784, 320)], 0, 0.3),
    'dead': ([(300, 280, 260), (220, 200, 260), (150, 50, 800)], 0.1, 0.5),
}


def synthesize(name):
    """Works out a sound one sample at a time, each from -1 to 1."""
    notes, hiss, gain = RECIPES[name]
    samples = []
    phase = 0
    for start, end, ms in notes:
        length = RATE * ms // 1000
        for i in range(length):
            t = i / length
            phase += (start + (end - start) * t) / RATE
            buzz = phase % 1 * 2 - 1 if start else 0
            noise = random.uniform(-1, 1) if start else 0
            samples.append((buzz * (1 - hiss) + noise * hiss) * (1 - t) ** 2 * gain)
    return samples


class Speaker:
    """Plays sounds, or stays quiet on a computer without a sound card."""

    def __init__(self):
        self.muted = False
        self.sounds = {}
        try:
            pygame.mixer.init(RATE, -16, 2, 512)
        except pygame.error:
            return
        pygame.mixer.set_num_channels(16)
        for name in RECIPES:
            stereo = array.array('h')
            for sample in synthesize(name):
                value = int(sample * 16000)
                stereo.extend((value, value))
            self.sounds[name] = pygame.mixer.Sound(buffer=stereo.tobytes())

    def play(self, name, pan=0, gain=1):
        """`pan` runs from -1 on the left to 1 on the right."""
        if self.muted or name not in self.sounds:
            return
        channel = self.sounds[name].play()
        if channel:
            channel.set_volume(gain * min(1, 1 - pan * 0.8), gain * min(1, 1 + pan * 0.8))
