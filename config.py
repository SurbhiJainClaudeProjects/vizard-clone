import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

WHISPER_MODEL_SIZE = "base"       # tiny | base | small | medium
MAX_VIDEO_DURATION_SECONDS = 600  # 10 minutes
MIN_CLIP_DURATION = 30
MAX_CLIP_DURATION = 90
TARGET_CLIP_COUNT = 5
TEMP_DIR = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
FONTS_DIR = os.path.join(BASE_DIR, "fonts")
JOB_MAX_AGE_HOURS = 24
PORT = 5000
DEBUG = True
