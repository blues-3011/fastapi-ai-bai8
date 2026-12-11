import os                                          # Đọc biến môi trường hệ thống
from dotenv import load_dotenv                     # Nạp biến cấu hình từ file .env
from sqlalchemy import create_engine               # Khởi tạo kết nối tới PostgreSQL
from sqlalchemy.orm import declarative_base, sessionmaker


load_dotenv()                                      # Đọc file .env vào môi trường

DATABASE_URL = os.environ["DATABASE_URL"]          # Bắt buộc đọc chuỗi kết nối PostgreSQL từ .env

engine = create_engine(DATABASE_URL)               # Engine quản lý kết nối PostgreSQL
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()                          # Lớp cơ sở để ORM Model kế thừa

def get_db():                                      # Dependency cấp phát DB session cho mỗi request
    db = SessionLocal()
    try:
        yield db                                   # Giao session cho route sử dụng
    finally:
        db.close()                                 # Đóng session an toàn khi kết thúc request