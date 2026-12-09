#!/usr/bin/env python3
"""Generate the offline streak.tech archive in archive/ from captured content.
Content captured 2026-12-08 from www.streak.tech and help.streak.tech
(all menus/submenus/dropdowns). Logged-in dashboard pages require the
user's own Kite session -- see LOGIN_AND_YOUR_DATA.md and dashboard.html.
Run: python3 tools/build_archive.py
"""
import json, html, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT/"archive"
FETCHED = "2026-12-08"
IMGDIR = OUT/"assets"/"img"
IMG_MIME = {".png":"image/png", ".jpg":"image/jpeg", ".jpeg":"image/jpeg",
            ".gif":"image/gif", ".webp":"image/webp", ".svg":"image/svg+xml"}

def img(url, alt=""):
    """Help-centre screenshot. If tools/fetch_archive_images.py saved the file
    into archive/assets/img/, embed it as a data URI (works with no internet);
    otherwise show an honest placeholder instead of a link that will be dead
    after 10 Dec 2026."""
    name = url.rsplit("/", 1)[-1]
    local = IMGDIR / name
    if local.exists() and local.stat().st_size > 0:
        import base64
        mime = IMG_MIME.get(local.suffix.lower(), "application/octet-stream")
        b64 = base64.b64encode(local.read_bytes()).decode("ascii")
        return (f'<figure class="shot"><img loading="lazy" src="data:{mime};base64,{b64}" '
                f'alt="{html.escape(alt)}"><figcaption>{html.escape(alt or name)}</figcaption></figure>')
    return (f'<p class="img-missing" title="{html.escape(url, quote=True)}">'
            f'&#128247; Screenshot not saved offline yet: <strong>{html.escape(alt or name)}</strong> '
            f'&mdash; run <code>python tools/fetch_archive_images.py</code> before 10 Dec 2026 '
            f'to embed it.</p>')
