import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const failures = new Rate("http_failures");
const latency = new Trend("api_latency", true);
const baseUrl = __ENV.BASE_URL || "http://localhost:8080";
const healthPath = __ENV.HEALTH_PATH || "/api/health/";

export const options = {
  stages: [
    { duration: "2m", target: 50 },
    { duration: "3m", target: 100 },
    { duration: "3m", target: 250 },
    { duration: "2m", target: 500 },
    { duration: "2m", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<750", "p(99)<1500"],
    http_failures: ["rate<0.01"],
  },
};

export default function () {
  const response = http.get(`${baseUrl}${healthPath}`, {
    tags: { endpoint: "health" },
    timeout: "5s",
  });
  latency.add(response.timings.duration);
  const ok = check(response, {
    "health endpoint returns 200": (r) => r.status === 200,
  });
  failures.add(!ok);
  sleep(1);
}
