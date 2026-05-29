"""
天海石油AI - DeepSeek NL-to-SQL 引擎
自然语言 → SQL → 查询结果 → 分析结论
"""
import os
import json
import re
import sqlite3
from openai import OpenAI
from database import get_conn, get_schema_info, DB_PATH

# 从环境变量读取DeepSeek API密钥
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

client = None
if DEEPSEEK_API_KEY:
    client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=BASE_URL)


def set_api_key(key):
    global client
    DEEPSEEK_API_KEY = key
    client = OpenAI(api_key=key, base_url=BASE_URL)


def nl_to_sql(question):
    """将自然语言转为SQL查询"""
    if not client:
        return {"error": "DeepSeek API 未配置，请设置 DEEPSEEK_API_KEY"}

    schema = get_schema_info()

    # 定义表格关系说明
    schema_context = f"""
数据库是SQLite，包含以下表：

{schema}

查询规则：
1. 只能使用 SELECT 查询，不允许 INSERT/UPDATE/DELETE/DROP
2. customers 表：客户画像数据
3. transactions 表：加油交易流水
4. price_calendar 表：每日油价与节假日日历
5. stations 表：加油站信息
6. 日期格式：YYYY-MM-DD 或 YYYY-MM-DD HH:MM
7. 返回完整的SQL语句，不要加任何解释
8. 如果问题无法用SQL回答，返回 --NO_ANSWER: 原因
"""

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": f"你是一个加油数据分析专家。将用户的问题转换为SQLite查询语句。{schema_context}"},
                {"role": "user", "content": question}
            ],
            temperature=0.1,
            max_tokens=500,
        )
        sql = resp.choices[0].message.content.strip()

        # 清理SQL：去掉markdown代码块标记
        sql = re.sub(r'```sql\s*', '', sql)
        sql = re.sub(r'```\s*', '', sql)
        sql = sql.strip()

        # 安全检查
        if sql.upper().startswith("--NO_ANSWER"):
            return {"error": sql, "sql": sql}

        if not sql.upper().lstrip().startswith("SELECT"):
            return {"error": f"生成的语句不是SELECT: {sql[:100]}", "sql": sql}

        # 执行查询
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(sql)
        results = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in results]
        conn.close()

        return {
            "sql": sql,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
    except Exception as e:
        return {"error": f"查询失败: {str(e)}", "sql": ""}


def analyze_results(question, query_result):
    """基于查询结果生成分析结论"""
    if not client:
        return {"conclusion": "（AI未配置，无法生成分析）"}

    if "error" in query_result:
        return {"conclusion": f"查询出错：{query_result['error']}"}

    data_preview = json.dumps(query_result.get("rows", [])[:10], ensure_ascii=False, indent=2)
    total = query_result.get("row_count", 0)

    # 额外取全量站点对比数据（辅助分析用）
    context_extra = ""
    try:
        conn = get_conn()
        cur = conn.cursor()
        # 各站点总销售额
        cur.execute("""
            SELECT station_name, COUNT(*) as cnt, ROUND(SUM(amount),2) as total
            FROM transactions GROUP BY station_no ORDER BY total DESC
        """)
        station_rank = [dict(r) for r in cur.fetchall()]
        if len(station_rank) > 1:
            context_extra += "\n【全站点销售额排名供参考】\n" + json.dumps(station_rank, ensure_ascii=False, indent=2)
        # 整体概况
        cur.execute("SELECT COUNT(*) as txn, ROUND(SUM(amount),2) as total, ROUND(AVG(amount),2) as avg FROM transactions")
        overview = dict(cur.fetchone())
        context_extra += f"\n【整体概况】交易{overview['txn']}笔,总额{overview['total']}元,均{overview['avg']}元/笔\n"
        conn.close()
    except:
        pass

    prompt = f"""你是一个加油站经营数据分析专家。根据以下数据，回答用户的问题，给出分析结论和营销建议。

用户问题：{question}

查询结果：共{total}条记录
数据预览：{data_preview}
{context_extra}

请用 **Markdown 格式** 输出，要包含：
1. **数据规律总结**（用数字说话，**加粗**关键数字）
2. **关联因素分析**（如果有全站对比数据，分析差异原因）
3. **经营建议**（营销参考、优化方向）

输出要点：
- 数字一律 **加粗**
- 分类内容用 ### 标题和 - 列表
- 关键结论用 `代码块` 标记数字
- 简洁中文，突出结论
"""

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "你是加油站经营数据分析专家，用简洁的中文输出分析结论，突出数据。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=800,
        )
        conclusion = resp.choices[0].message.content.strip()
        return {"conclusion": conclusion}
    except Exception as e:
        return {"conclusion": f"分析生成失败: {str(e)}"}


def ask(question):
    """一站式：自然语言 → SQL → 查询 → 分析"""
    qr = nl_to_sql(question)
    analysis = analyze_results(question, qr)
    return {
        "question": question,
        "sql": qr.get("sql", ""),
        "columns": qr.get("columns", []),
        "rows": qr.get("rows", []),
        "row_count": qr.get("row_count", 0),
        "error": qr.get("error", None),
        "conclusion": analysis.get("conclusion", ""),
    }
