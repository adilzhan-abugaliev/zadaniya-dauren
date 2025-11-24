import pygame
import numpy as np
from neural_network import NeuralNetwork

GRAVITY = 0.6
JUMP_STRENGTH = -10

class Bird:
    def __init__(self, x, y, brain=None):
        self.x = x
        self.y = y
        self.velocity = 0
        self.alive = True
        self.score = 0
        self.fitness = 0
        self.brain = brain if brain else NeuralNetwork(6, 8, 1)

        # Загружаем спрайт птицы
        self.images = [pygame.image.load("bird1.png").convert_alpha()]
        self.image_index = 0
        self.animation_counter = 0

    def update(self, pipes):
        self.velocity += GRAVITY
        self.y += self.velocity
        self.score += 1

        # Анимация крыльев
        self.animation_counter += 1
        if self.animation_counter % 5 == 0:
            self.image_index = (self.image_index + 1) % len(self.images)

        # Выбираем следующую трубу
        next_pipe = next((p for p in pipes if p.x + p.WIDTH > self.x), None)
        if next_pipe:
            inputs = np.array([
                self.y / 600,                        # позиция птицы
                self.velocity / 10,                  # скорость
                next_pipe.gap_y / 600,               # центр трубы
                (next_pipe.x - self.x) / 400,       # горизонтальная дистанция
                (next_pipe.gap_y - self.y) / 600,   # вертикальная дистанция до центра
                (next_pipe.gap_y - 75) / 600         # верх трубы
            ])
            output = self.brain.predict(inputs)
            if output > 0.5:
                self.flap()

        # Проверка границ
        if self.y > 600 or self.y < 0:
            self.alive = False

        for pipe in pipes:
            if pipe.collides(self):
                self.alive = False

    def flap(self):
        self.velocity = JUMP_STRENGTH

    def draw(self, win):
        img = self.images[self.image_index]
        rect = img.get_rect(center=(self.x, self.y))
        win.blit(img, rect)
