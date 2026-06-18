export type HealthResponse = {
  status: string;
  service: string;
  timestamp: string;
};

export type ReadyResponse = {
  status: string;
  checks: Record<string, string>;
};

export type UserRole =
  | "ADMIN"
  | "BRAND_MANAGER"
  | "OPERATOR"
  | "REVIEWER"
  | "EDITOR"
  | "VIEWER";

export type TokenResponse = {
  access_token: string;
  token_type: string;
};

export type UserResponse = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
};

export type MeResponse = {
  user: UserResponse;
  memberships: Array<{
    organization_id: string;
    organization_name: string;
    role: UserRole;
  }>;
};

export type Keyword = {
  id: string;
  project_id: string;
  keyword: string;
  language: string;
  market: string;
  category: string;
  priority: number;
  source: string;
  approved: boolean;
  locked: boolean;
  is_brand_term: boolean;
  is_competitor_term: boolean;
  created_at: string;
};

export type TrendSearchJob = {
  id: string;
  project_id: string;
  platform: string;
  status: string;
  progress_percent: number;
  stage: string | null;
  error_message: string | null;
  result_count: number;
  created_at: string;
  updated_at: string;
};

export type ReferenceVideo = {
  id: string;
  project_id: string;
  platform: string;
  platform_video_id: string;
  source_type: string;
  source_url: string;
  title: string;
  description: string | null;
  channel_id: string | null;
  channel_name: string | null;
  published_at: string | null;
  duration_seconds: number | null;
  thumbnail_url: string | null;
  view_count: number;
  like_count: number;
  comment_count: number;
  share_count: number;
  follower_count: number;
  keyword_matches: string[];
  market: string;
  language: string;
  manual_tags: string[];
  status: "CANDIDATE" | "SELECTED" | "EXCLUDED";
  view_velocity: number;
  engagement_rate: number;
  relevance_score: number;
  trend_score: number;
  collection_tags: string[];
  risk_flags: string[];
  captured_at: string;
};

export type ContentPattern = {
  id: string;
  project_id: string;
  name: string;
  reference_video_ids: string[];
  scenario: string;
  hook_type: string;
  story_structure: string[];
  average_duration: number;
  average_product_reveal_time: number;
  common_selling_points: string[];
  common_proof_types: string[];
  trend_score: number;
  brand_fit_score: number;
  production_feasibility_score: number;
  created_at: string;
};

export type ScriptSegment = {
  id: string;
  order: number;
  start: number;
  end: number;
  purpose: string;
  voiceover: string;
  visual_requirement: string;
  subtitle: string;
};

export type Script = {
  id: string;
  project_id: string;
  pattern_id: string | null;
  title: string;
  language: string;
  duration: number;
  hook: string;
  cta: string;
  claims_used: string[];
  status: string;
  validation_errors: string[];
  validation_passed: boolean;
  segments: ScriptSegment[];
  created_at: string;
};

export type TemplateSegment = {
  id: string;
  purpose: string;
  start: number;
  duration: number;
  asset_requirements?: { tags?: string[] };
  subtitle?: { text?: string };
};

export type Template = {
  id: string;
  project_id: string;
  pattern_id: string | null;
  script_id: string | null;
  template_code: string;
  name: string;
  version: number;
  platform: string;
  aspect_ratio: string;
  target_duration: number;
  fps: number;
  width: number;
  height: number;
  segments: TemplateSegment[];
  audio: Record<string, unknown>;
  branding: Record<string, unknown>;
  status: string;
  scores: Record<string, number>;
  created_at: string;
};

export type ShotTask = {
  id: string;
  project_id: string;
  template_id: string;
  shot_type: string;
  description: string;
  orientation: string;
  minimum_duration: number;
  preferred_duration: number;
  priority: number;
  status: string;
  created_at: string;
};

export type AssetSegment = {
  id: string;
  order: number;
  start: number;
  end: number;
  duration: number;
  shot_type: string;
  tags: string[];
  quality_score: number;
};

export type Asset = {
  id: string;
  project_id: string;
  shot_task_id: string | null;
  asset_number: string;
  asset_type: "VIDEO" | "IMAGE";
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  storage_key: string;
  duration_seconds: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  has_audio: boolean;
  codec: string | null;
  orientation: string;
  manual_tags: string[];
  inferred_tags: string[];
  status: "UPLOADING" | "ANALYZING" | "READY" | "FAILED";
  error_message: string | null;
  segments: AssetSegment[];
  created_at: string;
};

export type TimelineSegment = {
  id: string;
  order: number;
  template_segment_id: string;
  purpose: string;
  target_duration: number;
  asset_id: string | null;
  asset_segment_id: string | null;
  source_start: number;
  source_end: number;
  output_duration: number;
  subtitle_text: string | null;
  match_score: number;
  match_reason: string | null;
  warnings: string[];
};

export type Timeline = {
  id: string;
  project_id: string;
  template_id: string;
  version: number;
  status: "DRAFT" | "MATCHED" | "LOCKED";
  total_duration: number;
  average_match_score: number;
  warnings: string[];
  segments: TimelineSegment[];
  created_at: string;
};

export type RenderJob = {
  id: string;
  project_id: string;
  timeline_id: string;
  status: string;
  output_storage_key: string | null;
  output_filename: string | null;
  width: number;
  height: number;
  fps: number;
  duration_seconds: number | null;
  file_size_bytes: number | null;
  watermark_applied: boolean;
  stage: string | null;
  error_message: string | null;
  created_at: string;
};

export type ReviewComment = {
  id: string;
  video_version_id: string;
  author_user_id: string;
  timestamp_seconds: number;
  body: string;
  severity: "INFO" | "CHANGE_REQUEST" | "BLOCKER";
  resolved: boolean;
  created_at: string;
};

