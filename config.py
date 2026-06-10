"""
K-ARIS Test Backend — Configuration
"""
import os

# Server
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))

# Database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_URL = f"sqlite+aiosqlite:///{os.path.join(BASE_DIR, 'aris_test.db')}"
DATABASE_URL_SYNC = f"sqlite:///{os.path.join(BASE_DIR, 'aris_test.db')}"

# JWT
JWT_SECRET = "karis-test-backend-secret-key-2026"
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7

# Simulator
TELEMETRY_INTERVAL_MS = 500  # Push interval in ms
DEFAULT_VIN = "KGARIS001TEST001"
DEFAULT_VCU_ID = "VCU_TEST_001"

# Default test credentials
DEFAULT_USERNAME = "Pratham"
DEFAULT_PASSWORD = "pratham@77"
