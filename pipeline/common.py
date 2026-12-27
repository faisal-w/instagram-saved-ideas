"""Shared settings and helpers for the Python pipeline."""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('IG_DATA_DIR', ROOT / 'data'))
CONFIG = ROOT / 'config'
DB_PATH = DATA / 'instagram_saved.db'

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')  # Windows consoles choke on emoji otherwise


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def topic_names():
    """Human labels for NMF topic ids (config/topics.json). Missing ids fall back to 'Topic N'."""
    return {int(k): v for k, v in load_json(CONFIG / 'topics.json', {}).items()}


def collection_names():
    """Map of collection id -> name. Local only (config/collections.json is git-ignored)."""
    return load_json(CONFIG / 'collections.json', {})


# --- text cleaning (English + Indonesian stop words) ------------------------
_ID_EN_STOP = set('''yang dan di ke dari ini itu untuk dengan pada adalah juga tidak ada bisa kamu aku saya kita kami mereka
atau jadi akan sudah lagi aja nya ya kalau kalo buat dalam karena tapi biar banget gak ga nggak udah sama lebih bikin cara satu
dua semua the a an and or of to in on for is are was be with this that it you your my me we our i at as by from so if not just
like do get all can will have has more how what why who now new one out up no about here link bio comment follow save share dm
reel post day time make use using via best top free check video full know want need these those they them their its into than
then also only very really even any some most much many every first got see dont don t s re ll ve m people when where there
because thing things way going said say think made life good great let right look help start better gue lo kak guys tag yuk'''.split())


def stopwords():
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    return _ID_EN_STOP | set(ENGLISH_STOP_WORDS)


def clean(text, stop):
    t = re.sub(r'https?://\S+|@\w[\w.]*', ' ', (text or '').lower()).replace('#', ' ')
    t = re.sub(r'[^a-z0-9\u00c0-\u024f\s]', ' ', t)
    return ' '.join(w for w in t.split() if len(w) > 2 and w not in stop and not w.isdigit())


# --- Drone & Robotics keyword tag ------------------------------------------
DRONE = re.compile(r'\b(drones?|fpv|uavs?|uas|quadcopters?|multirotor|betaflight|ardupilot|px4|inav|flight ?controllers?|'
                   r'interceptors?|loitering|dji|kamikaze|shahed|counter.?drone|anti.?drone|vtol|fixed.?wing|airframe|gimbal|'
                   r'elrs|expresslrs|mavlink|propellers?)\b')
ROBOT = re.compile(r'\b(robots?|robotics?|robotic|humanoids?|robot ?dogs?|quadruped|actuators?|servos?|ros2|arduino|esp32|'
                   r'raspberry ?pi|stm32|microcontrollers?|mechatronics|cobot|robot ?arm|robotic ?arm|manipulator|lidar|slam|'
                   r'embodied|unitree|boston ?dynamics|optimus|teleoperation|kinematics|stepper|brushless|bldc|sensor fusion)\b')


def drone_robotics(text):
    t = (text or '').lower()
    d, r = bool(DRONE.search(t)), bool(ROBOT.search(t))
    sub = '+'.join(x for x, on in (('drone', d), ('robotics', r)) if on)
    return int(d or r), (sub or None)


def shortcode(url):
    return url.rstrip('/').split('/')[-1]
