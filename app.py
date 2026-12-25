import os, re, shutil, tempfile, secrets
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import duckdb

APP_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
MAX_BYTES = int(os.getenv("MAX_UPLOAD_GB", "5")) * 1024**3
DATA_DIR = Path(os.getenv("DATA_DIR", "/tmp/cx-csv"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="CX Cloud CSV Viewer", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory="static"), name="static")

SENSITIVE = re.compile(r"(phone|mobile|msisdn|aadhaar|aadhar|email|e.?mail|name|address|contact|number|subscriber|customer|account|upi|pan|dob|birth|pin|password|token)", re.I)

def authorize(password):
    if not APP_PASSWORD:
        raise HTTPException(503, "ADMIN_PASSWORD is not configured.")
    if not password or not secrets.compare_digest(password, APP_PASSWORD):
        raise HTTPException(401, "Incorrect password.")

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/health")
def health():
    return {"ok": True, "service": "CX Cloud CSV Viewer"}

@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), x_admin_password: str = Header(default="")):
    authorize(x_admin_password)
    filename = (file.filename or "dataset.csv").replace("/", "_").replace("\\", "_")
    if not filename.lower().endswith(".csv"):
        raise HTTPException(400, "Please provide a .csv file.")
    tmp_path = None
    try:
        fd, tmp_name = tempfile.mkstemp(prefix="cx_", suffix=".csv", dir=DATA_DIR)
        os.close(fd)
        tmp_path = Path(tmp_name)
        total = 0
        with tmp_path.open("wb") as out:
            while True:
                chunk = await file.read(8 * 1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BYTES:
                    raise HTTPException(413, f"File exceeds configured limit ({MAX_BYTES // 1024**3} GB).")
                out.write(chunk)

        con = duckdb.connect(database=":memory:")
        path_sql = str(tmp_path).replace("'", "''")
        try:
            # Read and aggregate on the server. No record values are returned to the browser.
            con.execute(f"CREATE VIEW source_data AS SELECT * FROM read_csv_auto('{path_sql}', header=true, sample_size=100000, ignore_errors=true)")
            columns = con.execute("DESCRIBE source_data").fetchall()
            col_names = [str(row[0]) for row in columns]
            row_count = con.execute("SELECT COUNT(*) FROM source_data").fetchone()[0]
            missing = []
            for col in col_names:
                if SENSITIVE.search(col):
                    continue
                safe = col.replace('"', '""')
                nulls = con.execute(f'SELECT COUNT(*) FROM source_data WHERE "{safe}" IS NULL').fetchone()[0]
                missing.append({"column": col[:80], "missing": int(nulls)})
            numeric = []
            for row in columns:
                col, dtype = str(row[0]), str(row[1]).upper()
                if SENSITIVE.search(col) or not any(t in dtype for t in ("INT", "DOUBLE", "FLOAT", "DECIMAL", "REAL", "HUGEINT")):
                    continue
                safe = col.replace('"', '""')
                stats = con.execute(
                    f'SELECT MIN(TRY_CAST("{safe}" AS DOUBLE)), MAX(TRY_CAST("{safe}" AS DOUBLE)), AVG(TRY_CAST("{safe}" AS DOUBLE)) FROM source_data'
                ).fetchone()
                numeric.append({
                    "column": col[:80],
                    "min": stats[0], "max": stats[1],
                    "average": round(stats[2], 4) if stats[2] is not None else None
                })
            return JSONResponse({
                "filename": filename, "size_bytes": total,
                "rows": int(row_count), "columns": len(col_names),
                "column_names": [c[:80] for c in col_names if not SENSITIVE.search(c)],
                "missing_values": missing,
                "numeric_summary": numeric,
                "privacy": "Record-level data was not returned. Sensitive-looking columns were excluded from summaries."
            })
        finally:
            con.close()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, "Could not parse this CSV. Check encoding, delimiter, and file integrity.") from exc
    finally:
        await file.close()
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

