import sys
import os
import subprocess
import uuid
import shutil
from typing import List
from urllib.parse import quote
from fastapi import FastAPI, UploadFile, Form
from fastapi.responses import Response, FileResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/voucher/upload")
async def upload_voucher(
    files: List[UploadFile],
    company: str = Form("和新管理顧問有限公司"),
    format: str = Form("pdf")
):
    # 建立臨時資料夾（例如 uploads/session_xxx）
    session_id = str(uuid.uuid4())[:8]
    input_folder = os.path.join("uploads", f"session_{session_id}")
    os.makedirs(input_folder, exist_ok=True)

    output_path = "output"
    os.makedirs(output_path, exist_ok=True)

    # ✅ 儲存所有上傳檔案
    for file in files:
        file_path = os.path.join(input_folder, file.filename)
        with open(file_path, "wb") as f:
            f.write(await file.read())

    # ✅ 呼叫 main.py，傳入「資料夾路徑」即可（沿用你原邏輯）
    python_exec = sys.executable
    cmd = [
        python_exec,
        os.path.join(os.path.dirname(__file__), "main.py"),
        input_folder,          # <-- 傳資料夾，不改 main.py
        "-o", output_path,
        "-r", "all",
        "-v", format,
        "-c", company,
    ]

    process = subprocess.run(cmd, capture_output=True, text=True)

    # ✅ 找出傳票檔案
    if process.returncode == 0:
        voucher_path = None
        for line in process.stdout.splitlines():
            if "傳票文件" in line and ("output" in line or "\\" in line or "/" in line):
                voucher_path = line.split(":")[-1].strip()
                break

        # ✅ 成功回傳 PDF 檔案
        if voucher_path and os.path.exists(voucher_path):
            filename = os.path.basename(voucher_path)
            media_type = (
                "application/pdf"
                if filename.lower().endswith(".pdf")
                else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

            try:
                shutil.rmtree(input_folder)
            except Exception:
                pass

            # ✅ 建立 FileResponse
            response = FileResponse(voucher_path, media_type=media_type)

            # ✅ 用 RFC5987 標準方式處理中文檔名
            filename_encoded = quote(filename)
            response.headers["content-disposition"] = f"attachment; filename*=UTF-8''{filename_encoded}"

            # ✅ 注意！必須暴露「小寫版 header」才會讓瀏覽器可讀
            response.headers["access-control-expose-headers"] = "content-disposition"

            return response

        # 若未找到輸出檔案，仍回傳 stdout
        return {"status": "ok", "stdout": process.stdout, "stderr": process.stderr}

    return {"status": "error", "stdout": process.stdout, "stderr": process.stderr}