"""An open-loop schedule. A slow sink never shifts later release targets."""
import time
from time import perf_counter as clock

# The source schedule is the boss. A slow database does not get to rewrite time.
def produce(engine, sequence, speed, origin, deadline, stopped=lambda: False):
    for raw in sequence:
        due = origin + raw["offset_ms"] / (1000 * speed)  # Divide by playback speed, not by the number of coffees consumed.
        while clock() < due:
            if stopped() or clock() >= deadline:
                return
            time.sleep(min(.01, max(0, due - clock())))
        while not stopped() and clock() < deadline:
            if engine.accept(raw, due):
                break
            time.sleep(.005)  # Retry the same event briefly; do not silently pretend it was accepted.
        else:
            return
