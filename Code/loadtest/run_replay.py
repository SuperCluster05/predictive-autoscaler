from pathlib import Path

from locust import HttpUser, LoadTestShape, constant_throughput, task

VISITORS = []
for line in open(Path(__file__).parent / "aug10_visitors.txt"):
    VISITORS.append(int(line))


class Visitor(HttpUser):
    wait_time = constant_throughput(1)

    @task
    def home(self):
        self.client.get("/")


class NasaReplay(LoadTestShape):
    def tick(self):
        step = int(self.get_run_time() // 6)
        if step >= len(VISITORS):
            return None
        return (VISITORS[step], 50)
