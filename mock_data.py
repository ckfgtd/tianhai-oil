"""
天海石油 - 模拟数据生成器
生成：
  1. 19座加油站基础数据
  2. 2025年12月油价日历 + 节假日
  3. 客户画像数据（基于样表结构）
  4. 交易流水数据
"""
import random
import hashlib
from datetime import datetime, timedelta
from database import get_conn, init_db

random.seed(42)

# ========= 1. 19座加油站 =========
STATIONS = [
    ("TH001", "天海石油十堰北京路站", "十堰市北京路"),
    ("TH002", "天海石油十堰人民路站", "十堰市人民路"),
    ("TH003", "天海石油十堰武当路站", "十堰市武当路"),
    ("TH004", "天海石油十堰车城路站", "十堰市车城路"),
    ("TH005", "天海石油十堰公园路站", "十堰市公园路"),
    ("TH006", "天海石油十堰东岳路站", "十堰市东岳路"),
    ("TH007", "天海石油十堰朝阳路站", "十堰市朝阳路"),
    ("TH008", "天海石油十堰柳林路站", "十堰市柳林路"),
    ("TH009", "天海石油十堰江苏路站", "十堰市江苏路"),
    ("TH010", "天海石油十堰浙江路站", "十堰市浙江路"),
    ("TH011", "天海石油十堰凯旋大道站", "十堰市凯旋大道"),
    ("TH012", "天海石油十堰发展大道站", "十堰市发展大道"),
    ("TH013", "天海石油十堰建设大道站", "十堰市建设大道"),
    ("TH014", "天海石油十堰天津路站", "十堰市天津路"),
    ("TH015", "天海石油十堰辽宁路站", "十堰市辽宁路"),
    ("TH016", "天海石油十堰东风大道站", "十堰市东风大道"),
    ("TH017", "天海石油十堰白浪路站", "十堰市白浪路"),
    ("TH018", "天海石油十堰丹江路站", "十堰市丹江路"),
    ("TH019", "天海石油十堰郧阳路站", "十堰市郧阳路"),
]

# ========= 2. 2025年12月油价与日历 =========
def build_calendar():
    """构建2025年12月油价日历"""
    # 2025年12月调价窗口：12月3日、12月17日、12月31日
    # 基准价：92# 7.50元/L, 95# 8.05元/L, 0#柴油 7.15元/L
    price_92 = 7.50
    price_95 = 8.05
    price_0 = 7.15

    calendar = {}

    # 节假日：12月无大型法定假日，但标注双休日
    # 2025-12-01 是周一
    holidays = {
        "2025-12-06": ("双休日", "weekend"),
        "2025-12-07": ("双休日", "weekend"),
        "2025-12-13": ("双休日", "weekend"),
        "2025-12-14": ("双休日", "weekend"),
        "2025-12-20": ("双休日", "weekend"),
        "2025-12-21": ("双休日", "weekend"),
        "2025-12-27": ("双休日", "weekend"),
        "2025-12-28": ("双休日", "weekend"),
    }

    # 油价调整记录
    price_events = {
        "2025-12-03": ("涨价", 0.12, 0.14, 0.10),
        "2025-12-17": ("涨价", 0.08, 0.09, 0.07),
        "2025-12-31": ("降价", -0.10, -0.11, -0.09),
    }

    for d in range(1, 32):
        date = f"2025-12-{d:02d}"
        change = "平价"
        delta_92 = 0
        delta_95 = 0
        delta_0 = 0

        if date in price_events:
            evt = price_events[date]
            change = evt[0]
            delta_92 = evt[1]
            delta_95 = evt[2]
            delta_0 = evt[3]

        is_weekend = 1 if date in holidays else 0
        is_holiday = 1 if date in holidays else 0
        h_name = holidays.get(date, ("", ""))[0]

        calendar[date] = {
            "92#": round(price_92 + delta_92, 2),
            "95#": round(price_95 + delta_95, 2),
            "0#柴油": round(price_0 + delta_0, 2),
            "price_change": change,
            "is_weekend": is_weekend,
            "is_holiday": is_holiday,
            "holiday_name": h_name,
        }

        # 调价后更新基准价
        if date in price_events:
            price_92 += delta_92
            price_95 += delta_95
            price_0 += delta_0

    return calendar


