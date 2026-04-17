import os
import sqlite3
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
import aiofiles

app = FastAPI()

DATA_DIR = "/app/data"
DB_PATH = os.path.join(DATA_DIR, "node.db")

def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS files (
            filename TEXT PRIMARY KEY,
            size INTEGER,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

@app.on_event("startup")
def startup_event():
    init_db()

@app.post("/upload")
async def upload_file(filename: str = Form(...), file: UploadFile = File(...)):
    file_path = os.path.join(DATA_DIR, filename)
    file_size = 0
    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()
        file_size = len(content)
        await out_file.write(content)
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO files (filename, size) VALUES (?, ?)', (filename, file_size))
    conn.commit()
    conn.close()
    
    return {"message": f"Successfully stored {filename}", "size": file_size}

@app.get("/download/{filename}")
async def download_file(filename: str):
    file_path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found on this node")
    return FileResponse(path=file_path, filename=filename)

@app.get("/health")
def health_check():
    return {"status": "ok", "node": os.getenv("NODE_ID", "unknown")}

@app.get("/files")
def list_files():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT filename, size, timestamp FROM files')
    files = cursor.fetchall()
    conn.close()
    return {"files": [{"filename": f[0], "size": f[1], "timestamp": f[2]} for f in files]}
