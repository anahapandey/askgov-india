export interface GovernmentBody {
  body_id: string;
  name: string;
  body_type: string;
  parent_body_id: string | null;
  official_url: string | null;
}

export interface Document {
  doc_id: string;
  sector: string;
  sub_category: string[];
  document_type: string;
  title: string;
  issuing_body_id: string | null;
  notification_no: string | null;
  date_notified: string | null;
  status: string;
  supersedes: string | null;
  superseded_by: string | null;
  official_source_url: string;
  summary: string;
  keywords_tags: string[] | null;
  last_verified_date: string;
  tier: string;
  cached_copy_url?: string | null;
  cache_status?: string;
}

export interface Activity {
  activity_id: string;
  title: string;
  description: string | null;
  sectors: string[];
}

export interface TopicBrief {
  brief_id: string;
  scope_type: string;
  scope_id: string;
  plain_summary: string;
  applicability: string;
  key_obligations: { obligation: string; source_doc_id: string; clause_ref: string }[];
  compliance_checklist: { item: string; source_doc_id: string; clause_ref: string }[];
  definitions: { term: string; definition: string; source_doc_id: string }[] | null;
  generated_from: string[];
  confidence_flag: string;
}

export interface SearchSource {
  doc_id: string;
  clause_ref: string | null;
  chunk_text: string;
  exact_figures: string | null;
  similarity: number;
  title?: string;
  official_source_url?: string;
  cached_copy_url?: string | null;
  status?: string;
  superseded_by?: string | null;
}

export interface SearchResult {
  answer: string;
  sources: SearchSource[];
  matchedActivity?: Activity | null;
}
