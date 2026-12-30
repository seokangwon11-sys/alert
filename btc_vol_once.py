import os
import requests
from datetime import datetime, timezone

SYMBOL = "BTCUSDT"
INTERVALS = ["1h", "4h"]
REQUIRE_TREND = True
VOL_BOOST_PCT = 0.0

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
BYBIT_KLINE_URL = "https://api.bybit.com/v5/market/kline"


def send_discord(text: str):
    if not WEBHOOK_URL:
        print("웹훅 없음:", text)
        return
    r = requests.post(WEBHOOK_URL, json={"content": text}, timeout=10)
    r.raise_for_status()


def fetch_closed_klines(interval: str, limit: int = 6):
    tf_map = {"1h": "60", "4h": "240"}
    r = requests.get(
        BYBIT_KLINE_URL,
        params={
            "category": "linear",
            "symbol": SYMBOL,
            "interval": tf_map[interval],
            "limit": limit,
        },
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    rows = data.get("result", {}).get("list", [])
    # Bybit는 최신 봉이 앞에 오므로 시간순으로 뒤집고, 현재 진행 중인 첫 봉([0] -> 뒤집은 뒤 [-1]) 제외
    rows = list(reversed(rows))[:-1]
    return [
        {
            "ts": int(row[0]),
            "open": float(row[1]),
            "close": float(row[4]),
            "volume": float(row[5]),
        }
        for row in rows
    ]


def check_interval(interval: str):
    candles = fetch_closed_klines(interval, limit=6)
    if len(candles) < 3:
        return

    c0, c1, c2 = candles[-1], candles[-2], candles[-3]
    mult = 1.0 + VOL_BOOST_PCT / 100.0
    vol3 = (c0["volume"] > c1["volume"] * mult) and (c1["volume"] > c2["volume"] * mult)

    long3 = (c0["close"] > c0["open"]) and (c1["close"] > c1["open"]) and (c2["close"] > c2["open"])
    short3 = (c0["close"] < c0["open"]) and (c1["close"] < c1["open"]) and (c2["close"] < c2["open"])

    trend_long_ok = (not REQUIRE_TREND) or (c0["close"] > c2["close"])
    trend_short_ok = (not REQUIRE_TREND) or (c0["close"] < c2["close"])

    tf_label = "4H" if interval == "4h" else "1H"
    kst_time = datetime.fromtimestamp(c0["ts"] / 1000, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")

    if long3 and vol3 and trend_long_ok:
        send_discord(f"🔴 **[BTC {tf_label} 롱 확정]** 거래량 3연속↑ + 양봉 3연속 | 종가 `{c0['close']}` | {kst_time}")
    elif short3 and vol3 and trend_short_ok:
        send_discord(f"🟢 **[BTC {tf_label} 숏 확정]** 거래량 3연속↑ + 음봉 3연속 | 종가 `{c0['close']}` | {kst_time}")
    else:
        print(f"[{tf_label}] 조건 미충족 ({kst_time})")


def main():
    for iv in INTERVALS:
        check_interval(iv)


if __name__ == "__main__":
    main()
