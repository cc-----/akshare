# AKShare 回测 API 参考手册

本指南记录所有经验证支持历史数据查询的 AKShare 接口，按量化回测用例分类整理。

## 速查表

| 类别 | 接口 | 粒度 | 历史深度 | 复权 |
|------|------|------|----------|------|
| **股票日K** | `stock_zh_a_hist()` | 日/周/月 | 1970+ | qfq/hfq/无 |
| **股票分钟** | `stock_zh_a_hist_min_em()` | 1/5/15/30/60分 | 5天(1分), 无限(其他) | qfq/hfq/无 |
| **股票逐笔** | `stock_intraday_sina()` | 逐笔 | 按日查询 | 无 |
| **指数日K** | `index_zh_a_hist()` | 日/周/月 | 1970+ | 无 |
| **指数分钟** | `index_zh_a_hist_min_em()` | 1/5/15/30/60分 | 5天(1分), 无限(其他) | 无 |
| **ETF日K** | `fund_etf_hist_em()` | 日/周/月 | 1970+ | qfq/hfq/无 |
| **ETF分钟** | `fund_etf_hist_min_em()` | 1/5/15/30/60分 | 5天(1分), 无限(其他) | qfq/hfq/无 |
| **期货日K** | `futures_hist_em()` | 日/周/月 | 1990+ | 无 |
| **龙虎榜** | `stock_lhb_detail_em()` | 日 | 2022+ | - |
| **融资融券** | `stock_margin_sse()` | 日 | 2001+ | - |
| **陆股通** | `stock_hsgt_stock_statistics_em()` | 日 | **仅近期** | - |

---

## 价格数据接口

### `stock_zh_a_hist()` - 股票日/周/月线

回测首选接口。数据来源：东方财富。

```python
import akshare as ak

df = ak.stock_zh_a_hist(
    symbol="000001",        # 6位股票代码（不含前缀）
    period="daily",         # "daily" | "weekly" | "monthly"
    start_date="19700101",  # YYYYMMDD 格式
    end_date="20500101",    # YYYYMMDD 格式
    adjust="qfq"            # "qfq"=前复权 | "hfq"=后复权 | ""=不复权
)
```

**返回字段（12列）：**
| 字段 | 类型 | 说明 |
|------|------|------|
| 日期 | str | 日期 (YYYY-MM-DD) |
| 股票代码 | str | 股票代码 |
| 开盘 | float | 开盘价 |
| 收盘 | float | 收盘价 |
| 最高 | float | 最高价 |
| 最低 | float | 最低价 |
| 成交量 | int | 成交量（股） |
| 成交额 | float | 成交额（元） |
| 振幅 | float | 振幅 % |
| 涨跌幅 | float | 涨跌幅 % |
| 涨跌额 | float | 涨跌额 |
| 换手率 | float | 换手率 % |

---

### `stock_zh_a_hist_min_em()` - 股票分钟线

分钟级回测数据。

```python
df = ak.stock_zh_a_hist_min_em(
    symbol="000001",
    start_date="1979-09-01 09:32:00",
    end_date="2222-01-01 09:32:00",
    period="5",             # "1" | "5" | "15" | "30" | "60"
    adjust=""               # "qfq" | "hfq" | ""
)
```

**周期限制：**
- `period="1"`：仅支持最近 **5个交易日**（API 限制）
- `period="5/15/30/60"`：无历史限制

**返回字段：**
- 1分钟：`时间, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 均价`
- 5/15/30/60分钟：`时间, 开盘, 收盘, 最高, 最低, 涨跌幅, 涨跌额, 成交量, 成交额, 振幅, 换手率`

---

### `stock_zh_a_daily()` - 股票日线（新浪源）

备选数据源，返回英文列名。

```python
df = ak.stock_zh_a_daily(
    symbol="sh603843",      # 需要市场前缀：sh/sz
    start_date="19900101",
    end_date="21000118",
    adjust=""               # "" | "qfq" | "hfq" | "qfq-factor" | "hfq-factor"
)
```

**返回字段（9列）：** `date, open, high, low, close, volume, amount, outstanding_share, turnover`

**特色功能：** `adjust="qfq-factor"` 或 `"hfq-factor"` 可获取复权因子。

**官方建议：** 推荐使用 `stock_zh_a_hist()` 替代（数据质量更高，无访问限制）。新浪源多次获取容易封禁IP。

---

### `stock_intraday_sina()` - 逐笔成交

历史日期的逐笔成交数据。

```python
df = ak.stock_intraday_sina(
    symbol="sz000001",      # 需要市场前缀
    date="20240321"         # 单日查询（YYYYMMDD）
)
```

**返回字段：** `price, volume, prev_price, ticktime`

**限制：** 每次调用只能查询一天，需循环获取多日数据。

---

## 指数数据接口

### `index_zh_a_hist()` - 指数日/周/月线

```python
df = ak.index_zh_a_hist(
    symbol="000300",        # 000300=沪深300, 000001=上证综指
    period="daily",         # "daily" | "weekly" | "monthly"
    start_date="19700101",
    end_date="22220101"
)
```

**返回字段（11列）：** `日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率`

**说明：** 无复权参数（指数无需复权）。

---

### `index_zh_a_hist_min_em()` - 指数分钟线

```python
df = ak.index_zh_a_hist_min_em(
    symbol="399006",        # 指数代码
    period="5",             # "1" | "5" | "15" | "30" | "60"
    start_date="1979-09-01 09:32:00",
    end_date="2222-01-01 09:32:00"
)
```

**周期限制同股票分钟线。**

---

## ETF 数据接口