# ---------------- Help centre articles ----------------
# (category, slug, title, original_help_id, updated, body_html)
HELP = [
# ===== HOME PAGE =====
("home-page","homepage","Homepage","o0q373cpi0c0cfca1jvunp9t","Tue, 13 Jan 2026",
"<p>The <strong>Home</strong> screen is where you begin every session. It is a quick overview of everything happening in your account, your <strong>Holdings</strong>, <strong>Live Strategy Overview</strong>, and overall Investment <strong>performance</strong> are all supported and displayed here in real time.</p><p>You can conveniently track major market indices such as <strong>Nifty 50</strong>, <strong>Bank Nifty</strong>, and <strong>Sensex</strong> at the top for quick market context. The top-right corner offers easy access to four key sections, i.e. Order Book, Positions, Notifications, and Profile.</p><p>The main <strong>chart</strong> window sits at the centre of the dashboard. This is your workspace for visual analysis, indicator studies and monitoring, etc.</p>"+img("https://help-be.streak.tech/uploads/Home_ac5b02b3ad.png","Home.png")),
("home-page","holdings-and-live-strategies","Holdings and Live Strategies Summary","u4mxvl9yb9xm50p1cyc3iltj","Tue, 13 Jan 2026",
"<p><strong>Holdings</strong></p><p>The Holdings section is a quick snapshot of into current investments and their performance.</p><p><strong>Live Strategies Overview</strong></p><p>The Live Strategy Overview provides a quick and comprehensive view of your live strategies, displaying how many strategies are currently <strong>active</strong>, <strong>closed</strong>, or <strong>deployed in total</strong>, in real time.</p>"+img("https://help-be.streak.tech/uploads/holdings_overview_7b67127146.png","holdings overview.png")),
("home-page","charts-and-quick-insights","Charts and quick insights","oe1tllunu28ba2fs3exeevfv","Tue, 13 Jan 2026",
"<p>The chart on your Home page gives you a real-time visual of the NIFTY50 index the moment you log in. To switch between instruments, simply search for the stock or index you want to view and click on it.</p>"+img("https://help-be.streak.tech/uploads/Chart_insights_effe0f17e5.gif","Chart insights.gif")+"<p><strong>Quick insights:</strong></p><p>The <strong>Technicals</strong> tab gives you a complete summary of the instrument's technical outlook, based on key indicators such as <strong>Moving Averages</strong>, <strong>Oscillators</strong>, and other analytical tools, providing real-time insights into market trends, support and resistance levels, and recent technical events like candlestick patterns.</p><p><strong>1.</strong> <strong>Option Chain</strong> lists all available options and allows you to place trades directly from the same view. When you hover over any row, <strong>B</strong> and <strong>S</strong> buttons appear (Buy / Sell).</p><p><strong>2.</strong> <strong>Open Interest (OI)</strong> and <strong>Put-Call Ratio (PCR)</strong> simplify options analysis by showing trader participation and overall sentiment.</p><p><strong>3.</strong> <strong>Advance/Decline</strong> shows how many stocks within the index are moving up or down, while <strong>ATM IV/Straddle</strong> provides key volatility data.</p>"),
("home-page","watchlist","Watchlist","at9gemaqq1j0inarro9y9ocw","Wed, 14 Jan 2026",
"<p><strong>Watchlist:</strong> A watchlist is a personalised list of stocks or instruments that you can create in order to track real-time price movements and take quick trading actions.</p><p>On the <strong>Home page</strong>, navigate to the <strong>Watchlist</strong> section to view existing lists (like <em>Watchlist 1</em> or <em>Watchlist 2</em>) or create a new one.</p>"+img("https://help-be.streak.tech/uploads/Watchlist_1_e264d19fd4.gif","Watchlist (1).gif")+"<p><strong>To create a New Watchlist:</strong></p><ol><li>Click on the \u201cCreate Watchlist +\u201d button above the list of current watchlists.</li><li>A small pop-up window will appear.</li><li>Click \u201cCreate Watchlist +\u201d and give your watchlist a unique name, then press \u201cCreate.\u201d</li><li>Click on your new watchlist, then select \u201c+ Add Symbols.\u201d</li><li>Search for stocks or instruments by name or symbol and add as many as you want.</li><li>Your added stocks appear in the list \u2014 hover over each to view the chart, buy, sell, or delete.</li><li>To remove the whole watchlist, select it and click \u201cDelete.\u201d</li></ol><p><strong>These watchlists can also be accessed while creating strategies and scanners.</strong></p>"),
("home-page","live-scanners","Live Scanners","jr7d3ic52dn9906uw31xqdy3","Wed, 14 Jan 2026",
"<p>The Live Scanners tab is a real-time market screening tool that helps you quickly identify potential opportunities across various instruments and indices using pre-built scanners. Each scanner runs on specific time frames (1 minute to 1 day) and analyzes candlestick chart data to detect technical setups. Results automatically refresh at the end of each time frame.</p><p>Pre-built scanners include <strong>Top Gainers</strong>, <strong>Top Losers</strong>, <strong>Opening Range Breakout</strong>, <strong>Bullish Engulfing</strong>, and more.</p>"+img("https://help-be.streak.tech/uploads/Live_Scanners_0c27ccb35e.gif","Live Scanners.gif")+"<p><strong>Additional features:</strong></p><ol><li>Actionable buttons (Chart, Buy, Sell) for seamless navigation and faster analysis.</li><li>A \u201cSee Full Results\u201d option to view the detailed logic and conditions behind each scan.</li><li>Flexible selection enables you to run scans across universes like NIFTY100 or NIFTY500, etc.</li></ol>"),
("home-page","live-backtest","Live backtest","bcvxbpvzvw7cclsbwsuzgwcb","Wed, 14 Jan 2026",
"<p>The <strong>Live Backtest</strong> section provides a clear summary of <strong>pre-built strategies</strong>' performance based on historical data. It allows you to evaluate how these strategies would have performed under past market conditions before deploying them live.</p>"+img("https://help-be.streak.tech/uploads/Live_Strategies_83922eebc6.gif","Live Strategies.gif")+"<p>It displays: <strong>1.</strong> Backtest P&amp;L &nbsp;<strong>2.</strong> Trades &nbsp;<strong>3.</strong> Win vs Loss &nbsp;<strong>4.</strong> Capital Used &nbsp;<strong>5.</strong> Max Gain / Max Loss.</p><p>The grid below provides a quick month-by-month summary. Click <strong>See Full Results</strong> for a detailed breakdown.</p>"),
# ===== SCALPER MODE =====
("scalper-mode","scalper","Scalper","e07ndyaqohxh2a7qtlenpke6","Thu, 08 Jan 2026",
"<p>The Scalper Page on Streak is a dedicated trading terminal that enables traders to enter and exit option positions within seconds. It supports tracking of up to three instruments simultaneously, allowing live monitoring of price movements, indicator analysis, and chart viewing all within a single, organized interface.</p>"+img("https://help-be.streak.tech/uploads/Scalper_1_2e327443e4.gif","Scalper (1).gif")+"<p>Designed for efficient decision-making, the Scalper Page offers the speed, control, and clarity essential for effective scalping strategies, supported by advanced systematic trading tools and real-time alerts.</p>"),
("scalper-mode","key-features","Key Streak Scalper Features","t89spcydm637r34vf6z35j7i","Thu, 20 Nov 2025",
"<ol><li><strong>Multiple instruments on one screen:</strong> Track up to three charts, prices, and indicators side by side.</li><li><strong>Single-screen trading experience:</strong> Place orders and monitor all open positions without switching tabs.</li><li><strong>Trade directly from the chart:</strong> Place, modify, or exit orders directly from the chart, including stop-loss and target levels.</li><li><strong>Live order and position updates:</strong> View order fills and active positions in real time. Instant notifications for order executions and strategy events.</li><li><strong>Required margin:</strong> View required margin inside the Buy and Sell buttons, updating automatically based on LTP and quantity.</li><li><strong>Comprehensive order tracking:</strong> All current-day orders from the Orders tab, including Open, Closed, Rejected, and Cancelled.</li><li><strong>Advanced technical analysis panel:</strong> OI and OI change across strikes, key indicators, Advance-Decline ratio, PCR, ATM IV, and ATM Straddle price.</li><li><strong>Quick Option Chain access:</strong> Open the Option Chain directly from the left of the index chart or by tapping the second chart's option name.</li><li><strong>Flexible Call/Put management:</strong> Instantly switch between Call and Put charts using the Call/Put toggle, or open a third chart using \u2018Add Chart\u2019.</li><li><strong>Synchronised Timeframes:</strong> Changing the timeframe on the first chart automatically updates all charts; each chart can later be adjusted individually.</li></ol>"),
("scalper-mode","chart-and-instrument-management","Chart & Instrument Management","s1cl1nsjzmmm1mz2aqnjgk0f","Wed, 14 Jan 2026",
"<p>When Scalper mode is opened for the first time, the interface displays the Nifty 50 chart on the left and its At-the-Money (ATM) Call Option (CE) chart on the right by default.</p><p><strong>Switching Instruments:</strong> The main instrument can be changed from Nifty 50 to any other index or stock (NSE or BSE) using the search bar. When a new instrument is selected, the accompanying chart automatically updates to display its ATM Call Option (CE).</p><p>To toggle between CE and PE, click the upside-down arrow beside the CE label. To view Index, CE, and PE simultaneously, click Add Chart.</p><p>Note: The primary chart supports only indices and stocks.</p>"+img("https://help-be.streak.tech/uploads/chart_and_instrument_1_82466a9b1b.gif","chart and instrument (1).gif")),
("scalper-mode","place-trades-from-charts","Place Trades Directly from Charts","z28as9woiryua49o6exdxlp8","Wed, 14 Jan 2026",
"<p>The charts support the Trade-from-Chart (TFC) feature, allowing orders to be placed, modified, or exited directly from the chart interface.</p><p><strong>1. Buy Button:</strong> Displays the best ask price. <strong>2. Sell Button:</strong> Displays the best bid price.</p>"+img("https://help-be.streak.tech/uploads/buy_sell_d194dfbcbf.png","buy sell .png")+"<p><strong>Placing an Order:</strong> 1. Click Buy or Sell. 2. Verify order type (Market by default). 3. Enter quantity. 4. Confirm.</p>"+img("https://help-be.streak.tech/uploads/Market_order_6703d1ba31.gif","Market order .gif")+"<p><strong>Specific Price Levels:</strong> Hover over the desired price level, click the plus (+) icon, enter order details and confirm.</p>"+img("https://help-be.streak.tech/uploads/Specifc_price_71024aac86.gif","Specifc price.gif")+"<p><strong>Orders on Chart:</strong> Drag and Drop to adjust prices; click to Modify; click X to Cancel or Close.</p>"+img("https://help-be.streak.tech/uploads/Modify1_2094a5a391.gif","Modify1.gif")),
("scalper-mode","positions-open-orders-order-book","Positions, Open Orders, and Order Book","xiigsosefl0i5vt69aiaj8ga","Fri, 16 Jan 2026",
"<p><strong>Positions:</strong> displays all currently active or recently closed trades, including intraday (MIS) and carried (CNC) positions, in real time.</p><p><strong>Open Orders:</strong> lists all pending orders not yet executed, including orders placed within Streak and via Kite.</p><p><strong>Order Book:</strong> complete record of all orders \u2014 executed, cancelled, or rejected.</p><p><strong>Total P&amp;L:</strong> at the bottom-right, combined profit/loss across all open positions.</p><p><strong>Trade Management Actions</strong> (three-dot menu): <strong>Buy, Sell, Info</strong> (order type, quantity, price, product type), <strong>Cancel Order, Modify Order, Add More, Exit</strong> (fully or partially).</p><p>At the top-right, the Collapse button minimises/expands the trading panel.</p>"+img("https://help-be.streak.tech/uploads/scalper_positons_1_8be12c8296.gif","scalper positons (1).gif")),
("scalper-mode","option-chain-and-watchlist","Option Chain and Watchlist","vm84uhsul2v7cdjog0iph2zv","Thu, 20 Nov 2025",
"<p><strong>Option Chain:</strong></p><ol><li><strong>Place Basket Order:</strong> select multiple option legs and execute them together as one combined order.</li><li><strong>Pre-Built Setup:</strong> pre-built strategies automatically select instruments and strikes based on live market data.</li><li><strong>Pay-off Graph:</strong> displays potential profit, loss, and breakeven points.</li></ol><p><strong>Watchlist:</strong> accessible from the left panel; create, edit, or delete watchlists directly from this panel.</p><p><strong>Note:</strong> Enabling a Watchlist restricts the interface to two charts only; if a third chart is added, the Watchlist will collapse.</p>"),
("scalper-mode","configuring-indicators","Configuring Indicators on Charts","gvix87i7w1k6y5t1s0i1wa0q","Tue, 13 Jan 2026",
"<ol><li>After adding scrips/instruments, click the \u201cFX Indicator\u201d icon to add one or more indicators.</li><li><strong>Multiple Indicator Support:</strong> Up to five indicators on a single chart.</li><li>Indicators can be added to the first two charts; the third chart does not support indicators by design.</li><li><strong>Flexible Timeframes:</strong> 1 min, 3 mins, 5 mins, 15 mins, 30 mins, 1 hr, and 1 day.</li></ol>"+img("https://help-be.streak.tech/uploads/Indicators_1ae30ff670.gif","Indicators.gif")),
]
HELP += [
# ===== STRATEGIES =====
("strategies","strategies","Strategies","aftu4k6qt3hebqsjy52h7dkn","Tue, 13 Jan 2026",
"<p>Strategies allow you to create, test, and execute trades systematically using predefined technical conditions. It offers the flexibility to build your own logic from scratch or start with ready-to-use, prebuilt strategies.</p><p>Each trade follows the exact rules you define, with entries and exits determined by clear, rule-based conditions.</p><p><strong>Discover Strategies:</strong> Explore a curated list of ready-to-use strategies. Filter by Equity Swing, Equity Intraday, Option Buying, or Option Selling.</p>"+img("https://help-be.streak.tech/uploads/Disc_strat_1_f9f7aec844.gif","Disc strat (1).gif")),
("strategies","create-strategy","Create Strategy","xe596bwoqppe4hz8vgt3z10b","Tue, 13 Jan 2026",
"<p>Define your own entry and exit logic, add indicators, select timeframes, and set risk parameters such as Stop Loss and Target Profit to build a fully rule-based strategy. When you select Create Strategy, a setup window opens with two options: Equity and Options.</p><p><strong>\u2022 Equity</strong> for equity-based strategies &nbsp; <strong>\u2022 Options</strong> for index or stock option strategies.</p>"+img("https://help-be.streak.tech/uploads/createstrategy_1_f59cf27c26.gif","createstrategy (1).gif")),
("strategies","equity-strategy","Equity Strategy","pfgdsjkva1zd65ika53eyrwk","Tue, 13 Jan 2026",
"<p>The Equity Trader tab is divided into two main sections: <strong>Strategy Setup on the left</strong> and <strong>Live Chart Visualisation on the right</strong>.</p>"+img("https://help-be.streak.tech/uploads/Equity_Create_1_b43e90ded9.gif","Equity Create (1).gif")+"<p><strong>Step 1: Position</strong> \u2014 Select Buy or Sell using the toggle.</p><p><strong>Step 2: Add Instruments</strong> \u2014 Select stocks/futures; up to 50 instruments at once; existing Watchlists can be imported. Select timeframe (1 min, 3 min, 1 hr, 1 day).</p><p><strong>Step 3: Define Entry Conditions</strong> \u2014 indicators such as RSI, EMA, Supertrend, ADX, Moving Averages; comparators, custom values, or pre-built setups.</p><p><strong>Step 4: Set Exit Conditions</strong> \u2014 Stop Loss, Target Profit, Trailing Stop Loss in percentage, points, or P&amp;L-based formats, with optional indicator-based exits.</p><p><strong>Live Chart Preview</strong> shows the selected instrument in real time. <strong>Save &amp; Test:</strong> Save, then backtest or deploy live.</p>"),
("strategies","execution-tab","Execution Tab","ugy6q4hbgv7m9wg8029l63fo","Fri, 16 Jan 2026",
"<p>The Execution tab is where you decide how your trading ideas or strategies should be executed.</p><p><strong>1. Notification-Based Trading:</strong> When your strategy conditions are satisfied, Streak sends an instant notification allowing you to review and decide whether to proceed. You stay informed in real-time; you decide when to execute.</p><p><strong>2. Backtest:</strong> Simulates your logic on historical market data \u2014 returns, accuracy, drawdown, and trade count.</p>"),
("strategies","options-strategy","Options Strategy","vuyk3hrzhwveqmtul6il3ge3","Fri, 21 Nov 2025",
"<p>The Option Trader tab enables creation of multi-leg option strategies with full control over entry logic, execution settings, and visual analysis.</p><p>The Options Strategy Builder offers two modes: <strong>1. Underlying-Based</strong> \u2014 driven by price movements. <strong>2. Time-Based</strong> \u2014 triggered by time-specific conditions.</p><p>Interface: <strong>Strategy Setup on the left</strong>, <strong>Payoff Chart on the right</strong>.</p><p><strong>Key Functions:</strong> 1. Create single-leg or multi-leg strategies using Buy (B) or Sell (S). 2. View live Premium, LTP, and Total Premium per leg. 3. Add Stop Loss (SL) and Target Profit (TP). 4. Combine multiple instruments using + Add Instruments (spreads, straddles, ratio-based). 5. Switch between Bullish, Bearish, and Neutral tabs for Prebuilt Strategies like Bull Call Spread, Call Ratio Back Spread, etc.</p>"),
("strategies","underlying-based-options","Underlying Based Options Strategy","ja5dz8dtnihxkpm4kdfc7oal","",
"<p><em>Note: this help article returned no body text when fetched on 2026-12-08 (page appears to load its content via script). Its title/menu entry is archived here; run <code>tools/download_streak.py</code> before 10 Dec 2026 to capture the rendered page, or open the original: <a href='https://help.streak.tech/ja5dz8dtnihxkpm4kdfc7oal'>help.streak.tech/ja5dz8dtnihxkpm4kdfc7oal</a>.</em></p><p>See also: <a href='options-strategy.html'>Options Strategy</a>, <a href='time-based-options.html'>Time Based Options Strategy</a> and <a href='strike-selection.html'>Strike Selection for Options Strategy</a>.</p>"),
("strategies","time-based-options","Time Based Options Strategy","bwedmi1in5ihbcblhte3l5t4","Tue, 13 Jan 2026",
"<p>A Time-Based options strategy triggers entries and exits based purely on time-related conditions rather than price or technical indicators. You can schedule trades to execute at specific times during the trading day or restrict them to certain days of the week.</p><p>This is ideal for traders who want to capture time decay, operate during preferred market sessions, or run strategies aligned with weekly option expiries.</p><p><strong>Example:</strong> Enter a trade on the Nifty 50 index at 9:30 AM every trading day, or execute only on a specific chosen day.</p>"+img("https://help-be.streak.tech/uploads/Timebased_0f75d8a122.gif","Timebased .gif")),
("strategies","strike-selection","Strike Selection for Options Strategy","so1lyaw78vacnyw7w58b9d03","Thu, 22 Jan 2026",
"<p>When <strong>+Add Instruments</strong> is selected, two options are displayed: <strong>Option Chain</strong> and <strong>Auto Strike Selection</strong>.</p><p><strong>Auto Strike Selection \u2014 1. ATM-Based:</strong> automatically identifies the At The Money (ATM) level and lets you choose strikes around it. Parameters: Underlying, Strike Selection (ATM \u00b1), Type (CE/PE), Expiry, Position (B/S).</p>"+img("https://help-be.streak.tech/uploads/ATM_based_b19af6b3a4.gif","ATM based .gif")+"<p><strong>2. Premium-Based:</strong> choose strikes based on premium value. <em>Premium equal to</em> (nearest available), <em>Premium higher than</em>, <em>Premium lower than</em>. Example: specify \u20b9100; nearest strikes at \u20b998 and \u20b9108 \u2192 selects \u20b998.</p>"+img("https://help-be.streak.tech/uploads/Premium_based_909543729a.gif","Premium based .gif")),
("strategies","payoff-graph","Payoff Graph","oz1hmyycpeflzqlyyupflgmb","Fri, 16 Jan 2026",
"<p>A payoff graph is a visual representation of the profit or loss of an option position, showing how profit/loss changes at different underlying price levels both before and at expiry.</p><p>Three key variables: Underlying price, Expiry date, and Premium value. <strong>X-axis:</strong> possible prices of the underlying. <strong>Y-axis:</strong> potential profit/loss (in \u20b9). <strong>Vertical line:</strong> current market price.</p><p>The graph dynamically updates as price, expiry, or time to expiry changes (Theta / Delta impact).</p>"),
("strategies","payoff-graph-metrics","Key Metrics of the Payoff Graph","r2yux4ial3qepa1tlhz688db","Fri, 16 Jan 2026",
"<p><strong>1. Target Price:</strong> underlying level to project profit/loss (slider). <strong>2. Max Profit.</strong> <strong>3. Max Loss.</strong> <strong>4. Break-even on Expiry:</strong> price at which total profit/loss is zero.</p><p><strong>Fund and Margin Overview:</strong> Margin Needed vs Margin Available.</p>"),
("strategies","what-is-backtest","What is Backtest?","eh2wi3mumu9iea27o8qftqat","Thu, 20 Nov 2025",
"<p>The Backtest section allows you to test your trading strategies on historical market data to understand their past performance before deploying them live.</p><p>Streak's backtesting engine enables you to backtest multiple stocks/instruments simultaneously. Report metrics: Profit and loss curve; Maximum gains and losses; Average gain/loss per trade; Maximum drawdown; other key indicators.</p>"),
("strategies","key-performance-metrics","Key Performance Metrics","sa3dovzi8dbl5rn7m7labku8","Thu, 04 Dec 2025",
"<p><strong>P&amp;L:</strong> total profit/loss from all simulated trades. <strong>Wins vs Losses:</strong> winning vs losing trades. <strong>Winning Streak (WS):</strong> highest consecutive wins. <strong>Losing Streak (LS):</strong> highest consecutive losses.</p><p><strong>Max Drawdown (Max DD):</strong> largest decline from peak to trough. MaxDD = (Peak \u2212 Trough) / Peak. Lower is better; ideally close to 0; no losing trades \u2192 Max DD of 0.</p>"),
("strategies","daily-monthly-returns","Daily and Monthly Returns","sr14clgb6sdo2ny2q21b8isb","Fri, 16 Jan 2026",
"<p><strong>Hypothetical cumulative P&amp;L:</strong> calendar-style day-wise results, green = profitable, red = loss-making. For CNC, carried-forward positions are marked on closing value vs buy price.</p><p><strong>Hypothetical Daily Summary:</strong> average return, max profit, max loss per weekday. <strong>Hypothetical Monthly Performance:</strong> month-wise, green/red.</p>"),
("strategies","transaction-details","What are Transaction Details?","tucjl1gvg3groj0xv1q5cyl9","Thu, 08 Jan 2026",
"<p>All hypothetical trades generated during the backtest, with entry price, exit price, and profit/loss per trade.</p><p><strong>Trigger Types:</strong> EN \u2013 Entry; SL \u2013 Stop Loss; TP \u2013 Target Profit; SO \u2013 Square Off; EX \u2013 Exit Condition; TSL \u2013 Trailing Stop Loss; EXP \u2013 Contract Expired.</p>"),
("strategies","backtest-assumptions","Backtest Assumptions","imz40d92sish0tgig1prdfiz","Mon, 02 Mar 2026",
"<p><strong>1. Capital:</strong> No margin/leverage assumed. Initial Capital \u2265 Quantity \u00d7 Close Price per instrument.</p><p><strong>2. Order Execution:</strong> signals execute at the open price of the next candle; entry only when condition turns true (false \u2192 true); no averaging.</p><p><strong>3. Exits:</strong> exit conditions / TP / SL / TSL, or MIS square-off (Equity at open of 3:15 PM candle; Currency at open of 4:30 PM candle). If SL and TP both hit in one candle, SL is assumed first.</p><p><strong>4. Candle interpretation:</strong> TSL tracking assumes long: O\u2192L\u2192H\u2192C; short: O\u2192H\u2192L\u2192C. Corporate actions are NOT adjusted \u2014 raw OHLCV.</p><p><strong>5. P&amp;L:</strong> Trade Value \u2264 Initial Capital + Cumulative P&amp;L (until previous trade). Freeze limits not considered.</p><p><strong>6. Lookback:</strong> 1-min \u2192 30 days; 3\u201330-min \u2192 90 days; 1-hour \u2192 365 days; 1-day \u2192 3 years.</p>"),
("strategies","backtest-errors","Backtest Error Messages","fszore8axs122z4n7hn7lkfb","Fri, 05 Dec 2025",
img("https://help-be.streak.tech/uploads/Screenshot_2025_12_04_at_6_27_20_PM_bc167cb964.png","Backtest error screenshot")+"<p><strong>1. No Trades Happened</strong> \u2014 conditions never met / misconfigured. Fix: review conditions, rerun.</p><p><strong>2. No Trades Happened Because the Initial Capital Is Low</strong> \u2014 increase capital or decrease quantity.</p><p><strong>3. Limit Exceeded</strong> \u2014 daily backtest limit reached; wait for reset.</p>"),
("strategies","trading-charges","Trading Charges","yz0rnnn3d6609r0g0xrhb67m","Fri, 21 Nov 2025",
"<p>Trading Charges include all applicable deductions as per your broker's brokerage calculator, covering brokerage, STT, transaction charges, GST, and SEBI fees, applied on both sides (buy and sell) of each trade for accurate net returns during backtesting.</p>"),
]
HELP += [
# ===== SCANNERS =====
("scanners","what-are-scanners","What are Scanners?","p8p0rdtg1pq6v3oe2ji7uvnt","Tue, 13 Jan 2026",
"<p>A Scanner continuously monitors live market data (price, volume, indicators, etc.) across multiple stocks, indices, or instruments to find matches for specific technical conditions in real time.</p><p>Create custom scanners using more than 50 technical indicators or select from over 50 prebuilt scanners (momentum, indicator-based, candlestick patterns, price/volume breakouts).</p>"+img("https://help-be.streak.tech/uploads/Discover_Scanners_e8b8e035bc.gif","Discover Scanners.gif")),
("scanners","why-use-scanners","Why Use Scanners?","tffynisxe4s1fe7h84wfsun8","Thu, 20 Nov 2025",
"<p><strong>1. Save Time</strong> \u2014 filter thousands of stocks in seconds. <strong>2. Never Miss Opportunities</strong> \u2014 real-time alerts. <strong>3. Systematic Approach</strong> \u2014 remove emotion. <strong>4. Customizable.</strong> <strong>5. Data-Driven.</strong> <strong>6. Multiple Options</strong> \u2014 pre-built or your own.</p><p><strong>Key Features:</strong> 1. Custom Baskets \u2014 scan within selected instruments/watchlists. 2. Direct Order Placement to Zerodha Kite from scanner results (Market, Limit, Stop-Loss, SLM).</p>"),
("scanners","create-scanner","Create Scanner","fn2gx7xweb98jt6xek2p89yg","Tue, 13 Jan 2026",
"<p>The <strong>Create Scanner</strong> page is where you build and customise your own market scanners.</p><p><strong>Left panel:</strong> <strong>1. Scan On:</strong> universe (Nifty 50, Nifty 500, Bank Nifty, custom watchlists). <strong>2. Chart Settings:</strong> Candlestick; 1m, 5m, 15m, 1h, 1d. <strong>3. Conditions:</strong> up to 5 conditions (e.g. Close crosses above 20 EMA, RSI(14) &gt; 60); use <strong>Assist</strong>. <strong>4. Prebuilt Setups:</strong> SMA, RSI, EMA, ADX, Supertrend.</p><p>Use <strong>Save</strong> or <strong>Run Scan</strong>. Search results by symbol/company.</p>"+img("https://help-be.streak.tech/uploads/Create_scanner_2_a44c172784.gif","Create scanner (2).gif")+"<p><strong>Scan on Option Baskets:</strong> weekly/next-weekly/monthly expiries for Nifty, Bank Nifty, Sensex. <strong>Strike Selection:</strong> ATM/ITM/OTM or strike range. <strong>Call/Put Filtering:</strong> CE only, PE only, or both. <strong>Volume Filter:</strong> Volume &gt; 0. <strong>Live Alerts</strong> available.</p>"),
("scanners","my-scanners","My Scanners","dujfreikb8f2b355218xflud","Fri, 21 Nov 2025",
"<p>All scanners you create, including those copied from <strong>Discover Scanners</strong>, are available under <strong>My Scanners</strong>.</p><p><strong>Manual Scanners:</strong> one-time check when you click Run Scan, based on the latest candle \u2014 ideal for quick/end-of-day checks.</p><p><strong>Live Scanners:</strong> continuously monitor conditions during market hours and update automatically as new candles form \u2014 ideal for intraday/momentum traders.</p>"),
("scanners","scanner-alerts","Scanner Alerts","bki99lk6d0j7xs9lrj1f6sbh","Tue, 13 Jan 2026",
"<p><strong>Scanner Alerts</strong> notify you instantly when a stock meets the conditions in your live scanner. The selected timeframe is the alert frequency: Streak checks conditions every time a new candle for that timeframe completes.</p><p><strong>Example:</strong> \u201cClose crosses above 20 EMA\u201d on 5-minute timeframe \u2192 checked at 10:15 candle close, next check 10:20.</p>"+img("https://help-be.streak.tech/uploads/Alerts_scanner_6f560907cf.gif","Alerts scanner.gif")),
("scanners","advance-create-scanners","Advance Create: Scanners","w1fv10mpf5jz6z3jybf8nzuz","Thu, 16 Jul 2026",
"<p><strong>Basic Create:</strong> Assist/prebuilt; simple single-condition setups; up to 5 conditions.</p><p><strong>Advanced Create:</strong> up to 10 conditions; AND/OR and group logic; math operators/functions; Weekly/Monthly; Multi-Timeframe (MTF).</p><p><strong>MTF Logic:</strong> base-timeframe condition checks the current candle; higher-timeframe conditions check only the last completed candle. At least one condition must be on the base timeframe, else: <em>At least one condition must use the base timeframe.</em></p>"+img("https://help-be.streak.tech/uploads/Screenshot_2026_07_16_172545_603092a080.png","MTF example")+"<p><strong>Manual Scan example:</strong> Base 5min, Cond1 5min, Cond2 15min. Run at 12:03 PM \u2192 Cond1 checks 12:00\u201312:05 candle; Cond2 checks last completed 15min candle (11:45\u201312:00). Re-run at 12:06 \u2192 Cond1 checks 12:05\u201312:10; Cond2 unchanged.</p><p><strong>Live Scanner example:</strong> alerts trigger each time the base candle closes (12:05, 12:10, 12:15\u2026); higher-timeframe condition updates only when that candle closes.</p><p><strong>Weekly/Monthly</strong> are supported only as MTF conditions, never as base timeframe.</p>"+img("https://help-be.streak.tech/uploads/Screenshot_2026_07_16_172657_c42a3daa20.png","Weekly monthly MTF")),
# ===== ADVANCE CREATE =====
("advance-create","math-operators","Math Operators & Functions","wiuqecaa5pue8wv2qqwn0e43","Mon, 09 Mar 2026",
"<p><strong>Math operators</strong> (+ \u2212 \u00d7 \u00f7) create complex conditions. Rising-RSI example: <code>(RSI(14,0) - RSI(14,-1)) higher than 0</code>, <code>(RSI(14,-1) - RSI(14,-2)) higher than 0</code>, <code>(RSI(14,-2) - RSI(14,-3)) higher than 0</code>.</p>"+img("https://help-be.streak.tech/uploads/Screenshot_2026_03_09_151242_e4333cb869.png","chart")+"<p><strong>Period Min:</strong> lowest value in a period. <code>Period Min(Period, Variable)</code>. E.g. <code>Close(0) crosses below Period Min(5, Low(-1))</code> on Nifty 100, 1 day.</p>"+img("https://help-be.streak.tech/uploads/Screenshot_2026_03_09_150324_297b9b27a2.png","period min")+"<p>Simplified rising RSI: <code>Period Min(3, RSI(14,0) - RSI(14,-1)) higher than 0</code>.</p><p><strong>Period Max:</strong> highest value in a period. E.g. <code>Close(0) crosses above Period Max(5, high(-1))</code>.</p>"+img("https://help-be.streak.tech/uploads/Screenshot_2026_03_09_150525_f5c642bd80.png","period max")+"<p><strong>Min:</strong> lower of two variables. E.g. <code>Close(0) lower than Min(SMA(Low,20,0), Low(-1))</code>.</p><p><strong>Max:</strong> higher of two variables. E.g. <code>Close(0) higher than Max(SMA(High,20,0), High(-1))</code>.</p><p><strong>Ceil:</strong> rounds up. E.g. <code>Close(0) higher than Ceil(SMA(Close,20,0))</code> (198.2 \u2192 199). <strong>Floor:</strong> rounds down. E.g. <code>Close(0) lower than Floor(SMA(Close,20,0))</code> (198.7 \u2192 198).</p>"),
("advance-create","advanced-create","Advanced Create","gyazemxw74t8urirmc9c9ifj","Mon, 09 Mar 2026",
"<p><strong>Getting Started:</strong> Go to Create Strategy \u2192 toggle at the top of the builder (next to \u201cBasic\u201d) \u2192 switch to Advance mode for complex logic, nested conditions, mathematical expressions, and multi-timeframe setups.</p>"+img("https://help-be.streak.tech/uploads/adv_vs_basic_a462eab55e.jpg","adv vs basic")+"<p><strong>1. AND/OR Logic:</strong> AND = all true; OR = at least one true. E.g. <em>RSI lower than 30 AND Close higher than 200 SMA</em>; <em>MACD crossover MACD Signal OR RSI higher than 60</em>.</p><p><strong>2. Group() \u2013 Nested Conditions:</strong> <code>(Condition A AND Condition B) OR (Condition C AND Condition D)</code>.</p><p><strong>3. Expression Comparator Expression:</strong> Indicator vs Indicator / Indicator vs Value / Expression vs Expression. Functions: Period Max, Period Min, brackets, arithmetic (+ \u2212 \u00d7 \u00f7) via the \u201c+\u201d button on hover. E.g. <code>Close(0) higher than Period Max(20, High(-1))</code>; <code>(High(0)+Low(0))/2 higher than Moving Average(close,20,simple,0)</code>.</p><p><strong>5. Multi-Timeframe:</strong> Base Timeframe (Chart Settings) is the evaluation frequency. Conditions on higher timeframes use the last completed candle. E.g. Base 5min; Cond1 5min <code>Close(0) crosses above Supertrend(7,3,0)</code>; Cond2 15min <code>EMA(close,5,0) higher than EMA(close,20,0)</code>; Cond3 30min <code>RSI(14,0) higher than 60</code> \u2014 trade only when all true at a 5-min close. Timeframe is set per condition, not per indicator.</p><p><strong>Look Back Period:</strong> 1-min \u2192 30 days; 3\u201330-min \u2192 90 days; 1-hour \u2192 365 days; 1-day \u2192 3 years. Indicators need enough candles (e.g. EMA(50) daily needs 50 completed daily candles \u2014 not available in a 1-min/30-day base).</p>"),
]
CATS = [
 ("home-page","Home Page","Sections, widgets and navigation on the homepage dashboard."),
 ("scalper-mode","Scalper Mode","Step-by-step guide to ultra-fast entry, exit, and execution."),
 ("strategies","Strategies","Creating, testing and managing equity & options strategies, backtests and payoff graphs."),
 ("scanners","Scanners","Exploring market opportunities using real-time filters."),
 ("faq","Frequently Asked Questions","Quick answers \u2014 all 94 questions archived in the FAQ index."),
 ("advance-create","Advance Create","Math operators, functions, advanced & multi-timeframe logic."),
]
FAQ = [
("Why did my order get rejected ?","xtzb4bbezlfwz39n9fj4uhwm"),("Can I log in with multiple accounts on Streak?","ixngthse7mdkgsxrrogr92xy"),("What is the significance of R1, R2, R3, and S1, S2, S3?","nirltk6qz1lr6wls66jtyv44"),("I can't find commodity contracts on Streak. Why?","m9knflf8pq418jyqb18aq30l"),("Are there any charges for using the Streak platform?","s6u88q5uq7laclgpzux1hcy7"),("Can I trade currency pairs on the Streak platform?","y2lo4294ydq3neuwdtdegy45"),("Is it secure to log in to Streak with my Kite credentials?","gkthhactr9xcj6105u7nwewd"),("How to avail margin benefits while trading in options contracts in Streak?","la3jjnwssls71a07puxxhflq"),("Can I automate my trades using Streak?","ilhvfy2r7zivr5ylr3bb6ye0"),("Can I create my own watchlists and place trades directly from the dashboard?","e8x4gnjr159iwpa48lucwh6a"),("I can't find period min and period max functions on Streak?","t0en438acdncy8ig65pl09gf"),("How do I log in to Streak?","ekkmu5uzwgwwa973eeqya9ni"),("Can I use Streak if my demat account is with a broker other than Zerodha?","h7nptcdw68d1a8usqfkldom7"),("What are technicals, and are they calculated in real time?","e66dk8ottx6iphzt2n8augxi"),("How many entry and exit conditions can be added in a strategy?","wcyaguzrnqavp82hu2d0xxeu"),("Can I create scanner conditions on Weekly and Monthly timeframes in Streak?","qm9s724jvyzdq115l3ce7wuk"),('Why am I seeing the error "At least one condition must use the base timeframe"?',"xobvuqy8oqhs0ylml95x0bwj"),("Do you provide APIs to access your screeners and strategies ?","viyffgenvqumob78kx2vyn94"),("How frequently do live scanner results update?","j9ol6rt5o010kmpmac3uh9et"),("Can I use 3 min and 5 min candle intervals in the strategy inputs?","o2icipegxzppazmru8ostoef"),("How do I pause a scanner?","ntrbv5yhn7yxv9tda9msc46d"),("Does streak provide any additional leverage for my trades?","xe0ksz4wxrcabkko6xcd8tt0"),("Can I use my custom watchlist for scanners and strategies?","tg71zwoffx4zczh8trps92eu"),("What is the Live Backtest section?","xpnuox20hobq52pedxt16jst"),("Where can I view my holdings?","iq2x9brgkxbzbd2ssswdvgay"),("What are Discover Scanners, and how can I use them?","sqmfgcyr7hwb3y25fkfh94pa"),("What is the Live Scanners tab?","se8iyu81gm98k1pu9anum9kl"),("How can I create my own watchlist?","q6iyeqmd1hccdlf3r6dx53jc"),("How do I create my own scanner?","bpx35huzlan2tv9orfq6gjnw"),("How do I log out of the platform?","liiixnfqki85uhqhbopipd6a"),("How do I take a scanner live in Streak?","tvn5t2x0syf1f9zjeaob3xxz"),("How many stocks can I add to one watchlist?","nsrmmknd3rncu0aa5c6a1euv"),("What does the RSI(14) value signify?","sv8l9q819f7oka8kbeahb64p"),("How multiple timeframes work in backtest?","bveyng9ssjyw5mhdysi9c55z"),("I can't find some math functions like addition(+), subtraction (-), multiplication(*), Division(/)","tw24c89dpca2c5otluagukmn"),("I am using Multi-timeframes with Nth candle and Previous N candle condition but my scanner results are not matching","urlqwne6fr61ntgykqr27wkj"),("Which is the most profitable strategies and scanners on streak?","boaczsurvhsz1d9hztb0jmve"),("I am unable to run backtest on options contracts?","l9j9k560rvqifmpgvbh1c82l"),("Why am I unable to add NSDL stock on the Streak platform?","nzut2h6ds5070aelhy04u0d5"),("Can I use Streak on mobile?","hgf9tsysfms8tvlpicbaub7l"),("My stop loss got triggered even though I don't see the price reaching my stop level on the chart?","vldld81w8ywucu7i7040aa1i"),('Difference betweeen "crosses above" and "higher than" comparator',"fr3jgo77twtv520rgzd6i7ni"),("Can I trade BSE-listed stocks?","exshxnr63rumuuccdtp0f0ax"),('How to add "and" and "or" condition in the same Strategy?',"vbgeqlecn8knaiw9ck8l2qsd"),("Does Streak support Margin trading facility? Can I place orders using MTF ?","da7nay9u2kdm1visb5e5zai1"),("When are entry conditions evaluated when using two different timeframes in Options Trader mode?","cmun5e4no1to4l7tzyvr3rds"),("How to share my Strategy and scanners with others?","w3g5lf23zsl3jyetr6aqy20n"),("Are my privately created strategies and scanners secure?","zuhs23mia62hjq5cscnrxeed"),("How many scanners can I take live at any given point in time?","iel46xraxtufutqo3f73eb7k"),("Can I place orders more than the freeze limit on Streak?","n564koqcc0vg8m5mtka3wqvl"),("I got a trigger post 3.30 pm based on my Strategy setup. Can I place the orders ?","fpbo8ptx64940b5koaovuklc"),("I have closed my position but can still see my P&L running in the live strategies page?","n99aufr4zsfqyqvugaiedefr"),("Why there is a mismatch in entries in backtest and notification based trading?","wtbu1t4t6frfyaqt6ipmwqny"),("Can I get call support for my query?","ddhcyexno68pzlhybneib3h0"),("I had set the combined stop loss as Rs 1000 but I can see that my loss is more than the amount set?","ks8tvyn620qqd1y031an8bv2"),("What is the difference between Equity trader and Options trader?","j19stda7khexceoyw38hbxv8"),("Does the past performance of a discover strategy guarantee similar results in the future?","doe6tejb3u04kl1ervsiobfa"),("I have a trading idea in mind and want to replicate it on the Streak. How to get support on this?","mxit0tbrp4eshqmy81bky754"),("I don't see this particular indicator on the Streak platform. How to get it on the platform?","kh8gfd5sx4s60dje5o9zln77"),("How to add Heikin Ashi candlestick to my strategies and scanners?","lumxubfpkincw89hmstqjl60"),("How much margin or leverage is provided by Streak?","mnnrtxi8l76jyz1x4trzdcsw"),("Does Streak support After market orders?","aw9jfdp2j218picamdzoe0uf"),("What are discover strategies? How to use them?","vckddbca8ngrrdoa224eg4xv"),("Does Streak support Renko charts?","pb3019ik1h7z3izmzdqckzu6"),("How does Streak generate signals on my input conditions?","d6vkbodone0hsip7dbikgu3n"),("My stop loss got hit even though the price didn't reach the level? Why?","vrcqph19t8ghx7ess3fx64fl"),("What does EN, EX and SO depicts on the chart?","m2ggix0dgfykw0h0nre6faa2"),("Will Streak square off my MIS position if my target profit or stop loss is not triggered?","u35mikvpcigwrd72k6bonzmd"),("What is latency on the Streak platform for signal generation?","qwg1xp15ppb07r4yvbjwjwxi"),("How does Streak manage target profit and stop loss?","w6fsx9ngbkv5h9qyy2izbicy"),("I can't see my strategies and scanners that were created in the older version of Streak in the new platform?","uzi0iv5zi5ka7f5a5hdjkab0"),("I can't find dynamic contract feature in the new Streak platform?","thg2xwteyxqjk07l5uhcibc6"),("Why my MIS strategy didn't trigger post 3.20 pm?","v9z15qqr7lcdikfzw9cts8mv"),("Why do scanner results sometimes show stocks that currently do not match the configured % change condition?","sdaoxgi4p6ix5x3nnyjgy7pj"),("How does Multi-Timeframe (MTF) scanning work?","i2q46087w17j03i10lcub09w"),("Can I create a scanner using only a higher timeframe?","r2t19xgppw7t8qid2hk854a9"),("How many positions I can deploy on the Streak platform?","n20koudvfiv6unhc2qted9uf"),("What is the combined stop loss and target profit feature?","v70f16wex8t3r3l7tij5k2b1"),("Does Streak support virtual trading ?","t5pcwnnhfe8hrh7cdthd2984"),("Which browser does Streak work best on?","dfzwhqnyk5kblnrzwy0292k1"),('What does "Live" image on dashboard indicate?',"algc75f86kmz61vy2wiexdc5"),("What does ATM, ATM 1 and ATM -1 in ATM based strike selection denotes?","teot30k90e9qlbyagdw4b80s"),("I only want to scan a single timeframe. Do I need MTF?","mjhzk26uwy2pmwdhj536r8m1"),("Why doesn't the scanner return results for EMA(50) on the Monthly timeframe in MTF mode?","m59fl457tk69kfgrne4guyxh"),("Why does increasing the EMA period affect scanner results on higher timeframes?","dhtto3xxaeeznbkfjmf8tygn"),("How does Streak evaluate Weekly Timeframe conditions in MTF?","s0z62rroc7w2y2cf8goicku3"),("Will Streak monitor the Target Profit for a partially filled order?","sjo49n4oc8rwldbqky97svxm"),("Why are Target Profit and Stop Loss not monitored for partially filled orders?","lvfdz7y6li6q37v3eepmcnmb"),("Is Kite Connect required for Streak?","cmv2zq3m8c9jk2mourpsbtqy"),("Do I need separate trading credentials for Streak?","tug2ls7sv00f01era34x4f6k"),("What is the backtest square-off time for F&O stocks?","hzf1m5g2hi1mkxbtc1ehj838"),("What is the backtest square-off time for Futures contracts?","yrioxa1d9cjf5qu41f86hcja"),("Does the backtest square-off time depend on the instrument?","ejnu7smyka178b65wmpkbjpk"),("Why is the square-off time set at 2:15 PM for the 1-hour timeframe for F&O stocks?","aq43z20dypj4jhzedxtsv4bb"),
]
# ---------------- Rendering ----------------
def relprefix(depth): return "../"*depth
def nav_html(depth):
    p = relprefix(depth)
    def drop(label, links):
        items = "".join(f'<a href="{href if href.startswith("http") else p+href}">{html.escape(t)}</a>' for t, href in links)
        return f'<div class="nav-item"><button type="button" aria-haspopup="true">{html.escape(label)} \u25be</button><div class="dropdown">{items}</div></div>'
    help_links = lambda cat: [(t, f"help/{c}/{s}.html") for c, s, t, *_ in HELP if c == cat]
    return (
      f'<a class="nav-item" href="{p}index.html" style="color:#eaecf0;padding:9px 12px">Home</a>'
      + drop("Dashboard (Login)", [("Dashboard overview (after login)", "dashboard.html"), ("Login with Kite \u2014 how it works", "login.html"), ("Your data: export before 10 Dec", "your-data.html"), ("Live site: streak.tech/dashboard", "https://www.streak.tech/dashboard"), ("Live beta: beta.streak.tech", "https://beta.streak.tech/")])
      + drop("Home Page", help_links("home-page"))
      + drop("Scalper Mode", help_links("scalper-mode"))
      + drop("Strategies", help_links("strategies"))
      + drop("Scanners", help_links("scanners"))
      + drop("FAQ", [("All 94 FAQ questions", "help/faq.html")] + [(t, f"https://help.streak.tech/{i}") for t, i in FAQ[:12]])
      + drop("Advance Create", help_links("advance-create"))
      + drop("Legal", [("Discontinuation Notice", "notice.html"), ("Terms of Use", "terms.html"), ("Privacy Policy", "privacy.html"), ("Risk Disclosure", "disclosure.html"), ("Full sitemap / manifest", "sitemap.html")])
    )