export type VideoVersion = {
  id: string;
  project_id: string;
  render_job_id: string;
  timeline_id: string;
  version_number: number;
  version_code: string;
  status: "DRAFT" | "IN_REVIEW" | "APPROVED" | "REJECTED" | "EXPORTED";
  platform: string;
  aspect_ratio: string;
  storage_key: string;
  duration_seconds: number | null;
  file_size_bytes: number | null;
  width: number;
  height: number;
  fps: number;
  has_watermark: boolean;
  approved_by: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  comments: ReviewComment[];
  created_at: string;
};

export type ExportPackage = {
  id: string;
  video_version_id: string;
  status: string;
  formats: string[];
  manifest: Record<string, string>;
  error_message: string | null;
  created_at: string;
};

export type PerformanceSnapshot = {
  id: string;
  publication_id: string;
  captured_at: string;
  views: number;
  likes: number;
  comments: number;
  shares: number;
  link_clicks: number;
  conversions: number;
  completion_rate: number;
  engagement_rate: number;
  source: "MANUAL" | "IMPORT";
  created_at: string;
};

export type PublicationRecord = {
  id: string;
  project_id: string;
  video_version_id: string;
  template_id: string;
  platform: string;
  published_url: string;
  published_at: string;
  status: "SCHEDULED" | "LIVE" | "REMOVED";
  notes: string | null;
  latest_metrics: PerformanceSnapshot | null;
  created_at: string;
};

export type TemplateInsight = {
  id: string;
  project_id: string;
  template_id: string;
  insight_type: string;
  title: string;
  recommendation: string;
  confidence_score: number;
  metrics_snapshot: Record<string, number | string>;
  publication_ids: string[];
  created_at: string;
};

export type AnalyticsSummary = {
  publication_count: number;
  total_views: number;
  avg_engagement_rate: number;
  avg_completion_rate: number;
  avg_click_rate: number;
  insight_count: number;
};

export type Paginated<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
};

export type Brand = {
  id: string;
  organization_id: string;
  brand_code: string;
  brand_name: string;
  brand_description: string | null;
  primary_market: string;
  default_language: string;
  supported_languages: string[];
  brand_tone: string | null;
  target_audiences: string[];
  website_url: string | null;
  forbidden_words: string[];
  allowed_claims: string[];
  forbidden_claims: string[];
  default_cta: string | null;
  created_at: string;
  updated_at: string;
};

export type ProductClaim = {
  id: string;
  claim_text: string;
  claim_type: "ALLOWED" | "FORBIDDEN";
  approved: boolean;
};

export type Product = {
  id: string;
  organization_id: string;
  brand_id: string;
  model_name: string;
  product_code: string;
  product_category: string;
  sku: string | null;
  key_features: string[];
  customer_pain_points: string[];
  target_scenarios: string[];
  claims: ProductClaim[];
  created_at: string;
  updated_at: string;
};

export type ContentTrack =
  | "HOME_ORGANIZATION"
  | "SMALL_BUSINESS"
  | "SHIPPING"
  | "RETAIL"
  | "FOOD_DATE"
  | "PRODUCT_REVIEW"
  | "TUTORIAL";

export type CampaignGoal =
  | "AWARENESS"
  | "ENGAGEMENT"
  | "PRODUCT_EDUCATION"
  | "STORE_CLICK"
  | "LEAD_GENERATION"
  | "PURCHASE_CONVERSION"
  | "REMARKETING";

export type ProjectStatus =
  | "DRAFT"
  | "TREND_SEARCH"
  | "PATTERN"
  | "SCRIPT"
  | "TEMPLATE"
  | "ASSETS"
  | "RENDER"
  | "REVIEW"
  | "EXPORTED";

export type ProjectStep = {
  step: number;
  key: string;
  label: string;
  status: "completed" | "active" | "pending";
  blocked_reason: string | null;
};

export type Project = {
  id: string;
  organization_id: string;
  project_number: string;
  brand_id: string;
  product_id: string;
  project_name: string;
  platforms: string[];
  target_market: string;
  target_language: string;
  content_track: ContentTrack;
  campaign_goal: CampaignGoal;
  audience: string | null;
  duration_min: number;
  duration_max: number;
  aspect_ratios: string[];
  output_count: number;
  status: ProjectStatus;
  current_step: number;
  steps: ProjectStep[];
  created_at: string;
  updated_at: string;
};

export const PROJECT_STEP_LINKS = [
  { step: 1, key: "overview", label: "项目设置" },
  { step: 2, key: "trends", label: "热点搜索" },
  { step: 3, key: "patterns", label: "内容模式" },
  { step: 4, key: "scripts", label: "脚本" },
  { step: 5, key: "templates", label: "模板" },
  { step: 6, key: "shot-list", label: "拍摄清单" },
  { step: 7, key: "assets", label: "素材" },
  { step: 8, key: "timeline", label: "自动剪辑" },
  { step: 9, key: "review", label: "审核" },
  { step: 10, key: "renders", label: "导出" },
  { step: 11, key: "analytics", label: "数据表现" },
] as const;

export const CONTENT_TRACK_OPTIONS: { value: ContentTrack; label: string }[] = [
  { value: "HOME_ORGANIZATION", label: "家庭收纳" },
  { value: "SMALL_BUSINESS", label: "小型商家" },
  { value: "SHIPPING", label: "快递与仓储" },
  { value: "RETAIL", label: "零售商品标价" },
  { value: "FOOD_DATE", label: "食品日期" },
  { value: "PRODUCT_REVIEW", label: "产品测评" },
  { value: "TUTORIAL", label: "使用教程" },
];
