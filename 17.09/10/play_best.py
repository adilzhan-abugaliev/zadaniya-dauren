import pygame
import pickle
from bird import Bird
from pipe import Pipe

pygame.init()
WIN = pygame.display.set_mode((400, 600))
CLOCK = pygame.time.Clock()

with open("best_bird.pkl", "rb") as f:
    brain = pickle.load(f)

bird = Bird(100, 300, brain)
pipes = [Pipe(400)]
frame = 0

run = True
while run:
    CLOCK.tick(60)
    WIN.fill((255, 255, 255))
    frame += 1

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            run = False

    if frame % 90 == 0:
        pipes.append(Pipe(400))

    for pipe in pipes:
        pipe.update()
    pipes = [p for p in pipes if not p.off_screen()]

    bird.update(pipes)
    for pipe in pipes:
        pipe.draw(WIN)
    bird.draw(WIN)

    pygame.display.update()

    if not bird.alive:
        print("Score:", bird.score)
        run = False
