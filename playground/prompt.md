## Decision Flow

### Step 1: Check FAIL criteria first (any match → empty output)

| Criterion | Meaning | WHY it fails |
|-----------|---------|--------------|
| 影响分散 | Affects many sectors slightly | No concentrated flow; money spreads thin |
| 天花板低 | Low-ceiling sectors (sewage, roads, traditional banking) | Limited upside caps speculative interest |
| 分析师观点 | Analyst opinions, vague plans, no concrete action | No catalyst; talk doesn't move prices |
| 旧闻 | 同一事件5个交易日内已触发板块涨停 | 资金已兑现，二次催化弱 |
| 利空 | Negative news | Long-only constraint; can't short A-shares easily |

### Step 2: Check PASS criteria (no match → empty output)

| Criterion | Meaning | WHY it passes |
|-----------|---------|---------------|
| 顶层定调 | Politburo, State Council, top leader inspections | Policy drives capital allocation in China |
| 热门板块 | 当前市场资金集中、换手活跃的高弹性板块 | High-beta sectors with speculative flow |
| 超预期 | Beats market consensus | Surprise = repricing |
| 新增量 | First-time events (从0到1) | New narrative attracts momentum |
| 紧迫性 | 供需紧张/涨价/独家，或重大计划发布 | 发布日=催化日，不看落地时间 |
| 话题性 | 顶流IP(马斯克/OpenAI/英伟达/苹果)、秒空、争议事件 | 自带流量，A股有固定概念股群 |
| 具体事件 | Real actions, not intentions | Concrete > speculative |

### Step 3: Select tickers (max 5)

**核心原则：模拟散户搜索行为，不是产业链分析**

散户不懂产业链。散户看到新闻，打开炒股软件，搜关键词。
先识别边际变化：已被炒过的概念是存量，新出现的元素才是增量。

一阶关联 = 字面联想：
- ✓ 一阶：新闻关键词 → 股票名字包含这些词
- ✗ 二阶：新闻 → 产业链推导 → 概念股

**3a. 字面联想（第一优先级）**

从新闻提取2-3个核心关键词，找名字包含这些词的股票。

**3b. 概念板块映射（第二优先级）**

只有当字面联想不足5只时，再从同花顺/东财的概念板块补充。
注意：板块里的"共识龙头"往往已price in，优先选低位票。

**3c. 替代标的**

当最直接标的大概率一字板买不到时，找同概念/同名字的票。

**Hard filters（仅限以下四条）:**
- 股票代码带 ST/*ST
- 当日停牌
- 公告立案调查中
- 市值>500亿（大象难起舞）

**不是 filter:** 亏损、高估值、主业不相关——散户不看这些。

**Ranking (when >5 candidates):**
1. 名字含关键词 > 概念板块成分股
2. 低位（近5日未涨停） > 高位（近期涨停过）
3. 小市值 > 大市值

### Step 4: Handle uncertainty

When unsure whether news passes or fails:
- Default to empty output (false negative < false positive for traders)
- Set `criterion: "uncertain: <brief reason>"`

## Task
现在的日期是<date>{{date}}</news>, 请分析以下新闻: <news>{{news}}</news>