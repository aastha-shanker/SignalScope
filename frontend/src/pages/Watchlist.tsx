import { useEffect, useMemo, useState } from "react";
import { ExternalLink, Eye, Plus, Search, Trash2, X } from "lucide-react";
import { SUPPORTED_COMPANIES, SUPPORTED_TICKERS } from "../constants/market";
import type { NewsArticle } from "../services/api";
import { safeExternalUrl } from "../components/externalUrl";

const STORAGE_KEY = "signalscope.watchlist.v1";
type SentimentFilter = "all" | "positive" | "negative" | "neutral";

interface WatchlistProps {
  articles: NewsArticle[];
  loading: boolean;
  error?: string;
  onRetry: () => void;
}

function readWatchlist(): string[] {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    const parsed: unknown = stored ? JSON.parse(stored) : [];
    return Array.isArray(parsed)
      ? [...new Set(parsed.filter((ticker): ticker is string => typeof ticker === "string" && SUPPORTED_TICKERS.has(ticker)))]
      : [];
  } catch {
    return [];
  }
}

function formatPublishedAt(value: string | null) {
  if (!value || Number.isNaN(new Date(value).getTime())) return "Publication time unavailable";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function SentimentBadge({ sentiment }: { sentiment: NewsArticle["sentiment"] }) {
  const style = sentiment === "positive" ? "bg-green-400/10 text-green-400" : sentiment === "negative" ? "bg-red-400/10 text-red-400" : "bg-slate-400/10 text-slate-400";
  return <span className={`rounded-full px-2.5 py-1 text-xs font-medium capitalize ${style}`}>{sentiment ?? "Pending"}</span>;
}

function SummaryCard({ label, value, tone = "text-white" }: { label: string; value: number; tone?: string }) {
  return <div className="rounded-xl border border-slate-800 bg-[#0D1420] p-4"><p className="text-xs text-slate-500">{label}</p><p className={`mt-2 text-2xl font-semibold ${tone}`}>{value}</p></div>;
}

export default function Watchlist({ articles, loading, error, onRetry }: WatchlistProps) {
  const [watchlist, setWatchlist] = useState<string[]>(readWatchlist);
  const [isPickerOpen, setIsPickerOpen] = useState(false);
  const [companySearch, setCompanySearch] = useState("");
  const [selectedTicker, setSelectedTicker] = useState("all");
  const [sentiment, setSentiment] = useState<SentimentFilter>("all");

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(watchlist)); } catch { /* Retain the in-memory selection if storage is unavailable. */ }
  }, [watchlist]);

  const watchedArticles = useMemo(() => {
    const followed = new Set(watchlist);
    return articles.filter((article) => article.related_ticker !== null && followed.has(article.related_ticker)).sort((a, b) => {
      const aTime = a.published_at ? new Date(a.published_at).getTime() : 0;
      const bTime = b.published_at ? new Date(b.published_at).getTime() : 0;
      return bTime - aTime || b.article_id - a.article_id;
    });
  }, [articles, watchlist]);

  const counts = useMemo(() => ({
    positive: watchedArticles.filter(({ sentiment: itemSentiment }) => itemSentiment === "positive").length,
    negative: watchedArticles.filter(({ sentiment: itemSentiment }) => itemSentiment === "negative").length,
    neutral: watchedArticles.filter(({ sentiment: itemSentiment }) => itemSentiment === "neutral").length,
  }), [watchedArticles]);

  const feedArticles = watchedArticles
    .filter((article) => (selectedTicker === "all" || article.related_ticker === selectedTicker) && (sentiment === "all" || article.sentiment === sentiment))
    .map((article) => ({ ...article, article_url: safeExternalUrl(article.article_url) ?? undefined }));
  const matchingCompanies = SUPPORTED_COMPANIES.filter(({ ticker, name }) => {
    const query = companySearch.trim().toLowerCase();
    return !query || ticker.toLowerCase().includes(query) || name.toLowerCase().includes(query);
  });

  const addCompany = (ticker: string) => setWatchlist((current) => current.includes(ticker) ? current : [...current, ticker]);
  const removeCompany = (ticker: string) => {
    setWatchlist((current) => current.filter((item) => item !== ticker));
    if (selectedTicker === ticker) setSelectedTicker("all");
  };

  return <div className="space-y-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><div className="flex items-center gap-3"><Eye className="text-cyan-400" size={25} /><h2 className="text-2xl font-semibold text-white">Watchlist</h2></div><p className="mt-2 text-sm text-slate-500">Follow supported US companies and review their latest classified news.</p></div>
      <button type="button" onClick={() => setIsPickerOpen(true)} className="inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-cyan-300"><Plus size={17} /> Add company</button>
    </div>

    {error && <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-400">{error}<button type="button" onClick={onRetry} className="ml-3 underline">Retry</button></div>}

    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
      <SummaryCard label="Companies followed" value={watchlist.length} tone="text-cyan-400" /><SummaryCard label="Articles found" value={watchedArticles.length} /><SummaryCard label="Positive articles" value={counts.positive} tone="text-green-400" /><SummaryCard label="Negative articles" value={counts.negative} tone="text-red-400" /><SummaryCard label="Neutral articles" value={counts.neutral} tone="text-slate-400" />
    </div>

    {watchlist.length === 0 ? <div className="rounded-2xl border border-dashed border-slate-700 bg-[#0B121D] px-6 py-14 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-400"><Eye size={22} /></div><h3 className="mt-5 text-lg font-semibold text-white">Your watchlist is empty</h3><p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">Add companies from SignalScope's supported US market universe to see their stored news and FinBERT classifications here.</p><button type="button" onClick={() => setIsPickerOpen(true)} className="mt-6 inline-flex items-center gap-2 rounded-lg border border-cyan-500/60 px-4 py-2.5 text-sm font-medium text-cyan-400 transition hover:bg-cyan-400/10"><Plus size={17} /> Add company</button>
    </div> : <>
      <section className="overflow-hidden rounded-2xl border border-slate-800/80 bg-[#0B121D]">
        <div className="border-b border-slate-800 p-5"><h3 className="font-semibold text-white">Followed companies</h3><p className="mt-1 text-xs text-slate-500">Select a row to filter the news feed below.</p></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[780px] text-left text-sm"><thead className="bg-[#0D1725] text-xs uppercase tracking-wider text-slate-500"><tr><th className="px-5 py-3">Company</th><th className="px-5 py-3">Latest sentiment</th><th className="px-5 py-3">Articles</th><th className="px-5 py-3">Latest headline</th><th className="px-5 py-3">Published</th><th className="px-5 py-3"><span className="sr-only">Remove</span></th></tr></thead><tbody className="divide-y divide-slate-800/70">
          {watchlist.map((ticker) => {
            const company = SUPPORTED_COMPANIES.find((item) => item.ticker === ticker)!;
            const companyArticles = watchedArticles.filter((article) => article.related_ticker === ticker);
            const latest = companyArticles[0];
            return <tr key={ticker} tabIndex={0} onClick={() => setSelectedTicker(ticker)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") setSelectedTicker(ticker); }} className={`cursor-pointer transition hover:bg-slate-800/30 focus:bg-slate-800/30 focus:outline-none ${selectedTicker === ticker ? "bg-cyan-400/[0.04]" : ""}`}>
              <td className="px-5 py-4"><p className="font-medium text-white">{company.name}</p><p className="mt-1 text-xs text-cyan-400">{ticker}</p></td><td className="px-5 py-4">{latest ? <SentimentBadge sentiment={latest.sentiment} /> : <span className="text-xs text-slate-500">No recent news</span>}</td><td className="px-5 py-4 text-slate-300">{companyArticles.length}</td><td className="max-w-sm px-5 py-4 text-slate-300">{latest ? <span className="line-clamp-2">{latest.headline}</span> : <span className="text-slate-500">No recent news</span>}</td><td className="whitespace-nowrap px-5 py-4 text-xs text-slate-500">{latest ? formatPublishedAt(latest.published_at) : "—"}</td><td className="px-5 py-4"><button type="button" onClick={(event) => { event.stopPropagation(); removeCompany(ticker); }} className="rounded-lg p-2 text-slate-500 transition hover:bg-red-500/10 hover:text-red-400" aria-label={`Remove ${company.name} from watchlist`}><Trash2 size={16} /></button></td>
            </tr>;
          })}
        </tbody></table></div>
      </section>

      <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D]">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 p-5"><div><h3 className="font-semibold text-white">Watchlist news</h3><p className="mt-1 text-xs text-slate-500">Latest articles from the API's currently loaded result set.</p></div><div className="flex flex-wrap gap-2"><select value={selectedTicker} onChange={(event) => setSelectedTicker(event.target.value)} className="rounded-lg border border-slate-700 bg-[#070B12] px-3 py-2 text-xs text-slate-300 outline-none focus:border-cyan-500"><option value="all">All companies</option>{watchlist.map((ticker) => <option key={ticker} value={ticker}>{ticker}</option>)}</select>{(["all", "positive", "negative", "neutral"] as SentimentFilter[]).map((option) => <button key={option} type="button" onClick={() => setSentiment(option)} className={`rounded-lg border px-3 py-2 text-xs capitalize transition ${sentiment === option ? "border-cyan-400/60 bg-cyan-400/10 text-cyan-400" : "border-slate-700 text-slate-400 hover:text-slate-200"}`}>{option}</button>)}</div></div>
        <div className="divide-y divide-slate-800/70">{loading ? <p className="p-10 text-center text-sm text-slate-500">Loading watchlist news...</p> : feedArticles.length === 0 ? <p className="p-10 text-center text-sm text-slate-500">No matching news is available in the currently loaded articles.</p> : feedArticles.map((article) => <article key={article.article_id} className="flex flex-col gap-4 p-5 sm:flex-row sm:items-start sm:justify-between"><div className="min-w-0"><a href={article.article_url} target="_blank" rel="noopener noreferrer" className="font-medium leading-6 text-slate-200 transition hover:text-cyan-400">{article.headline}<ExternalLink size={12} className="ml-1.5 inline" /></a><p className="mt-2 text-xs text-slate-500">{article.source} · {article.related_ticker ?? "Market"} · {formatPublishedAt(article.published_at)}</p></div><SentimentBadge sentiment={article.sentiment} /></article>)}</div>
      </section>
    </>}

    {isPickerOpen && <div className="fixed inset-0 z-30 flex items-center justify-center bg-[#070B12]/80 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="company-picker-title"><div className="max-h-[80vh] w-full max-w-xl overflow-hidden rounded-2xl border border-slate-700 bg-[#0D1420] shadow-2xl"><div className="flex items-center justify-between border-b border-slate-800 p-5"><div><h3 id="company-picker-title" className="font-semibold text-white">Add a company</h3><p className="mt-1 text-xs text-slate-500">Choose from the 26 supported US companies.</p></div><button type="button" onClick={() => setIsPickerOpen(false)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white" aria-label="Close company picker"><X size={18} /></button></div><div className="border-b border-slate-800 p-4"><label className="relative block"><Search size={17} className="absolute left-3 top-3 text-slate-500" /><input autoFocus value={companySearch} onChange={(event) => setCompanySearch(event.target.value)} placeholder="Search ticker or company name..." className="w-full rounded-lg border border-slate-700 bg-[#070B12] py-2.5 pl-10 pr-4 text-sm text-white outline-none placeholder:text-slate-600 focus:border-cyan-500" /></label></div><div className="max-h-[48vh] overflow-y-auto p-2">{matchingCompanies.length === 0 ? <p className="p-8 text-center text-sm text-slate-500">No supported company matches that search.</p> : matchingCompanies.map((company) => { const added = watchlist.includes(company.ticker); return <div key={company.ticker} className="flex items-center justify-between gap-4 rounded-xl p-3 hover:bg-slate-800/50"><div><p className="font-medium text-slate-200">{company.name}</p><p className="mt-1 text-xs text-cyan-400">{company.ticker}</p></div><button type="button" disabled={added} onClick={() => addCompany(company.ticker)} className={`rounded-lg px-3 py-2 text-xs font-medium ${added ? "cursor-not-allowed border border-slate-700 text-slate-600" : "bg-cyan-400 text-slate-950 hover:bg-cyan-300"}`}>{added ? "Added" : "Add"}</button></div>; })}</div></div></div>}
  </div>;
}
