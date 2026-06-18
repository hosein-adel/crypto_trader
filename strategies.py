import numpy as np
import pandas as pd

class TechnicalStrategies:
    """
    موتور محاسبات ریاضی و اندیکاتورها (طراحی شده برای پایداری و دقت بالا)
    توسعه‌دهنده: مهندس کامپیوتر | بهینه‌سازی پارامترها: مهندس مکانیک
    """

    @staticmethod
    def calculate_rsi(prices, period=14):
        """
        محاسبه اندیکاتور RSI (قدرت نسبی بازار)
        """
        deltas = np.diff(prices)
        seed = deltas[:period+1]
        up = seed[seed >= 0].sum() / period
        down = -seed[seed < 0].sum() / period
        rs = up / down if down != 0 else 0
        rsi = np.zeros_like(prices)
        rsi[:period] = 100. - 100. / (1. + rs)

        for i in range(period, len(prices)):
            delta = deltas[i - 1]
            if delta > 0:
                upval = delta
                downval = 0.
            else:
                upval = 0.
                downval = -delta

            up = (up * (period - 1) + upval) / period
            down = (down * (period - 1) + downval) / period
            rs = up / down if down != 0 else 0
            rsi[i] = 100. - 100. / (1. + rs)
        return rsi

    @classmethod
    def evaluate_trend(cls, df):
        """
        ۱. استراتژی روند: تقاطع میانگین متحرک (SMA 20 vs SMA 50)
        تایم فریم ۴ ساعته
        """
        if len(df) < 50:
            return 0
        
        sma20 = df['close'].rolling(20).mean().iloc[-1]
        sma50 = df['close'].rolling(50).mean().iloc[-1]
        
        # اگر میانگین ۲۰ بالای ۵0 باشه یعنی روند صعودیه
        if sma20 > sma50:
            return 1.0  # سیگنال خرید
        elif sma20 < sma50:
            return -1.0 # سیگنال فروش
        return 0.0

    @classmethod
    def evaluate_reversion(cls, df):
        """
        ۲. استراتژی بازگشت به میانگین (RSI)
        اگر بازار اشباع فروش (زیر 30) باشد -> فرصت خرید
        اگر بازار اشباع خرید (بالای 70) باشد -> فرصت فروش
        """
        if len(df) < 15:
            return 0
        
        prices = df['close'].values
        rsi_values = cls.calculate_rsi(prices, period=14)
        current_rsi = rsi_values[-1]

        if current_rsi <= 30:
            return 1.0   # بازار بیش از حد ریخته، احتمال جهش هست -> خرید
        elif current_rsi >= 70:
            return -1.0  # بازار بیش از حد رشد کرده -> فروش
        else:
            # در منطقه خنثی، نمره ملایمی بر اساس فاصله از خط میانی (50) می‌دهیم
            # مثلا RSI 60 نمره -0.5 می‌دهد و RSI 40 نمره +0.5
            normalized = (50.0 - current_rsi) / 20.0
            # محدود کردن بین 1 و -1
            return max(-1.0, min(1.0, normalized))

    @classmethod
    def evaluate_volume(cls, df):
        """
        ۳. استراتژی حجم معاملات
        اگر حجم معامله کندل آخر از میانگین ۲۰ کندل قبلی بیشتر باشد و کندل صعودی باشد -> تایید ورود پول
        """
        if len(df) < 20:
            return 0
        
        last_volume = df['volume'].iloc[-1]
        vol_sma20 = df['volume'].rolling(20).mean().iloc[-1]
        
        last_open = df['open'].iloc[-1]
        last_close = df['close'].iloc[-1]

        if last_volume > vol_sma20:
            if last_close > last_open:
                return 1.0  # ورود پول قوی (خرید)
            elif last_close < last_open:
                return -1.0 # خروج پول قوی (فروش)
        return 0.0
