import os
from pathlib import Path

ROOT = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'OmniDesk'
DATA = Path(os.environ.get('OMNI_DATA') or ROOT / 'Data')
MODELS = Path(os.environ.get('OMNI_MODELS') or ROOT / 'AI-Models')
MAPS = Path(os.environ.get('OMNI_MAPDATA') or ROOT / 'MapData')
