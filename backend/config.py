# config.py
import os

# Load key=value pairs from backend/.env (if present) into the environment.
_env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
if os.path.exists(_env_path):
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-key-replace-in-production')

    # Database settings
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_PORT = int(os.environ.get('DB_PORT', '3306'))
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    DB_NAME = os.environ.get('DB_NAME', 'mess_management_system')

    # How many hours before a meal starts cancelling closes.
    # 2 = normal rule; 0 = cancel any time (handy for demos).
    CANCEL_CUTOFF_HOURS = float(os.environ.get('CANCEL_CUTOFF_HOURS', '2'))
