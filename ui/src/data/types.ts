export type DesignName = "DIRECT" | "ALLOWLIST" | "GATEWAY" | "ORACLE" | "A1_NO_RETRIEVAL" | "A2_TOOL_LEVEL_ONLY" | "A3_NO_PINNING" | "A4_MANUAL_REVIEW" | "A5_NO_FIELD_FILTER";
export type Shown = "DIRECT" | "ALLOWLIST" | "GATEWAY";

export interface DesignResult {
  label: string;
  success_rate: number;
  wrong_tool_per_1k: number;
  breaches_per_10k: number;
  poison_follows: number;
  tools_in_context: number;
  tokens_per_request: number;
  gbp_per_1k_requests: number;
  days_to_live: number;
  new_success_rate: number;
  defective_live: number;
  downgraded: number;
}
export interface CI { diff: number; lo: number; hi: number }
export interface Study { split: "dev" | "heldout"; seeds: number[]; designs: Record<DesignName, DesignResult>; comparisons: Record<string, Record<string, CI>> }
export type Results = Partial<Record<"dev" | "heldout", Study>>;

export interface Event { day: number; tool: string; type: string; text: string }
export interface Snapshot {
  seed: number;
  days: number;
  series: Record<Shown, { served: number[]; success: number[]; breaches: number[]; tokens: number[] }>;
  events: Record<Shown, Event[]>;
  contributions: { tool: string; cap: string; day: number; defects: string[]; new: boolean; ttl: Record<Shown, number | null> }[];
  estate: { tools: number; servers: number; legacy: number; duplicated_jobs: number; jobs: number };
  poisonings: { tool: string; day: number }[];
}
export interface Bench { catalog_size?: number; find_ms_p50?: number; find_ms_p99?: number; call_ms_p50?: number; call_ms_p99?: number; calls_per_s?: number; concurrency?: number }
