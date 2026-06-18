import os
import sys
import time
import json
import threading
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request

# اضافه کردن مسیر پوشه فعلی
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import config
from bot import UltimateFusionTrader

# ==============================================================================
#            سرور فرماندهی و کنترل تعاملی ربات (Web Command & Control 🖥️ 🚀)
# ==============================================================================

app = Flask(__name__)

# ساختار مدیریت وضعیت ربات در حافظه
SYSTEM_STATE = {
    "engine_status": "🟢 فعال (در حال اسکن خودکار)",
    "last_scan_time": "--:--:--",
    "next_scan_seconds": config.SCAN_INTERVAL * 60,
    "live_trading": config.EXCHANGE_CONFIG['enable_real_trading'],
    "active_markets": [],
    "position": None,
    "last_log": "سرور فرماندهی با موفقیت راه‌اندازی شد.",
    "scan_force_requested": False,
    "emergency_sell_requested": False
}

# راه‌اندازی هسته تریدر
trader_engine = UltimateFusionTrader()

def autonomous_trading_thread():
    """حلقه ابدی ترید در پس‌زمینه سرور وب"""
    global SYSTEM_STATE
    
    while True:
        try:
            # بررسی درخواست‌های اضطراری از طرف داشبورد
            if SYSTEM_STATE["emergency_sell_requested"] and trader_engine.open_position:
                SYSTEM_STATE["last_log"] = f"🚨 [فرمان اضطراری]: فروش فوری دارایی {trader_engine.open_position['symbol']} توسط کاربر!"
                trader_engine.execute_trade("SELL", trader_engine.open_position['symbol'], trader_engine.open_position.get('current_price', 100))
                trader_engine.clear_position()
                SYSTEM_STATE["position"] = None
                SYSTEM_STATE["emergency_sell_requested"] = False
                continue

            if SYSTEM_STATE["scan_force_requested"]:
                SYSTEM_STATE["last_log"] = "⚡️ [فرمان کاربر]: اجرای اسکن و تحلیل فوری بازارها..."
                SYSTEM_STATE["scan_force_requested"] = False
            
            # ۱. اجرای اسکن بازارها
            SYSTEM_STATE["engine_status"] = "🔍 در حال دریافت و پردازش کندل‌ها..."
            market_ranks = trader_engine.scan_markets()
            SYSTEM_STATE["active_markets"] = market_ranks
            SYSTEM_STATE["last_scan_time"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            # ۲. بررسی پوزیشن باز
            if trader_engine.open_position:
                p = trader_engine.open_position
                holding_symbol = p['symbol']
                entry_price = p['entry_price']
                
                current_data = next((item for item in market_ranks if item['symbol'] == holding_symbol), None)
                current_price = current_data['price'] if current_data else entry_price
                
                tp_pct, sl_pct = trader_engine.get_risk_params(holding_symbol)
                profit_pct = (current_price - entry_price) / entry_price * 100
                
                p['current_price'] = current_price
                p['current_profit'] = round(profit_pct, 2)
                SYSTEM_STATE["position"] = p

                # شرایط خروج
                exit_reason = None
                if profit_pct >= tp_pct * 100: exit_reason = f"تاچ شدن حد سود {tp_pct*100}% 🟢"
                elif profit_pct <= -sl_pct * 100: exit_reason = f"فعال شدن حد ضرر {sl_pct*100}% 🔴"
                elif current_data and current_data['score'] <= config.SELL_THRESHOLD:
                    exit_reason = "سیگنال خروج توسط مشاوران ربات 🔴"

                if exit_reason:
                    SYSTEM_STATE["last_log"] = f"🚨 دستور خروج و فروش {holding_symbol} به دلیل: {exit_reason}"
                    trader_engine.execute_trade("SELL", holding_symbol, current_price)
                    trader_engine.clear_position()
                    SYSTEM_STATE["position"] = None
                else:
                    SYSTEM_STATE["last_log"] = f"🟡 پوزیشن {holding_symbol} باز است (سود/ضرر: {profit_pct:+.2f}%). شرایط خروج تاچ نشده (HOLD)."

            # ۳. استراتژی ورود جدید
            else:
                SYSTEM_STATE["position"] = None
                best_market = market_ranks[0]

                if best_market['score'] >= config.BUY_THRESHOLD:
                    target_symbol = best_market['symbol']
                    target_price = best_market['price']
                    tp_pct, sl_pct = trader_engine.get_risk_params(target_symbol)
                    
                    SYSTEM_STATE["last_log"] = f"🟢 🎯 شکار طلایی: دارایی {target_symbol} با نمره {best_market['score']:+.2f} خریداری شد!"
                    amount = trader_engine.execute_trade("BUY", target_symbol, target_price)
                    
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
                    trader_engine.save_position(pos_data)
                    SYSTEM_STATE["position"] = pos_data
                else:
                    SYSTEM_STATE["last_log"] = "🟡 در حال حاضر هیچ‌کدام از بازارها شرایط آستانه خرید را ندارند. صبر می‌کنیم (HOLD)."

            # ثانیه‌شمار معکوس
            wait_seconds = config.SCAN_INTERVAL * 60
            SYSTEM_STATE["engine_status"] = "🟢 خواب فعال (در انتظار اسکن بعدی)"
            
            for remaining in range(wait_seconds, 0, -1):
                # در صورتی که کاربر درخواست اسکن فوری داد، حلقه خواب را می‌شکنیم
                if SYSTEM_STATE["scan_force_requested"] or SYSTEM_STATE["emergency_sell_requested"]:
                    break
                SYSTEM_STATE["next_scan_seconds"] = remaining
                time.sleep(1)

        except Exception as e:
            SYSTEM_STATE["last_log"] = f"⚠️ خطای موتور: {e}. تلاش مجدد در 30 ثانیه..."
            time.sleep(30)

# ==============================================================================
#            تعریف Endpointهای API برای پنل گرافیکی
# ==============================================================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/telemetry')
def get_telemetry():
    """ارسال وضعیت لحظه‌ای به مرورگر"""
    return jsonify(SYSTEM_STATE)

@app.route('/api/config', methods=['GET'])
def get_config_api():
    """دریافت تنظیمات فعلی از فایل"""
    conf = {
        "buy_threshold": config.BUY_THRESHOLD,
        "sell_threshold": config.SELL_THRESHOLD,
        "scan_interval": config.SCAN_INTERVAL,
        "crypto_tp": config.CRYPTO_RISK['take_profit'] * 100,
        "crypto_sl": config.CRYPTO_RISK['stop_loss'] * 100,
        "metals_tp": config.METALS_RISK['take_profit'] * 100,
        "metals_sl": config.METALS_RISK['stop_loss'] * 100,
        "weight_trend": config.STRATEGY_WEIGHTS['trend'] * 100,
        "weight_rsi": config.STRATEGY_WEIGHTS['reversion'] * 100,
        "weight_vol": config.STRATEGY_WEIGHTS['volume'] * 100,
    }
    return jsonify(conf)

@app.route('/api/config', methods=['POST'])
def update_config_api():
    """بروزرسانی مستقیم فایل config.py توسط کاربر از مرورگر"""
    try:
        new_c = request.json
        
        # بازنویسی فایل config.py با مقادیر جدید مهندسی شده
        config_content = f"""# ==============================================================================
# ⚙️ تنظیمات کالیبره شده توسط کاربر از پنل فرماندهی (Interactive UI)
# ==============================================================================

MARKET = "Multi-Asset (Crypto + Gold & Silver)"
WATCHLIST = ["PAXGUSDT", "XAGUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "LTCUSDT"]
TIMEFRAME = "4h"
SCAN_INTERVAL = {int(new_c.get('scan_interval', 15))}

STRATEGY_WEIGHTS = {{
    'trend': {float(new_c.get('weight_trend', 25)) / 100.0},
    'reversion': {float(new_c.get('weight_rsi', 45)) / 100.0},
    'volume': {float(new_c.get('weight_vol', 30)) / 100.0}
}}

BUY_THRESHOLD = {float(new_c.get('buy_threshold', 0.25))}
SELL_THRESHOLD = {float(new_c.get('sell_threshold', -0.25))}

CRYPTO_RISK = {{
    'take_profit': {float(new_c.get('crypto_tp', 10)) / 100.0},
    'stop_loss': {float(new_c.get('crypto_sl', 5)) / 100.0}
}}

METALS_RISK = {{
    'take_profit': {float(new_c.get('metals_tp', 2.5)) / 100.0},
    'stop_loss': {float(new_c.get('metals_sl', 1)) / 100.0}
}}

EXCHANGE_CONFIG = {{
    'exchange_name': 'nobitex',
    'api_token': '{config.EXCHANGE_CONFIG.get('api_token', 'YOUR_NOBITEX_API_TOKEN_HERE')}',
    'dest_currency': 'usdt',
    'enable_real_trading': {config.EXCHANGE_CONFIG.get('enable_real_trading', False)}
}}
"""
        config_file_path = os.path.join(os.path.dirname(__file__), 'config.py')
        with open(config_file_path, 'w', encoding='utf-8') as f:
            f.write(config_content)
        
        # اعمال تغییرات در حافظه
        config.SCAN_INTERVAL = int(new_c.get('scan_interval', 15))
        config.BUY_THRESHOLD = float(new_c.get('buy_threshold', 0.25))
        config.SELL_THRESHOLD = float(new_c.get('sell_threshold', -0.25))
        
        return jsonify({"status": "ok", "message": "تنظیمات با موفقیت در هسته ربات اعمال و ذخیره شد!"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/api/force_scan', methods=['POST'])
def force_scan_api():
    global SYSTEM_STATE
    SYSTEM_STATE["scan_force_requested"] = True
    return jsonify({"status": "ok", "message": "فرمان اسکن فوری ارسال شد!"})

@app.route('/api/emergency_sell', methods=['POST'])
def emergency_sell_api():
    global SYSTEM_STATE
    if trader_engine.open_position:
        SYSTEM_STATE["emergency_sell_requested"] = True
        return jsonify({"status": "ok", "message": "فرمان فروش اضطراری به هسته معاملاتی فرستاده شد!"})
    return jsonify({"status": "error", "message": "هیچ معامله بازی برای فروش وجود ندارد!"})

@app.route('/api/toggle_live', methods=['POST'])
def toggle_live_api():
    global SYSTEM_STATE
    new_status = not config.EXCHANGE_CONFIG['enable_real_trading']
    config.EXCHANGE_CONFIG['enable_real_trading'] = new_status
    trader_engine.live_trading = new_status
    trader_engine.client.enable_live = new_status
    SYSTEM_STATE["live_trading"] = new_status
    
    mode_name = "واقعی با پول واقعی ⚠️" if new_status else "مجازی (Paper Trade) 🟢"
    return jsonify({"status": "ok", "message": f"موتور معاملاتی به حالت {mode_name} تغییر کرد."})

if __name__ == "__main__":
    # راه‌اندازی نخ پس‌زمینه ربات
    t = threading.Thread(target=autonomous_trading_thread, daemon=True)
    t.start()
    
    print("\n🖥️ [وب‌سرور فعال]: پنل فرماندهی ربات روی آدرس http://localhost:5000 در دسترس است.")
    # اجرای وب‌سرور Flask
    app.run(host='0.0.0.0', port=5000, debug=False)
