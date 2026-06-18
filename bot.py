import os
import sys
import time
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# اضافه کردن مسیر پوشه فعلی
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from strategies import TechnicalStrategies
from nobitex_client import NobitexClient

class UltimateFusionTrader:
    POSITION_FILE = os.path.join(os.path.dirname(__file__), 'open_position.json')
    TELEMETRY_FILE = os.path.join(os.path.dirname(__file__), 'telemetry.json')

    def __init__(self):
        self.watchlist = config.WATCHLIST
        self.timeframe = config.TIMEFRAME
        self.weights = config.STRATEGY_WEIGHTS
        self.live_trading = config.EXCHANGE_CONFIG['enable_real_trading']
        self.dest_currency = config.EXCHANGE_CONFIG['dest_currency']
        
        api_token = config.EXCHANGE_CONFIG.get('api_token')
        self.client = NobitexClient(api_token=api_token, enable_live=self.live_trading)
        self.open_position = self.load_position()

    def load_position(self):
        if os.path.exists(self.POSITION_FILE):
            try:
                with open(self.POSITION_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def save_position(self, pos_data):
        with open(self.POSITION_FILE, 'w', encoding='utf-8') as f:
            json.dump(pos_data, f, ensure_ascii=False, indent=4)
        self.open_position = pos_data

    def clear_position(self):
        if os.path.exists(self.POSITION_FILE):
            os.remove(self.POSITION_FILE)
        self.open_position = None

    def save_telemetry(self, market_ranks, last_log):
        """ذخیره دیتای لحظه‌ای برای نمایش در داشبورد گرافیکی (HTML)"""
        telemetry_data = {
            "update_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "live_trading": self.live_trading,
            "next_scan_minutes": config.SCAN_INTERVAL,
            "markets": market_ranks,
            "position": self.open_position,
            "last_log": last_log
        }
        with open(self.TELEMETRY_FILE, 'w', encoding='utf-8') as f:
            json.dump(telemetry_data, f, ensure_ascii=False, indent=4)

        # نسخه JS اختصاصی برای اجرای آفلاین داشبورد در ویندوز (بدون خطای CORS)
        js_file = os.path.join(os.path.dirname(__file__), 'telemetry.js')
        with open(js_file, 'w', encoding='utf-8') as f:
            f.write(f"const TELEMETRY_DATA = {json.dumps(telemetry_data, ensure_ascii=False, indent=4)};")

    def get_risk_params(self, symbol):
        if symbol in ["PAXGUSDT", "XAGUSDT", "PAXGRLS", "XAGRLS"]:
            return config.METALS_RISK['take_profit'], config.METALS_RISK['stop_loss']
        else:
            return config.CRYPTO_RISK['take_profit'], config.CRYPTO_RISK['stop_loss']

    def execute_trade(self, side, symbol, price):
        src_currency = symbol.lower().replace("usdt", "").replace("rls", "")
        if side == "BUY":
            amount = round(1000.0 / price, 4) if "paxg" in src_currency or "xag" in src_currency else round(1000.0 / price, 6)
            order_type = "buy"
        else:
            amount = self.open_position.get('amount', 0.001)
            order_type = "sell"

        self.client.create_market_order(
            order_type=order_type,
            src_currency=src_currency,
            dest_currency=self.dest_currency,
            amount=amount
        )
        return amount

    def scan_markets(self):
        results = []
        print(f"\n🔍 [رادار هوشمند] در حال اسکن {len(self.watchlist)} بازار (طلا، نقره و کریپتو)...")
        
        for symbol in self.watchlist:
            df = self.client.fetch_ohlcv(symbol=symbol, resolution="240", limit=100)
            last_price = df['close'].iloc[-1]
            
            trend = TechnicalStrategies.evaluate_trend(df)
            reversion = TechnicalStrategies.evaluate_reversion(df)
            volume = TechnicalStrategies.evaluate_volume(df)
            
            score = (
                trend * self.weights['trend'] +
                reversion * self.weights['reversion'] +
                volume * self.weights['volume']
            )
            
            asset_type = "✨ طلا / نقره" if symbol in ["PAXGUSDT", "XAGUSDT"] else "⚡️ کریپتو"
            
            results.append({
                'symbol': symbol,
                'type': asset_type,
                'price': last_price,
                'trend': trend,
                'reversion': reversion,
                'volume': volume,
                'score': round(score, 3)
            })

        sorted_results = sorted(results, key=lambda x: x['score'], reverse=True)
        return sorted_results

    def run_one_cycle(self):
        last_log = ""
        print(f"\n==========================================================================================")
        print(f" 🤖 ربات تریدر تلفیقی هوش مصنوعی (Ultimate Fusion: Crypto + Gold & Silver)")
        print(f" زمان اجرا: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | حالت ترید واقعی: {self.live_trading}")
        print(f"==========================================================================================")

        market_ranks = self.scan_markets()

        print("\n📊 [رتبه‌بندی دارایی‌ها جهت شکار بهترین موقعیت]:")
        dashboard_df = pd.DataFrame(market_ranks).rename(columns={
            'symbol': 'بازار', 'type': 'کلاس دارایی', 'price': 'قیمت فعلی',
            'trend': 'روند', 'reversion': 'نوسان(RSI)', 'volume': 'حجم', 'score': 'نمره نهایی'
        })
        print(dashboard_df.to_string(index=False))
        print("------------------------------------------------------------------------------------------")

        # مدیریت معامله باز
        if self.open_position:
            holding_symbol = self.open_position['symbol']
            entry_price = self.open_position['entry_price']
            
            current_data = next((item for item in market_ranks if item['symbol'] == holding_symbol), None)
            current_price = current_data['price'] if current_data else entry_price
            
            tp_pct, sl_pct = self.get_risk_params(holding_symbol)
            profit_pct = (current_price - entry_price) / entry_price * 100
            
            asset_label = "انس طلا/نقره" if holding_symbol in ["PAXGUSDT", "XAGUSDT"] else "ارز دیجیتال"
            
            # به‌روزرسانی پوزیشن با قیمت و سود لحظه‌ای
            self.open_position['current_price'] = current_price
            self.open_position['current_profit'] = round(profit_pct, 2)

            print(f"📦 [پوزیشن فعال]: شما {asset_label} ({holding_symbol}) را در قیمت ${entry_price:,.2f} خریده‌اید.")
            print(f" سود/ضرر لحظه‌ای: {profit_pct:+.2f}% | حد سود سیستم: {tp_pct*100:.1f}% | حد ضرر: {sl_pct*100:.1f}%")

            exit_reason = None
            if profit_pct >= tp_pct * 100: exit_reason = f"رسیدن به حد سود {tp_pct*100}% (Take-Profit 🟢)"
            elif profit_pct <= -sl_pct * 100: exit_reason = f"فعال شدن حد ضرر {sl_pct*100}% (Stop-Loss 🔴)"
            elif current_data and current_data['score'] <= config.SELL_THRESHOLD:
                exit_reason = "سیگنال خروج توسط مشاوران ربات 🔴"

            if exit_reason:
                last_log = f"🚨 دستور خروج و فروش {holding_symbol} به دلیل: {exit_reason}"
                print(last_log)
                self.execute_trade("SELL", holding_symbol, current_price)
                self.clear_position()
            else:
                last_log = f"🟡 معامله {holding_symbol} باز است (سود/ضرر: {profit_pct:+.2f}%). شرایط خروج تاچ نشده (HOLD)."
                print(last_log)

        # استراتژی ورود جدید
        else:
            print("📦 [پوزیشن فعال]: شما هیچ معامله بازی ندارید. سرمایه آزاد است.")
            best_market = market_ranks[0]

            if best_market['score'] >= config.BUY_THRESHOLD:
                target_symbol = best_market['symbol']
                target_price = best_market['price']
                tp_pct, sl_pct = self.get_risk_params(target_symbol)
                
                last_log = f"🟢 🎯 شکار طلایی: دارایی {target_symbol} با نمره {best_market['score']:+.2f} خریداری شد!"
                print(last_log)
                print(f" ⚙️ اعمال ریسک هوشمند: حد سود -> {tp_pct*100:.1f}% | حد ضرر -> {sl_pct*100:.1f}%")

                amount = self.execute_trade("BUY", target_symbol, target_price)
                
                pos_data = {
                    'symbol': target_symbol,
                    'entry_price': target_price,
                    'current_price': target_price,
                    'current_profit': 0.0,
                    'entry_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'amount': amount,
                    'take_profit': target_price * (1 + tp_pct),
                    'stop_loss': target_price * (1 - sl_pct)
                }
                self.save_position(pos_data)
            else:
                last_log = "🟡 در حال حاضر هیچ‌کدام از بازارها شرایط آستانه خرید را ندارند. صبر می‌کنیم (HOLD)."
                print(last_log)

        # ذخیره تلمتری برای داشبورد
        self.save_telemetry(market_ranks, last_log)
        print(f"==========================================================================================")

def run_24_7_autonomous_loop():
    bot = UltimateFusionTrader()
    while True:
        try:
            bot.run_one_cycle()
            wait_seconds = config.SCAN_INTERVAL * 60
            print(f"\n⏳ [رادار فعال]: تحلیل انجام شد. اسکن بعدی دقیقاً {config.SCAN_INTERVAL} دقیقه دیگر انجام می‌شود...")
            
            for remaining in range(wait_seconds, 0, -1):
                sys.stdout.write(f"\r🔍 زمان باقی‌مانده تا اسکن مجدد بازارها: {timedelta(seconds=remaining)} ")
                sys.stdout.flush()
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n\n🛑 اجرای خودکار توسط کاربر متوقف شد.")
            break
        except Exception as e:
            print(f"\n[خطا در حلقه] {e}. تلاش مجدد...")
            time.sleep(30)

if __name__ == "__main__":
    # اجرای سیستم ترید تمام‌خودکار ۲۴ ساعته (حلقه ابدی با ثانیه‌شمار زنده)
    run_24_7_autonomous_loop()
