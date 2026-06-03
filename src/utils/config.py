import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production-use-256-bit-key")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_SECONDS = 3600

CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./chroma_db")
DATA_DIR = os.getenv("DATA_DIR", "./data/raw")
ACCESS_POLICIES_PATH = os.getenv("ACCESS_POLICIES_PATH", "./data/access_policies.json")
USERS_PATH = os.getenv("USERS_PATH", "./data/users.json")
AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "./audit_log.jsonl")

CHUNK_SIZE = 512
CHUNK_OVERLAP = 64
TOP_K_DEFAULT = 5
EMBEDDING_BATCH_SIZE = 20
RRF_K = 60

GEMINI_GENERATION_MODEL = "gemini-2.0-flash"
GEMINI_ROUTING_MODEL = "gemini-2.0-flash"
GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"
GENERATION_TEMPERATURE = 0.1
GENERATION_MAX_TOKENS = 1024

COLLECTIONS = [
    "finance_txt", "finance_csv",
    "hr_txt",
    "engineering_txt",
    "compliance_txt",
    "logs_json",
    "operations_csv"
]
