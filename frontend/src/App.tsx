
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  ChevronDown,
  Clock3,
  ExternalLink,
  LayoutDashboard,
  Newspaper,
  RefreshCw,
  Search,
  SlidersHorizontal,
  TrendingDown,
  TrendingUp,
  Wallet,
} from "lucide-react";
import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { fetchNews, type NewsArticle } from "./services/api";
import { startNewsPolling } from "./services/newsPolling";
import { ExternalArticleLink } from "./components/ExternalArticleLink";
import NewsIntelligence from "./pages/NewsIntelligence";
import SentimentAnalysis from "./pages/SentimentAnalysis";
import Watchlist from "./pages/Watchlist";
import { Analytics } from '@vercel/analytics/react';

const COLORS = {
  positive: "#22C55E",
  negative: "#F87171",
  neutral: "#64748B",
};

type Page = "overview" | "news" | "sentiment" | "watchlist";

const pageDetails: Record<Page, { breadcrumb: string; title: string }> = {
  overview: { breadcrumb: "WORKSPACE / OVERVIEW", title: "Market Intelligence" },
  news: { breadcrumb: "WORKSPACE / NEWS INTELLIGENCE", title: "News Intelligence" },
  sentiment: { breadcrumb: "WORKSPACE / ARTICLE ANALYSIS", title: "Article Analysis" },
  watchlist: { breadcrumb: "WORKSPACE / WATCHLIST", title: "Watchlist" },
};

