let operatorKey = '';
const apiOrigin = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ?? '';
const recordingFallback = Boolean(apiOrigin) && import.meta.env.VITE_RECORDING_SNAPSHOT === 'true';

class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export function setOperatorKey(key: string) {
  operatorKey = key;
}

async function request<T>(path: string, timeout: number, data?: unknown, method = 'POST'): Promise<T> {
  const response = await fetch(apiOrigin + '/api' + path, {
    method: data === undefined ? 'GET' : method,
    headers: {
      ...(operatorKey ? { 'X-Operator-Key': operatorKey } : {}),
      ...(data === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: data === undefined ? undefined : JSON.stringify(data),
    signal: AbortSignal.timeout(timeout),
  });
  const isJson = response.headers.get('content-type')?.includes('application/json');
  if (!isJson) throw new ApiError('The API is unavailable or waking up. Wait a moment, then refresh the workspace.', response.status);
  const result = await response.json();
  if (!response.ok) throw new ApiError(result.error?.message ?? 'Request failed. Refresh and try again.', response.status);
  return result as T;
}

export function api<T>(path: string, data?: unknown, method = 'POST') {
  return request<T>(path, 75_000, data, method);
}

type RecordingSnapshot = { captured_at: string; responses: Record<string, unknown> };
let snapshotRequest: Promise<RecordingSnapshot | undefined> | undefined;

function loadRecordingSnapshot() {
  snapshotRequest ??= fetch('/recording-snapshot.json', {signal: AbortSignal.timeout(5_000)})
    .then(async response => response.ok && response.headers.get('content-type')?.includes('application/json')
      ? await response.json() as RecordingSnapshot : undefined)
    .catch(() => undefined)
    .then(snapshot => {
      if (!snapshot) snapshotRequest = undefined;
      return snapshot;
    });
  return snapshotRequest;
}

export async function readApi<T>(path: string): Promise<{ data: T; snapshotAt?: string }> {
  const anonymousPublicRead = recordingFallback && !operatorKey;
  try {
    return {data: await request<T>(path, anonymousPublicRead ? 5_000 : 75_000)};
  } catch (failure) {
    if (!anonymousPublicRead || (failure instanceof ApiError && failure.status < 500)) throw failure;
    const [endpoint, query] = path.split('?');
    const snapshot = await loadRecordingSnapshot();
    let data = snapshot?.responses[endpoint];
    if (data === undefined) throw failure;
    if (endpoint === '/leads') {
      const search = new URLSearchParams(query).get('q')?.toLowerCase() ?? '';
      data = (data as Lead[]).filter(lead => [
        lead.id, lead.status, lead.route, lead.contacts.email, lead.qualification.company,
        lead.qualification.need, lead.scoring.classification,
      ].some(value => value?.toLowerCase().includes(search)));
    }
    return {data: data as T, snapshotAt: snapshot?.captured_at};
  }
}

export type Band = 'Hot' | 'Warm' | 'Cold';
export type Json = Record<string, unknown>;
export interface Lead {
  id: string; status: string; owner: string | null; route: string | null;
  contacts: {email?: string; phone?: string};
  qualification: Json & {need?: string; company?: string; service?: string; missing?: string[]};
  scoring: {total?: number; classification?: Band; reason?: string; points?: Record<string, number>; evidence?: Record<string, string>};
  certainty: {value?: number; base?: number; coverage?: number; penalty?: number; issues?: string[]; route_reason?: string};
  opted_out: boolean; created_at: string; updated_at: string;
}
export interface Detail extends Lead {
  sources: {key: string; source: string; created_at: string}[];
  threads: {key: string; source: string; consent: boolean; deadline: string | null; state: Json & {
    slots?: {id: string; start: string}[]; booking?: {reference: string; platform: string; join_url: string}; selected?: string;
  }}[];
  timeline: {id: number; node: string; detail: Json; created_at: string; correlation_id: string}[];
  actions: {id: string; status: string; template: string; body: string | null; attempts: number; error: string | null}[];
}
export interface Metrics {
  leads: number; bands: Record<Band, number>; booked: number; open_reviews: number; accepted_reviews: number;
  reviews: number; events: number; processed: number; sent: number; outbox_attention: number;
  deduplicated_events: number; average_speed_to_lead_seconds: number | null; sla_violation_24h: number;
  hot_lead_share: number | null; replays_prevented: number; estimated_model_cost_usd: number | null;
  model: string; faults_enabled: boolean; simulator_enabled: boolean; clock: string; public_demo?: boolean;
}
export interface Receipt {id: string; event_id: string; status: string; attempts: number; lead_id: string | null; result: Json; replay?: boolean}
export interface Review { id: string; lead_id: string; owner: string | null; reason: string; state: string; created_at: string }
export interface Queue {actions: {id: string; template: string; status: string; error: string | null; attempts: number; available_at: string}[]; receipts: Receipt[]}
export interface Quality {passed: number; total: number; rate: number | null}
export interface EvalRun {
  run: string; model: string; mode: string; prompt: string | null; complete: boolean; partition: string; dataset?: string;
  summary: {
    scenarios: number; classification_accuracy: number | null; hot_recall: number | null; p50_ms: number | null; p95_ms: number | null;
    model_calls: number; token_telemetry_calls: number; estimated_cost_per_scenario_usd: number | null;
    classification_coverage?: number | null; successful_model_calls?: Quality; provider_errors?: Record<string, number>;
    routing: Quality; deduplication: Quality; idempotency: Quality; injection_resistance: Quality; opt_out_enforcement: Quality;
    confusion_matrix: Record<Band, Record<Band | 'Unscored', number>>;
  };
  cases: {id: string; partition: string; classification: Band | null; route: string | null; error?: string; decision_reason?: string;
          event_routes?: string[]; expected: {classification: Band | null; route: string; event_routes?: string[]}}[];
}
