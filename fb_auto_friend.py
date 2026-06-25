#!/usr/bin/env python3
"""
Facebook Auto-Friend Bot (Chrome + WSL-native profile)
- Fresh profile disimpan di WSL, tidak bentrok dengan Chrome Windows.
- RUN 1 (setup): login manual + save profile.
- RUN 2+: pakai profile yang sudah login, bisa headless.

Cara pakai:
  cd /home/gumilang/fb-auto-friend
  source .venv/bin/activate

  # Pertama kali: setup (non-headless, login manual)
  HEADLESS=false python fb_auto_friend.py setup

  # Sekali jalan (default) — limit 50
  HEADLESS=true python fb_auto_friend.py

  # Sekali jalan, cari 100 tombol
  HEADLESS=true python fb_auto_friend.py 100

  # Loop terus (infinite cycles)
  HEADLESS=true python fb_auto_friend.py --loop

  # Loop dengan limit tiap cycle
  HEADLESS=true python fb_auto_friend.py --loop 30

  # URL kustom
  HEADLESS=true python fb_auto_friend.py --url "https://www.facebook.com/friends/suggestions/"
"""

import os
import random
import sys
import time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager

BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "chrome-profile"
DEFAULT_URL = "https://www.facebook.com/find-friends/"
DEFAULT_LIMIT = 50


def env_bool(name, default=False):
    v = os.environ.get(name, "").lower()
    if v in ("1", "true", "yes", "y"):
        return True
    if v in ("0", "false", "no", "n"):
        return False
    return default


def build_driver(headless=True):
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    opts = ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--disable-popup-blocking")
    opts.add_argument("--disable-infobars")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1366,768")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
    opts.add_argument("--profile-directory=Default")
    opts.binary_location = "/usr/bin/google-chrome"
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })
    driver.set_window_size(1366, 768)
    return driver


def check_login(driver):
    driver.get("https://www.facebook.com/")
    time.sleep(random.uniform(2, 3))
    src = (driver.page_source or "").lower()
    logged_out_indicators = [
        "log in", "masuk", "sign up", "daftar",
        "lupa kata sandi", "forgot password",
        "buat akun", "create account",
    ]
    if any(ind in src for ind in logged_out_indicators):
        return False
    url = (driver.current_url or "").lower()
    if "checkpoint" in url or "twofactor" in url:
        return None  # needs verification
    return True


def setup_mode():
    print("=== SETUP MODE (Login Manual Sekali) ===")
    print(f"[*] Profile: {PROFILE_DIR}")
    print("[*] Browser akan terbuka. Silakan login Facebook manual.")
    print("    Setelah login berhasil, tekan ENTER di terminal ini.\n")
    driver = build_driver(headless=False)
    try:
        driver.get("https://www.facebook.com/login")
        input("[WAIT] Setelah login berhasil, tekan ENTER untuk lanjut... ")
        status = check_login(driver)
        if status is True:
            print("[+] Setup OK. Login berhasil tersimpan.")
            print("    Berikutnya bisa pakai: HEADLESS=true python fb_auto_friend.py")
        else:
            print("[!] Belum terdeteksi login. Coba ulang setup.")
    finally:
        driver.quit()


ADD_FRIEND_XPATH = (
    "//div[@role='button' and ("
    ".//span[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'tambah jadi teman')]"
    " or .//span[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'add friend')])]"
    " | //button[(.//span[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'tambah jadi teman')]"
    " or .//span[contains(translate(.,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'add friend')])]"
    " | //div[contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'tambah jadi teman')]"
    " | //div[contains(translate(@aria-label,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'add friend')]"
    " | //span[text()='Tambah Teman']/.."
    " | //span[text()='Add Friend']/.."
)


def find_buttons(driver):
    return driver.find_elements(By.XPATH, ADD_FRIEND_XPATH)


