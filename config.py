import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-in-prod")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB upload limit

    # MySQL — set these in your .env file
    DB_USER     = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "password")
    DB_HOST     = os.getenv("DB_HOST", "localhost")
    DB_PORT     = os.getenv("DB_PORT", "3306")
    DB_NAME     = os.getenv("DB_NAME", "invoice_db")

    SQLALCHEMY_DATABASE_URI = "mysql://root:mysql%40123@localhost/invoice_db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File storage
    UPLOAD_FOLDER   = os.path.join(os.path.dirname(__file__), "uploads")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "tiff", "bmp", "pdf"}

    # Tesseract — update path for Windows if needed
    # e.g. r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    TESSERACT_CMD = os.getenv("TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
