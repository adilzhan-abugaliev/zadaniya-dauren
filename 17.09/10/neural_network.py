import numpy as np

class NeuralNetwork:
    def __init__(self, input_size, hidden_size, output_size):
        # Используем небольшие случайные веса для стабильного старта
        self.w1 = np.random.randn(hidden_size, input_size) * 0.5
        self.b1 = np.zeros(hidden_size)
        self.w2 = np.random.randn(output_size, hidden_size) * 0.5
        self.b2 = np.zeros(output_size)

    def predict(self, inputs):
        h = np.tanh(np.dot(self.w1, inputs) + self.b1)
        o = self._sigmoid(np.dot(self.w2, h) + self.b2)
        return o[0]

    def crossover(self, other):
        child = NeuralNetwork(self.w1.shape[1], self.w1.shape[0], self.w2.shape[0])
        child.w1 = self._mix(self.w1, other.w1)
        child.b1 = self._mix(self.b1, other.b1)
        child.w2 = self._mix(self.w2, other.w2)
        child.b2 = self._mix(self.b2, other.b2)
        return child

    def mutate(self, rate=0.05):
        def mutate_array(arr):
            mutation_mask = np.random.rand(*arr.shape) < rate
            arr += mutation_mask * np.random.randn(*arr.shape) * 0.3
        mutate_array(self.w1)
        mutate_array(self.b1)
        mutate_array(self.w2)
        mutate_array(self.b2)

    def _mix(self, a, b):
        mask = np.random.rand(*a.shape) < 0.5
        return np.where(mask, a, b)

    def _sigmoid(self, x):
        return 1 / (1 + np.exp(-x))
