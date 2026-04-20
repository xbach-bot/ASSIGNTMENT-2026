import os

import numpy as np


class DeepBehaviorModel:
    """Simple deep neural network (3-layer MLP) implemented with numpy."""

    def __init__(self, model_path="models/model_behavior.npz", input_dim=8, hidden_1=32, hidden_2=16, output_dim=4):
        self.model_path = model_path
        self.input_dim = input_dim
        self.hidden_1 = hidden_1
        self.hidden_2 = hidden_2
        self.output_dim = output_dim
        self.labels = ["explorer", "budget", "loyal", "premium"]

        self.W1 = np.random.randn(input_dim, hidden_1) * 0.05
        self.b1 = np.zeros((1, hidden_1))
        self.W2 = np.random.randn(hidden_1, hidden_2) * 0.05
        self.b2 = np.zeros((1, hidden_2))
        self.W3 = np.random.randn(hidden_2, output_dim) * 0.05
        self.b3 = np.zeros((1, output_dim))

    def relu(self, x):
        return np.maximum(x, 0)

    def relu_grad(self, x):
        return (x > 0).astype(float)

    def softmax(self, x):
        z = x - np.max(x, axis=1, keepdims=True)
        exp_z = np.exp(z)
        return exp_z / np.sum(exp_z, axis=1, keepdims=True)

    def forward(self, X):
        z1 = X @ self.W1 + self.b1
        a1 = self.relu(z1)
        z2 = a1 @ self.W2 + self.b2
        a2 = self.relu(z2)
        z3 = a2 @ self.W3 + self.b3
        probs = self.softmax(z3)
        cache = (X, z1, a1, z2, a2, probs)
        return probs, cache

    def train(self, X, y, epochs=800, lr=0.015):
        n = X.shape[0]
        y_onehot = np.eye(self.output_dim)[y]

        for _ in range(epochs):
            probs, cache = self.forward(X)
            X0, z1, a1, z2, a2, _ = cache

            dz3 = (probs - y_onehot) / n
            dW3 = a2.T @ dz3
            db3 = np.sum(dz3, axis=0, keepdims=True)

            da2 = dz3 @ self.W3.T
            dz2 = da2 * self.relu_grad(z2)
            dW2 = a1.T @ dz2
            db2 = np.sum(dz2, axis=0, keepdims=True)

            da1 = dz2 @ self.W2.T
            dz1 = da1 * self.relu_grad(z1)
            dW1 = X0.T @ dz1
            db1 = np.sum(dz1, axis=0, keepdims=True)

            self.W3 -= lr * dW3
            self.b3 -= lr * db3
            self.W2 -= lr * dW2
            self.b2 -= lr * db2
            self.W1 -= lr * dW1
            self.b1 -= lr * db1

    def save(self):
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        np.savez(
            self.model_path,
            W1=self.W1,
            b1=self.b1,
            W2=self.W2,
            b2=self.b2,
            W3=self.W3,
            b3=self.b3,
        )

    def load(self):
        if not os.path.exists(self.model_path):
            return False
        data = np.load(self.model_path)
        self.W1 = data["W1"]
        self.b1 = data["b1"]
        self.W2 = data["W2"]
        self.b2 = data["b2"]
        self.W3 = data["W3"]
        self.b3 = data["b3"]
        return True

    def fit_if_needed(self):
        if self.load():
            return

        X, y = build_synthetic_training_data()
        self.train(X, y)
        self.save()

    def predict(self, feature_vector):
        X = np.array(feature_vector, dtype=float).reshape(1, -1)
        probs, _ = self.forward(X)
        idx = int(np.argmax(probs[0]))
        return {
            "segment": self.labels[idx],
            "confidence": float(probs[0][idx]),
            "distribution": {
                self.labels[i]: float(probs[0][i]) for i in range(self.output_dim)
            },
        }


def build_synthetic_training_data(samples_per_class=300):
    rng = np.random.default_rng(42)
    X = []
    y = []

    # Feature vector schema (8 dims):
    # [order_count, avg_order_value_million, cart_items, laptop_ratio, mobile_ratio, recency_days_scaled, cod_ratio, search_depth]

    # explorer
    for _ in range(samples_per_class):
        x = [
            rng.uniform(0, 2),
            rng.uniform(8, 20),
            rng.uniform(0, 2),
            rng.uniform(0.3, 0.7),
            rng.uniform(0.3, 0.7),
            rng.uniform(0.5, 1.0),
            rng.uniform(0.4, 0.8),
            rng.uniform(0.4, 1.0),
        ]
        X.append(x)
        y.append(0)

    # budget
    for _ in range(samples_per_class):
        x = [
            rng.uniform(1, 8),
            rng.uniform(5, 16),
            rng.uniform(1, 5),
            rng.uniform(0.2, 0.8),
            rng.uniform(0.2, 0.8),
            rng.uniform(0.0, 0.7),
            rng.uniform(0.6, 1.0),
            rng.uniform(0.3, 0.9),
        ]
        X.append(x)
        y.append(1)

    # loyal
    for _ in range(samples_per_class):
        x = [
            rng.uniform(5, 20),
            rng.uniform(12, 30),
            rng.uniform(2, 8),
            rng.uniform(0.3, 0.8),
            rng.uniform(0.2, 0.7),
            rng.uniform(0.0, 0.4),
            rng.uniform(0.3, 0.8),
            rng.uniform(0.2, 0.7),
        ]
        X.append(x)
        y.append(2)

    # premium
    for _ in range(samples_per_class):
        x = [
            rng.uniform(3, 14),
            rng.uniform(25, 60),
            rng.uniform(1, 5),
            rng.uniform(0.5, 1.0),
            rng.uniform(0.0, 0.5),
            rng.uniform(0.0, 0.5),
            rng.uniform(0.0, 0.5),
            rng.uniform(0.2, 0.8),
        ]
        X.append(x)
        y.append(3)

    X_arr = np.array(X, dtype=float)
    y_arr = np.array(y, dtype=int)

    # Normalize to stable range.
    mins = X_arr.min(axis=0)
    maxs = X_arr.max(axis=0)
    X_norm = (X_arr - mins) / (maxs - mins + 1e-8)

    return X_norm, y_arr


def normalize_features(features):
    # Runtime normalization with practical limits.
    caps = np.array([20, 60, 10, 1, 1, 30, 1, 1], dtype=float)
    arr = np.array(features, dtype=float)
    arr = np.clip(arr / caps, 0.0, 1.0)
    return arr.tolist()
