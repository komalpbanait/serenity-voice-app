# 🎙️ Serenity Voice — Full Setup Guide (VS Code)

## Project Structure
```
serenity_voice_app/
│
├── app.py                    ← Flask backend (all API routes)
├── config.py                 ← DB + Flask configuration
├── requirements.txt          ← Python dependencies
├── .env                      ← Your secrets (edit this!)
│
├── ml/
│   ├── feature_extractor.py  ← Audio → 193 feature vector
│   ├── train_model.py        ← Train on RAVDESS, saves best model
│   └── models/               ← emotion_model.pkl saved here after training
│
├── dataset/
│   └── ravdess/              ← ⬅ PLACE YOUR RAVDESS DATASET HERE
│       ├── Actor_01/
│       │   ├── 03-01-01-01-01-01-01.wav
│       │   └── ...
│       ├── Actor_02/
│       └── ...
│
├── database/
│   └── schema.sql            ← Run this in MySQL first
│
├── templates/
│   └── index.html            ← Full SPA frontend
│
└── uploads/                  ← Temp audio files (auto-created)
```

---

## Step 1 — Install MySQL
1. Download MySQL Community Server: https://dev.mysql.com/downloads/
2. Install and note your root password
3. Open MySQL Workbench or terminal

---

## Step 2 — Create the Database
In MySQL Workbench or terminal:
```sql
mysql -u root -p < database/schema.sql
```
Or open schema.sql in Workbench and click ▶ Run.

---

## Step 3 — Download RAVDESS Dataset

### Option A — Kaggle (recommended)
```python
import kagglehub
path = kagglehub.dataset_download("uwrfkaggler/ravdess-emotional-speech-audio")
print("Downloaded to:", path)
```
Then **copy the downloaded folder** into your project:
```
serenity_voice_app/dataset/ravdess/
```
You should see folders: Actor_01, Actor_02, … Actor_24

### Option B — Manual Download
Go to: https://zenodo.org/record/1188976
Download the "Audio_Speech_Actors_01-24.zip", unzip into:
```
serenity_voice_app/dataset/ravdess/
```

---

## Step 4 — Python Environment (VS Code)
```bash
# Open the project folder in VS Code
# Open terminal (Ctrl + `)

# Create virtual environment
python -m venv venv

# Activate
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Step 5 — Configure .env
Edit `.env` and set your MySQL password:
```
MYSQL_PASSWORD=your_actual_mysql_password
```

---

## Step 6 — Train the ML Model
**This is the most important step. Do this before running the app.**
```bash
python ml/train_model.py --data_path dataset/ravdess
```
This will:
- Extract 193 audio features from all RAVDESS .wav files (~1440 files)
- Train 4 models: MLP, SVM, Random Forest, Gradient Boosting
- Auto-select the best performing model
- Save it to `ml/models/emotion_model.pkl`

Expected time: 10–30 minutes depending on your CPU.
Expected accuracy: 70–85%

---

## Step 7 — Run the App
```bash
python app.py
```
Open browser: http://localhost:5000

---

## Login Credentials (Demo)
| Role     | Email           | Password |
|----------|-----------------|----------|
| Patient  | abc@gmail.com   | 123      |
| Doctor 1 | doc@gmail.com   | 123      |
| Doctor 2 | pqr@gmail.com   | 567      |

Doctor 1 (doc@gmail.com) sees: Demo Patient, Arjun Nair, Kavya Reddy
Doctor 2 (pqr@gmail.com) sees: Suresh Pillai, Meera Iyer, Rohit Varma

---

## How the ML Pipeline Works
```
User records voice
      ↓
Audio file uploaded to Flask (/api/predict)
      ↓
librosa extracts 193 features:
  - MFCC (40)          ← pitch/timbre
  - Chroma (12)        ← harmonic content
  - Mel Spectrogram (128) ← frequency energy
  - Spectral Contrast (7)  ← spectral peaks
  - Tonnetz (6)        ← tonal centroid
      ↓
ML Pipeline (StandardScaler → Best Classifier)
      ↓
Predicted emotion + probabilities
      ↓
Wellness score computed (0-100)
      ↓
Risk level assigned (Low/Moderate/High)
      ↓
Result saved to MySQL → Returned to frontend
```

---

## VS Code Extensions Recommended
- Python (Microsoft)
- Pylance
- MySQL (cweijan)
- REST Client (for testing APIs)

---

## Common Issues

**"Model not loaded"** — You haven't run `train_model.py` yet.

**MySQL connection error** — Check `.env` password matches your MySQL root password.

**librosa install fails on Windows** — Run: `pip install librosa soundfile`

**No .wav files found** — Check your dataset path structure. Folders should be Actor_01, Actor_02 etc. containing .wav files.
