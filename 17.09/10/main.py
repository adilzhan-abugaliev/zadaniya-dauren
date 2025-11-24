import pygame
import sys
from genetic_algorithm import Population
from pipe import Pipe

pygame.init()

# --- Размеры окна ---
WIDTH, HEIGHT = 500, 650
INFO_WIDTH = 200   # справа
INFO_HEIGHT = 120  # снизу
WIN = pygame.display.set_mode((WIDTH + INFO_WIDTH, HEIGHT + INFO_HEIGHT))

CLOCK = pygame.time.Clock()
FONT = pygame.font.SysFont("Arial", 20)
SMALL_FONT = pygame.font.SysFont("Arial", 16)

NUM_BIRDS = 50
PIPE_FREQ = 80

# Фон
bg = pygame.image.load("bg.png").convert_alpha()
bg = pygame.transform.scale(bg, (WIDTH, HEIGHT))

# Цветовая палитра нового стиля
COLORS = {
    "background": (10, 0, 20),
    "game_bg": (15, 5, 35),
    "info_panel": (20, 10, 50),
    "record_panel": (25, 5, 25),
    "text_gold": (212, 175, 55),
    "text_neon": (0, 255, 120),
    "graph_line": (0, 255, 120),
    "divider": (212, 175, 55),
}

def main():
    population = Population(NUM_BIRDS)
    frame = 0
    pipes = [Pipe(WIDTH)]
    generation_history = []

    run = True
    while run:
        CLOCK.tick(60)
        frame += 1

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
                sys.exit()

        # Добавляем новые трубы
        if frame % PIPE_FREQ == 0:
            pipes.append(Pipe(WIDTH))

        # Обновляем трубы
        for pipe in pipes:
            pipe.update()
        pipes = [p for p in pipes if not p.off_screen()]

        # Обновляем популяцию
        population.update(pipes)

        # --- Основной фон ---
        WIN.fill(COLORS["background"])
        pygame.draw.rect(WIN, COLORS["game_bg"], (0, 0, WIDTH, HEIGHT))
        WIN.blit(bg, (0, 0))

        # --- Рисуем трубы и птиц через draw() ---
        for pipe in pipes:
            pipe.draw(WIN)
        population.draw(WIN)

        # --- Блок рекорда снизу ---
        pygame.draw.rect(WIN, COLORS["record_panel"], (0, HEIGHT, WIDTH, INFO_HEIGHT))
        pygame.draw.line(WIN, COLORS["divider"], (0, HEIGHT), (WIDTH, HEIGHT), 2)
        record_text = FONT.render(f"Best Score: {population.best_score_ever}", True, COLORS["text_gold"])
        current_best_text = FONT.render(f"Current Best: {max([b.score for b in population.birds if b.alive], default=0)}", True, COLORS["text_neon"])
        WIN.blit(record_text, (15, HEIGHT + 10))
        WIN.blit(current_best_text, (15, HEIGHT + 50))

        # --- Блок информации справа ---
        pygame.draw.rect(WIN, COLORS["info_panel"], (WIDTH, 0, INFO_WIDTH, HEIGHT + INFO_HEIGHT))
        pygame.draw.line(WIN, COLORS["divider"], (WIDTH, 0), (WIDTH, HEIGHT + INFO_HEIGHT), 2)
        info_lines = [
            f"Generation: {population.generation}",
            f"Alive Birds: {sum(b.alive for b in population.birds)}",
            f"Average Score: {int(sum([b.score for b in population.birds]) / NUM_BIRDS)}",
        ]
        for i, line in enumerate(info_lines):
            text_surf = FONT.render(line, True, COLORS["text_neon"])
            WIN.blit(text_surf, (WIDTH + 10, 10 + i * 40))

        # --- График прогресса поколений ---
        generation_history.append(population.best_score_ever)
        if len(generation_history) > INFO_WIDTH - 20:
            generation_history.pop(0)
        if len(generation_history) > 1:
            graph_x = WIDTH + 10
            graph_y = HEIGHT + INFO_HEIGHT - 100
            graph_h = 80
            max_score = max(generation_history) if max(generation_history) > 0 else 1
            for i in range(1, len(generation_history)):
                pygame.draw.line(
                    WIN,
                    COLORS["graph_line"],
                    (graph_x + i - 1, graph_y + graph_h - (generation_history[i-1] / max_score) * graph_h),
                    (graph_x + i, graph_y + graph_h - (generation_history[i] / max_score) * graph_h),
                    2
                )

        pygame.display.update()

        # --- Конец поколения ---
        if population.all_dead():
            population.evolve()
            pipes = [Pipe(WIDTH)]
            frame = 0

if __name__ == "__main__":
    main()
