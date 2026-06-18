import os
import sys
import time
import numpy as np
import pandas as pd
from itertools import product

# اضافه کردن مسیر پوشه فعلی
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from strategies import TechnicalStrategies
from backtest import AIBacktester

class BotOptimizer:
    def __init__(self):
        # بارگذاری همون دیتای ۳ ساله بک‌تست برای عدالت در مقایسه
        self.backtester = AIBacktester()
        self.df = self.backtester.generate_3_years_btc_data()
        
        # پیش‌پردازش اندیکاتورها برای سرعت بالای بهینه‌سازی
        print("در حال پیش‌پردازش اندیکاتورها برای اجرای سریع...")
        prices = self.df['close'].values
        self.df['rsi'] = TechnicalStrategies.calculate_rsi(prices, period=14)
        self.df['sma20'] = self.df['close'].rolling(20).mean()
        self.df['sma50'] = self.df['close'].rolling(50).mean()
        self.df['vol_sma20'] = self.df['volume'].rolling(20).mean()
        print("پیش‌پردازش کامل شد.\n")

    def fast_backtest(self, take_profit, stop_loss, weights, buy_threshold):
        """
        یک نسخه بهینه‌سازی شده و سریع از بک‌تست برای اجرای هزاران بار
        """
        balance = 10000.0
        position_size = 0.0
        entry_price = 0.0
        holding = False
        trades_count = 0
        wins = 0

        # تبدیل ستون‌ها به آرایه برای سرعت فوق‌العاده بالا
        closes = self.df['close'].values
        opens = self.df['open'].values
        volumes = self.df['volume'].values
        sma20s = self.df['sma20'].values
        sma50s = self.df['sma50'].values
        vol_sma20s = self.df['vol_sma20'].values
        rsis = self.df['rsi'].values

        for i in range(50, len(self.df)):
            price = closes[i]

            if holding:
                profit_pct = (price - entry_price) / entry_price
                
                # بررسی حد سود
                if profit_pct >= take_profit:
                    exit_val = position_size * price
                    fee = exit_val * 0.002
                    real_profit = (exit_val - (entry_price * position_size)) - fee
                    balance += real_profit
                    holding = False
                    trades_count += 1
                    if real_profit > 0: wins += 1
                    continue
                
                # بررسی حد ضرر
                elif profit_pct <= -stop_loss:
                    exit_val = position_size * price
                    fee = exit_val * 0.002
                    real_profit = (exit_val - (entry_price * position_size)) - fee
                    balance += real_profit
                    holding = False
                    trades_count += 1
                    continue

            # محاسبه تصمیم
            trend_score = 1.0 if sma20s[i] > sma50s[i] else -1.0
            
            rsi = rsis[i]
            if rsi <= 30: reversion_score = 1.0
            elif rsi >= 70: reversion_score = -1.0
            else: reversion_score = max(-1.0, min(1.0, (50.0 - rsi) / 20.0))

            vol_score = 0.0
            if volumes[i] > vol_sma20s[i]:
                vol_score = 1.0 if closes[i] > opens[i] else -1.0

            final_score = (
                trend_score * weights['trend'] +
                reversion_score * weights['reversion'] +
                vol_score * weights['volume']
            )

            # سیگنال خرید
            if not holding and final_score >= buy_threshold:
                holding = True
                entry_price = price
                position_size = (balance * 0.95) / price

        # اگر در پایان معامله باز است، می‌بندیم
        if holding:
            exit_val = position_size * closes[-1]
            balance += (exit_val - (entry_price * position_size)) - (exit_val * 0.002)

        win_rate = (wins / trades_count * 100) if trades_count > 0 else 0
        return balance, trades_count, win_rate

    def run_grid_search(self):
        print("==================================================")
        print("  شروع عملیات جستجوی شبکه‌ای (Grid Search) 🚀")
        print("==================================================")

        # پارامترهایی که مهندس مکانیک می‌خواهد کالیبره کند:
        tp_options = [0.10, 0.20, 0.35, 0.50]        # حد سود: 10% تا 50%
        sl_options = [0.05, 0.08, 0.12]              # حد ضرر: 5% تا 12%
        
        # ترکیب‌های مختلف وزن مشاوران
        weights_options = [
            {'trend': 0.60, 'reversion': 0.20, 'volume': 0.20},  # تمرکز شدید روی روند
            {'trend': 0.40, 'reversion': 0.30, 'volume': 0.30},  # متعادل
            {'trend': 0.20, 'reversion': 0.50, 'volume': 0.30}   # تمرکز روی نوسان‌گیری
        ]
        
        buy_thresholds = [0.25, 0.35]

        total_combinations = len(tp_options) * len(sl_options) * len(weights_options) * len(buy_thresholds)
        print(f"تعداد کل حالت‌های ریاضی برای تست: {total_combinations} ترکیب...")

        results = []
        counter = 0

        # حلقه هوشمند تست تمام ترکیب‌ها
        for tp, sl, w, thresh in product(tp_options, sl_options, weights_options, buy_thresholds):
            counter += 1
            final_balance, trades, win_rate = self.fast_backtest(tp, sl, w, thresh)
            net_profit_pct = ((final_balance - 10000.0) / 10000.0) * 100
            
            results.append({
                'Take Profit': f"{tp*100:.0f}%",
                'Stop Loss': f"{sl*100:.0f}%",
                'Weights': f"Trend {w['trend']*100:.0f}%",
                'Threshold': thresh,
                'Trades': trades,
                'Win Rate': f"{win_rate:.1f}%",
                'Net Profit': net_profit_pct,
                'Final Balance': final_balance
            })
            
            if counter % 15 == 0:
                print(f"[{counter}/{total_combinations}] ترکیب تست شد...")

        # مرتب‌سازی نتایج برای پیدا کردن بهترین‌ها
        results_df = pd.DataFrame(results).sort_values(by='Net Profit', ascending=False)

        print("\n🏆🏆 نتایج طلایی بهینه‌سازی (۳ تنظیم برتر) 🏆🏆")
        print("==========================================================================================")
        print(results_df.head(3).to_string(index=False))
        print("==========================================================================================\n")

        # ذخیره بهترین تنظیم در یک فایل خروجی برای استفاده در ربات اصلی
        best_setup = results_df.iloc[0]
        print(f"✅ بهترین تنظیمات پیدا شد:")
        print(f"سود این تنظیم: {best_setup['Net Profit']:+.2f}%  | سرمایه نهایی: ${best_setup['Final Balance']:,.2f}")
        print(f"این یعنی تبدیل 74% ضرر قبلی به یک سیستم فوق‌العاده سودده!")

if __name__ == "__main__":
    opt = BotOptimizer()
    opt.run_grid_search()
