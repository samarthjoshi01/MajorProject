import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { get, post, type Params } from "./api";
import { actionNameFromKey } from "./format";
import type {
  InferenceLimits,
  ActionsResponse,
  Capabilities,
  Analysis,
  DatasetSummary,
  EvaluationRow,
  Health,
  Intervention,
  Job,
  MetricsResponse,
  ModelRow,
  ModelStatus,
  Operator,
  Outcome,
  Paged,
  Question,
  RecordDetail,
  RecordRow,
  ResearchStatus,
  RunDetail,
  RunRow,
} from "@/types/api";

const STATIC = { staleTime: 5 * 60_000 };

export const useHealth = () =>
  useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => get<Health>("/api/health", undefined, signal),
    refetchInterval: 15_000,
    retry: 0,
  });

export const useResearchStatus = () =>
  useQuery({ queryKey: ["research-status"], queryFn: ({ signal }) => get<ResearchStatus>("/api/research/status", undefined, signal), ...STATIC });

export const useCapabilities = () =>
  useQuery({ queryKey: ["capabilities"], queryFn: ({ signal }) => get<Capabilities>("/api/research/capabilities", undefined, signal), ...STATIC });

/** Readable names for action keys (A01 … A10, A09-SA1 …), derived from the action parameters. */
export function useActionNames(): (key: string) => string {
  const actions = useActions();
  const byId = new Map((actions.data?.actions ?? []).map((a) => [a.action_id, a]));
  return (key: string) => actionNameFromKey(key, byId);
}

export const useDataset = () =>
  useQuery({ queryKey: ["dataset"], queryFn: ({ signal }) => get<DatasetSummary>("/api/datasets/summary", undefined, signal), ...STATIC });

export const useActions = () =>
  useQuery({ queryKey: ["actions"], queryFn: ({ signal }) => get<ActionsResponse>("/api/decoding/actions", undefined, signal), ...STATIC });

export const useModels = () =>
  useQuery({
    queryKey: ["models"],
    queryFn: ({ signal }) => get<{ models: ModelRow[]; live: ModelStatus | null }>("/api/models", undefined, signal),
    ...STATIC,
  });

export const useEvaluations = () =>
  useQuery({
    queryKey: ["evaluations"],
    queryFn: ({ signal }) =>
      get<{ evaluations: EvaluationRow[]; default_evaluation_id: string | null }>("/api/experiments/summary", undefined, signal),
    ...STATIC,
  });

export const useMetrics = (evaluationId?: string) =>
  useQuery({
    queryKey: ["metrics", evaluationId],
    queryFn: ({ signal }) => get<MetricsResponse>("/api/experiments/metrics", { evaluation_id: evaluationId }, signal),
    enabled: evaluationId !== undefined,
    ...STATIC,
  });

export const useEvaluationQuestions = (evaluationId?: string) =>
  useQuery({
    queryKey: ["eval-questions", evaluationId],
    queryFn: ({ signal }) =>
      get<{ questions: { item_id: string; question: string | null; outcomes: number; exclusions: string[] }[] }>(
        `/api/experiments/${evaluationId}/questions`,
        undefined,
        signal,
      ),
    enabled: !!evaluationId,
    ...STATIC,
  });

export const useOutcomes = (evaluationId?: string, queryId?: string, actions?: string[], replicate?: number) =>
  useQuery({
    queryKey: ["outcomes", evaluationId, queryId, actions?.join(","), replicate],
    queryFn: ({ signal }) =>
      get<{ question: string | null; outcomes: Outcome[]; note: string }>(
        `/api/experiments/${evaluationId}/outcomes`,
        { query_id: queryId, actions: actions?.join(","), replicate },
        signal,
      ),
    enabled: !!evaluationId && !!queryId && (actions?.length ?? 0) > 0,
    placeholderData: keepPreviousData,
    ...STATIC,
  });

export const useQuestions = (params: Params) =>
  useQuery({
    queryKey: ["questions", params],
    queryFn: ({ signal }) => get<Paged<Question>>("/api/questions", params, signal),
    placeholderData: keepPreviousData,
    ...STATIC,
  });

export const useRuns = () =>
  useQuery({ queryKey: ["runs"], queryFn: ({ signal }) => get<{ runs: RunRow[] }>("/api/runs", undefined, signal), ...STATIC });

export const useRun = (runId?: string) =>
  useQuery({
    queryKey: ["run", runId],
    queryFn: ({ signal }) => get<RunDetail>(`/api/runs/${runId}`, undefined, signal),
    enabled: !!runId,
    ...STATIC,
  });

export const useRecords = (runId: string | undefined, params: Params) =>
  useQuery({
    queryKey: ["records", runId, params],
    queryFn: ({ signal }) => get<Paged<RecordRow>>(`/api/runs/${runId}/records`, params, signal),
    enabled: !!runId,
    placeholderData: keepPreviousData,
    ...STATIC,
  });

export const useRecord = (runId?: string, generationId?: string) =>
  useQuery({
    queryKey: ["record", runId, generationId],
    queryFn: ({ signal }) => get<RecordDetail>(`/api/runs/${runId}/records/${generationId}`, undefined, signal),
    enabled: !!runId && !!generationId,
    ...STATIC,
  });

export const useOperators = () =>
  useQuery({
    queryKey: ["operators"],
    queryFn: ({ signal }) => get<{ operators: Operator[]; quarantined_variants: number; note: string }>("/api/interventions/operators", undefined, signal),
    ...STATIC,
  });

export const useAnalyze = () =>
  useMutation({ mutationFn: (question: string) => post<Analysis>("/api/query/analyze", { question }) });

export const useIntervene = () =>
  useMutation({
    mutationFn: (body: { operator_id: string; item_id?: string; question?: string }) => post<Intervention>("/api/query/intervene", body),
  });

export const useSubmitGenerate = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => post<Job>("/api/inference/generate", body),
    onSuccess: (job) => client.setQueryData(["job", job.job_id], job),
  });
};

export const useSubmitCompare = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => post<Job>("/api/inference/compare", body),
    onSuccess: (job) => client.setQueryData(["job", job.job_id], job),
  });
};

export const useJob = (jobId?: string | null) =>
  useQuery({
    queryKey: ["job", jobId],
    queryFn: ({ signal }) => get<Job>(`/api/jobs/${jobId}`, undefined, signal),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state === "queued" || state === "running" ? 700 : false;
    },
  });

export const useCancelJob = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => post<Job>(`/api/jobs/${jobId}/cancel`, {}),
    onSuccess: (job) => client.setQueryData(["job", job.job_id], job),
  });
};

export const useInferenceStatus = (enabled = true) =>
  useQuery({
    queryKey: ["inference-status"],
    queryFn: ({ signal }) => get<{ model: ModelStatus; jobs_active: boolean; limits: InferenceLimits }>("/api/inference/status", undefined, signal),
    enabled,
    refetchInterval: 10_000,
    retry: 0,
  });