def layout(title, body, depth=0, crumb=""):
    p = relprefix(depth)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} | Streak Archive (streak.tech)</title>
<meta name="description" content="Offline archive of streak.tech captured {FETCHED} before its 10 Dec 2026 shutdown.">
<link rel="stylesheet" href="{p}assets/style.css"></head><body>
<header class="topbar"><div class="topbar-inner">
<a class="logo" href="{p}index.html">streak<span>.tech</span> <span style="font-size:13px;color:#d0d5dd">ARCHIVE</span></a>
<span class="badge">V 1.0.0 (In Beta Phase) \u00b7 captured {FETCHED}</span>
<nav class="mainnav" aria-label="All menus">{nav_html(depth)}</nav></div></header>
<div class="announce"><strong>Shutdown notice:</strong> Streak services are discontinued effective <strong>4:00 PM on 10 December 2026</strong>. <a href="{p}notice.html">Read the full notice</a> \u00b7 <a href="{p}your-data.html">Save your own strategies/scanners before then</a></div>
<main class="wrap">{crumb}{body}</main>
<footer><div class="wrap"><span>\u00a9 2026 Streak. All rights reserved. Offline archive captured {FETCHED} \u2014 original: <a href="https://www.streak.tech/">www.streak.tech</a></span>
<span><a href="{p}disclosure.html">Risk Disclosure</a> \u00b7 <a href="{p}terms.html">Terms of Use</a> \u00b7 <a href="{p}privacy.html">Privacy Policy</a> \u00b7 Support: support@streak.tech</span></div></footer>
<script src="{p}assets/app.js"></script></body></html>"""
def write(path, content):
    """Write a file. HTML goes through unlink_live() so every live-site link
    (nav, dropdown, sidebar, article body) becomes an offline note -- the
    archive must contain no dependency on streak.tech after shutdown."""
    fp = OUT/path; fp.parent.mkdir(parents=True, exist_ok=True)
    if path.endswith((".html", ".htm")):
        content = unlink_live(content)
    fp.write_text(content, encoding="utf-8")
    return str(path)


# ---------------- Offline self-containment ----------------
# After the shutdown these hosts no longer exist. Any link that would send the
# reader to www/help/beta.streak.tech is turned into an offline note instead,
# so the archive is 100% self-contained (check_offline.py verifies it).
HOST_ANY = r"(?:https?:)?//(?:www|help|beta|app|streak)\.streak\.tech|(?:https?:)?//streak\.zerodha\.com"
LIVE_RE = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*(["'])((?:%s)[^"']*)\1[^>]*>(.*?)</a>""" % HOST_ANY, re.I | re.S)
DEAD_NOTE = ("<span class=\"deadlink\" title=\"The live site is shut down; this page exists only "
             "in this offline archive\">\\1 &#8599; (live site ended 10 Dec 2026)</span>")

