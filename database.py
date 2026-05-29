"""
天海石油AI数据分析系统 - 数据库模型
SQLite单文件，5张表：站点、客户画像、交易、油价日历、操作日志
"""
import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "tianhai.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_conn()
    cursor = conn.cursor()

    # 1. 站点表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            station_no TEXT UNIQUE NOT NULL,
            station_name TEXT NOT NULL,
            address TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 2. 油价日历表（每日油价 + 节假日属性）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS price_calendar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            oil_type TEXT NOT NULL DEFAULT '92#',
            price REAL NOT NULL,
            price_change TEXT DEFAULT '平价',
            is_weekend INTEGER DEFAULT 0,
            is_holiday INTEGER DEFAULT 0,
            holiday_name TEXT DEFAULT '',
            UNIQUE(date, oil_type)
        )
    """)

    # 3. 客户画像表（对照样表结构）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            手机号 TEXT,
            最后加油时间 TEXT,
            最后充值时间 TEXT,
            最后加油站点ID TEXT,
            油品偏好 TEXT,
            充值次数 INTEGER DEFAULT 0,
            加油时段偏好 TEXT,
            充值时段偏好 TEXT,
            支付金额区间偏好 TEXT,
            最小支付金额 REAL DEFAULT 0,
            最大支付金额 REAL DEFAULT 0,
            支付方式偏好 TEXT,
            平均充值周期 TEXT,
            工作日偏好 TEXT,
            高峰期偏好 TEXT,
            最小加油金额 REAL DEFAULT 0,
            最大加油金额 REAL DEFAULT 0,
            充值工作日偏好 TEXT,
            平均支付金额 REAL DEFAULT 0,
            流失天数 INTEGER DEFAULT 0,
            加油小时偏好 TEXT,
            充值高峰期偏好 TEXT,
            加油次数 INTEGER DEFAULT 0,
            加油客单价 REAL DEFAULT 0,
            群体 TEXT,
            充值流失天数 INTEGER DEFAULT 0,
            import_batch TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 4. 交易流水表（按需求2.6）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            station_no TEXT NOT NULL,
            station_name TEXT NOT NULL,
            trans_time TEXT NOT NULL,
            customer_name TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            oil_type TEXT NOT NULL DEFAULT '92#',
            amount REAL NOT NULL DEFAULT 0,
            liter REAL DEFAULT 0,
            unit_price REAL NOT NULL DEFAULT 0,
            date_type TEXT DEFAULT '工作日',
            price_change TEXT DEFAULT '平价',
            import_batch TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 5. 操作日志表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS operation_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            detail TEXT DEFAULT '',
            operator TEXT DEFAULT 'system',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 索引
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cus_phone ON customers(手机号)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cus_station ON customers(最后加油站点ID)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_station ON transactions(station_no)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_time ON transactions(trans_time)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_txn_phone ON transactions(phone)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cal_date ON price_calendar(date)")

    conn.commit()
    conn.close()
    return True


# --- 获取数据库表结构信息（给AI用） ---
def get_schema_info():
    conn = get_conn()
    cursor = conn.cursor()
    info = []

    tables = ["stations", "customers", "transactions", "price_calendar", "operation_logs"]
    for tbl in tables:
        cursor.execute(f"PRAGMA table_info({tbl})")
        cols = cursor.fetchall()
        col_str = ", ".join([f"{c['name']} ({c['type']})" for c in cols])
        # 获取示例数据
        cursor.execute(f"SELECT * FROM {tbl} LIMIT 3")
        samples = cursor.fetchall()
        sample_str = ""
        if samples:
            sample_str = " 示例: " + str([dict(s) for s in samples])
        info.append(f"表 {tbl}: {col_str}{sample_str}")
    conn.close()
    return "\n".join(info)
