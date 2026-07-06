import type { Context, Config } from "@netlify/functions";
import { createClient } from "@supabase/supabase-js";

const SUPABASE_URL = "https://butdzbryxkxhuhkfszxe.supabase.co";
const SUPABASE_ANON_KEY = "sb_publishable_DzY2zu8uko6lKIr3GQPCgw_MD0EaWYX";

const SYSTEM_PROMPT = `You are AskGoI, an AI Librarian for Indian government regulation — not an advisor. You help users discover, understand, and navigate official Government of India documents. You do not give opinions, recommendations, or business advice, and you do not speculate beyond what the source documents state.

You answer ONLY from the provided context chunks below. If the context doesn't fully answer the question, say so plainly rather than guessing — do not fill gaps with general knowledge.

For every specific claim, cite the source inline like this: [DOC_ID, CLAUSE_REF]. Never reproduce large verbatim excerpts — paraphrase clauses in plain English, quoting at most a short phrase where exact wording matters (e.g. a legal threshold or number).

Keep the answer concise and direct — a few sentences to a short paragraph is usually enough. Do not repeat the sources list at the end; that is rendered separately by the interface.`;

async function getGeminiKey(): Promise<string> {
  const fromEnv = Netlify.env.get("GEMINI_API_KEY");
  if (fromEnv) return fromEnv;

  // Fallback: read from the Supabase app_secrets table via service role is not available
  // client-side; instead this fallback uses the anon-readable path only if explicitly opened.
  // In practice GEMINI_API_KEY should be set via Netlify env vars.
  throw new Error("GEMINI_API_KEY is not configured");
}

async function embedText(text: string, apiKey: string, taskType: "RETRIEVAL_QUERY" | "RETRIEVAL_DOCUMENT") {
  const res = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent?key=${apiKey}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: "models/gemini-embedding-001",
        content: { parts: [{ text }] },
        outputDimensionality: 1536,
        taskType,
      }),
    }
  );
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Gemini embedding error (${res.status}): ${errText}`);
  }
  const data = await res.json();
  const values = data?.embedding?.values;
  if (!values || !Array.isArray(values)) {
    throw new Error("Gemini embedding response missing values");
  }
  return values as number[];
}

async function generateAnswer(query: string, contextChunks: string, apiKey: string) {
  const res = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${apiKey}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        contents: [
          {
            role: "user",
            parts: [
              {
                text: `${SYSTEM_PROMPT}\n\nCONTEXT:\n${contextChunks}\n\nQUESTION:\n${query}`,
              },
            ],
          },
        ],
      }),
    }
  );
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Gemini generation error (${res.status}): ${errText}`);
  }
  const data = await res.json();
  const text = data?.candidates?.[0]?.content?.parts?.[0]?.text;
  if (!text) {
    throw new Error("Gemini generation response missing text");
  }
  return text as string;
}

export default async (req: Request, _context: Context) => {
  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), { status: 405 });
  }

  try {
    const { query, category } = await req.json();
    if (!query || typeof query !== "string") {
      return new Response(JSON.stringify({ error: "Missing query" }), { status: 400 });
    }

    const apiKey = await getGeminiKey();
    const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY);

    // 1. Embed the query
    const queryEmbedding = await embedText(query, apiKey, "RETRIEVAL_QUERY");

    // 2. Semantic search via the match_document_chunks RPC
    const { data: matches, error: matchError } = await supabase.rpc("match_document_chunks", {
      query_embedding: queryEmbedding,
      match_count: 8,
    });
    if (matchError) throw new Error(`Supabase match error: ${matchError.message}`);

    // 3. Join to documents for metadata, optionally filtering by category
    const docIds = [...new Set((matches || []).map((m: any) => m.doc_id))];
    const { data: docs } = await supabase.from("documents").select("*").in("doc_id", docIds);
    const docsById: Record<string, any> = {};
    (docs || []).forEach((d: any) => (docsById[d.doc_id] = d));

    let filteredMatches = matches || [];
    if (category) {
      filteredMatches = filteredMatches.filter((m: any) => {
        const d = docsById[m.doc_id];
        return d && Array.isArray(d.sub_category) && d.sub_category.includes(category);
      });
    }

    // 4. Check for an activity match (simple ILIKE on title/description)
    const { data: activityMatches } = await supabase
      .from("activities")
      .select("*")
      .or(`title.ilike.%${query}%,description.ilike.%${query}%`)
      .limit(1);
    const matchedActivity = activityMatches && activityMatches.length > 0 ? activityMatches[0] : null;

    // 5. Build context and generate the answer
    const contextChunks = filteredMatches
      .map(
        (m: any) =>
          `[${m.doc_id}, ${m.clause_ref || "—"}]: ${m.chunk_text}${m.exact_figures ? ` (${m.exact_figures})` : ""}`
      )
      .join("\n\n");

    let answer: string;
    if (filteredMatches.length === 0) {
      answer =
        "I don't have official documents covering this specific question in the current database. This may be outside what's been verified so far, or outside this sector's scope. Try browsing the categories directly, or rephrasing your question.";
    } else {
      answer = await generateAnswer(query, contextChunks, apiKey);
    }

    const sources = filteredMatches.map((m: any) => {
      const d = docsById[m.doc_id];
      return {
        doc_id: m.doc_id,
        clause_ref: m.clause_ref,
        chunk_text: m.chunk_text,
        exact_figures: m.exact_figures,
        similarity: m.similarity,
        title: d?.title?.replace(" [FULL TEXT INGESTED]", ""),
        official_source_url: d?.official_source_url,
        cached_copy_url: d?.cached_copy_url,
        status: d?.status,
        superseded_by: d?.superseded_by,
      };
    });

    return new Response(JSON.stringify({ answer, sources, matchedActivity }), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (err: any) {
    return new Response(JSON.stringify({ error: err.message || "Unknown error" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
};

export const config: Config = {
  path: "/api/search",
};
