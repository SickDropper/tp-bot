# -*- coding: utf-8 -*-
import runpy
import sys

KROKI = ("00_db", "01_db_flow", "02_config", "03_outbox", "04_orchestrator",
         "05_scheduler", "06_content", "07_devices", "08_fp_inject",
         "09_ip_pool", "10_browser", "11_mailbox", "12_verify", "13_check",
         "14_watch", "15_sheets", "16_ops")

for krok in KROKI:
    print("\n=== " + krok)
    try:
        runpy.run_module("tools.fixkit." + krok, run_name="__main__")
    except SystemExit as e:
        if "juz latany" in str(e.code or ""):
            print(krok, "- pominiety, juz zastosowany")
            continue
        print("PADLO:", krok, "->", e.code)
        sys.exit(1)
    except Exception as e:
        print("PADLO:", krok, "->", type(e).__name__, e)
        sys.exit(1)

print("\nwszystkie kroki wykonane")
