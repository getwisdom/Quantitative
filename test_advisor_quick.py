#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""快速测试推荐引擎"""

import logging
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

logging.basicConfig(level=logging.WARNING, format='%(name)s - %(message)s')

from src.signal.realtime_advisor import get_advisor
import time

advisor = get_advisor()
watchlist = advisor.get_watchlist()

print(f"\n[INFO] watchlist count: {len(watchlist)}")
print("stocks:", watchlist)

if watchlist:
    success_count = 0
    for code in watchlist[:3]:  # 只测试前3只
        print(f"\nAnalyzing {code}...")
        try:
            rec = advisor.analyze_stock(code)
            if rec:
                print(f"  [OK] {rec.code} {rec.name}: {rec.recommendation.value} (conf: {rec.confidence:.0f}%)")
                success_count += 1
            else:
                print(f"  [FAIL] {code}")
        except Exception as e:
            print(f"  [ERROR] {code}: {e}")
        time.sleep(1)
    
    print(f"\nSuccess: {success_count}/{min(3, len(watchlist))}")
else:
    print("\nWatchlist is empty!")
