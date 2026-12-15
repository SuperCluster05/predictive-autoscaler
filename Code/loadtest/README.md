# Load test (Locust)

Replays real traffic from the NASA-HTTP log of 10 Aug 1995 (06:00 to 16:00) against our test website.

- `aug10_visitors.txt`: number of visitors for each step, already multiplied by 5.5 (made in `Code/Data/prepare_data.ipynb`).
- `run_replay.py`: every 6 real seconds moves to the next line (10x speed: 10 NASA minutes per real minute). Each visitor sends 1 request per second.
- `capacity_test.py`: plain load test used to find that one t3.micro is full at about 34 requests per second (we use 24 as the safe value).

```powershell
$N=9   # run number, change it every run
cd Code\loadtest
$URL = terraform '-chdir=..\infra' output -raw website_url
locust -f run_replay.py --headless -H $URL --csv results_run$N --csv-full-history
```

Start it about 1 minute after `run_controller.py`. The `results_run*.csv` files are copied to `Evidence/RunN_locust/` after the run.
