export type AnomalyResult = 'normal' | 'anomaly' | 'unavailable';
export type OverallStatus = 'complete' | 'partial' | 'model_unavailable';

export interface StageOut {
  name: string;
  status: string;
  message: string;
}

export interface AnomalyStageOut extends StageOut {
  is_anomaly: boolean | null;
}

export interface FaultStageOut extends StageOut {
  fault_type: string | null;
}

export interface DiagnosisDetail {
  id: number;
  created_at: string;
  source: 'manual' | 'csv' | string;
  label: string | null;
  csv_filename: string | null;
  csv_row: number | null;
  engine_speed: number;
  load_bin: number;
  overall_status: OverallStatus | string;
  stage1: AnomalyStageOut;
  stage2: FaultStageOut;
  sensor_values: Record<string, number>;
}

export interface DiagnosisSummary {
  id: number;
  created_at: string;
  source: string;
  label: string | null;
  engine_speed: number;
  load_bin: number;
  overall_status: string;
  is_anomaly: boolean | null;
  fault_type: string | null;
}

export interface PaginatedDiagnoses {
  items: DiagnosisSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface CsvRowPreview {
  row: number;
  valid: boolean;
  engine_speed: number | null;
  load_bin: number | null;
  errors: string[];
}

export interface CsvValidation {
  filename: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  missing_columns: string[];
  extra_columns: string[];
  can_import: boolean;
  errors: string[];
  preview: CsvRowPreview[];
}

export interface CsvImportResult {
  created: number;
  ids: number[];
}

export interface ModelStatus {
  stage: 'anomaly_detection' | 'fault_classification';
  name: string;
  provider: string;
  status: 'available' | 'unavailable';
  message: string;
}

export interface ModelInfo {
  id: string;
  stage: string;
  name: string;
  source: string;
  status: string;
  summary: string;
}

export interface FeatureSchema {
  source: string;
  feature_count: number;
  model1_required_count: number;
  features: { name: string; unit: string; category: string; required_for_model1: boolean }[];
}

export interface DashboardSummary {
  totals: {
    diagnoses: number;
    anomalies: number;
    normal: number;
    model_unavailable: number;
    awaiting_fault_type: number;
  };
  fault_distribution: { fault_type: string; count: number }[];
  load_distribution: { load: number; count: number }[];
  recent: DiagnosisSummary[];
  models: ModelStatus[];
}

export interface Health {
  status: string;
  database: string;
}

/** Metrics in percent. A null value means its denominator was zero, so the metric is not defined. */
export interface EvaluationMetrics {
  total: number;
  tp: number;
  tn: number;
  fp: number;
  fn: number;
  accuracy: number | null;
  precision: number | null;
  recall: number | null;
  specificity: number | null;
  f1: number | null;
  balanced_accuracy: number | null;
}

export interface EvaluationSummary {
  id: number;
  created_at: string;
  filename: string;
  total_rows: number;
  provider: string;
  combined: EvaluationMetrics;
}

export interface EvaluationPrediction {
  row: number;
  load: number;
  truth: 0 | 1;
  predicted: 0 | 1;
  correct: boolean;
}

export interface EvaluationLoadMetric extends EvaluationMetrics {
  load: number;
}

export interface EvaluationDetail extends EvaluationSummary {
  test_note: string;
  per_load: EvaluationLoadMetric[];
  predictions: EvaluationPrediction[];
}

/** `detail` of a 422 response from POST /api/evaluations/model1/csv. */
export interface EvaluationValidationDetail {
  message: string;
  file_errors: string[];
  missing_columns: string[];
  invalid_rows: number;
  errors: { row: number; errors: string[] }[];
  max_rows: number;
}