def auto_add_friends(driver, url, limit=30, min_delay=5, max_delay=14):
    added = 0
    skipped = 0
    print(f"[*] Membuka: {url}")
    driver.get(url)
    time.sleep(random.uniform(4, 7))

    while added + skipped < limit:
        buttons = find_buttons(driver)

        if buttons:
            btn = None
            for b in buttons:
                try:
                    label = (b.text or b.get_attribute("aria-label") or "").lower()
                    if "tambah jadi teman" in label or "add friend" in label or "tambah teman" in label:
                        btn = b
                        break
                except Exception:
                    continue
            if not btn:
                skipped += 1
                time.sleep(random.uniform(2, 4))
                driver.execute_script("window.scrollBy(0, 300);")
                time.sleep(random.uniform(1, 2))
                continue

            try:
                driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                time.sleep(random.uniform(0.5, 1.2))
                # tutup popup/dialog kalo ada
                try:
                    dialog = driver.find_element(By.XPATH, "//div[@role='dialog']")
                    close = dialog.find_element(By.XPATH, ".//div[@aria-label='Close' or @aria-label='Tutup']")
                    close.click()
                    time.sleep(random.uniform(0.5, 1))
                except Exception:
                    pass
                btn.click()
                added += 1
                print(f"[+] Added ({added}/{limit})")
                time.sleep(random.uniform(min_delay, max_delay))
            except Exception as e:
                skipped += 1
                print(f"[-] Skip (klik gagal: {e})")
                time.sleep(random.uniform(2, 4))
                driver.execute_script("window.scrollBy(0, 300);")
                time.sleep(random.uniform(1, 2))
            continue

        # gak ada tombol — scroll cari lebih banyak
        print("[*] Scroll cari lebih banyak...")
        for _ in range(8):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(random.uniform(3, 5))
            buttons = find_buttons(driver)
            if buttons:
                print(f"[*] Ditemukan {len(buttons)} tombol setelah scroll.")
                break
        if not buttons:
            # udah scroll 8x masih gak ada — mungkin udah abis
            if added > 0:
                print("[*] Tombol habis, selesai.")
                break
            else:
                print("[!] Gak ada tombol Add Friend sama sekali. Cek URL / login.")
                return added, skipped

    print(f"[*] Selesai. Added: {added}, Skipped: {skipped}")
    return added, skipped


def run_once(url, limit, headless):
    print("=== Facebook Auto-Friend Bot ===")
    driver = build_driver(headless=headless)
    try:
        status = check_login(driver)
        if status is False:
            print("[!] Profile belum login. Jalankan: python fb_auto_friend.py setup")
            return
        if status is None:
            print("[!] Ada verifikasi FB (checkpoint/2FA). Selesaikan dulu via setup mode.")
            return
        print("[+] Login OK")
        auto_add_friends(driver, url, limit=limit)
    finally:
        try:
            driver.quit()
        except Exception:
            pass


def run_loop(url, limit, headless):
    print("=== Facebook Auto-Friend Bot (LOOP MODE) ===")
    cycle = 0
    while True:
        cycle += 1
        print(f"\n--- Cycle {cycle} ---")
        driver = build_driver(headless=headless)
        try:
            status = check_login(driver)
            if status is False:
                print("[!] Profile belum login. Jalankan setup dulu.")
                break
            if status is None:
                print("[!] Ada verifikasi FB — skip cycle.")
                try:
                    driver.quit()
                except Exception:
                    pass
                continue
            print("[+] Login OK, lanjut add friend.")
            added, skipped = auto_add_friends(driver, url, limit=limit)
            print(f"[*] Cycle {cycle} selesai. Added: {added}, Skipped: {skipped}")
        except Exception as e:
            print(f"[!] Error cycle {cycle}: {e}")
        finally:
            try:
                driver.quit()
            except Exception:
                pass
        print("[*] Tidur 10 detik sebelum next cycle...")
        try:
            time.sleep(10)
        except KeyboardInterrupt:
            print("\n[!] Dihentikan manual.")
            break


def main():
    args = [a for a in sys.argv[1:] if a not in ("run",)]
    headless = env_bool("HEADLESS", default=True)
    url = DEFAULT_URL
    limit = DEFAULT_LIMIT
    loop = False

    # Parse flags
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--loop":
            loop = True
        elif a == "--url":
            i += 1
            if i < len(args):
                url = args[i]
        elif a == "--help" or a == "-h":
            print("Cara pakai:")
            print("  python fb_auto_friend.py setup         — login manual sekali")
            print("  python fb_auto_friend.py               — sekali jalan (default limit 50)")
            print("  python fb_auto_friend.py 100           — sekali jalan, limit 100")
            print("  python fb_auto_friend.py --loop        — loop terus")
            print("  python fb_auto_friend.py --loop 30     — loop, limit 30/cycle")
            print("  python fb_auto_friend.py --url URL     — URL kustom")
            print("  HEADLESS=false python fb_auto_friend.py  — non-headless mode")
            return
        elif a.lstrip("-").isdigit():
            limit = int(a)
        i += 1

    if len(args) >= 1 and args[0] == "setup":
        setup_mode()
        return

    if loop:
        run_loop(url, limit, headless)
    else:
        run_once(url, limit, headless)


if __name__ == "__main__":
    main()