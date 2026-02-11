import threading
from collections import Counter, defaultdict

REQUEST_DURATION_BUCKETS = [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]


def _escape_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._http_requests_total: Counter[tuple[str, str, str]] = Counter()
        self._http_request_duration_sum: defaultdict[tuple[str, str], float] = defaultdict(float)
        self._http_request_duration_count: Counter[tuple[str, str]] = Counter()
        self._http_request_duration_bucket: Counter[tuple[str, str, str]] = Counter()
        self._scan_total: Counter[str] = Counter()

    def observe_http_request(self, method: str, path: str, status_code: int, duration_seconds: float) -> None:
        status = str(status_code)
        with self._lock:
            self._http_requests_total[(method, path, status)] += 1
            self._http_request_duration_sum[(method, path)] += duration_seconds
            self._http_request_duration_count[(method, path)] += 1
            for bucket in REQUEST_DURATION_BUCKETS:
                if duration_seconds <= bucket:
                    self._http_request_duration_bucket[(method, path, str(bucket))] += 1
            self._http_request_duration_bucket[(method, path, "+Inf")] += 1

    def inc_scan(self, status: str) -> None:
        with self._lock:
            self._scan_total[status] += 1

    def render_prometheus(self) -> str:
        with self._lock:
            lines: list[str] = []

            lines.append("# HELP http_requests_total Total HTTP requests handled.")
            lines.append("# TYPE http_requests_total counter")
            for (method, path, status), count in sorted(self._http_requests_total.items()):
                lines.append(
                    f'http_requests_total{{method="{_escape_label(method)}",path="{_escape_label(path)}",status="{_escape_label(status)}"}} {count}'
                )

            lines.append("# HELP http_request_duration_seconds HTTP request duration in seconds.")
            lines.append("# TYPE http_request_duration_seconds histogram")
            for (method, path), count in sorted(self._http_request_duration_count.items()):
                for bucket in [*(str(v) for v in REQUEST_DURATION_BUCKETS), "+Inf"]:
                    bucket_count = self._http_request_duration_bucket.get((method, path, bucket), 0)
                    lines.append(
                        f'http_request_duration_seconds_bucket{{method="{_escape_label(method)}",path="{_escape_label(path)}",le="{_escape_label(bucket)}"}} {bucket_count}'
                    )
                lines.append(
                    f'http_request_duration_seconds_sum{{method="{_escape_label(method)}",path="{_escape_label(path)}"}} {self._http_request_duration_sum[(method, path)]}'
                )
                lines.append(
                    f'http_request_duration_seconds_count{{method="{_escape_label(method)}",path="{_escape_label(path)}"}} {count}'
                )

            lines.append("# HELP regex_engine_scans_total Total scans by final status.")
            lines.append("# TYPE regex_engine_scans_total counter")
            for status, count in sorted(self._scan_total.items()):
                lines.append(f'regex_engine_scans_total{{status="{_escape_label(status)}"}} {count}')

            return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()