def unlink_live(text: str) -> str:
    """Replace <a href="https://…streak.tech/…">Label</a> with a plain note."""
    def repl(m):
        label = re.sub(r"<[^>]+>", "", m.group(3))
        label = re.sub(r"\s+", " ", label).strip() or "live site"
        return (f'<span class="deadlink" title="The live site shut down on 10 Dec 2026; '
                f'this is the offline archive copy">{html.escape(label)} &#8599;</span>')
    text = LIVE_RE.sub(repl, text)
    return text


def write_html(path, content):
    """write() for HTML: makes live-site links into offline notes."""
    return write(path, unlink_live(content))
manifest = []
def reg(url, local, title, kind):
    manifest.append({"original_url": url, "archive_file": local, "title": title, "type": kind, "captured": FETCHED})
def sidebar(current_cat, current_slug, depth=2):
    p = relprefix(depth); out = ['<aside class="sidebar"><h4>Help centre menus</h4>']
    for cat, label, _desc in CATS:
        out.append(f"<h4>{html.escape(label)}</h4>")
        if cat == "faq":
            out.append(f'<a href="{p}help/faq.html">All 94 FAQ questions</a>'); continue
        for c, s, t, *_ in HELP:
            if c == cat:
                cls = ' class="active"' if s == current_slug else ""
                out.append(f'<a{cls} href="{p}help/{c}/{s}.html">{html.escape(t)}</a>')
    out.append(f'<h4>Site</h4><a href="{p}index.html">Homepage</a><a href="{p}dashboard.html">Dashboard (login)</a><a href="{p}notice.html">Shutdown notice</a><a href="{p}sitemap.html">Full sitemap</a></aside>')
    return "".join(out)

