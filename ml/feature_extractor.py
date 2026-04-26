"""
feature_extractor.py
--------------------
Extracts a 193-dimensional feature vector from any audio file.
Features: MFCC (40) + Chroma (12) + Mel Spectrogram (128) +
          Spectral Contrast (7) + Tonnetz (6)
"""
import warnings
warnings.filterwarnings("ignore")
import numpy as np
import librosa


def extract_features(file_path: str) -> np.ndarray | None:
    try:
        # Convert webm/ogg to wav first if needed
        import os
        wav_path = file_path
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext in ['.webm', '.ogg', '.m4a']:
            from pydub import AudioSegment
            wav_path = file_path.rsplit('.', 1)[0] + '_converted.wav'
            audio_seg = AudioSegment.from_file(file_path)
            audio_seg.export(wav_path, format='wav')

        audio, sr = librosa.load(wav_path, res_type='kaiser_fast',
                                 duration=3, sr=22050, offset=0.5)

        # Check audio is long enough
        if len(audio) < sr * 0.5:
            print(f"[FeatureExtractor] Audio too short: {len(audio)} samples")
            return None

        mfcc     = np.mean(librosa.feature.mfcc(y=audio, sr=sr, n_mfcc=40).T, axis=0)
        stft     = np.abs(librosa.stft(audio))
        chroma   = np.mean(librosa.feature.chroma_stft(S=stft, sr=sr).T, axis=0)
        mel      = np.mean(librosa.feature.melspectrogram(y=audio, sr=sr).T, axis=0)
        contrast = np.mean(librosa.feature.spectral_contrast(S=stft, sr=sr).T, axis=0)
        harmonic = librosa.effects.harmonic(audio)
        tonnetz  = np.mean(librosa.feature.tonnetz(y=harmonic, sr=sr).T, axis=0)

        return np.concatenate([mfcc, chroma, mel, contrast, tonnetz])

    except Exception as e:
        print(f"[FeatureExtractor] Error: {e}")
        return None
    
    finally:
        # Clean up converted file
        if wav_path != file_path and os.path.exists(wav_path):
            os.remove(wav_path)


# ── RAVDESS emotion code → label ─────────────────────────────
EMOTION_MAP = {
    '01': 'neutral', '02': 'calm',     '03': 'happy',    '04': 'sad',
    '05': 'angry',   '06': 'fearful',  '07': 'disgust',  '08': 'surprised'
}

# ── Emotion → mental-health assessment ──────────────────────
MENTAL_HEALTH_MAP = {
    'neutral':   {'score_base': 70, 'risk': 'Low',      'advice': 'Voice patterns suggest emotional stability.'},
    'calm':      {'score_base': 80, 'risk': 'Low',      'advice': 'Calm vocal tone — positive mental state detected.'},
    'happy':     {'score_base': 85, 'risk': 'Low',      'advice': 'Positive affect detected. Keep it up!'},
    'surprised': {'score_base': 65, 'risk': 'Low',      'advice': 'Surprise in voice — generally a neutral indicator.'},
    'sad':       {'score_base': 45, 'risk': 'Moderate', 'advice': 'Sadness detected. Consider talking to someone you trust.'},
    'disgust':   {'score_base': 40, 'risk': 'Moderate', 'advice': 'Negative affect detected. Mindfulness practices may help.'},
    'angry':     {'score_base': 30, 'risk': 'High',     'advice': 'Anger detected. Breathing exercises may help. Consider professional support.'},
    'fearful':   {'score_base': 25, 'risk': 'High',     'advice': 'Fear/anxiety detected. Please consider reaching out to a mental health professional.'},
}


def compute_wellness_score(emotion: str, confidence: float) -> float:
    """Return 0-100 wellness score from emotion + model confidence."""
    base  = MENTAL_HEALTH_MAP.get(emotion, {}).get('score_base', 50)
    noise = (confidence - 0.5) * 20          # confidence boosts/lowers score slightly
    return round(min(100, max(0, base + noise)), 1)
