from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

VALID_STATES = {"M", "E", "S"}

@dataclass
class CacheLine:
    value: int
    state: str

@dataclass
class MESISimulator:
    processor_names: List[str] = field(default_factory=lambda: ["P0", "P1", "P2", "P3"])
    memory: Dict[str, int] = field(default_factory=lambda: {"X": 10, "Y": 20, "Z": 30})
    caches: Dict[str, Dict[str, CacheLine]] = field(init=False)
    log: List[Dict[str, Any]] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=lambda: {
        "reads": 0, "writes": 0, "read_hits": 0, "read_misses": 0,
        "write_hits": 0, "write_misses": 0, "invalidations": 0,
        "bus_transactions": 0, "writebacks": 0
    })

    def __post_init__(self):
        self.caches = {p: {} for p in self.processor_names}

    def _record(self, operation: str, processor: str, address: str,
                message: str, bus: str = "-", value: Optional[int] = None):
        self.log.append({
            "step": len(self.log) + 1, "operation": operation,
            "processor": processor, "address": address, "value": value,
            "bus": bus, "message": message
        })

    def _writeback(self, owner: str, address: str):
        line = self.caches[owner].get(address)
        if line and line.state == "M":
            self.memory[address] = line.value
            self.stats["writebacks"] += 1
            self._record("WRITEBACK", owner, address,
                         f"{owner} writes modified value {line.value} back to main memory.",
                         "Flush", line.value)

    def read(self, processor: str, address: str):
        if processor not in self.caches:
            raise ValueError("Unknown processor.")
        if address not in self.memory:
            raise ValueError("Unknown memory address.")

        self.stats["reads"] += 1
        local = self.caches[processor].get(address)

        if local and local.state in VALID_STATES:
            self.stats["read_hits"] += 1
            self._record("READ HIT", processor, address,
                         f"{processor} reads {local.value} from its {local.state} cache line.",
                         "-", local.value)
            return local.value

        self.stats["read_misses"] += 1
        self.stats["bus_transactions"] += 1
        other_valid = [(p, self.caches[p][address])
                       for p in self.processor_names
                       if p != processor and address in self.caches[p]
                       and self.caches[p][address].state in VALID_STATES]

        if not other_valid:
            value = self.memory[address]
            self.caches[processor][address] = CacheLine(value, "E")
            self._record("READ MISS", processor, address,
                         f"No other cache owns {address}; loaded {value} from memory into E state.",
                         "BusRd", value)
            return value

        # A Modified owner must make its newest value available before sharing.
        value = self.memory[address]
        for owner, line in other_valid:
            if line.state == "M":
                self._writeback(owner, address)
                value = line.value
                line.state = "S"
                self._record("SNOOP", owner, address,
                             f"{owner} supplies the modified value and downgrades M -> S.",
                             "Flush/BusRd", value)
            elif line.state == "E":
                line.state = "S"
                value = line.value
                self._record("SNOOP", owner, address,
                             f"{owner} observes BusRd and downgrades E -> S.",
                             "BusRd", value)
            elif line.state == "S":
                value = line.value

        self.caches[processor][address] = CacheLine(value, "S")
        self._record("READ MISS", processor, address,
                     f"Loaded shared value {value}; requester enters S state.",
                     "BusRd", value)
        return value

    def write(self, processor: str, address: str, value: int):
        if processor not in self.caches:
            raise ValueError("Unknown processor.")
        if address not in self.memory:
            raise ValueError("Unknown memory address.")

        self.stats["writes"] += 1
        local = self.caches[processor].get(address)

        if local and local.state == "M":
            self.stats["write_hits"] += 1
            local.value = int(value)
            self._record("WRITE HIT", processor, address,
                         f"Updated local Modified line to {value}; no bus transaction needed.",
                         "-", int(value))
            return

        if local and local.state == "E":
            self.stats["write_hits"] += 1
            local.value = int(value)
            local.state = "M"
            self._record("WRITE HIT", processor, address,
                         f"Exclusive line upgraded locally E -> M; value is now {value}.",
                         "-", int(value))
            return

        if local and local.state == "S":
            self.stats["write_hits"] += 1
            self.stats["bus_transactions"] += 1
            # BusUpgr invalidates every other shared copy.
            for other in self.processor_names:
                if other != processor and address in self.caches[other]:
                    other_line = self.caches[other][address]
                    if other_line.state in VALID_STATES:
                        other_line.state = "I"
                        self.stats["invalidations"] += 1
                        self._record("INVALIDATE", other, address,
                                     f"{other}'s shared copy is invalidated by {processor}'s write.",
                                     "BusUpgr")
            local.value = int(value)
            local.state = "M"
            self._record("WRITE", processor, address,
                         f"BusUpgr completed; {processor} transitions S -> M and writes {value}.",
                         "BusUpgr", int(value))
            return

        # Write miss: BusRdX obtains ownership and invalidates other copies.
        self.stats["write_misses"] += 1
        self.stats["bus_transactions"] += 1
        current_value = self.memory[address]
        for other in self.processor_names:
            if other == processor or address not in self.caches[other]:
                continue
            other_line = self.caches[other][address]
            if other_line.state in VALID_STATES:
                if other_line.state == "M":
                    self._writeback(other, address)
                    current_value = other_line.value
                other_line.state = "I"
                self.stats["invalidations"] += 1
                self._record("INVALIDATE", other, address,
                             f"{other}'s copy is invalidated by BusRdX from {processor}.",
                             "BusRdX")
        self.caches[processor][address] = CacheLine(int(value), "M")
        self._record("WRITE MISS", processor, address,
                     f"BusRdX obtained ownership; {processor} stores {value} in M state.",
                     "BusRdX", int(value))

    def flush_all(self):
        for processor in self.processor_names:
            for address, line in self.caches[processor].items():
                if line.state == "M":
                    self._writeback(processor, address)
                    line.state = "E"
                    self._record("FLUSH", processor, address,
                                 "Modified line written back; with no other sharers it becomes E.",
                                 "Flush", line.value)

    def reset(self):
        initial_memory = {"X": 10, "Y": 20, "Z": 30}
        self.memory = initial_memory.copy()
        self.caches = {p: {} for p in self.processor_names}
        self.log = []
        for key in self.stats:
            self.stats[key] = 0

    def snapshot(self):
        rows = []
        for processor in self.processor_names:
            for address, line in self.caches[processor].items():
                rows.append({"Processor": processor, "Address": address,
                             "Cached Value": line.value, "State": line.state})
        return rows

    def memory_rows(self):
        rows = []
        for address, value in self.memory.items():
            owners = []
            for p in self.processor_names:
                line = self.caches[p].get(address)
                if line and line.state in VALID_STATES:
                    owners.append(f"{p}:{line.state}")
            rows.append({"Address": address, "Main Memory Value": value,
                         "Valid Cache Copies": ", ".join(owners) if owners else "None"})
        return rows