# ---- Help articles ----
for cat, slug, title, hid, updated, body in HELP:
    url = f"https://help.streak.tech/{hid}"
    full = f"""<div class="layout">{sidebar(cat, slug)}
<article class="content"><p class="meta"><a href="../index.html">Streak Help</a> / {html.escape(dict((c,l) for c,l,_ in CATS).get(cat,cat))} \u00b7 Updated on {html.escape(updated)}</p>
<h1>{html.escape(title)}</h1>{body}
<p class="srcbox">Original page: <a href="{url}">{url}</a><br>Archived offline {FETCHED} from help.streak.tech (all menus/submenus/dropdowns crawled). Images load from the original hosts while they are up; run <code>tools/download_streak.py</code> to save byte-exact HTML + image files locally.</p>
<p><a class="btn alt" href="../index.html">\u2190 All help topics</a></p></article></div>"""
    write(f"help/{cat}/{slug}.html", layout(title, full, depth=2))
    reg(url, f"help/{cat}/{slug}.html", title, "help-article")

# ---- Help index ----
cards = "".join(f'<div class="card" data-search="{html.escape(label+" "+desc)}"><h3>{html.escape(label)}</h3><p>{html.escape(desc)}</p>' +
    "".join(f'<div><a href="{c}/{s}.html">{html.escape(t)}</a></div>' for c, s, t, *_ in HELP if c == cat) +
    (f'<div><a href="faq.html">All 94 FAQ questions \u2192</a></div>' if cat == "faq" else "") + "</div>"
  for cat, label, desc in CATS)
