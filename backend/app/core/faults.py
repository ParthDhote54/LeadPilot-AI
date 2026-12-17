from threading import Lock


class Faults:
    OPTIONS = {"llm_timeout", "llm_malformed", "crm_failure", "delivery_transient", "delivery_permanent", "lost_ack"}

    def __init__(self, enabled):
        self.enabled = enabled
        self.counters = {}
        self.lock = Lock()

    def arm(self, name, count):
        if not self.enabled or name not in self.OPTIONS:
            raise ValueError("Fault unavailable")
        with self.lock:
            self.counters[name] = count

    def take(self, name):
        with self.lock:
            left = self.counters.get(name, 0)
            if self.enabled and left > 0:
                self.counters[name] = left - 1
                return True
            return False

