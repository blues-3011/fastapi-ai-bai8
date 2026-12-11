from sqlalchemy import Column, Integer, String, Text
from database import Base

class Task(Base):                                  # Bảng lưu input, output và trạng thái tác vụ AI
    __tablename__ = "summary_tasks"                # Tên bảng trong PostgreSQL

    id = Column(Integer, primary_key=True, index=True)              # Mã Task tự tăng (#1, #2...)
    status = Column(String(20), nullable=False, default="running")  # running / done / failed
    input_text = Column(Text, nullable=False)                       # Văn bản gốc người dùng gửi lên
    result_text = Column(Text, nullable=True)                       # Kết quả AI trả về (hoặc lỗi)