write_html("help/index.html", layout("Streak Help", f"""<h1>Streak Help</h1><p>How can we help you? Find answers to common questions and explore our most popular features. Every menu, submenu and dropdown article from <a href="https://help.streak.tech/">help.streak.tech</a>, archived offline.</p>
<input class="searchbox" id="archive-search" type="search" placeholder="Search help topics\u2026 (e.g. scalper, backtest, watchlist)">
<div class="grid">{cards}</div>
<div class="alert info">Need Help? Write to <a href="mailto:support@streak.tech">support@streak.tech</a> (note: support ends 10 Dec 2026, 4:00 PM).</div>""", depth=1))
reg("https://help.streak.tech/", "help/index.html", "Streak Help home", "help-index")

# ---- FAQ index (all 94) ----
faq_items = "".join(
  f'<details data-search="faq {html.escape(t)}"><summary>{html.escape(t)}</summary>'
  f'<p>Archived index entry. Full answer (still live until 10 Dec 2026): <a href="https://help.streak.tech/{i}">help.streak.tech/{i}</a> \u00b7 '
  f'Offline byte-exact copy: run <code>python3 tools/download_streak.py --cookies cookies.txt</code> \u2014 this URL is in <code>archive/data/seeds.txt</code>.</p></details>'
  for t, i in FAQ)
faq_body = f"""<div class="layout">{sidebar('faq','',depth=1)}
<article class="content"><p class="meta">Help / Frequently Asked Questions \u00b7 Updated Fri, 16 Jan 2026</p><h1>Frequently Asked Questions</h1>
<p>Quick answers to common questions about using Streak \u2014 <strong>all {len(FAQ)} questions</strong> in the FAQ dropdown menu, in original order. Use search to filter. Each entry links to the original answer and is seeded in <code>archive/data/seeds.txt</code> for the one-command offline mirror.</p>
<div class="alert ok"><strong>Fully archived answer \u2014 \u201cWhy did my order get rejected?\u201d</strong><br>All orders are executed through your broker (e.g., Zerodha). View the reason by clicking the \u201cOrder Rejected\u201d icon in the orderbook. If you already have an open position and place an SL/SLM order for it, no additional margin is required; but if an SL/SLM is already active and you place an additional sell order for the same contract, your broker's RMS treats it as a new short position needing margin \u2014 if unavailable, the order is rejected. Avoid it by (a) maintaining sufficient free margin, or (b) cancelling the existing SL/SLM before placing the new short order.</div>
<input class="searchbox" id="archive-search" type="search" placeholder="Search FAQs\u2026">
{faq_items}
<p class="srcbox">Original FAQ menu: <a href="https://help.streak.tech/xtzb4bbezlfwz39n9fj4uhwm">help.streak.tech/xtzb4bbezlfwz39n9fj4uhwm</a></p></article></div>"""
write_html("help/faq.html", layout("Frequently Asked Questions", faq_body, depth=1))
for t, i in FAQ:
    reg(f"https://help.streak.tech/{i}", "help/faq.html", t, "faq-index-entry (full text via downloader/seeds.txt)")
# ---- Main site pages ----
NOTICE = """<h1>IMPORTANT ANNOUNCEMENT: DISCONTINUATION OF STREAK SERVICES</h1>
<p class="meta">Date of Notice: 19 November 2026 \u00b7 Original: <a href="https://www.streak.tech/notice">www.streak.tech/notice</a></p>
<p>We wish to inform you that Streak will be discontinuing its platform and all associated services with effect from <strong>4:00 PM on 10 December 2026</strong>.</p>
<p>Accordingly, from 4:00 PM on 10 December 2026, the Streak platform and all its associated services will cease to operate, and users will no longer be able to access or use Streak.</p>
<p>This discontinuation will apply to all Streak services across all platforms, including but not limited to:</p>
<ul><li>Streak Android application and iOS application.</li><li>Streak mobile website.</li><li>Streak website (www.streak.tech).</li><li>Streak platform accessible through streak.zerodha.com.</li><li>Streak widgets, tools and integrations available within the Kite website, Kite mobile application, Kite subdomains and other Zerodha platforms.</li></ul>
<h2>What this means for users (with effect from 4:00 PM on 10 December 2026)</h2>
<p><strong>Platform Access:</strong> Users will no longer be able to log in to or access the Streak platform through any of the above channels.</p>
<p><strong>Strategies:</strong> Users will no longer be able to create, view, modify, backtest, deploy or execute trading strategies through Streak.</p>
<p><strong>Scanners:</strong> Scanner creation, configuration, deployment and usage will be discontinued.</p>
<p><strong>Charts:</strong> All charting features and related functionalities offered through Streak will be discontinued.</p>
<p><strong>Other Features:</strong> All other features, tools, widgets, integrations and functionalities will cease to be available.</p>
<h2>Permanent deletion of user data</h2>
<p>All user-generated data \u2014 including saved strategies, scanner configurations, charts, preferences, settings and other configurations \u2014 will be <strong>permanently deleted after 4:00 PM on 10 December 2026</strong>. Once deleted, such data will be permanently inaccessible. Users are advised to make any necessary arrangements to retain information they may require before the discontinuation.</p>
<h2>Discontinuation of customer support</h2>
<p>Customer support will also cease from 4:00 PM on 10 December 2026. <code>support@streak.tech</code> will no longer be monitored or enabled.</p>
<p>We sincerely thank all our users for being part of the Streak journey. \u2014 Team Streak</p>"""
write_html("notice.html", layout("Discontinuation Notice", f"<article class='content'>{NOTICE}</article>"))
reg("https://www.streak.tech/notice", "notice.html", "Discontinuation Notice", "main-page")

def legal(title, intro, sections):
    secs = "".join(f"<h2>{html.escape(h)}</h2><p>{b}</p>" for h, b in sections)
    return f"<article class='content'><h1>{html.escape(title)}</h1><p>{intro}</p>{secs}<p class='srcbox'>Byte-exact original HTML is captured by <code>tools/download_streak.py</code> (seeded in archive/data/seeds.txt) before shutdown.</p></article>"

TERMS_SECTIONS = [
("Important Regulatory Clarification","Streak does NOT provide auto-trading or algorithmic trading services and does not place orders automatically on your behalf in any market or instrument. All strategies, scanners, alerts, charts, payoff graphs, execution views, and notifications are decision-support tools only. All orders must be manually placed by the user through their broker. References to Strategy / Systematic Trading / Rule-based Trading / Deployment / Live Strategy mean signal generation and notification, not automated order placement."),
("1. Introduction & Scope","Welcome to www.streak.tech, including sub-domains and mobile applications, owned and operated by Streak AI Technologies Private Limited. These Terms govern access to the Platform and all services, tools, features, data and content made available through it. By using the Platform you agree to these Terms, the Risk Disclosure Statement, and the Privacy Policy."),
("2. Definitions","Strategy: user-defined logical rules generating signals. Live Strategy: actively tracking market data and notifying when conditions are met. Notification-based Trading: alerts generated, user manually decides. Equity Trader / Options Trader: strategy creation interfaces for equity / options. Scalper Mode: high-speed multi-chart interface for manual trading. Live Scanners: continuously running scans generating alerts. Discover Strategies/Scanners: pre-built samples for education. Live Backtest: observing how a strategy would have performed on recent historical data. Payoff Graph: visual profit/loss representation. Assist / Pre-built Setups: convenience tools to populate conditions."),
("3. Use of Services","Limited, non-exclusive, non-transferable, revocable licence for personal, non-commercial use. To use trading features you must hold a valid trading/demat account with a supported broker. Scope includes strategy creation (equities & options), backtesting/live backtesting, charting, scanners/alerts, watchlists/dashboards, options analytics (payoff graphs, option chain), and notification-based deployment. No investment advice; services on an \u2018as-is\u2019 basis."),
("4\u20135. Educational Content & No Performance Guarantee","Discover Strategies, Discover Scanners, examples and templates are for education only \u2014 not investment advice or buy/sell recommendations, not tailored to any individual. No representation that any strategy will be profitable or that any backtest reflects real-world performance."),
("6. Scalper Mode \u2013 Special Risk Disclosure","Scalper Mode does not place orders automatically. Charts/prices/indicators may be delayed; multiple charts may temporarily desynchronise. No guarantee of real-time accuracy. User bears sole responsibility."),
("7. Options Trading \u2013 Specific Risk Disclosure","Options carry high risk. Dynamic contract selection (ITM/ATM/OTM/premium) uses data that may change rapidly. Payoff graphs are simulations ignoring liquidity, spreads, slippage, margin changes and execution delays. Multi-leg strategies face partial fills, rejections and margin fluctuations."),
("8\u20139. Live Scanners, Alerts, Live Strategies","Scanners run on a best-effort basis; alerts may be delayed/incomplete and are not recommendations. Live Strategies generate notifications the user must independently verify before ordering. Streak is not responsible for missed alerts, incorrect/unplaced orders, or broker rejections/outages."),
("10\u201312. Backtesting, Charts/Data, Indicators","Backtests use historical/simulated data with inherent limitations and do not account for real-world execution constraints. The Platform may integrate TradingView, ChartIQ and market-data providers whose accuracy Streak does not control. Indicators/OI/PCR/IV/straddle/technical scores are model-derived and may produce false/conflicting signals."),
("13. Fair Usage Policy","Live Strategies: up to 100 concurrent instruments. Live Scanners: up to 25 concurrent scanners. Alerts/backtests subject to system thresholds. Streak may modify limits, throttle, or suspend abusive usage."),
("14\u201316. Beta, User Responsibilities, Suspension","Beta features may be incomplete/unstable. Users must maintain credential confidentiality and are liable for account activity. Streak may suspend/terminate access for violations, misuse, circumvention, legal/regulatory reasons, or abusive conduct (zero-tolerance policy toward abusive language toward staff)."),
("17. Termination of Services","Streak may discontinue services (including apps, streak.tech, streak.zerodha.com, Kite widgets) with 15 days' prior notice published on the website, and may restrict new registrations at any time."),
("18\u201320. Liability, Indemnification, IP","To the maximum extent permitted by law, Streak is not liable for trading losses, missed opportunities, data inaccuracies, delays or broker failures. All Platform IP belongs to Streak AI Technologies Private Limited; users must not copy, reproduce, distribute, reverse-engineer, or extract data using scraping/automation/bots, or use content commercially without consent. (Note: this archive is a personal preservation copy made because the service is shutting down and user data will be deleted.)"),
("21\u201325. Data, Third Parties, Compliance, Modifications","Data handled per Privacy Policy; broker integrations use secure token-based authentication; Streak does not store broker passwords. Third-party services (brokers, exchanges, data/notification/cloud providers) are outside Streak's control. Users must comply with SEBI/exchange/broker rules. Streak may modify Terms/features/pricing; continued use = acceptance."),
("26\u201330. Governing Law, Arbitration, Entire Agreement","Governed by Indian law; courts in Bengaluru, Karnataka. Disputes by binding arbitration (Arbitration and Conciliation Act, 1996), seat Bengaluru, English, single arbitrator. Severability and entire-agreement clauses apply. By using the Platform you acknowledge the risks and agree to be bound."),
]
write_html("terms.html", layout("Terms of Use", legal("TERMS & CONDITIONS","Kindly read the following Terms of Use carefully. By using the streak.tech website or mobile app you acknowledge that you have read, understood, and agreed to all terms below. Original: <a href='https://www.streak.tech/terms'>www.streak.tech/terms</a>", TERMS_SECTIONS)))
reg("https://www.streak.tech/terms", "terms.html", "Terms of Use", "main-page")

