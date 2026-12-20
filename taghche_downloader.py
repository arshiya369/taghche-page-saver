from playwright.sync_api import sync_playwright
import os
import re
import time

PROFILE = "chrome_profile"
OUT_DIR = "pages"
TIMEOUT = 25
os.makedirs(OUT_DIR, exist_ok=True)

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def get_page_no(page):
    try:
        frames = page.frames
    except Exception:
        return None, None
    for frame in frames:
        try:
            text = frame.inner_text("body").translate(DIGITS)
        except Exception:
            continue
        m = re.search(r"(\d+)\s*از\s*(\d+)", text)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None, None


def find_reader_page(context):
    alive = []
    for pg in context.pages:
        try:
            if not pg.is_closed():
                alive.append(pg)
        except Exception:
            pass

    for pg in alive:
        try:
            if "reader.taaghche.com" in pg.url:
                return pg
        except Exception:
            pass

    for pg in alive:
        no, _ = get_page_no(pg)
        if no is not None:
            return pg
    return None


def ask_direction():
    while True:
        ans = input("جهت رفتن به صفحه بعد؟ (l = فلش چپ / r = فلش راست): ").strip().lower()
        if ans in ("l", "left"):
            return "left"
        if ans in ("r", "right"):
            return "right"
        print("ورودی نامعتبر است. فقط l یا r وارد کن.")


def turn(page, old_no, direction):
    key = "ArrowLeft" if direction == "left" else "ArrowRight"
    page.keyboard.press(key)

    if old_no is None:
        page.wait_for_timeout(2000)
        return None

    waited = 0.0
    while waited < TIMEOUT:
        page.wait_for_timeout(500)
        waited += 0.5
        new_no, _ = get_page_no(page)
        if new_no is not None and new_no != old_no:
            page.wait_for_timeout(1000)
            return new_no
    return old_no


with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=PROFILE,
        channel="chrome",
        headless=False,
        ignore_default_args=["--enable-automation"],
        args=["--disable-blink-features=AutomationControlled"],
    )
    try:
        first = context.pages[0] if context.pages else context.new_page()
        first.goto("https://taaghche.com", timeout=60000)

        print("یک تب جدید باز کن، کتاب را از هیستوری بیاور،")
        print("و روی صفحه‌ای که می‌خواهی از آن شروع شود بمان.")
        input("آماده شدی Enter بزن...")

        page = None
        for _ in range(20):
            page = find_reader_page(context)
            if page:
                break
            print("تب کتاب‌خوان پیدا نشد، دوباره تلاش می‌کنم...")
            time.sleep(1)
        if page is None:
            raise RuntimeError("تب کتاب‌خوان پیدا نشد. مطمئن شو کتاب در یک تب باز است.")

        print("آدرس تب:", page.url)
        count = int(input("چند صفحه ذخیره شود؟ "))
        direction = ask_direction()

        page = find_reader_page(context) or page
        page.bring_to_front()

        no, total = get_page_no(page)
        print(f"صفحه شروع: {no} از {total}")
        print("جهت صفحه بعد:", "فلش چپ" if direction == "left" else "فلش راست")

        for i in range(1, count + 1):
            page.wait_for_timeout(800)
            before, _ = get_page_no(page)
            page.screenshot(path=f"{OUT_DIR}/page_{i:03d}.png")
            print(f"ذخیره شد {i}/{count}  (صفحه کتاب: {before})")

            if i < count:
                after = turn(page, before, direction)
                if before is not None and after == before:
                    print(f"{TIMEOUT} ثانیه صبر کردم و عوض نشد، یک بار دیگه تلاش می‌کنم...")
                    after = turn(page, before, direction)
                    if after == before:
                        print("صفحه عوض نشد (احتمالاً آخر کتاب)، توقف.")
                        break
    except Exception as e:
        print("خطا:", e)
    finally:
        input("برای بستن مرورگر Enter بزن...")
        context.close()