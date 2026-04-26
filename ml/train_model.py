"""
train_model.py
--------------
Train emotion classifier on RAVDESS dataset and save best model.

Usage (from project root):
    python ml/train_model.py --data_path dataset/ravdess

RAVDESS filename format:
    03-01-{emotion_code}-{intensity}-{statement}-{rep}-{actor}.wav
    emotion_code is index 2 when split by '-'

After running you will find:
    ml/models/emotion_model.pkl
"""

import os
import glob
import argparse
import pickle
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, classification_report

from ml.feature_extractor import extract_features, EMOTION_MAP

# ── 1. LOAD ──────────────────────────────────────────────────
def load_dataset(data_path: str):
    features, labels = [], []
    wav_files = glob.glob(os.path.join(data_path, '**', '*.wav'), recursive=True)
    print(f"[Dataset] Found {len(wav_files)} .wav files in '{data_path}'")

    for fp in wav_files:
        parts = os.path.basename(fp).replace('.wav', '').split('-')
        if len(parts) < 3:
            continue
        label = EMOTION_MAP.get(parts[2])
        if not label:
            continue
        feat = extract_features(fp)
        if feat is not None:
            features.append(feat)
            labels.append(label)

    print(f"[Dataset] Loaded {len(features)} samples | {len(set(labels))} classes")
    return np.array(features), np.array(labels)


# ── 2. TRAIN ─────────────────────────────────────────────────
def train(data_path: str, output: str = 'ml/models/emotion_model.pkl'):
    X, y = load_dataset(data_path)
    if len(X) == 0:
        raise RuntimeError("No data loaded. Check --data_path.")

    le    = LabelEncoder()
    y_enc = le.fit_transform(y)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )

    candidates = {
        'MLP': MLPClassifier(
            hidden_layer_sizes=(512, 256, 128), activation='relu',
            max_iter=500, early_stopping=True, random_state=42
        ),
        'SVM': SVC(kernel='rbf', C=10, gamma='scale',
                   probability=True, random_state=42),
        'RandomForest': RandomForestClassifier(
            n_estimators=300, random_state=42
        ),
        'GradientBoosting': GradientBoostingClassifier(
            n_estimators=200, learning_rate=0.1, random_state=42
        ),
    }

    best_acc, best_pipe, best_name = 0, None, ''

    for name, clf in candidates.items():
        print(f"\n[Train] Fitting {name}…")
        pipe = Pipeline([('scaler', StandardScaler()), ('clf', clf)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        acc   = accuracy_score(y_test, preds)
        print(f"  ✔ {name}: accuracy={acc:.4f}")
        print(classification_report(y_test, preds, target_names=le.classes_))
        if acc > best_acc:
            best_acc, best_pipe, best_name = acc, pipe, name

    print(f"\n[Result] Best: {best_name}  accuracy={best_acc:.4f}")
    os.makedirs(os.path.dirname(output), exist_ok=True)
    with open(output, 'wb') as f:
        pickle.dump({'pipeline': best_pipe, 'label_encoder': le}, f)
    print(f"[Saved] → {output}")


# ── 3. ENTRY ─────────────────────────────────────────────────
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data_path', required=True,
                        help='Path to RAVDESS root folder  e.g. dataset/ravdess')
    parser.add_argument('--output', default='ml/models/emotion_model.pkl',
                        help='Where to save the trained model')
    args = parser.parse_args()
    train(args.data_path, args.output)