PRIVACY_SECTIONS = [
("1. Privacy Commitment","256-bit SSL encryption, secure hosted infrastructure, access controls/monitoring, token-based broker authentication. No internet transmission can be guaranteed 100% secure."),
("2. Information We Collect","Personal: name, email, login credentials, support communications, user-generated strategies/scanners/notes/configurations. Broker integration: broker/client ID, token-based credentials, transaction metadata (broker passwords are NOT stored). Technical/device: IP, device/OS/browser, app version, logs, usage, crash diagnostics. Aggregate: statistical, non-identifying usage data."),
("3. Purpose","Account authentication, platform functionality, strategy deployment/alerts, service improvement, security monitoring, fraud detection, support, legal compliance. Personal information is not sold."),
("4. Sharing & Disclosure","With brokers/banks/financial institutions/credit bureaus/clearing networks/regulators where authorised or legally required; legal/regulatory disclosure; business transfers in merger/acquisition/sale/restructuring/bankruptcy."),
("5\u20136. User Responsibilities & Transfers","Users must keep passwords confidential, choose strong passwords, and not share credentials. Platform is hosted by third-party vendors; access from outside India may transfer data to India."),
("7. Cookies","Cookies maintain login sessions, save preferences, improve functionality and analyse usage. Deleting cookies may break features."),
("8\u201310. Email, Push, Mobile Permissions","Service/promotional emails (promotional can be opted out; service-related cannot while account is active). Push/browser alerts per user settings. Mobile permissions (internet, network state, storage, phone state, vibration, system alert) only as required for app function."),
("11\u201315. Security, Retention, IP, Changes, Acknowledgement","Reasonable industry-standard security, but no system is completely secure. Data retained while accounts are active / as required by law, then anonymised/deleted. Company retains IP rights. Policy may be modified at any time; continued use = acceptance."),
]
write_html("privacy.html", layout("Privacy Policy", legal("PRIVACY POLICY","Streak AI Technologies Private Limited operates www.streak.tech, its sub-domains and mobile applications. This policy describes how information is collected, used, stored and protected. Original: <a href='https://www.streak.tech/privacy'>www.streak.tech/privacy</a>", PRIVACY_SECTIONS)))
reg("https://www.streak.tech/privacy", "privacy.html", "Privacy Policy", "main-page")

DISCLOSURE_SECTIONS = [
("1. Regulatory Disclosure \u2013 Derivatives","As per SEBI study dated 25 Jan 2023 (FY2021\u201322): 9 out of 10 individual F&O traders incurred net losses; average loss \u2248 \u20b950,000 plus ~28% transaction costs. Derivatives trading is highly speculative; you may lose all or more than invested."),
("2. No Auto-Trading","Streak provides no automated trading, algorithmic execution, or order placement on your behalf, and no investment/financial/tax/legal advice. You alone evaluate signals, verify markets, place orders and manage positions."),
("3. Market Risks","Volatility, liquidity, slippage, gap, news/event and systemic risks; options add theta decay, IV changes, partial fills and margin/liquidity constraints."),
("4\u20135. Backtest & Scanner/Alert Risks","Backtests are historical/simulated and exclude slippage, latency, liquidity and rejections; past performance does not guarantee future results. Scanner/alert delivery depends on third-party data, your connection/device/browser and server load; missed alerts create no liability."),
("6\u20138. Technology, Broker, Data Risks","Software/infrastructure may fail or degrade; maintenance may interrupt service. Brokers may reject/delay orders or suffer outages; latency may cause unintended outcomes. Third-party price/OHLCV/tick/indicator data is best-effort and may be inaccurate/stale."),
("9\u201313. Cyber, Plugins, Scalping, Discover, System Failure","Systems are subject to hacking/phishing/malware. Third-party plugins may interfere and are discouraged. Scalping amplifies execution/slippage/latency risk and duplicate-order risk. Discover content is educational; baskets may be stale. Combined failures may cause total/partial loss of functionality."),
("14\u201315. Liability & Acknowledgement","Streak is not liable for trading losses, missed opportunities, inaccuracies, alert failures, broker errors, outages, latency or cyber incidents. By using the Platform you acknowledge you may lose all invested capital, Streak is a technology provider only, and all decisions are yours. Consult a qualified advisor if in doubt."),
]
write_html("disclosure.html", layout("Risk Disclosure", legal("RISK DISCLOSURE POLICY","This Risk Disclosure applies to all users of www.streak.tech, its sub-domains and mobile applications, operated by Streak AI Technologies Private Limited. Original: <a href='https://www.streak.tech/disclosure'>www.streak.tech/disclosure</a>", DISCLOSURE_SECTIONS)))
reg("https://www.streak.tech/disclosure", "disclosure.html", "Risk Disclosure", "main-page")
# ---- Homepage (replica of www.streak.tech/) ----
home_cards = "".join(f'<div class="card"><h3>{t}</h3><p>{d}</p><a href="{h}">Open archived section \u2192</a></div>' for t, d, h in [
 ("Scalper","Frictionless scalping \u2014 monitor price action and manage trades across several instruments.","help/scalper-mode/scalper.html"),
 ("Strategies","Design, customise and deploy equity & options strategies with pre-built, assisted or fully custom rule-based frameworks.","help/strategies/strategies.html"),
 ("Scanners","Scan markets with real-time live scanners; trigger alerts instantly and spot emerging trends across sectors.","help/scanners/what-are-scanners.html"),
 ("Backtest","Test strategies on historical data \u2014 P&L curve, drawdown, win/loss, daily/monthly returns.","help/strategies/what-is-backtest.html"),
 ("Dashboard (after login)","Home dashboard, holdings, live strategies, watchlist, charts, order book & positions \u2014 login-gated; see how to capture it.","dashboard.html"),
 ("Help Centre","All help menus/submenus: Home Page, Scalper, Strategies, Scanners, FAQ (94), Advance Create.","help/index.html"),
])
hero_imgs = "".join(img(u, a) for u, a in [
 ("https://www.streak.tech/_next/static/media/scalper-card-hover.5fb8c801.png","Scalper"),
 ("https://www.streak.tech/_next/static/media/strategy-card-hover.d2e9419b.png","Strategies"),
 ("https://www.streak.tech/_next/static/media/scanner-card-hover.4c7ae814.png","Scanners"),
 ("https://www.streak.tech/_next/static/media/backtest-card-hover.ed198500.png","Backtest"),
 ("https://www.streak.tech/_next/static/media/scalper.24ed58ab.png","Scalper platform"),
 ("https://www.streak.tech/_next/static/media/scanner.81ffdea0.webp","Live scanners"),
 ("https://www.streak.tech/_next/static/media/options.c975d34f.webp","Options & equity strategies"),
])
write_html("index.html", layout("Streak | Free Systematic Trading Platform", f"""
<section class="hero"><p class="meta" style="color:#bcd">Exclusive for Zerodha users \u00b7 Version v1.0.0 (In Beta Phase)</p>
<h1>A systematic approach to trading</h1>
<p>Explore the Latest Features \u2014 a powerful set of new features designed to help you trade faster, smarter, and more systematically. One platform for every trading style: scalping, live scanners, and options &amp; equity strategies.</p>
<p><a class="btn" href="login.html">Login with Kite</a> <a class="btn alt" href="dashboard.html">What is behind login? \u2192</a></p>
<p style="font-size:13px">Get it on: <a style="color:#fff" href="https://apps.apple.com/in/app/streak-unlimited-access/id6476100104">App Store</a> \u00b7 <a style="color:#fff" href="https://play.google.com/store/apps/details?id=com.open.streak">Google Play</a> (com.open.streak)</p></section>
<div class="alert warn"><strong>This is an offline archive captured {FETCHED}</strong> of streak.tech (all public menus/submenus/dropdowns + help centre), made because Streak shuts down <strong>10 Dec 2026, 4:00 PM</strong> and deletes all user data. The logged-in dashboard is captured with the downloader tool using <em>your own</em> Kite session \u2014 see <a href="your-data.html">Your data</a>.</div>
<h2>Explore the Latest Features</h2><div class="grid">{home_cards}</div>
<h2>Scalping at Its Best</h2><p>Experience frictionless scalping, using our advanced platform, designed to monitor price action and manage trades across several instruments.</p>
<h2>Live Scanners That Work for You</h2><p>Scan the markets using real-time scanners. Trigger alerts instantly and identify emerging trends across sectors as they develop.</p>
<h2>Options &amp; Equity Strategies</h2><p>Design, customize, and deploy equity and options strategies using pre-built logic, assisted conditions, or fully custom rule-based frameworks.</p>
{hero_imgs}
<h2>Your Trading Journey begins with Streak</h2>
<p><a class="btn" href="login.html">Login with Kite</a></p>
<p class="srcbox">Original homepage: <a href="https://www.streak.tech/">www.streak.tech</a> \u00b7 Support Mail: <a href="mailto:support@streak.tech">support@streak.tech</a> \u00b7 \u00a9 2026 Streak. All rights reserved.</p>
"""))
reg("https://www.streak.tech/", "index.html", "Homepage", "main-page")

