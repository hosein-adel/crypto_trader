class Strategies:
    """
    در این کلاس استراتژی‌های مختلف (ساده و پیچیده) تعریف می‌شوند.
    هر استراتژی وضعیت بازار را تحلیل می‌کند و یک سیگنال می‌دهد:
    +1 (خرید)
    -1 (فروش)
     0 (صبر/نگهداری)
    """

    @staticmethod
    def trend_following_strategy(data):
        # استراتژی ساده: تعقیب روند (مثلا تقاطع میانگین متحرک)
        # در اینجا به صورت فرضی یک سیگنال تولید می‌کنیم
        print("[سیگنال] استراتژی روند: بازار صعودی است -> پیشنهاد خرید (+1)")
        return 1

    @staticmethod
    def mean_reversion_strategy(data):
        # استراتژی بازگشت به میانگین (مثلا اندیکاتور RSI وقتی بازار اشباع خرید/فروش است)
        print("[سیگنال] استراتژی نوسان‌گیر (RSI): قیمت خیلی بالا رفته -> پیشنهاد فروش (-1)")
        return -1

    @staticmethod
    def volume_breakout_strategy(data):
        # استراتژی پیشرفته: بررسی حجم معاملات و شکست مقاومت
        print("[سیگنال] استراتژی حجم معاملات: حجم ورود پول بالاست -> پیشنهاد خرید (+1)")
        return 1


class TradingBrain:
    """
    هسته مرکزی تصمیم‌گیری (مغز ربات)
    این بخش سیگنال‌های تمام استراتژی‌ها را می‌گیرد، به آن‌ها وزن می‌دهد و تصمیم نهایی را می‌گیرد.
    """
    def __init__(self):
        # وزن یا اعتبار هر استراتژی (از نظر ریاضی می‌توانیم این‌ها را بهینه‌سازی کنیم)
        self.weights = {
            'trend': 0.4,
            'reversion': 0.3,
            'volume': 0.3
        }
        # حد آستانه برای تایید نهایی
        self.buy_threshold = 0.3
        self.sell_threshold = -0.3

    def decide(self, market_data):
        print("\n--- در حال پردازش همزمان استراتژی‌ها ---")
        
        # دریافت نظر هر استراتژی
        s1 = Strategies.trend_following_strategy(market_data)
        s2 = Strategies.mean_reversion_strategy(market_data)
        s3 = Strategies.volume_breakout_strategy(market_data)

        # محاسبه نمره نهایی (ترکیب خطی یا Voting System)
        final_score = (s1 * self.weights['trend']) + \
                      (s2 * self.weights['reversion']) + \
                      (s3 * self.weights['volume'])

        print(f"\nنمره نهایی محاسبه شده توسط مغز ربات: {final_score:.2f} (بازه بین 1+ تا 1-)")

        # تصمیم‌گیری نهایی
        if final_score >= self.buy_threshold:
            return "BUY (خرید تایید شد 🟢)"
        elif final_score <= self.sell_threshold:
            return "SELL (فروش تایید شد 🔴)"
        else:
            return "HOLD (سیگنال‌ها متناقض هستند، صبر می‌کنیم 🟡)"

# اجرای آزمایشی ربات
if __name__ == "__main__":
    bot_brain = TradingBrain()
    # ارسال دیتای فرضی به ربات
    decision = bot_brain.decide(market_data={})
    print(f"\n*** تصمیم نهایی ربات برای ارسال به صرافی: {decision} ***\n")
