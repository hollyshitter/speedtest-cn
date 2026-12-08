# -*- coding: utf-8 -*-
"""Multi-source multi-connection download speed test with live UI.

Usage: python speed_test.py [threads]   (default 24)
"""
import concurrent.futures
import os
import sys
import threading
import time
import urllib.request

os.system("")  # enable ANSI escape sequences on Windows console
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

E = "\x1b["
RST, BOLD = E + "0m", E + "1m"
DIM, CYAN, GREEN, YELLOW, RED = E + "90m", E + "96m", E + "92m", E + "93m", E + "91m"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

SOURCES = [
    ("npmmirror", "https://cdn.npmmirror.com/binaries/electron/33.2.0/electron-v33.2.0-win32-x64.zip"),
    ("SJTU", "https://mirrors.sjtug.sjtu.edu.cn/ubuntu-releases/24.04/ubuntu-24.04.3-desktop-amd64.iso"),
]

TEST_SECONDS = 15
SIZE_CAP = 200 * 1048576
BAR_W = 22


def bar(frac, width, fill_c, char="="):
    frac = max(0.0, min(1.0, frac))
    n = int(round(frac * width))
    return fill_c + char * n + RST + DIM + "." * (width - n) + RST


def banner():
    print(CYAN + BOLD)
    print("  +------------------------------------+")
    print("  |        NETWORK SPEED TEST          |")
    print("  |            v2.0  2026              |")
    print("  +------------------------------------+" + RST)


def probe(url):
    """Return (ok, ttfb_ms)."""
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers=UA, method="HEAD")
        r = urllib.request.urlopen(req, timeout=10)
        return getattr(r, "status", 200) == 200, (time.time() - t0) * 1000
    except Exception:
        pass
    try:
        req = urllib.request.Request(url, headers=UA)
        r = urllib.request.urlopen(req, timeout=10)
        b = r.read(65536)
        return getattr(r, "status", 200) == 200 and len(b) > 0, (time.time() - t0) * 1000
    except Exception:
        return False, (time.time() - t0) * 1000


def test_source(idx, name, url, threads):
    counter = [0]
    lock = threading.Lock()

    def worker(_i):
        n = 0
        t0 = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15)
            while n < SIZE_CAP and time.time() - t0 < TEST_SECONDS:
                b = r.read(262144)
                if not b:
                    break
                n += len(b)
                with lock:
                    counter[0] += len(b)
        except Exception:
            pass

    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(threads) as ex:
        futs = [ex.submit(worker, i) for i in range(threads)]
        while True:
            done = sum(1 for f in futs if f.done())
            el = time.time() - t0
            mbps = counter[0] * 8.0 / max(el, 0.001) / 1e6
            frac = min(el / TEST_SECONDS, 1.0)
            color = GREEN if mbps >= 850 else (CYAN if mbps >= 500 else YELLOW)
            sys.stdout.write(
                "\r  " + DIM + "SRC%d" % idx + RST + " [" + bar(frac, BAR_W, color, "=") + "] "
                + BOLD + color + "%6.0f" % mbps + RST + " Mbps  "
                + DIM + "%6.1f MB  %2.0fs  %d/%d" % (counter[0] / 1048576.0, el, done, threads) + RST + "  "
            )
            sys.stdout.flush()
            if done >= len(futs):
                break
            time.sleep(0.12)
    wall = max(time.time() - t0, 0.001)
    mbps = counter[0] * 8.0 / wall / 1e6
    final_c = GREEN if mbps >= 850 else (CYAN if mbps >= 500 else YELLOW)
    sys.stdout.write("\r  " + DIM + "SRC%d" % idx + RST + " [" + bar(1.0, BAR_W, final_c, "=") + "] "
                     + BOLD + final_c + "%6.0f" % mbps + RST + " Mbps  "
                     + DIM + "%6.1f MB  %2.0fs" % (counter[0] / 1048576.0, wall) + RST + "\n")
    return mbps


def main():
    threads = 24
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        threads = int(sys.argv[1])
    banner()
    print("  " + DIM + "threads=%d   window=%ds   cap=%dMB/stream" % (threads, TEST_SECONDS, SIZE_CAP // 1048576) + RST)
    print()

    ok = []
    for i, (name, url) in enumerate(SOURCES, 1):
        sys.stdout.write("  " + DIM + "PROBE" + RST + " %-10s " % name + DIM + "connecting..." + RST)
        sys.stdout.flush()
        good, ms = probe(url)
        if good:
            print("\r  " + DIM + "PROBE" + RST + " %-10s " % name + GREEN + "OK " + RST + DIM + "%d ms" % ms + RST)
            ok.append((i, name, url))
        else:
            print("\r  " + DIM + "PROBE" + RST + " %-10s " % name + RED + "UNREACHABLE" + RST)
    print()
    if not ok:
        print("  " + RED + "所有测速源不可达，检查网络后重试" + RST)
        return

    best_name, best = "", 0.0
    for idx, name, url in ok:
        try:
            m = test_source(idx, name, url, threads)
        except Exception as e:
            print("  %s: FAIL %s" % (name, type(e).__name__))
            continue
        if m > best:
            best_name, best = name, m

    print()
    frac = min(best / 1000.0, 1.0)
    color = GREEN if best >= 850 else (CYAN if best >= 500 else YELLOW)
    print("  " + BOLD + "RESULT  " + RST + "[" + bar(frac, 30, color, "#") + "]")
    print("  " + BOLD + color + "%7.0f Mbps" % best + RST + DIM + "  (%.1f MB/s)  via %s / %d conns" % (best / 8.0, best_name, threads) + RST)
    print()
    if best >= 850:
        print("  " + GREEN + BOLD + "  [PASS] " + RST + GREEN + "千兆跑满" + RST)
    elif best >= 600:
        print("  " + CYAN + BOLD + "  [PASS] " + RST + CYAN + "千兆基本跑满(源端略有波动), 正常" + RST)
    elif best < 100:
        print("  " + YELLOW + BOLD + "  [WARN] " + RST + YELLOW + "测速源全部拉取失败或被限流, 稍后重跑" + RST)
    else:
        print("  " + YELLOW + BOLD + "  [WARN] " + RST + YELLOW + "明显低于千兆: 先重跑一次; 若仍低, 查网卡协商/Wi-Fi中转/路由器限速" + RST)


if __name__ == "__main__":
    main()
