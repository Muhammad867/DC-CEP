import os
import sqlite3
import httpx
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()

DATA_DIR = "/app/data"
DB_PATH = os.path.join(DATA_DIR, "gateway.db")
STORAGE_NODES = os.getenv("STORAGE_NODES", "http://storage_node_1:8000,http://storage_node_2:8000,http://storage_node_3:8000").split(",")

# Ensure templates directory exists before starting
os.makedirs("templates", exist_ok=True)
templates = Jinja2Templates(directory="templates")

def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metadata (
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

@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT filename, size, timestamp FROM metadata ORDER BY timestamp DESC')
    files = cursor.fetchall()
    conn.close()
    file_list = [{"filename": f[0], "size": f[1], "timestamp": f[2]} for f in files]
    return templates.TemplateResponse(request=request, name="index.html", context={"request": request, "files": file_list})

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename missing")
    
    content = await file.read()
    filename = file.filename
    size = len(content)
    
    success_nodes = []
    
    # Replicate horizontally across all defined storage nodes
    async with httpx.AsyncClient() as client:
        for node_url in STORAGE_NODES:
            try:
                # Forward file to node
                response = await client.post(
                    f"{node_url}/upload",
                    data={"filename": filename},
                    files={"file": (filename, content, file.content_type)},
                    timeout=15.0
                )
                if response.status_code == 200:
                    success_nodes.append(node_url)
                else:
                    print(f"Failed to upload to {node_url}: {response.text}")
            except Exception as e:
                print(f"Error uploading to {node_url}: {e}")
                
    if not success_nodes:
        raise HTTPException(status_code=500, detail="Failed to upload to any storage node. Cluster may be offline.")
        
    # Update Metadata DB
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO metadata (filename, size) VALUES (?, ?)', (filename, size))
    conn.commit()
    conn.close()
    
    return {"message": "File uploaded and replicated successfully", "reachable_nodes": len(success_nodes)}

@app.get("/api/download/{filename}")
async def download_file(filename: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT filename FROM metadata WHERE filename = ?', (filename,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="File metadata not found in Gateway")
        
    # Attempt to fetch from any active node (Iterates blindly to simulate HA fallback)
    async with httpx.AsyncClient() as client:
        for node_url in STORAGE_NODES:
            try:
                url = f"{node_url}/download/{filename}"
                req = client.build_request("GET", url)
                r = await client.send(req, stream=True)
                if r.status_code == 200:
                    # Provide content disposition so browser downloads logic handles it appropriately
                    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
                    return StreamingResponse(r.aiter_raw(), media_type="application/octet-stream", headers=headers)
            except Exception as e:
                print(f"Node unavailable {node_url}: {e}")
                
    raise HTTPException(status_code=500, detail="File could not be retrieved from any tracking storage node. Data unavailable.")
