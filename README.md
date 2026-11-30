# Cache Coherence Simulator Using MESI Protocol

An educational, interactive simulator for a simplified four-processor snooping MESI cache-coherence system.

## Features
- Four private processor caches (P0–P3)
- Shared main memory with sample addresses X, Y, Z
- Read and write operations
- MESI states: Modified, Exclusive, Shared, Invalid
- BusRd, BusRdX, BusUpgr and writeback event logging
- Cache hit/miss, invalidation, bus transaction and writeback counters
- Streamlit dashboard with cache panels, memory table and charts
- Reset and flush-modified-lines controls

## Requirements
Python 3.10 or newer is recommended.

## Run on Windows PowerShell

```powershell
cd mesi_cache_simulator
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

If PowerShell blocks activation, run the install and app commands using the venv interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Streamlit normally opens the app at http://localhost:8501.

## Demo sequence
1. P0 reads X -> P0 enters E.
2. P1 reads X -> P0 and P1 enter S.
3. P0 writes X=200 -> P0 enters M and P1 becomes I.
4. P1 reads X -> modified value is written back; P0 and P1 become S with value 200.

## Simplifications and limitations
This project models protocol behavior, not a physical CPU. It uses a simplified snooping bus, one cache entry per address, no cache capacity/eviction, no timing/latency, and sequential user-triggered operations. It is intended for learning and demonstration. The simulator makes modified data visible to another reader through a writeback before sharing.
