"""Mock data generator for the Doris demo database.

Generates 4 DWD fact tables (user_active / order / bill / churn) at ~200K rows
each and 3 DIM tables (province / product / channel). Total ~800K DWD rows +
151 DIM rows = ~1M rows.

Design choices:
- Pure Python, no pandas dep (we want this runnable in CI without extras)
- Deterministic via `seed` so tests are reproducible
- Generates dicts (not ORM objects) so caller can serialize however they want
- Default scale = 1.0 → 200K rows per DWD. Use scale=5.0 for 1M, etc.

Per spec §9:
  dwd_user_active_di  200K rows (30 days × ~6.7K users/day)
  dwd_order_di        200K rows
  dwd_bill_di         200K rows
  dwd_churn_di        200K rows
  dim_province          31 rows
  dim_product           100 rows
  dim_channel            20 rows
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

# 31 provinces (CN mobile coverage). Code matches GB/T 2260 prefix.
PROVINCES: list[str] = [f"P{i:02d}" for i in range(1, 32)]

CHANNELS: list[tuple[str, str]] = [
    ("ONLINE", "线上"), ("OFFLINE", "线下"), ("APP", "App"), ("WECHAT", "微信"),
    ("PHONE", "电话"), ("SMS", "短信"), ("STORE", "门店"), ("AGENT", "代理"),
    ("PARTNER", "合作"), ("OTHER", "其他"),
    # 10 more
    ("DOOR", "上门"), ("KIOSK", "自助"), ("MALL", "商圈"), ("COMMUNITY", "社区"),
    ("SCHOOL", "校园"), ("ENTERPRISE", "集团"), ("CROSS", "交叉"), ("GOV", "政企"),
    ("RURAL", "农村"), ("VIP", "VIP"),
]

PRODUCT_CATEGORIES: list[str] = [
    "套餐", "增值业务", "流量包", "语音包", "短信包",
    "宽带", "视频会员", "云盘", "终端", "配件",
]


# ============================================================================
# DWD Fact Tables
# ============================================================================

def gen_user_active(
    n_users: int = 50_000,
    n_days: int = 30,
    start: str = "2026-05-01",
    seed: int = 42,
) -> list[dict[str, Any]]:
    """One row per (user, day) in the active log.

    Defaults: 50K users × 30 days = 1.5M (caller can scale down for unit tests).
    """
    rng = random.Random(seed)
    start_d = date.fromisoformat(start)
    out: list[dict[str, Any]] = []
    days = [start_d + timedelta(days=i) for i in range(n_days)]
    for user_id in range(1, n_users + 1):
        for d in days:
            out.append({
                "user_id": user_id,
                "dt": d.isoformat(),
                "is_active": rng.random() < 0.7,  # 70% daily active
                "province_code": rng.choice(PROVINCES),
            })
    return out


def gen_order(
    n_rows: int = 200_000,
    start: str = "2026-05-01",
    n_days: int = 30,
    seed: int = 43,
) -> list[dict[str, Any]]:
    """One row per order event."""
    rng = random.Random(seed)
    start_d = date.fromisoformat(start)
    days = [start_d + timedelta(days=i) for i in range(n_days)]
    out: list[dict[str, Any]] = []
    for i in range(n_rows):
        out.append({
            "order_id": f"O{i + 1:08d}",
            "user_id": rng.randint(1, 50_000),
            "dt": rng.choice(days).isoformat(),
            "amount": round(rng.uniform(9.9, 999.0), 2),
            "channel_code": rng.choice(CHANNELS)[0],
            "product_id": rng.randint(1, 100),
        })
    return out


def gen_bill(
    n_rows: int = 200_000,
    start: str = "2026-05-01",
    n_days: int = 30,
    seed: int = 44,
) -> list[dict[str, Any]]:
    """One row per billing event (postpaid cycle or prepaid recharge)."""
    rng = random.Random(seed)
    start_d = date.fromisoformat(start)
    days = [start_d + timedelta(days=i) for i in range(n_days)]
    bill_types = ["POSTPAID", "PREPAID_RECHARGE", "REFUND", "ADJUSTMENT"]
    out: list[dict[str, Any]] = []
    for i in range(n_rows):
        out.append({
            "bill_id": f"B{i + 1:08d}",
            "user_id": rng.randint(1, 50_000),
            "dt": rng.choice(days).isoformat(),
            "amount": round(rng.uniform(0, 500.0), 2),
            "bill_type": rng.choice(bill_types),
        })
    return out


def gen_churn(
    n_rows: int = 200_000,
    start: str = "2026-05-01",
    n_days: int = 30,
    seed: int = 45,
) -> list[dict[str, Any]]:
    """携号转网 events (mobile number portability)."""
    rng = random.Random(seed)
    start_d = date.fromisoformat(start)
    days = [start_d + timedelta(days=i) for i in range(n_days)]
    operators = ["CMCC", "CUCC", "CTCC"]
    out: list[dict[str, Any]] = []
    for i in range(n_rows):
        from_op = rng.choice(operators)
        to_op = rng.choice([o for o in operators if o != from_op])
        out.append({
            "churn_id": f"C{i + 1:08d}",
            "user_id": rng.randint(1, 50_000),
            "dt": rng.choice(days).isoformat(),
            "from_operator": from_op,
            "to_operator": to_op,
        })
    return out


# ============================================================================
# DIM Tables
# ============================================================================

PROVINCE_NAMES: dict[str, str] = {
    "P01": "北京", "P02": "天津", "P03": "河北", "P04": "山西", "P05": "内蒙古",
    "P06": "辽宁", "P07": "吉林", "P08": "黑龙江", "P09": "上海", "P10": "江苏",
    "P11": "浙江", "P12": "安徽", "P13": "福建", "P14": "江西", "P15": "山东",
    "P16": "河南", "P17": "湖北", "P18": "湖南", "P19": "广东", "P20": "广西",
    "P21": "海南", "P22": "重庆", "P23": "四川", "P24": "贵州", "P25": "云南",
    "P26": "西藏", "P27": "陕西", "P28": "甘肃", "P29": "青海", "P30": "宁夏",
    "P31": "新疆",
}


def gen_dim_province() -> list[dict[str, Any]]:
    return [
        {"code": code, "name": PROVINCE_NAMES[code], "region": _region_for(code)}
        for code in PROVINCES
    ]


def _region_for(code: str) -> str:
    """Rough 7-region bucketing for sample queries."""
    n = int(code[1:])
    if n <= 5:
        return "华北"
    if n <= 8:
        return "东北"
    if n <= 15:
        return "华东"
    if n <= 20:
        return "华南"
    if n <= 25:
        return "西南"
    if n <= 28:
        return "西北"
    return "其他"


def gen_dim_product(n: int = 100) -> list[dict[str, Any]]:
    return [
        {
            "product_id": i + 1,
            "name": f"{_rng_name(i)}",
            "category": PRODUCT_CATEGORIES[i % len(PRODUCT_CATEGORIES)],
            "list_price": round(9.9 + i * 1.1, 2),
        }
        for i in range(n)
    ]


def _rng_name(i: int) -> str:
    prefixes = ["畅享", "动感", "全球通", "神州行", "校园", "家庭", "政企", "互联网"]
    return f"{prefixes[i % len(prefixes)]}套餐-{i + 1:03d}"


def gen_dim_channel(n: int = 20) -> list[dict[str, Any]]:
    """n is the total channel count; the first `len(CHANNELS)` get the curated names."""
    out: list[dict[str, Any]] = []
    for i in range(n):
        if i < len(CHANNELS):
            code, name = CHANNELS[i]
            ch_type = "DIGITAL" if code in ("ONLINE", "APP", "WECHAT", "SMS") else "PHYSICAL"
        else:
            code = f"C{i + 1:02d}"
            name = f"渠道{i + 1:02d}"
            ch_type = "OTHER"
        out.append({"channel_code": code, "name": name, "type": ch_type})
    return out


# ============================================================================
# Aggregated top-level entry point (for scripts/generate_data.py)
# ============================================================================

def all_tables(scale: float = 1.0) -> dict[str, list[dict[str, Any]]]:
    """Generate all demo tables. scale=1.0 matches spec §9 (~1M total).

    At small scales, round up n_days to at least 1 to keep user_active non-empty.
    """
    return {
        "dwd_user_active_di": gen_user_active(
            n_users=50_000,
            n_days=max(1, int(30 * scale)),
        ),
        "dwd_order_di": gen_order(n_rows=int(200_000 * scale)),
        "dwd_bill_di": gen_bill(n_rows=int(200_000 * scale)),
        "dwd_churn_di": gen_churn(n_rows=int(200_000 * scale)),
        "dim_province": gen_dim_province(),
        "dim_product": gen_dim_product(n=100),
        "dim_channel": gen_dim_channel(n=20),
    }
