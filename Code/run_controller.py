import time

from config.loader import settings
from Actuator.s1_read_traffic import last_windows
from Actuator.s2_decide import servers_needed
from Actuator.s4_scaler import get_group, scale_to
from Actuator.s5_logbook import log_decision
from Actuator.s3_gate import apply_ceiling, current_limit

RULES = settings["controller"]
FORECAST = settings["forecast"]
SAFE_RPS = settings["capacity"]["safe_rps_per_server"]
COST = settings["cost"]

lower_in_a_row = 0
last_seen = None

while True:
    try:
        started = time.time()
        windows = last_windows(FORECAST["history_windows"])
        read_s = round(time.time() - started, 1)
        wanted, predicted = servers_needed(windows, FORECAST["lookahead_windows"], SAFE_RPS)
        wanted, blocked = apply_ceiling(wanted, current_limit())
        group = get_group()
        current = group["DesiredCapacity"]
        aws_s = round(time.time() - started - read_s, 1)
        print(f"timing: read CloudWatch {read_s} s | decide + read ASG {aws_s} s")

        if current != last_seen:
            lower_in_a_row = 0

        if wanted < current:
            lower_in_a_row = lower_in_a_row + 1
        else:
            lower_in_a_row = 0

        if wanted < current and lower_in_a_row < RULES["scale_down_after"]:
            target = current
            print(f"Want {wanted}, keeping {current} ({lower_in_a_row}/{RULES['scale_down_after']} lower in a row)")
        else:
            target = wanted
            if wanted < current:
                target = current - 1
                lower_in_a_row = 0

        if RULES["dry_run"]:
            print(f"DRY RUN: would set {current} -> {target}")
            ok, before, after = True, current, current
        else:
            ok, before, after = scale_to(target, group)
        loop_ms = round((time.time() - started) * 1000)
        print(f"loop took {loop_ms} ms")
        log_decision(windows, predicted, wanted, before, after, ok, blocked, COST["price_per_server_hour"], loop_ms)
        last_seen = after

    except Exception as error:
        print("ERROR this round, trying again next minute:", error)

    time_left = RULES["loop_seconds"] - (time.time() - started)
    time.sleep(max(0, time_left))
