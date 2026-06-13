Extract structured test case data from the user's free-form input and update NEWS_DATA in playground/playground_akshare.py.

## Input
$ARGUMENTS

## Task
Parse the input to extract:
1. **news_date** - The date (YYYY-MM-DD format)
2. **news_timing** - "intraday" if time is 09:30-15:00 Beijing time, otherwise "after_hours"
3. **predicted** - List of ticker names from model output
4. **expected** - List of expected ticker names (human-labeled ground truth)
5. **criterion** - The criterion/reasoning string

## Rules
- Date/time can appear in various formats (2024-09-03, 9月3日, etc.)
- Times like 10:50, 上午, 盘中 indicate intraday; 盘后, 收盘后, evening times indicate after_hours
- If no time specified, default to after_hours
- Predicted tickers come from "model output", "tickers", or similar
- Expected tickers come from "expected", "ground truth", "human", or similar
- criterion comes from "criterion", "reasoning", or the JSON field

## Output
1. Update the NEWS_DATA dict in playground/playground_akshare.py with the extracted values. Keep id and input as "NA".
2. Run the playground script: `uv run python playground/playground_akshare.py`
