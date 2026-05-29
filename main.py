"""
天海石油AI数据分析系统 - FastAPI后端
提供REST API：数据导入、AI查询、图表数据
"""
import os
import json
import sqlite3
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
import openpyxl

from database import get_conn, init_db, DB_PATH
from ai_engine import ask, set_api_key

app = FastAPI(title="天海石油AI分析系统")

# CORS：允许前端访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==== 数据模型 ====
class QueryRequest(BaseModel):
    question: str

class ApiKeyRequest(BaseModel):
    api_key: str

# ==== 启动时初始化 ====
@app.on_event("startup")
def startup():
    init_db()
    # 从环境变量读取DeepSeek密钥
    dk = os.environ.get("DEEPSEEK_API_KEY", "")
    if dk:
        set_api_key(dk)


# ==== 健康检查 ====
@app.get("/api/health")
def health():
    return {"status": "ok", "db": os.path.exists(DB_PATH)}


# ==== 站点列表 ====
@app.get("/api/stations")
def get_stations():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM stations ORDER BY station_no")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"stations": rows}


# ==== 概览数据 ====
@app.get("/api/overview")
def get_overview():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as c FROM stations")
    stations = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM customers")
    customers = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) as c FROM transactions")
    transactions = cur.fetchone()["c"]
    cur.execute("SELECT SUM(amount) as total FROM transactions")
    total_amount = cur.fetchone()["total"] or 0
    cur.execute("SELECT COUNT(DISTINCT date) as days FROM price_calendar")
    days = cur.fetchone()["days"]
    conn.close()
    return {
        "stations": stations,
        "customers": customers,
        "transactions": transactions,
        "total_amount": round(total_amount, 2),
        "calendar_days": days,
    }


# ==== 上传Excel导入客户数据 ====
@app.post("/api/upload")
async def upload_excel(file: UploadFile = File(...)):
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(400, "请上传.xlsx文件")

    content = await file.read()
    tmp_path = f"/tmp/{file.filename}"
    with open(tmp_path, "wb") as f:
        f.write(content)

    try:
        wb = openpyxl.load_workbook(tmp_path)
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        # 检查是否符合样表结构
        expected = ["手机号", "最后加油时间", "最后充值时间", "最后加油站点ID"]
        if not all(h in headers for h in expected):
            raise HTTPException(400, f"表头不符合标准: 缺少必要字段，现有: {headers}")

        # 导入数据
        conn = get_conn()
        cur = conn.cursor()
        count = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            vals = [str(v) if v is not None else "" for v in row]
            if not vals[0]:
                continue  # 跳过空行
            placeholders = ",".join(["?"] * (len(headers) + 1))
            cols = ",".join(headers + ["import_batch"])
            cur.execute(
                f"INSERT INTO customers ({cols}) VALUES ({placeholders})",
                vals + ["upload_" + file.filename]
            )
            count += 1
        conn.commit()
        conn.close()

        cur.execute("INSERT INTO operation_logs (action, detail) VALUES (?, ?)",
                    ("upload", f"上传{file.filename},导入{count}条"))
        conn.commit()
        conn.close()

        return {"success": True, "rows": count, "headers": headers}
    except Exception as e:
        raise HTTPException(400, f"导入失败: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# ==== AI查询 ====
@app.post("/api/query")
def query(request: QueryRequest):
    if not request.question.strip():
        raise HTTPException(400, "请输入问题")
    result = ask(request.question)
    return result


# ==== 设置API密钥 ====
@app.post("/api/set-key")
def set_key(request: ApiKeyRequest):
    set_api_key(request.api_key)
    return {"success": True}


# ==== 导出数据 ====
@app.get("/api/export/tables/{table}")
def export_table(table: str, format: str = "json"):
    allowed = ["customers", "transactions", "stations", "price_calendar"]
    if table not in allowed:
        raise HTTPException(400, f"不支持的表格: {table}")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {table} LIMIT 5000")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()

    if format == "json":
        return {"table": table, "rows": rows, "count": len(rows)}
    return JSONResponse(content=rows)


# ==== 图表数据API（预置分析维度） ====
@app.get("/api/chart/daily-sales")
def daily_sales():
    """每日销售额趋势"""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT substr(trans_time,1,10) as day,
               COUNT(*) as trans_count,
               ROUND(SUM(amount),2) as total_amount,
               ROUND(AVG(amount),2) as avg_amount
        FROM transactions
        GROUP BY day
        ORDER BY day
        LIMIT 31
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"data": rows}


@app.get("/api/chart/station-rank")
def station_rank():
    """站点销售额排名"""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT station_name,
               COUNT(*) as trans_count,
               ROUND(SUM(amount),2) as total_amount
        FROM transactions
        GROUP BY station_no
        ORDER BY total_amount DESC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"data": rows}


@app.get("/api/chart/oil-type")
def oil_type_dist():
    """油品类型分布"""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT oil_type,
               COUNT(*) as trans_count,
               ROUND(SUM(amount),2) as total_amount
        FROM transactions
        GROUP BY oil_type
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"data": rows}


@app.get("/api/chart/weekday-analysis")
def weekday_analysis():
    """工作日vs双休日对比"""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT date_type,
               COUNT(*) as trans_count,
               ROUND(SUM(amount),2) as total_amount,
               ROUND(AVG(amount),2) as avg_amount
        FROM transactions
        GROUP BY date_type
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"data": rows}


@app.get("/api/chart/price-impact")
def price_impact():
    """油价变动对交易影响"""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT price_change,
               COUNT(*) as trans_count,
               ROUND(SUM(amount),2) as total_amount,
               ROUND(AVG(liter),2) as avg_liter
        FROM transactions
        GROUP BY price_change
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"data": rows}


# ==== 操作日志 ====
@app.get("/api/logs")
def get_logs(limit: int = 20):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM operation_logs ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"logs": rows}


# ==== 静态文件（前端） ====
from fastapi.staticfiles import StaticFiles
from pathlib import Path

static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
# index.html 挂载到根路径
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
