import os                                          # Đọc biến môi trường từ file .env
import requests                                    # Gọi HTTP POST gọi Google Gemini API
from dotenv import load_dotenv                     # Nạp cấu hình bí mật từ file .env
from fastapi import BackgroundTasks, Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from models import Task

load_dotenv()                                      # Nạp biến môi trường từ file .env
app = FastAPI(title="Bài 7: Background Tasks & UX")

Base.metadata.create_all(bind=engine)              # Tự động tạo bảng summary_tasks nếu chưa có
templates = Jinja2Templates(directory="templates") # Trỏ thư mục chứa giao diện HTML

LLM_API_KEY = os.getenv("LLM_API_KEY", "")         # Khóa API lấy từ Google AI Studio
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash") # Tên model Gemini sử dụng
LLM_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{LLM_MODEL}:generateContent"


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home_page(request: Request):                   # Chỉ hiển thị trang chủ chứa form nhập liệu
    return templates.TemplateResponse(request=request, name="summarize.html")


@app.post("/", include_in_schema=False)
def create_task(
    background_tasks: BackgroundTasks,             # Hàng đợi tác vụ nền có sẵn của FastAPI
    document_text: str = Form(...),                # Văn bản người dùng nhập từ thẻ <textarea>
    db: Session = Depends(get_db),                 # Kết nối PostgreSQL của request hiện tại
):
    text = document_text.strip()                   # Xóa khoảng trắng thừa hai đầu
    if not text:                                   # Nếu gửi rỗng thì quay lại trang chủ
        return RedirectResponse("/", status_code=303)

    task = Task(input_text=text, status="running") # 1. Lưu input vào DB với trạng thái đang chạy
    db.add(task); db.commit(); db.refresh(task)    # Lưu xuống PostgreSQL để lấy mã task.id
    task_id = task.id                              # Giữ lại số nguyên task_id cho hàm chạy ngầm

    def run_task():                                # 2. Hàm chạy ngầm gọi Gemini và cập nhật kết quả vào DB
        prompt = (                                 # Tạo câu lệnh tóm tắt 3 phần gửi lên Google Gemini
            "Hãy tóm tắt tài liệu sau theo 3 phần: ý chính, kỹ thuật quan trọng, gợi ý trình bày.\n\n"
            f"Tài liệu:\n{text}"
        )
        payload = {                                # Đóng gói dữ liệu gửi lên Google Gemini API
            "systemInstruction": {"parts": [{"text": "Bạn là trợ lý học tập. Ưu tiên tiếng Việt, ngắn gọn."}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 2048},
        }
        headers = {"Content-Type": "application/json", "x-goog-api-key": LLM_API_KEY} # Gắn API Key

        try:
            res = requests.post(LLM_API_URL, headers=headers, json=payload, timeout=90) # Gọi Gemini API
            res.raise_for_status()                 # Báo lỗi ngay nếu HTTP trả về 4xx / 5xx
            candidates = res.json().get("candidates") or [] # Lấy danh sách phương án AI trả về
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            texts = [p.get("text") for p in parts if p.get("text")] # Gom các đoạn chữ lại
            result = "\n".join(texts).strip() or "Gemini không trả về nội dung."
            status = "done"                        # Đánh dấu hoàn thành
        except Exception as e:
            result, status = f"Lỗi gọi Gemini: {e}", "failed" # Ghi nhận lỗi nếu gọi API thất bại

        with SessionLocal() as bg_db:              # Mở kết nối DB riêng (vì db của request đã đóng!)
            t = bg_db.get(Task, task_id)           # Tìm lại bản ghi Task vừa tạo theo mã ID
            if t:
                t.result_text = result             # Lưu kết quả AI (output) xuống PostgreSQL
                t.status = status                  # Đổi trạng thái running -> done / failed
                bg_db.commit()                     # Ghi nhận thay đổi xuống DB (tự đóng bg_db khi xong)

    background_tasks.add_task(run_task)            # 3. Đẩy hàm run_task chạy ngầm
    return RedirectResponse(f"/tasks/{task_id}", status_code=303) # Mở ngay trang theo dõi (< 50ms)


@app.get("/tasks/{task_id}", response_class=HTMLResponse, include_in_schema=False)
def task_status_page(task_id: int, request: Request, db: Session = Depends(get_db)):
    task = db.get(Task, task_id)                   # Lấy đúng Task theo mã ID trong PostgreSQL
    if not task:                                   # Không tìm thấy thì quay về trang chủ
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(             # Render trang theo dõi (tự reload 3s khi running)
        request=request, name="task_status.html", context={"task": task}
    )