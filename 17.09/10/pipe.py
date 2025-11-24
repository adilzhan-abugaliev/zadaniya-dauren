import pygame
import random

class Pipe:
    WIDTH = 60
    SPEED = 3

    def __init__(self, x):
        self.x = x
        self.gap_y = random.randint(150, 450)
        
        # Спрайты для трубы (верх и низ)
        self.top_img = pygame.image.load("pipe_top.png").convert_alpha()
        self.bottom_img = pygame.image.load("pipe_bottom.png").convert_alpha()
        self.top_img = pygame.transform.scale(self.top_img, (self.WIDTH, self.gap_y - 75))
        self.bottom_img = pygame.transform.scale(self.bottom_img, (self.WIDTH, 600 - (self.gap_y + 75)))

    def update(self):
        self.x -= self.SPEED

    def draw(self, win):
        win.blit(self.top_img, (self.x, 0))
        win.blit(self.bottom_img, (self.x, self.gap_y + 75))

    def collides(self, bird):
        if bird.x + 16 > self.x and bird.x - 16 < self.x + self.WIDTH:
            if bird.y - 16 < self.gap_y - 75 or bird.y + 16 > self.gap_y + 75:
                return True
        return False

    def off_screen(self):
        return self.x + self.WIDTH < 0
