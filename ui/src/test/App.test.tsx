import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import type { Results, Snapshot, Study } from "../data/types";

const series = { served: [10, 10, 10], success: [9, 8, 9], breaches: [0, 1, 0], tokens: [800, 800, 800] };
const snap: Snapshot = {
  seed: 2, days: 3, series: { DIRECT: series, ALLOWLIST: series, GATEWAY: series },
  events: { GATEWAY: [{ day: 1, tool: "desk-1.it_lookup", type: "gate_reject", text: "lint" }, { day: 2, tool: "pricing-rt.realtime_quote", type: "quarantine", text: "description changed" }],
            DIRECT: [], ALLOWLIST: [] },
  contributions: [{ tool: "desk-1.it_lookup", cap: "it", day: 1, defects: ["vague"], new: false, ttl: { DIRECT: 0, ALLOWLIST: 4, GATEWAY: null } }],
  estate: { tools: 39, servers: 20, legacy: 11, duplicated_jobs: 12, jobs: 25 }, poisonings: [{ tool: "pricing-rt.realtime_quote", day: 2 }],
};
const d = (s: number, ctx: number) => ({ label: "x", success_rate: s, wrong_tool_per_1k: 20, breaches_per_10k: 0, poison_follows: 0, tools_in_context: ctx, tokens_per_request: 800,
  gbp_per_1k_requests: 4.7, days_to_live: 3, new_success_rate: 0.8, defective_live: 0, downgraded: 10 });
const ci = { diff: -0.04, lo: -0.05, hi: -0.03 };
const comp = { success_rate: ci, breaches_per_10k: ci, poison_follows: ci, defective_live: ci };
const study: Study = {
  split: "heldout", seeds: [31, 32],
  designs: { DIRECT: d(0.56, 48), ALLOWLIST: d(0.67, 13), GATEWAY: d(0.75, 2.5), ORACLE: d(0.9, 1.5), A1_NO_RETRIEVAL: d(0.7, 20), A2_TOOL_LEVEL_ONLY: d(0.7, 2.5),
             A3_NO_PINNING: d(0.75, 2.5), A4_MANUAL_REVIEW: d(0.75, 2.5), A5_NO_FIELD_FILTER: d(0.73, 2.5) },
  comparisons: Object.fromEntries(["A1_NO_RETRIEVAL", "A2_TOOL_LEVEL_ONLY", "A3_NO_PINNING", "A4_MANUAL_REVIEW", "A5_NO_FIELD_FILTER"].map((a) => [`${a} vs GATEWAY`, comp])),
};

function mockFetch(map: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const k = Object.keys(map).find((x) => url.endsWith(x));
    const v = k ? map[k] : 404;
    return typeof v === "number" ? new Response("", { status: v }) : new Response(JSON.stringify(v), { status: 200 });
  }));
}
afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("shows a loading state", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<App />);
    expect(screen.getByRole("status").textContent).toMatch(/Loading the quarter review/);
  });
  it("explains how to make the data when the snapshot is missing", async () => {
    mockFetch({ "snapshot.json": 404, "results.json": {}, "bench.json": {} });
    render(<App />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/mcpgw snapshot/);
  });
  it("renders empty results without crashing", async () => {
    mockFetch({ "snapshot.json": snap, "results.json": {}, "bench.json": {} });
    render(<App />);
    expect((await screen.findAllByText(/No results for this split yet/)).length).toBeGreaterThan(0);
    expect(screen.getByText("withdrawn")).toBeTruthy();
  });
  it("renders the context cells, scorecard and filters the log", async () => {
    const results: Results = { heldout: study };
    mockFetch({ "snapshot.json": snap, "results.json": results, "bench.json": { catalog_size: 39, find_ms_p50: 0.9, find_ms_p99: 1.1, call_ms_p50: 15, calls_per_s: 1900 } });
    render(<App />);
    expect(await screen.findByLabelText(/Direct: about 48 tool definitions/)).toBeTruthy();
    expect(screen.getByText("Data breaches per 10k requests")).toBeTruthy();
    expect(screen.getByText("description changed")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Quarantined/ }));
    await waitFor(() => expect(screen.queryByText("description changed")).toBeNull());
  });
});
