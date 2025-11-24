from bird import Bird
import numpy as np
import pickle

class Population:
    def __init__(self, size):
        self.size = size
        self.birds = [Bird(100, 300) for _ in range(size)]
        self.generation = 1
        self.best_score_ever = 0
        self.best_brain = None

    def update(self, pipes):
        for bird in self.birds:
            if bird.alive:
                bird.update(pipes)

    def draw(self, win):
        for bird in self.birds:
            if bird.alive:
                bird.draw(win)

    def all_dead(self):
        return all(not bird.alive for bird in self.birds)

    def evolve(self):
        # Вычисляем фитнес
        for bird in self.birds:
            bird.fitness = bird.score

        # Сортируем по фитнесу
        self.birds.sort(key=lambda b: b.fitness, reverse=True)
        best = self.birds[0]
        avg_fitness = sum(b.fitness for b in self.birds) / self.size

        # Сохраняем лучший мозг
        if best.fitness > self.best_score_ever:
            self.best_score_ever = best.fitness
            self.best_brain = best.brain
            with open("best_bird.pkl", "wb") as f:
                pickle.dump(self.best_brain, f)
            print(f"Saved Best Brain | Score: {self.best_score_ever}")

        print(f"Generation {self.generation} | Best: {best.fitness} | Avg: {round(avg_fitness,2)} | Overall Best: {self.best_score_ever}")

        # Элитизм: топ-5 птиц копируем без мутации
        elite_count = 5
        top = self.birds[:elite_count]
        new_birds = [Bird(100, 300, e.brain) for e in top]

        # Остальные создаём через кроссовер и мутацию
        while len(new_birds) < self.size:
            parent1, parent2 = np.random.choice(top, 2)
            child_brain = parent1.brain.crossover(parent2.brain)

            # Адаптивная мутация (сильнее в начале, уменьшается с ростом поколения)
            mutation_rate = max(0.02, 0.07 - self.generation * 0.0015)
            child_brain.mutate(mutation_rate)

            new_birds.append(Bird(100, 300, child_brain))

        self.birds = new_birds
        self.generation += 1