# ---- Login page (replica/explainer; collects NO credentials) ----
write_html("login.html", layout("Login", f"""
<article class="content"><h1>Login with Kite</h1>
<p>Streak has <strong>no Streak password</strong>. Login is via your Zerodha <strong>Kite</strong> account (OAuth):</p>
<ol><li>Go to <a href="https://www.streak.tech/">www.streak.tech</a> (or beta.streak.tech / streak.zerodha.com) and click <strong>Login / Login with Kite</strong>.</li>
<li>You are redirected to Kite/Zerodha \u2014 enter your Kite credentials + PIN/2FA <em>there</em> (never on streak.tech, and never share them with anyone, including this archive).</li>
<li>Kite redirects you back logged-in to the dashboard (<code>/dashboard</code>). Your browser now holds a session cookie.</li></ol>
<div class="alert warn"><strong>Security:</strong> This archived login page is an offline explainer only \u2014 it has no form and collects nothing. Never enter your Kite password/PIN anywhere except Kite's own login page. Streak states it does not store broker passwords and uses token-based authentication.</div>
<h2>To download the logged-in website (dashboard &amp; everything inside)</h2>
<ol><li>Log in as above, in Chrome/Edge/Firefox.</li>
<li>Export cookies for <code>streak.tech</code> to <code>cookies.txt</code> (Netscape format) \u2014 step-by-step in <a href="your-data.html">Your data</a>.</li>
<li>Run: <pre>python3 tools/download_streak.py --out mirror --cookies cookies.txt --rewrite</pre></li>
<li>Open <code>mirror/www.streak.tech/dashboard/index.html</code> etc. offline.</li></ol>
<p><a class="btn" href="https://www.streak.tech/login">Go to live Login with Kite \u2192</a> <a class="btn alt" href="your-data.html">Full instructions</a></p>
<p class="srcbox">Original: <a href="https://www.streak.tech/login">www.streak.tech/login</a> \u00b7 Without a session, /dashboard returns this same marketing/login page \u2014 verified {FETCHED}.</p></article>"""))
reg("https://www.streak.tech/login", "login.html", "Login with Kite", "main-page")

# ---- Dashboard page (structure behind login, from help centre) ----
dash_rows = "".join(f"<tr><td><a href='help/{c}/{s}.html'>{html.escape(t)}</a></td><td>{html.escape(label)}</td></tr>"
    for c, s, t, *_ in HELP for label in [dict((x, l) for x, l, _ in CATS)[c]])
write_html("dashboard.html", layout("Dashboard (after login)", f"""
<article class="content"><h1>Dashboard \u2014 the website behind login</h1>
<p class="meta">Live URL: <a href="https://www.streak.tech/dashboard">streak.tech/dashboard</a> \u00b7 Also: beta.streak.tech, streak.zerodha.com, Kite widgets \u2014 all end 10 Dec 2026, 4:00 PM.</p>
<div class="alert warn"><strong>Why this page is a reconstruction, honestly:</strong> without <em>your</em> Kite session, <code>/dashboard</code> returns only the marketing homepage/login wall (verified {FETCHED}). Your private dashboard \u2014 your strategies, scanners, watchlists, holdings, orders \u2014 exists only under your login, and Streak will permanently delete it after shutdown. Nobody can download it for you without your session, and you should never hand your password/cookies to a third party. The one-command tool in this repo captures it <em>on your machine, with your session</em>.</div>
<h2>Everything inside the dashboard (from the official help centre menus)</h2>
<p>Top bar: Nifty 50 / Bank Nifty / Sensex indices \u00b7 Order Book \u00b7 Positions \u00b7 Notifications \u00b7 Profile. Centre: main chart. Sections:</p>
<div class="grid">
<div class="card"><h3>Home Page</h3><p>Holdings &amp; Live Strategies summary, charts &amp; Technicals (moving averages, oscillators, OI, PCR, Advance/Decline, ATM IV/straddle), Option Chain (B/S from hover), Watchlist, Live Scanners, Live Backtest.</p><a href="help/index.html">All Home Page articles \u2192</a></div>
<div class="card"><h3>Scalper Mode</h3><p>Up to 3 charts (index + ATM CE/PE), trade-from-chart, basket orders, pre-built option setups, payoff graph, positions/open orders/order book, indicators (up to 5/chart).</p><a href="help/scalper-mode/scalper.html">Scalper articles \u2192</a></div>
<div class="card"><h3>Strategies</h3><p>Create Strategy \u2192 Equity Trader &amp; Options Trader (underlying-based &amp; time-based), strike selection (ATM/premium), payoff graph &amp; metrics, Execution tab, backtest (metrics, returns, transactions, assumptions, errors, charges), Discover Strategies.</p><a href="help/strategies/strategies.html">Strategy articles \u2192</a></div>
<div class="card"><h3>Scanners</h3><p>Create Scanner (up to 5 conditions basic / 10 advanced, option baskets), My Scanners, Manual vs Live scanners, Scanner Alerts, Discover Scanners, Advance Create &amp; MTF logic.</p><a href="help/scanners/what-are-scanners.html">Scanner articles \u2192</a></div>
</div>
<h2>Every dashboard-related help page (dropdown-by-dropdown)</h2>
<table><tr><th>Page</th><th>Menu</th></tr>{dash_rows}</table>
<h2>Capture your actual dashboard now</h2>
<pre>python3 tools/download_streak.py --out mirror --cookies cookies.txt --rewrite --max-depth 8</pre>
<p>Then browse <code>mirror/</code> offline and check <code>mirror/manifest.json</code>. Full steps: <a href="your-data.html">Your data &amp; login export guide</a>.</p></article>"""))
reg("https://www.streak.tech/dashboard", "dashboard.html", "Dashboard (login-gated; reconstruction + capture guide)", "login-gated-app")

# ---- Your data / export guide ----
write_html("your-data.html", layout("Your data: export before shutdown", """
<article class="content"><h1>Save YOUR data before 10 Dec 2026, 4:00 PM</h1>
<p>After shutdown all user-generated data \u2014 saved strategies, scanner configurations, charts, preferences, settings \u2014 is <strong>permanently deleted</strong> and cannot be retrieved. Do this while you can still log in:</p>
<h2>Option A \u2014 Full website mirror with your login (recommended)</h2>
<ol>
<li>Log in with Kite at <a href="https://www.streak.tech/">streak.tech</a> in your browser.</li>
<li>Export cookies: install a \u201cGet cookies.txt LOCALLY\u201d style extension, or use browser DevTools (F12 \u2192 Network \u2192 any streak.tech request \u2192 copy its <code>Cookie:</code> header), and save as <code>cookies.txt</code>. <strong>Keep it private \u2014 it is effectively a login key. Delete it after mirroring.</strong></li>
<li>On your computer (internet required \u2014 this sandbox cannot reach streak.tech directly):
<pre>python3 tools/download_streak.py --out mirror --cookies cookies.txt --rewrite --max-depth 8 --max-pages 5000</pre>
or simply: <pre>python tools/download_streak.py https://www.streak.tech/dashboard --out mirror --cookies cookies.txt --rewrite</pre></li>
<li>Browse: <code>python3 -m http.server 8000 --directory mirror/www.streak.tech</code> \u2192 http://localhost:8000/dashboard/</li>
<li>Verify coverage: <code>mirror/manifest.json</code> / <code>manifest.csv</code> lists every URL, status and file.</li>
</ol>
<h2>Option B \u2014 Manually save your own creations (belt &amp; braces)</h2>
<ul>
<li><strong>Strategies:</strong> open each saved strategy (My Strategies / Discover copies) \u2192 screenshot + copy every condition (indicator, comparator, values, timeframe, position sizing, SL/TP/TSL, execution settings). Use the browser\u2019s <em>Save page as \u2192 Webpage, Complete</em> on each.</li>
<li><strong>Scanners:</strong> same for My Scanners \u2014 universe, timeframe, all conditions, alerts setup.</li>
<li><strong>Watchlists, holdings, order book:</strong> export/screenshot lists.</li>
<li>Keep a spreadsheet: Strategy name | Entry conditions | Exit | Timeframe | Instruments | SL/TP.</li>
</ul>
<h2>What the downloader captures</h2>
<p>All menus/submenus/dropdowns are followed breadth-first: homepage, notice/terms/privacy/disclosure, login, <code>/dashboard</code> and every route linked from the app HTML/JS bundles (Scalper, Strategies, Scanners, Watchlist, Technicals, Orders/Positions\u2026), plus CSS/JS/images/fonts under streak.tech hosts, robots.txt and sitemap.xml, plus every URL in <code>archive/data/seeds.txt</code> (all help articles + all 94 FAQs). SPA screens whose data loads via API calls after login are saved as their HTML/JS shells; for your <em>data</em> inside them, also do Option B screenshots/exports while logged in.</p>
<div class="alert warn">Deadline is hard: <strong>10 December 2026, 4:00 PM IST</strong>. After that, login, strategies, scanners, charts and support (support@streak.tech) all cease.</div>
</article>"""))
reg("(your logged-in session)", "your-data.html", "Your data export guide", "guide")
# ---- Sitemap + manifest ----
def _orig(m):
    u = m["original_url"]
    if u.startswith("http"):
        return html.escape(u)
    return f"<span class='deadlink'>{html.escape(u)} &#8599;</span>"

rows = "".join(f"<tr><td><a href='{html.escape(m['archive_file'])}'>{html.escape(m['title'])}</a></td><td>{_orig(m)}</td><td>{html.escape(m['type'])}</td></tr>" for m in manifest)
write_html("sitemap.html", layout("Sitemap & Manifest", f"""
<h1>Full sitemap \u2014 every page captured</h1>
<p>{len(manifest)} URLs from all menus/submenus/dropdowns of <strong>www.streak.tech</strong> and <strong>help.streak.tech</strong>, captured {FETCHED}. Machine-readable: <a href="manifest.json">manifest.json</a> \u00b7 Downloader seeds: <a href="data/seeds.txt">data/seeds.txt</a></p>
<input class="searchbox" id="archive-search" type="search" placeholder="Filter sitemap\u2026">
<table><tr><th>Archived page</th><th>Original URL</th><th>Type</th></tr>
<tbody>{rows}</tbody></table>
<script>document.getElementById('archive-search').addEventListener('input',function(){{var q=this.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(function(r){{r.style.display=r.textContent.toLowerCase().indexOf(q)===-1?'none':''}})}}</script>
"""))
reg("(index)", "sitemap.html", "Sitemap", "index")
(OUT/"manifest.json").write_text(json.dumps({"site":"streak.tech","captured":FETCHED,"shutdown":"2026-12-10T16:00:00+05:30","pages":manifest}, indent=2, ensure_ascii=False), encoding="utf-8")
(OUT/"data"/"faq-index.json").write_text(json.dumps([{"question":t,"original_url":f"https://help.streak.tech/{i}"} for t,i in FAQ], indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Built {len(manifest)} archived pages in {OUT}")
for m in manifest: print(" ", m["archive_file"], "<-", m["original_url"])
