// k6 load test: reviewers browsing while an analyst re-imports (BUILD_SPEC §9 performance).
// Run:  docker run --rm -i -v "$PWD/data:/data:ro" -e BASE_URL=http://host.docker.internal:8080 \
//         grafana/k6 run - < perf/load.js
// Fails (exit code 99) if a threshold below is broken.
import http from "k6/http";
import { check, sleep } from "k6";

const BASE = __ENV.BASE_URL || "http://localhost:8080";
const FILES = ["agents", "employees", "connectors", "exemptions"];
const CSV = Object.fromEntries(FILES.map((f) => [f, open(`/data/${f}.csv`, "b")]));

export const options = {
  scenarios: {
    reviewers: { executor: "constant-vus", vus: 50, duration: "30s", exec: "browse" },
    importer: { executor: "constant-arrival-rate", rate: 1, timeUnit: "3s", duration: "30s",
                preAllocatedVUs: 2, exec: "reimport" },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],                          // < 1% errors
    "http_req_duration{kind:read}": ["p(95)<500"],           // reads stay fast under load
    "http_req_duration{kind:import}": ["p(95)<5000"],        // "a few seconds, not minutes"
    checks: ["rate>0.99"],
  },
};

export function browse() {
  const read = { tags: { kind: "read" } };
  const pages = [
    "/api/summary",
    "/api/dashboard",
    "/api/agents?page_size=50&sort=-risk_score",
    "/api/agents?stage=Retire&q=agent",
    "/api/review-queue",
    `/api/agents/AGT-${String(1 + Math.floor(Math.random() * 300)).padStart(4, "0")}`,
  ];
  for (const path of pages) {
    const res = http.get(`${BASE}${path}`, read);
    check(res, { [`${path.split("?")[0]} 200`]: (r) => r.status === 200 || r.status === 404 });
  }
  sleep(0.5);
}

export function reimport() {
  const body = Object.fromEntries(FILES.map((f) => [f, http.file(CSV[f], `${f}.csv`, "text/csv")]));
  const res = http.post(`${BASE}/api/imports`, body, { tags: { kind: "import" } });
  check(res, {
    "import 201": (r) => r.status === 201,
    "import 300 agents": (r) => r.status === 201 && r.json("agents_in_register") === 300,
  });
}