# ========= 3. 模拟客户数据 =========
def gen_customers(count=200):
    phone_base = 13800000000
    names_pool = ["张伟", "王芳", "李强", "刘洋", "陈静", "杨勇", "赵敏", "黄磊",
                  "周杰", "吴婷", "徐明", "孙丽", "马超", "朱红", "胡波", "郭雪",
                  "林峰", "何琳", "高飞", "罗静", "梁辉", "宋丹", "唐亮", "韩冰",
                  "曹阳", "邓萍", "许杰", "彭艳", "苏磊", "潘霞"]
    oil_types = ["92#", "95#", "0#柴油"]
    pay_methods = ["微信支付", "支付宝", "现金", "加油卡"]
    groups = ["普通客户", "会员客户", "VIP客户", "企业客户"]
    time_slots = ["06:00-09:00", "09:00-12:00", "12:00-14:00", "14:00-17:00",
                  "17:00-20:00", "20:00-23:00"]

    customers = []
    for i in range(count):
        phone = str(phone_base + i)
        station = random.choice(STATIONS)
        oil = random.choice(oil_types)
        pay = random.choice(pay_methods)
        group = random.choice(groups)
        # 随机天数的最后加油时间（2025年12月范围内）
        days_back = random.randint(1, 90)
        last_fuel = (datetime(2025, 12, 31) - timedelta(days=days_back)).strftime("%Y-%m-%d %H:%M")
        last_recharge = (datetime(2025, 12, 31) - timedelta(days=random.randint(1, 120))).strftime("%Y-%m-%d %H:%M")
        fuel_count = random.randint(3, 60)

        customers.append((
            phone,
            last_fuel,
            last_recharge,
            station[0],
            oil,
            random.randint(0, 20),
            random.choice(time_slots),
            random.choice(time_slots),
            f"{random.randint(100, 500)}元",
            round(random.uniform(50, 100), 2),
            round(random.uniform(200, 500), 2),
            pay,
            f"{random.randint(7, 60)}天",
            random.choice(["工作日", "节假日", "不限"]),
            random.choice(["高峰", "平峰"]),
            round(random.uniform(50, 150), 2),
            round(random.uniform(200, 500), 2),
            random.choice(["工作日", "不限"]),
            round(random.uniform(100, 300), 2),
            random.randint(0, 180),
            random.choice(time_slots),
            random.choice(["高峰", "平峰"]),
            fuel_count,
            round(random.uniform(150, 350), 2),
            group,
            random.randint(0, 365),
        ))
    return customers


# ========= 4. 模拟交易流水 =========
def gen_transactions(calendar, count=1000):
    oil_types = ["92#", "95#", "0#柴油"]
    name_pool = ["张伟", "王芳", "李强", "刘洋", "陈静", "杨勇", "赵敏",
                 "周杰", "吴婷", "徐明", "孙丽", "马超", "朱红", "胡波"]

    transactions = []
    dates = list(calendar.keys())

    for _ in range(count):
        date = random.choice(dates)
        cal = calendar[date]
        station = random.choice(STATIONS)
        oil = random.choice(oil_types)
        price = cal[oil]
        # 加油量 10~60L
        liter = round(random.uniform(10, 60), 2)
        amount = round(liter * price, 2)
        hour = random.randint(6, 22)
        minute = random.randint(0, 59)
        trans_time = f"{date} {hour:02d}:{minute:02d}"

        # 根据节假日属性调整
        date_type = "工作日"
        if cal["is_weekend"]:
            date_type = "双休日"
        if cal["holiday_name"]:
            date_type = cal["holiday_name"]

        # 周末加油量略高（模拟波动）
        if cal["is_weekend"]:
            liter = round(liter * 1.15, 2)
            amount = round(liter * price, 2)

        # 调价日前交易量冲高（模拟）
        if cal["price_change"] == "涨价":
            liter = round(liter * 1.25, 2)
            amount = round(liter * price, 2)

        name = random.choice(name_pool)
        phone = str(13800000000 + random.randint(0, 999))

        transactions.append((
            station[0], station[1], trans_time, name, phone,
            oil, amount, liter, price, date_type, cal["price_change"]
        ))
    return transactions


