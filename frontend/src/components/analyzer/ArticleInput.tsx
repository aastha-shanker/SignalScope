import { FileText, Search, X } from "lucide-react";
import { useState } from "react";
import type { NewsArticle } from "../../services/api";

export function ArticleInput({ articles, busy, onAnalyze }: { articles: NewsArticle[]; busy: boolean; onAnalyze: (data: { text?: string; url?: string; article_id?: number }) => void }) {
  const [mode, setMode] = useState<"text" | "url" | "database">("text");
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [id, setId] = useState("");
  const [error, setError] = useState("");

  const submit = () => {
    const data = mode === "text" ? { text: text.trim() } : mode === "url" ? { url: url.trim() } : { article_id: Number(id) };
    if ((mode === "text" && data.text!.length < 20) || (mode === "url" && !/^https?:\/\/[^\s/$.?#][^\s]*$/i.test(url.trim())) || (mode === "database" && !id)) {
      setError(mode === "text" ? "Paste at least 20 characters of article text." : mode === "url" ? "Enter a valid HTTP or HTTPS news URL." : "Select a stored article.");
      return;
    }
    setError("");
    onAnalyze(data);
  };

  return <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5 sm:p-6">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h3 className="font-semibold text-white">Analyze a financial article</h3>
        <p className="mt-1 text-sm text-slate-500">Paste text, securely analyze a news URL, or select a stored headline.</p>
      </div>
      <div className="flex rounded-lg border border-slate-700 p-1 text-xs">
        {(["text", "url", "database"] as const).map((item) => <button key={item} type="button" onClick={() => setMode(item)} className={`rounded-md px-3 py-2 capitalize ${mode === item ? "bg-cyan-400/10 text-cyan-400" : "text-slate-500 hover:text-white"}`}>{item === "database" ? "News database" : item === "url" ? "News URL" : "Text"}</button>)}
      </div>
    </div>
    {mode === "text" ? <>
      <textarea value={text} onChange={(event) => setText(event.target.value)} maxLength={50000} rows={9} placeholder="Paste a financial news article or market statement…" className="mt-5 w-full rounded-xl border border-slate-700 bg-[#070B12] p-4 text-sm text-white outline-none placeholder:text-slate-600 focus:border-cyan-500" />
      <div className="mt-2 flex justify-between text-xs text-slate-500"><span>{text.length}/50,000 characters</span><button type="button" onClick={() => setText("")} className="inline-flex items-center gap-1 hover:text-cyan-400"><X size={13} /> Clear</button></div>
    </> : mode === "url" ? <div className="mt-5"><label className="text-sm text-slate-300" htmlFor="article-url">News article URL</label><input id="article-url" type="url" value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://publisher.example/article" className="mt-2 w-full rounded-xl border border-slate-700 bg-[#070B12] p-3 text-sm text-white outline-none placeholder:text-slate-600 focus:border-cyan-500" /><p className="mt-2 text-xs text-slate-500">The backend validates the destination and extracts readable HTML. It never fetches URLs from your browser.</p></div> : <div className="mt-5">
      <label className="flex items-center gap-2 rounded-xl border border-slate-700 bg-[#070B12] px-4"><Search size={17} className="text-slate-500" /><select value={id} onChange={(event) => setId(event.target.value)} className="w-full bg-transparent py-3 text-sm text-white outline-none"><option value="">Select a stored article…</option>{articles.map((article) => <option key={article.article_id} value={article.article_id}>{article.related_ticker ? `${article.related_ticker} — ` : ""}{article.headline}</option>)}</select></label>
      <p className="mt-2 text-xs text-slate-500">Stored news records contain headlines, not article bodies; headline-only analysis will be used.</p>
    </div>}
    {error && <p role="alert" className="mt-3 text-sm text-red-400">{error}</p>}
    <button type="button" disabled={busy} onClick={submit} className="mt-5 inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 disabled:opacity-50"><FileText size={17} />{busy ? "Processing article…" : "Analyze article"}</button>
  </section>;
}
