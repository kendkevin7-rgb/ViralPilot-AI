export type PlatformRole = "SUPER_ADMIN" | "USER";

export type OrgRole =
  | "OWNER"
  | "ADMIN"
  | "MARKETING_MANAGER"
  | "CONTENT_CREATOR"
  | "ANALYST";

export type PlanTier = "FREE" | "STARTER" | "PROFESSIONAL" | "BUSINESS" | "AGENCY";

export interface User {
  id: string;
  email: string;
  full_name: string;
  platform_role: PlatformRole;
  is_active: boolean;
  email_verified: boolean;
  avatar_url: string | null;
  created_at: string;
}

export interface OrganizationMembership {
  id: string;
  name: string;
  slug: string;
  role: OrgRole;
  plan: PlanTier;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  website: string | null;
  country: string;
  timezone: string;
  plan: PlanTier;
  role: OrgRole | null;
  member_count: number;
  business_profile_count: number;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthResponse extends TokenPair {
  user: User;
  organizations: OrganizationMembership[];
}

export interface MeResponse {
  user: User;
  organizations: OrganizationMembership[];
}

export interface BusinessProfile {
  id: string;
  organization_id: string;
  name: string;
  industry: string;
  description: string | null;
  country: string;
  city: string | null;
  website: string | null;
  target_audience: string | null;
  brand_tone: string | null;
  logo_url: string | null;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface BusinessProfileInput {
  name: string;
  industry: string;
  description?: string | null;
  country?: string;
  city?: string | null;
  website?: string | null;
  target_audience?: string | null;
  brand_tone?: string | null;
  logo_url?: string | null;
  is_primary?: boolean;
}

export interface PlanLimits {
  business_profiles: number;
  team_members: number;
  social_accounts: number;
  ai_generations_per_month: number;
}

export interface SetupChecklist {
  email_verified: boolean;
  business_profile_created: boolean;
  primary_profile_set: boolean;
  team_invited: boolean;
}

export interface DashboardSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  plan: PlanTier;
  role: OrgRole;
  member_count: number;
  business_profile_count: number;
  active_invitation_count: number;
  limits: PlanLimits;
  setup: SetupChecklist;
  ai_usage: AIUsage;
  primary_profile: BusinessProfile | null;
  profiles: BusinessProfile[];
}

export interface Member {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  role: OrgRole;
  joined_at: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: OrgRole;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
}

export interface InvitationCreated extends Invitation {
  debug_invite_url: string | null;
}

export interface InvitationPreview {
  organization_name: string;
  email: string;
  role: OrgRole;
  expires_at: string;
  valid: boolean;
}

export interface InvitationAcceptResponse {
  organization_id: string;
  organization_name: string;
  role: OrgRole;
}

export interface TeamOverview {
  members: Member[];
  invitations: Invitation[];
  member_limit: number;
  plan: PlanTier;
}

export interface AuditLogEntry {
  id: string;
  action: string;
  actor_user_id: string | null;
  resource_type: string | null;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminStats {
  total_users: number;
  active_users: number;
  total_organizations: number;
  total_business_profiles: number;
  total_members: number;
}

export interface AdminOrganizationRow {
  id: string;
  name: string;
  slug: string;
  plan: PlanTier;
  country: string;
  member_count: number;
  business_profile_count: number;
  created_at: string;
}

export interface AdminUserRow {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  email_verified: boolean;
  platform_role: string;
  created_at: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface MessageResponse {
  message: string;
}

export type AdPlatform =
  | "INSTAGRAM"
  | "FACEBOOK"
  | "TIKTOK"
  | "X"
  | "LINKEDIN"
  | "WHATSAPP";

export type AdObjective =
  | "AWARENESS"
  | "TRAFFIC"
  | "ENGAGEMENT"
  | "LEADS"
  | "SALES"
  | "APP_PROMOTION";

export type AdStatus = "DRAFT" | "GENERATED" | "APPROVED" | "ARCHIVED";

export type AdAssetKind = "IMAGE" | "VIDEO";

export interface AdPlatformFormat {
  label: string;
  max_headline: number;
  max_caption: number;
  max_description: number;
  max_cta: number;
  max_hashtags: number;
  supports_script: boolean;
  style: string;
}

export interface AdVariant {
  id: string;
  platform: AdPlatform;
  headline: string;
  caption: string;
  description: string;
  cta: string;
  hashtags: string[];
  script: string | null;
  provider: string;
  model: string | null;
  generation: number;
  is_edited: boolean;
  is_approved: boolean;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
  format: AdPlatformFormat;
}

export interface AdAsset {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  kind: AdAssetKind;
  created_at: string;
}

export interface AIUsage {
  used: number;
  limit: number;
  remaining: number;
  period_start: string;
  resets_at: string;
  provider: string;
  provider_model: string;
  provider_is_mock: boolean;
}

export interface AIProvider {
  name: string;
  model: string;
  is_mock: boolean;
  configured: boolean;
}

export interface AdProjectSummary {
  id: string;
  product_name: string;
  status: AdStatus;
  objective: AdObjective;
  tone: string;
  target_audience: string;
  variant_count: number;
  asset_count: number;
  platforms: AdPlatform[];
  created_at: string;
  updated_at: string;
}

export interface AdProjectDetail extends AdProjectSummary {
  product_description: string;
  price: string | null;
  promotion: string | null;
  variants: AdVariant[];
  assets: AdAsset[];
  usage: AIUsage;
}

export interface AdProjectInput {
  product_name: string;
  product_description: string;
  price?: string | null;
  promotion?: string | null;
  target_audience: string;
  objective: AdObjective;
  tone: string;
}

export interface AdVariantUpdate {
  headline?: string;
  caption?: string;
  description?: string;
  cta?: string;
  hashtags?: string[];
  script?: string | null;
}

export type SocialAccountStatus = "CONNECTED" | "NEEDS_REAUTH" | "DISCONNECTED" | "ERROR";

export interface SocialAccount {
  id: string;
  platform: AdPlatform;
  account_name: string;
  external_account_id: string;
  status: SocialAccountStatus;
  is_mock: boolean;
  last_error: string | null;
  last_health_check_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SocialAccountOverview {
  items: SocialAccount[];
  used: number;
  limit: number;
  remaining: number;
  provider_mode: string;
}

export interface ConnectStartResponse {
  authorize_url: string;
  is_mock: boolean;
  provider_mode: string;
  platform: AdPlatform;
}

export type PublishingStatus =
  | "SCHEDULED"
  | "PUBLISHING"
  | "PUBLISHED"
  | "FAILED"
  | "CANCELLED";

export type PublishingAttemptStatus = "SUCCESS" | "FAILED";

export interface PublishingAttempt {
  id: string;
  attempt_number: number;
  status: PublishingAttemptStatus;
  error: string | null;
  http_status: number | null;
  started_at: string;
  finished_at: string | null;
}

export interface PublishingAccountRef {
  id: string;
  account_name: string;
  platform: AdPlatform;
  is_mock: boolean;
}

export interface PublishingJob {
  id: string;
  platform: AdPlatform;
  status: PublishingStatus;
  scheduled_for: string;
  timezone: string;
  account: PublishingAccountRef;
  ad_project_id: string | null;
  ad_variant_id: string | null;
  headline: string;
  caption: string;
  description: string;
  cta: string;
  hashtags: string[];
  script: string | null;
  attempt_count: number;
  max_attempts: number;
  next_retry_at: string | null;
  external_post_id: string | null;
  last_error: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PublishingJobDetail extends PublishingJob {
  attempts: PublishingAttempt[];
}

export interface PublishingVariantOption {
  variant_id: string;
  project_id: string;
  product_name: string;
  platform: AdPlatform;
  headline: string;
  caption: string;
}

export interface PublishingOptions {
  variants: PublishingVariantOption[];
  accounts: SocialAccount[];
  timezone: string;
  provider_mode: string;
}

export interface PublishingJobInput {
  variant_id: string;
  social_account_ids: string[];
  scheduled_for: string;
  timezone?: string;
  idempotency_key?: string;
}

export type TrendCategory = "HASHTAG" | "TOPIC" | "PRODUCT" | "FORMAT";

export type TrendDirection = "RISING" | "STEADY" | "COOLING";

export interface TrendObservation {
  observed_at: string;
  score: number;
  growth_rate: number;
  engagement_signal: number;
  search_interest: number | null;
  data_points: number;
}

export interface TrendRecord {
  id: string;
  platform: AdPlatform;
  category: TrendCategory;
  name: string;
  country: string;
  region: string | null;
  direction: TrendDirection;
  score: number;
  growth_rate: number;
  engagement_signal: number;
  search_interest: number | null;
  consistency: number;
  relevance: number;
  confidence: number;
  data_points: number;
  age_days: number;
  source: string;
  is_mock: boolean;
  first_seen_at: string;
  last_seen_at: string;
}

export interface TrendDetail extends TrendRecord {
  observations: TrendObservation[];
}

export interface TrendOverview {
  items: TrendRecord[];
  total: number;
  provider_mode: string;
  last_refreshed_at: string | null;
  data_note: string;
}

export interface TrendRecommendation {
  trend: TrendRecord;
  reason: string;
  relevance_score: number;
  platform_connected: boolean;
}

export interface TrendRecommendationsResponse {
  items: TrendRecommendation[];
  generated_at: string;
  provider_mode: string;
  data_note: string;
}

export type MetricKind =
  | "REACH"
  | "IMPRESSIONS"
  | "VIEWS"
  | "LIKES"
  | "COMMENTS"
  | "SHARES"
  | "SAVES"
  | "CLICKS"
  | "CONVERSIONS";

export interface AnalyticsTotals {
  followers: number | null;
  audience_gained: number | null;
  reach: number | null;
  impressions: number | null;
  views: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  saves: number | null;
  clicks: number | null;
  conversions: number | null;
  engagements: number | null;
}

export interface DailyPoint {
  date: string;
  values: Record<string, number | null>;
}

export interface PlatformBreakdown {
  platform: AdPlatform;
  post_count: number;
  totals: AnalyticsTotals;
  engagement_rate: number | null;
}

export interface MetricAvailability {
  metric: MetricKind;
  available: boolean;
}

export interface AnalyticsOverview {
  organization_id: string;
  days: number;
  provider_mode: string;
  provider_name: string;
  is_mock: boolean;
  data_note: string;
  has_data: boolean;
  generated_at: string;
  totals: AnalyticsTotals;
  previous_totals: AnalyticsTotals;
  deltas: Record<string, number | null>;
  daily: DailyPoint[];
  platforms: PlatformBreakdown[];
  metric_availability: MetricAvailability[];
  last_ingested_at: string | null;
  published_posts: number;
  connected_accounts: number;
}

export interface PostPerformance {
  job_id: string;
  platform: AdPlatform;
  headline: string;
  account_name: string;
  published_at: string | null;
  engagements: number | null;
  reach: number | null;
  impressions: number | null;
  engagement_rate: number | null;
  metrics_available: MetricKind[];
  is_mock: boolean;
}

export interface PostPerformanceList {
  order: "top" | "bottom";
  items: PostPerformance[];
  data_note: string;
}

export type BestTimeBasis = "historical_performance" | "audience_activity" | "rule_of_thumb";

export interface BestTimeSlot {
  platform: AdPlatform;
  day_of_week: number;
  hour: number;
  score: number;
  sample_size: number;
  basis: BestTimeBasis;
  confidence: number;
}

export interface BestTimesResponse {
  timezone: string;
  data_sufficient: boolean;
  disclaimer: string;
  provider_mode: string;
  is_mock: boolean;
  slots: BestTimeSlot[];
}

export interface AudienceSlot {
  platform: AdPlatform;
  day_of_week: number;
  hour: number;
  score: number;
  sample_size: number;
  is_mock: boolean;
}

export interface PeakWindow {
  platform: AdPlatform;
  day_of_week: number;
  hour: number;
  score: number;
}

export interface AudienceActivityResponse {
  slots: AudienceSlot[];
  peaks: PeakWindow[];
  data_note: string;
}

export interface AnalyticsIngestResult {
  accounts_processed: number;
  posts_processed: number;
  snapshots_upserted: number;
  metrics_upserted: number;
  audience_slots_upserted: number;
  provider_mode: string;
  provider_name: string;
  is_mock: boolean;
  data_note: string;
  ingested_at: string;
}

export type AssistantRole = "USER" | "ASSISTANT";

export interface AssistantEvidence {
  label: string;
  value: string;
  source: string;
}

export interface AssistantMessage {
  id: string;
  role: AssistantRole;
  content: string;
  evidence: AssistantEvidence[];
  data_gaps: string[];
  suggested_actions: string[];
  provider: string;
  is_mock: boolean;
  created_at: string;
}

export interface AssistantReply {
  id: string;
  question: string;
  answer: string;
  evidence: AssistantEvidence[];
  data_gaps: string[];
  suggested_actions: string[];
  provider: string;
  is_mock: boolean;
  data_note: string;
  created_at: string;
}

export interface AssistantHistory {
  items: AssistantMessage[];
  provider_mode: string;
  provider_name: string;
  is_mock: boolean;
  data_note: string;
}

export interface AssistantSuggestions {
  items: string[];
}

export interface AssistantContextSummary {
  business_profile_complete: boolean;
  connected_platforms: AdPlatform[];
  trend_count: number;
  analytics_available: boolean;
  best_times_available: boolean;
  published_posts: number;
  campaign_count: number;
  data_gaps: string[];
  provider_name: string;
  is_mock: boolean;
  data_note: string;
}

export type SubscriptionStatus =
  | "ACTIVE"
  | "TRIALING"
  | "PAST_DUE"
  | "CANCELED"
  | "INCOMPLETE";

export type InvoiceStatus = "DRAFT" | "OPEN" | "PAID" | "VOID" | "UNCOLLECTIBLE";

export interface Invoice {
  id: string;
  number: string;
  plan: PlanTier;
  amount_cents: number;
  currency: string;
  status: InvoiceStatus;
  provider: string;
  external_ref: string | null;
  period_start: string;
  period_end: string | null;
  paid_at: string | null;
  line_items: Array<Record<string, unknown>>;
  created_at: string;
}

export interface BillingPlan {
  plan: PlanTier;
  label: string;
  price_cents: number;
  currency: string;
  business_profiles: number;
  team_members: number;
  social_accounts: number;
  ai_generations_per_month: number;
  trend_intelligence: boolean;
  advanced_analytics: boolean;
  report_export: boolean;
  ai_assistant: boolean;
  is_current: boolean;
}

export interface UsageCounter {
  used: number;
  limit: number;
  remaining: number;
}

export interface AIUsageCounter extends UsageCounter {
  period_start: string;
  resets_at: string;
}

export interface BillingUsage {
  business_profiles: UsageCounter;
  team_members: UsageCounter;
  social_accounts: UsageCounter;
  ai_generations: AIUsageCounter;
}

export interface BillingOverview {
  organization_id: string;
  organization_name: string;
  plan: PlanTier;
  plan_label: string;
  subscription_status: SubscriptionStatus;
  provider_mode: string;
  provider_name: string;
  is_mock: boolean;
  data_note: string;
  payment_note: string;
  current_period_start: string;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  can_manage: boolean;
  usage: BillingUsage;
  plans: BillingPlan[];
  invoices: Invoice[];
  invoice_count: number;
}

export interface BillingCheckoutResponse {
  plan: PlanTier;
  activated: boolean;
  amount_cents: number;
  currency: string;
  provider: string;
  is_mock: boolean;
  checkout_url: string | null;
  invoice: Invoice | null;
  message: string;
}

export type CampaignObjective = "AWARENESS" | "ENGAGEMENT" | "TRAFFIC" | "LEADS" | "SALES" | "CONVERSIONS";
export type CampaignStatus = "DRAFT" | "ACTIVE" | "PAUSED" | "COMPLETED";

export interface Campaign {
  id: string;
  name: string;
  objective: CampaignObjective;
  status: CampaignStatus;
  start_date: string;
  end_date: string;
  target_audience: string;
  product_summary: string | null;
  budget_cents: number | null;
  currency: string;
  notes: string | null;
  post_count: number;
  created_at: string;
  updated_at: string;
}

export interface CampaignPostRef {
  job_id: string;
  platform: AdPlatform;
  status: PublishingStatus;
  headline: string;
  scheduled_for: string;
  published_at: string | null;
}

export interface CampaignResults {
  totals: AnalyticsTotals;
  engagement_rate: number | null;
  posts_count: number;
  published_count: number;
  scheduled_count: number;
  failed_count: number;
  platforms: PlatformBreakdown[];
  data_note: string;
}

export interface CampaignDetail extends Campaign {
  posts: CampaignPostRef[];
  results: CampaignResults;
  paid_disclaimer: string;
}

export type NotificationType =
  | "PUBLISH_SUCCESS"
  | "PUBLISH_FAILED"
  | "UPCOMING_POST"
  | "ACCOUNT_DISCONNECTED"
  | "PERMISSION_EXPIRING"
  | "TREND_DISCOVERY"
  | "PERFORMANCE_MILESTONE"
  | "SUBSCRIPTION_EVENT";

export interface AppNotification {
  id: string;
  type: NotificationType;
  title: string;
  body: string;
  resource_type: string | null;
  resource_id: string | null;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
}

export interface NotificationList {
  items: AppNotification[];
  total: number;
  unread_count: number;
}
