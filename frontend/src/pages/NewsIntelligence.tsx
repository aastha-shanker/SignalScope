
import { useMemo, useState } from "react";
import { Search, Newspaper } from "lucide-react";
import { type NewsArticle } from "../services/api";
import { ExternalArticleLink } from "../components/ExternalArticleLink";

interface NewsIntelligenceProps {
  articles: NewsArticle[];
  loading: boolean;
  error?: string;
  onRetry: () => void;
}

export default function NewsIntelligence({
  articles,
  loading,
  error,
  onRetry,
}: NewsIntelligenceProps) {
  const [search, setSearch] = useState("");
  const [sentiment, setSentiment] = useState("all");
  const [ticker, setTicker] = useState("all");

  const filteredArticles = articles.filter((article) => {
    const matchesSearch =
      article.headline.toLowerCase().includes(search.toLowerCase()) ||
      article.source.toLowerCase().includes(search.toLowerCase());

    const matchesSentiment =
      sentiment === "all" || article.sentiment === sentiment;

    const matchesTicker =
      ticker === "all" || article.related_ticker === ticker;

    return matchesSearch && matchesSentiment && matchesTicker;
  });

  const tickers = useMemo(
    () => [...new Set(articles.map((article) => article.related_ticker).filter(Boolean))].sort(),
    [articles]
  );

  return (
    <div className="space-y-8">
      <div>
        <div className="flex items-center gap-3">
          <Newspaper className="text-cyan-400" size={25} />
          <h2 className="text-2xl font-semibold text-white">
            News Intelligence
          </h2>
        </div>
        <p className="mt-2 text-sm text-slate-500">
          Explore financial news analyzed by SignalScope's FinBERT engine.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-400">
          {error}
          <button onClick={onRetry} className="ml-3 underline">Retry</button>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-[#0D1420] p-5">
          <p className="text-sm text-slate-400">Total Articles</p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {articles.length}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0D1420] p-5">
          <p className="text-sm text-slate-400">Filtered Results</p>
          <p className="mt-2 text-3xl font-semibold text-cyan-400">
            {filteredArticles.length}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0D1420] p-5">
          <p className="text-sm text-slate-400">Tracked Tickers</p>
          <p className="mt-2 text-3xl font-semibold text-white">
            {tickers.length}
          </p>
        </div>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-[#0D1420] p-4 lg:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-3 text-slate-500" size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search headlines or sources..."
            className="w-full rounded-lg border border-slate-700 bg-[#070B12] py-2.5 pl-10 pr-4 text-sm text-white outline-none focus:border-cyan-500"
          />
        </div>

        <select
          value={sentiment}
          onChange={(e) => setSentiment(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#070B12] px-4 py-2.5 text-sm text-slate-300"
        >
          <option value="all">All Sentiments</option>
          <option value="positive">Positive</option>
          <option value="negative">Negative</option>
          <option value="neutral">Neutral</option>
        </select>

        <select
          value={ticker}
          onChange={(e) => setTicker(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#070B12] px-4 py-2.5 text-sm text-slate-300"
        >
          <option value="all">All Tickers</option>
          {tickers.map((item) => (
            <option key={item} value={item!}>{item}</option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-[#0D1420] text-slate-400">
            <tr>
              <th className="px-5 py-4">Headline</th>
              <th className="px-5 py-4">Source</th>
              <th className="px-5 py-4">Ticker</th>
              <th className="px-5 py-4">Sentiment</th>
              <th className="px-5 py-4">Confidence</th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-800">
            {filteredArticles.map((article) => (
              <tr key={article.article_id} className="hover:bg-[#0D1420]">
                <td className="max-w-md px-5 py-4">
                  <ExternalArticleLink
                    href={article.article_url}
                    className="font-medium text-slate-200 hover:text-cyan-400"
                  >
                    {article.headline}
                  </ExternalArticleLink>
                </td>
                <td className="px-5 py-4 text-slate-400">{article.source}</td>
                <td className="px-5 py-4 text-cyan-300">
                  {article.related_ticker || "N/A"}
                </td>
                <td className="px-5 py-4">
                  <span className="rounded-full bg-slate-800 px-3 py-1 text-xs">
                    {article.sentiment || "Pending"}
                  </span>
                </td>
                <td className="px-5 py-4 text-slate-300">
                  {article.scores
                    ? `${(Math.max(
                        article.scores.positive,
                        article.scores.negative,
                        article.scores.neutral
                      ) * 100).toFixed(1)}%`
                    : "N/A"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {loading && (
          <p className="p-8 text-center text-cyan-400">Loading articles...</p>
        )}

        {!loading && filteredArticles.length === 0 && (
          <p className="p-8 text-center text-slate-500">
            No matching articles found.
          </p>
        )}
      </div>
    </div>
  );
}