function App() {
  const [activePage, setActivePage] = useState<Page>("overview");
  const [articles, setArticles] = useState<NewsArticle[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [sentimentFilter, setSentimentFilter] = useState("all");
  const [tickerFilter, setTickerFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const loadNews = useCallback(async (refresh = false) => {
    if (refresh) setRefreshing(true);
    else setLoading(true);

    setError("");

    try {
      const response = await fetchNews({ limit: 100 });
      setArticles(response.articles);
      setLastUpdated(new Date());
    } catch {
      setError("Unable to connect to SignalScope API.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    return startNewsPolling(loadNews);
  }, [loadNews]);
  const total = articles.length;

  const positive = articles.filter(
    (a) => a.sentiment === "positive"
  ).length;

  const negative = articles.filter(
    (a) => a.sentiment === "negative"
  ).length;

  const neutral = articles.filter(
    (a) => a.sentiment === "neutral"
  ).length;

  const chartData = [
    { name: "Positive", value: positive, color: COLORS.positive },
    { name: "Negative", value: negative, color: COLORS.negative },
    { name: "Neutral", value: neutral, color: COLORS.neutral },
  ].filter((item) => item.value > 0);

  const tickers = useMemo(
    () => [...new Set(
      articles
        .map((a) => a.related_ticker)
        .filter((t): t is string => Boolean(t))
    )].sort(),
    [articles]
  );

  const filteredArticles = articles.filter((article) => {
    const matchesSentiment =
      sentimentFilter === "all" ||
      article.sentiment === sentimentFilter;

    const matchesTicker =
      tickerFilter === "all" ||
      article.related_ticker === tickerFilter;

    const matchesSearch =
      article.headline.toLowerCase().includes(search.toLowerCase()) ||
      article.source.toLowerCase().includes(search.toLowerCase());

    return matchesSentiment && matchesTicker && matchesSearch;
  });

  return (
    <>
      <Analytics />

      <div className="min-h-screen bg-[#070B12] text-slate-200">
      <div className="flex min-h-screen">

        {/* Sidebar */}
        <aside className="hidden w-64 shrink-0 border-r border-slate-800/80 bg-[#090F19] p-6 lg:flex lg:flex-col">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-cyan-400/10 p-2.5 text-cyan-400">
              <Activity size={23} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">
                SignalScope
              </h1>
              <p className="text-[10px] tracking-[0.2em] text-slate-500">
                MARKET INTELLIGENCE
              </p>
            </div>
          </div>

          <p className="mb-4 mt-12 text-[10px] font-semibold tracking-[0.2em] text-slate-600">
            WORKSPACE
          </p>

          <nav className="space-y-2">
            <SidebarItem icon={<LayoutDashboard size={18} />} label="Overview" active={activePage === "overview"} onClick={() => setActivePage("overview")} />
            <SidebarItem icon={<Newspaper size={18} />} label="News Intelligence" active={activePage === "news"} onClick={() => setActivePage("news")} />
            <SidebarItem icon={<BarChart3 size={18} />} label="Article Analysis" active={activePage === "sentiment"} onClick={() => setActivePage("sentiment")} />
            <SidebarItem icon={<Wallet size={18} />} label="Watchlist" active={activePage === "watchlist"} onClick={() => setActivePage("watchlist")} />
          </nav>

          
        </aside>

        {/* Main */}
        <main className="min-w-0 flex-1">
          <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 bg-[#070B12]/95 px-5 py-4 backdrop-blur-xl sm:px-8">
            <div>
              <p className="text-xs text-slate-500">{pageDetails[activePage].breadcrumb}</p>
              <h2 className="mt-1 text-lg font-semibold text-white">
                {pageDetails[activePage].title}
              </h2>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => loadNews(true)}
                disabled={refreshing}
                className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 transition hover:border-cyan-500 hover:text-cyan-400 disabled:opacity-50"
              >
                <div className="text-right">
  <p className="text-xs text-slate-500">
    DASHBOARD REFRESHED
  </p>
  <p className="text-sm text-slate-300">
    {lastUpdated
      ? lastUpdated.toLocaleTimeString()
      : "Waiting for data..."}
  </p>
</div>
                <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} />
                <span className="hidden sm:inline">Refresh</span>
              </button>
              
            </div>
          </header>

          <nav aria-label="Mobile workspace navigation" className="flex gap-1 overflow-x-auto border-b border-slate-800/80 bg-[#090F19] px-3 py-2 lg:hidden">
            <SidebarItem icon={<LayoutDashboard size={16} />} label="Overview" active={activePage === "overview"} compact onClick={() => setActivePage("overview")} />
            <SidebarItem icon={<Newspaper size={16} />} label="News" active={activePage === "news"} compact onClick={() => setActivePage("news")} />
            <SidebarItem icon={<BarChart3 size={16} />} label="Sentiment" active={activePage === "sentiment"} compact onClick={() => setActivePage("sentiment")} />
            <SidebarItem icon={<Wallet size={16} />} label="Watchlist" active={activePage === "watchlist"} compact onClick={() => setActivePage("watchlist")} />
          </nav>

          {activePage === "overview" ? <section className="mx-auto max-w-[1600px] space-y-8 p-5 sm:p-8">

            {/* Intro */}
            <div>
              <p className="text-sm text-cyan-400">GLOBAL MARKETS</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight text-white">
                Market Overview
              </h2>
              <p className="mt-2 text-sm text-slate-500">
                Financial news, sentiment signals and market intelligence in one place.
              </p>
            </div>

            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-400">
                {error}
                <button onClick={() => loadNews()} className="ml-3 underline">
                  Retry
                </button>
              </div>
            )}

            {/* Metrics */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                title="Total Articles"
                value={loading ? "—" : total}
                subtitle="Articles stored and analyzed"
                icon={<Newspaper size={19} />}
                color="cyan"
              />
              <MetricCard
                title="Positive Sentiment"
                value={loading ? "—" : positive}
                subtitle={total ? `${(positive / total * 100).toFixed(1)}% of articles` : "No data yet"}
                icon={<TrendingUp size={19} />}
                color="green"
              />
              <MetricCard
                title="Negative Sentiment"
                value={loading ? "—" : negative}
                subtitle={total ? `${(negative / total * 100).toFixed(1)}% of articles` : "No data yet"}
                icon={<TrendingDown size={19} />}
                color="red"
              />
              <MetricCard
                title="Neutral Sentiment"
                value={loading ? "—" : neutral}
                subtitle={total ? `${(neutral / total * 100).toFixed(1)}% of articles` : "No data yet"}
                icon={<Activity size={19} />}
                color="slate"
              />
            </div>

            {/* Analytics */}
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
              <div className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-6 xl:col-span-1">
                <div>
                  <h3 className="font-semibold text-white">Sentiment Distribution</h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Classification across available articles
                  </p>
                </div>

                {loading ? (
                  <div className="flex h-64 items-center justify-center text-sm text-slate-500">
                    Loading analytics...
                  </div>
                ) : total === 0 ? (
                  <div className="flex h-64 items-center justify-center text-sm text-slate-500">
                    No sentiment data available.
                  </div>
                ) : (
                  <>
                    <div className="relative h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={chartData}
                            dataKey="value"
                            nameKey="name"
                            innerRadius={72}
                            outerRadius={100}
                            paddingAngle={4}
                            stroke="none"
                          >
                            {chartData.map((entry) => (
                              <Cell key={entry.name} fill={entry.color} />
                            ))}
                          </Pie>
                          <Tooltip
                            contentStyle={{
                              background: "#111827",
                              border: "1px solid #334155",
                              borderRadius: "10px",
                              color: "#fff",
                            }}
                          />
                        </PieChart>
                      </ResponsiveContainer>
                      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                        <span className="text-3xl font-semibold text-white">{total}</span>
                        <span className="text-xs text-slate-500">Articles</span>
                      </div>
                    </div>
                    <div className="space-y-3">
                      {chartData.map((item) => (
                        <div key={item.name} className="flex items-center justify-between text-sm">
                          <div className="flex items-center gap-2">
                            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                            <span className="text-slate-400">{item.name}</span>
                          </div>
                          <span className="font-medium text-white">
                            {item.value} <span className="text-xs text-slate-500">({(item.value / total * 100).toFixed(1)}%)</span>
                          </span>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>

              {/* Market feed */}
              <div className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-6 xl:col-span-2">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-semibold text-white">Latest Market News</h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Latest stored and analyzed headlines
                    </p>
                  </div>
                  <span className="rounded-full border border-slate-700 px-3 py-1 text-xs text-cyan-400">
                    {total} Articles
                  </span>
                </div>

                <div className="mt-5 space-y-3">
                  {loading ? (
                    <p className="py-12 text-center text-sm text-slate-500">
                      Loading market news...
                    </p>
                  ) : articles.length === 0 ? (
                    <p className="py-12 text-center text-sm text-slate-500">
                      No articles available.
                    </p>
                  ) : (
                    articles.slice(0, 5).map((article) => (
                      <NewsItem key={article.article_id} article={article} />
                    ))
                  )}
                </div>
              </div>
            </div>

            {/* Full news table */}
            <div className="overflow-hidden rounded-2xl border border-slate-800/80 bg-[#0B121D]">
              <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 p-6">
                <div>
                  <h3 className="font-semibold text-white">News Intelligence</h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Explore and filter your financial news database
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <div className="flex items-center gap-2 rounded-lg border border-slate-700 px-3">
                    <Search size={15} className="text-slate-500" />
                    <input
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Search headlines..."
                      className="w-36 bg-transparent py-2 text-xs text-white outline-none placeholder:text-slate-600"
                    />
                  </div>

                  <div className="flex items-center gap-2 rounded-lg border border-slate-700 px-3">
                    <SlidersHorizontal size={14} className="text-slate-500" />
                    <select
                      value={sentimentFilter}
                      onChange={(e) => setSentimentFilter(e.target.value)}
                      className="bg-[#0B121D] py-2 text-xs text-slate-300 outline-none"
                    >
                      <option value="all">All sentiments</option>
                      <option value="positive">Positive</option>
                      <option value="negative">Negative</option>
                      <option value="neutral">Neutral</option>
                    </select>
                  </div>

                  <div className="flex items-center gap-2 rounded-lg border border-slate-700 px-3">
                    <select
                      value={tickerFilter}
                      onChange={(e) => setTickerFilter(e.target.value)}
                      className="bg-[#0B121D] py-2 text-xs text-slate-300 outline-none"
                    >
                      <option value="all">All tickers</option>
                      {tickers.map((ticker) => (
                        <option key={ticker} value={ticker}>{ticker}</option>
                      ))}
                    </select>
                    <ChevronDown size={13} className="text-slate-500" />
                  </div>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full min-w-[850px] text-left text-sm">
                  <thead className="bg-[#0D1725] text-xs uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-6 py-4">Headline</th>
                      <th className="px-6 py-4">Source</th>
                      <th className="px-6 py-4">Ticker</th>
                      <th className="px-6 py-4">Sentiment</th>
                      <th className="px-6 py-4">Confidence</th>
                      <th className="px-6 py-4">Published</th>
                      <th className="px-6 py-4">Ingested</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {filteredArticles.map((article) => (
                      <tr key={article.article_id} className="transition hover:bg-slate-800/20">
                        <td className="max-w-md px-6 py-4">
                          <ExternalArticleLink
                            href={article.article_url}
                            className="font-medium leading-relaxed text-slate-200 hover:text-cyan-400"
                          >
                            {article.headline}
                            <ExternalLink size={12} className="ml-2 inline text-slate-600" />
                          </ExternalArticleLink>
                        </td>
                        <td className="px-6 py-4 text-slate-400">{article.source}</td>
                        <td className="px-6 py-4">
                          <span className="rounded-md bg-cyan-400/10 px-2 py-1 text-xs text-cyan-300">
                            {article.related_ticker || "N/A"}
                          </span>
                        </td>
                        <td className="px-6 py-4">
                          <SentimentBadge sentiment={article.sentiment} />
                        </td>
                        <td className="px-6 py-4 text-slate-300">
                          {article.scores
                            ? `${(Math.max(article.scores.positive, article.scores.negative, article.scores.neutral) * 100).toFixed(1)}%`
                            : "N/A"}
                        </td>
                        <td className="whitespace-nowrap px-6 py-4 text-xs text-slate-500">
                          {article.published_at
                            ? new Date(article.published_at).toLocaleDateString()
                            : "N/A"}
                        </td>
                        <td className="whitespace-nowrap px-6 py-4 text-xs text-slate-500">
                          {new Date(article.ingested_at).toLocaleDateString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {!loading && filteredArticles.length === 0 && (
                  <p className="p-10 text-center text-sm text-slate-500">
                    No articles match these filters.
                  </p>
                )}
              </div>
              <div className="border-t border-slate-800 px-6 py-4 text-xs text-slate-500">
                Showing {filteredArticles.length} of {total} articles
              </div>
            </div>

            <footer className="flex flex-wrap items-center justify-between gap-3 pb-4 text-xs text-slate-600">
              <span>SignalScope · Financial Market Intelligence</span>
              <span className="flex items-center gap-2">
                <Clock3 size={13} /> Data from your connected news database
              </span>
            </footer>
          </section> : (
            <section className="mx-auto max-w-[1600px] p-5 sm:p-8">
              {activePage === "news" && <NewsIntelligence articles={articles} loading={loading} error={error} onRetry={() => loadNews()} />}
              {activePage === "sentiment" && <SentimentAnalysis articles={articles} loading={loading} error={error} onRetry={() => loadNews()} />}
              {activePage === "watchlist" && <Watchlist articles={articles} loading={loading} error={error} onRetry={() => loadNews()} />}
            </section>
          )}
        </main>
      </div>
          </div>
    </>
  );
}

function SidebarItem({
  icon,
  label,
  active = false,
  compact = false,
  onClick,
}: {
  icon: React.ReactNode;
  label: string;
  active?: boolean;
  compact?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex items-center gap-3 rounded-xl px-4 py-3 text-left text-sm transition ${compact ? "w-auto shrink-0 px-3 py-2 text-xs" : "w-full"} ${
        active
          ? "bg-cyan-400/10 text-cyan-400"
          : "text-slate-500 hover:bg-slate-800/50 hover:text-slate-200"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

function MetricCard({
  title,
  value,
  subtitle,
  icon,
  color,
}: {
  title: string;
  value: number | string;
  subtitle: string;
  icon: React.ReactNode;
  color: string;
}) {
  const colors: Record<string, string> = {
    cyan: "text-cyan-400 bg-cyan-400/10",
    green: "text-green-400 bg-green-400/10",
    red: "text-red-400 bg-red-400/10",
    slate: "text-slate-400 bg-slate-400/10",
  };

  return (
    <div className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5 transition hover:border-slate-700">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <div className={`rounded-lg p-2 ${colors[color]}`}>{icon}</div>
      </div>
      <p className="mt-5 text-3xl font-semibold tracking-tight text-white">{value}</p>
      <p className="mt-2 text-xs text-slate-500">{subtitle}</p>
    </div>
  );
}

function SentimentBadge({
  sentiment,
}: {
  sentiment: string | null;
}) {
  const style =
    sentiment === "positive"
      ? "bg-green-400/10 text-green-400"
      : sentiment === "negative"
      ? "bg-red-400/10 text-red-400"
      : "bg-slate-400/10 text-slate-400";

  return (
    <span className={`rounded-full px-3 py-1 text-xs font-medium capitalize ${style}`}>
      {sentiment || "Pending"}
    </span>
  );
}

function NewsItem({ article }: { article: NewsArticle }) {
  return (
    <ExternalArticleLink
      href={article.article_url}
      className="block rounded-xl border border-slate-800/70 bg-[#0D1725]/60 p-4 transition hover:border-cyan-500/40 hover:bg-[#0D1725]"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="line-clamp-2 text-sm font-medium leading-relaxed text-slate-200">
            {article.headline}
          </p>
          <p className="mt-2 text-xs text-slate-500">
            {article.source} · {article.related_ticker || "Market"}
          </p>
        </div>
        <SentimentBadge sentiment={article.sentiment} />
      </div>
    </ExternalArticleLink>
  );
}

export default App;