### `fund_etf_hist_em()` - ETF 日/周/月线

```python
df = ak.fund_etf_hist_em(
    symbol="159707",        # ETF 代码
    period="daily",         # "daily" | "weekly" | "monthly"
    start_date="19700101",
    end_date="20500101",
    adjust=""               # "qfq" | "hfq" | ""
)
```

**返回字段：** 同 `stock_zh_a_hist()`

---

### `fund_etf_hist_min_em()` - ETF 分钟线

```python
df = ak.fund_etf_hist_min_em(
    symbol="159707",
    start_date="1979-09-01 09:32:00",
    end_date="2222-01-01 09:32:00",
    period="5",             # "1" | "5" | "15" | "30" | "60"
    adjust=""               # "qfq" | "hfq" | ""
)
```

---

## 期货数据接口

### `futures_hist_em()` - 期货日/周/月线

```python
df = ak.futures_hist_em(
    symbol="热卷主连",       # 中文合约名称
    period="daily",         # "daily" | "weekly" | "monthly"
    start_date="19900101",
    end_date="20500101"
)
```

**返回字段（10列）：** `时间, 开盘, 最高, 最低, 收盘, 涨跌, 涨跌幅, 成交量, 成交额, 持仓量`

---

## 另类数据接口

### `stock_lhb_detail_em()` - 龙虎榜明细

机构交易活动记录。

```python
df = ak.stock_lhb_detail_em(
    start_date="20220314",  # YYYYMMDD（支持2022年及以后数据）
    end_date="20220315"
)
```

**返回字段（21列）：** 包含净买卖额、机构排名、上榜后1/2/5/10日收益率等。

**说明：** 单次调用返回所有历史数据，数据始于2022年。

---

### `stock_margin_sse()` - 融资融券数据（上交所）

上海证券交易所融资融券数据，始于2001年。

```python
df = ak.stock_margin_sse(
    start_date="20010106",  # YYYYMMDD
    end_date="20230922"
)
```

**返回字段（7列）：** `信用交易日期, 融资余额, 融资买入额, 融券余量, 融券余量金额, 融券卖出量, 融资融券余额`

---

### `stock_hsgt_stock_statistics_em()` - 陆股通持股

沪深港通持股统计。

```python
df = ak.stock_hsgt_stock_statistics_em(
    symbol="北向持股",      # "北向持股" | "南向持股" | "沪股通持股" | "深股通持股"
    start_date="20240110",  # YYYYMMDD（仅近期日期有效）
    end_date="20240110"
)
```

**返回字段（11列）：** 个股级持股数据，包含1/5/10日市值变化。

**重要限制：** 该接口**只能获取近期数据**，不支持长期历史回测。

---

## 实时数据（不可回测）

以下接口仅提供当前市场状态：

| 接口 | 数据类型 | 不可回测原因 |
|------|----------|-------------|
| `stock_zh_a_spot_em()` | 行情快照 | 无日期参数，仅当前价格 |
| `stock_bid_ask_em()` | 盘口（5档） | 实时深度，无历史存档 |
| `stock_fund_flow_individual()` | 个股资金流 | 固定周期(3/5/10/20日)，不支持自定义日期 |
| `stock_fund_flow_concept()` | 概念资金流 | 同上 |
| `stock_fund_flow_industry()` | 行业资金流 | 同上 |
| `stock_intraday_em()` | 当日逐笔 | 仅当日数据 |
| `stock_hot_rank_em()` | 人气排名 | 当前情绪快照 |
| `stock_changes_em()` | 异动提醒 | 盘中事件，仅当日 |

---

## 辅助接口

### `stock_info_a_code_name()` - 股票列表

```python
stocks = ak.stock_info_a_code_name()
# 返回：code, name
```

---

## 最佳实践

### 1. 复权选择
```python
# 前复权（qfq）：适合看盘、技术分析
df = ak.stock_zh_a_hist(symbol="000001", adjust="qfq")

# 后复权（hfq）：官方推荐用于量化研究，反映真实收益率
df = ak.stock_zh_a_hist(symbol="000001", adjust="hfq")
```

**注意：**
- 前复权历史价格会随新分红事件调整，同一日期在不同时点查询可能不同
- 持续分红公司的前复权价可能出现负值
- 后复权价格反映投资者的长期财富增长曲线

### 2. 处理空返回
```python
df = ak.stock_zh_a_hist(symbol="000001", ...)
if df.empty:
    print(f"无数据: {symbol}")
    return None
```

### 3. 限速处理
```python
import time
for symbol in symbols:
    df = ak.stock_zh_a_hist(symbol=symbol, ...)
    time.sleep(0.5)  # 避免触发限速
```

### 4. 缓存历史数据
```python
# 获取后本地缓存
df.to_parquet(f"cache/{symbol}_{start}_{end}.parquet")
```

### 5. 中文列名映射
```python
COLUMNS = {
    '日期': 'date', '开盘': 'open', '收盘': 'close',
    '最高': 'high', '最低': 'low', '成交量': 'volume',
    '成交额': 'amount', '涨跌幅': 'pct_change', '换手率': 'turnover'
}
df = df.rename(columns=COLUMNS)
```

### 6. A股交易规则
- **最小单位：** 100股（1手）
- **T+1：** 当日买入次日才能卖出
- **涨跌幅限制：** 主板±10%，创业板/科创板±20%

---

## 数据来源说明

| 来源 | 对应接口 |
|------|----------|
| 东方财富 | `*_em()` 系列函数 |
| 新浪财经 | `*_sina()` 系列函数 |
| 上海证券交易所 | `stock_margin_sse()` |