# ========= 5. 执行导入 =========
def seed_all():
    init_db()
    conn = get_conn()
    cur = conn.cursor()

    print("== 导入站点 ==")
    for st in STATIONS:
        cur.execute(
            "INSERT OR IGNORE INTO stations (station_no, station_name, address) VALUES (?, ?, ?)",
            st
        )
    print(f"  已导入 {len(STATIONS)} 个站点")

    print("== 生成油价日历 ==")
    calendar = build_calendar()
    for date, cal in calendar.items():
        for oil_type in ["92#", "95#", "0#柴油"]:
            cur.execute("""
                INSERT OR IGNORE INTO price_calendar
                (date, oil_type, price, price_change, is_weekend, is_holiday, holiday_name)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (date, oil_type, cal[oil_type], cal["price_change"],
                  cal["is_weekend"], cal["is_holiday"], cal["holiday_name"]))
    print(f"  已导入 {len(calendar)} 天油价日历")

    print("== 生成客户画像 ==")
    customers = gen_customers(200)
    placeholders = ",".join(["?"] * 26)
    cur.executemany(f"""
        INSERT INTO customers (
            手机号, 最后加油时间, 最后充值时间, 最后加油站点ID, 油品偏好,
            充值次数, 加油时段偏好, 充值时段偏好, 支付金额区间偏好,
            最小支付金额, 最大支付金额, 支付方式偏好, 平均充值周期,
            工作日偏好, 高峰期偏好, 最小加油金额, 最大加油金额,
            充值工作日偏好, 平均支付金额, 流失天数, 加油小时偏好,
            充值高峰期偏好, 加油次数, 加油客单价, 群体, 充值流失天数,
            import_batch
        ) VALUES ({placeholders}, 'mock_001')
    """, customers)
    print(f"  已导入 {len(customers)} 条客户数据")

    print("== 生成交易流水 ==")
    txn = gen_transactions(calendar, 1200)
    placeholders = ",".join(["?"] * 11)
    cur.executemany(f"""
        INSERT INTO transactions (
            station_no, station_name, trans_time, customer_name, phone,
            oil_type, amount, liter, unit_price, date_type, price_change
        ) VALUES ({placeholders})
    """, txn)
    print(f"  已导入 {len(txn)} 条交易流水")

    cur.execute("INSERT INTO operation_logs (action, detail) VALUES (?, ?)",
                ("seed_data", f"导入站点{len(STATIONS)}个,客户{len(customers)}条,交易{len(txn)}条"))
    conn.commit()
    conn.close()
    print("== 数据初始化完成 ==")
    return calendar


def seed_monthly(years, months):
    """为指定年份和月份列表生成油价日历和交易流水（每个月独立生成）"""
    conn = get_conn()
    cur = conn.cursor()

    # 从12月结束的价格继续延续（与 build_calendar 计算结果一致）
    price_92 = 7.50 + 0.12 + 0.08 - 0.10  # 7.60
    price_95 = 8.05 + 0.14 + 0.09 - 0.11  # 8.17
    price_0 = 7.15 + 0.10 + 0.07 - 0.09   # 7.23

    oil_types = ["92#", "95#", "0#柴油"]
    oil_weights = [6, 3, 1]
    name_pool = ["张伟", "王芳", "李强", "刘洋", "陈静", "杨勇", "赵敏",
                 "周杰", "吴婷", "徐明", "孙丽", "马超", "朱红", "胡波"]

    # 2025年主要节假日
    holidays_map = {
        (1, 28): "春节假期", (1, 29): "春节假期", (1, 30): "春节假期",
        (1, 31): "春节假期", (2, 1): "春节假期", (2, 2): "春节假期",
        (2, 3): "春节假期", (2, 4): "春节假期",
        (5, 1): "劳动节", (10, 1): "国庆节",
    }

    for year in years:
        for month in months:
            seasonal_adj = 0.0
            volume_factor = 1.0
            if month in (1, 2):
                seasonal_adj = 0.2
                volume_factor = 1.15
            elif month in (7, 8):
                seasonal_adj = 0.3
                volume_factor = 1.20

            # 当月天数
            if month == 2:
                days_in_month = 29 if (year % 4 == 0 and year % 100 != 0) or year % 400 == 0 else 28
            elif month in (4, 6, 9, 11):
                days_in_month = 30
            else:
                days_in_month = 31

            # 调价事件（每月1日和15日）
            price_events = {}
            for day in [1, 15]:
                if day <= days_in_month:
                    adj_92 = round(random.uniform(-0.15, 0.20), 2)
                    adj_95 = round(adj_92 * 1.07, 2)
                    adj_0 = round(adj_92 * 0.95, 2)
                    change_type = "涨价" if adj_92 > 0 else ("降价" if adj_92 < 0 else "平价")
                    price_events[day] = (change_type, adj_92, adj_95, adj_0)

            # 构建当月日历
            calendar = {}
            for d in range(1, days_in_month + 1):
                date = f"{year}-{month:02d}-{d:02d}"
                dt = datetime(year, month, d)
                is_weekend = 1 if dt.weekday() >= 5 else 0

                h_name = holidays_map.get((month, d), "")
                if is_weekend and not h_name:
                    h_name = "双休日"
                is_holiday = 1 if h_name else 0

                change = "平价"
                delta_92 = delta_95 = delta_0 = 0.0

                if d in price_events:
                    evt = price_events[d]
                    change = evt[0]
                    delta_92 = evt[1]
                    delta_95 = evt[2]
                    delta_0 = evt[3]

                p_92 = round(price_92 + seasonal_adj + delta_92, 2)
                p_95 = round(price_95 + seasonal_adj * 1.07 + delta_95, 2)
                p_0 = round(price_0 + seasonal_adj * 0.95 + delta_0, 2)

                calendar[date] = {
                    "92#": p_92,
                    "95#": p_95,
                    "0#柴油": p_0,
                    "price_change": change,
                    "is_weekend": is_weekend,
                    "is_holiday": is_holiday,
                    "holiday_name": h_name,
                }

                if d in price_events:
                    price_92 += delta_92
                    price_95 += delta_95
                    price_0 += delta_0

            # 写入油价日历（INSERT OR IGNORE 避免重复）
            cal_count = 0
            for date, cal in calendar.items():
                for oil_type in oil_types:
                    cur.execute("""
                        INSERT OR IGNORE INTO price_calendar
                        (date, oil_type, price, price_change, is_weekend, is_holiday, holiday_name)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (date, oil_type, cal[oil_type], cal["price_change"],
                          cal["is_weekend"], cal["is_holiday"], cal["holiday_name"]))
                    if cur.rowcount > 0:
                        cal_count += 1

            # 生成当月交易流水
            txn_target = random.randint(800, 1200)
            dates_list = list(calendar.keys())
            transactions = []

            for _ in range(txn_target):
                date = random.choice(dates_list)
                cal = calendar[date]
                station = random.choice(STATIONS)
                oil = random.choices(oil_types, weights=oil_weights, k=1)[0]
                price = cal[oil]

                liter = round(random.uniform(10, 60), 2)
                liter = round(liter * volume_factor, 2)
                amount = round(liter * price, 2)

                hour = random.randint(6, 22)
                minute = random.randint(0, 59)
                trans_time = f"{date} {hour:02d}:{minute:02d}"

                date_type = "工作日"
                if cal["is_weekend"]:
                    date_type = "双休日"
                if cal["holiday_name"] and cal["holiday_name"] != "双休日":
                    date_type = cal["holiday_name"]

                if cal["is_weekend"]:
                    liter = round(liter * 1.15, 2)
                    amount = round(liter * price, 2)

                if cal["price_change"] == "涨价":
                    liter = round(liter * 1.25, 2)
                    amount = round(liter * price, 2)

                name = random.choice(name_pool)
                phone = str(13800000000 + random.randint(0, 999))

                transactions.append((
                    station[0], station[1], trans_time, name, phone,
                    oil, amount, liter, price, date_type, cal["price_change"]
                ))

            placeholders = ",".join(["?"] * 11)
            cur.executemany(f"""
                INSERT INTO transactions (
                    station_no, station_name, trans_time, customer_name, phone,
                    oil_type, amount, liter, unit_price, date_type, price_change
                ) VALUES ({placeholders})
            """, transactions)

            print(f"  {year}-{month:02d}: 油价日历 {cal_count} 条, 交易流水 {len(transactions)} 条")

    conn.commit()
    conn.close()
    print("== 月度数据导入完成 ==")


if __name__ == "__main__":
    seed_all()
    seed_monthly([2025], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
