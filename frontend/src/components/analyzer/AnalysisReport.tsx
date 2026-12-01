import { AlertTriangle, Building2, Lightbulb, TrendingDown, TrendingUp } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { AnalysisResult } from "../../services/analysisApi";

const badge = (s: string | null) =>
  s === "positive"
    ? "bg-green-400/10 text-green-400"
    : s === "negative"
      ? "bg-red-400/10 text-red-400"
      : s === "neutral"
        ? "bg-slate-400/10 text-slate-400"
        : "bg-amber-400/10 text-amber-400";

export function AnalysisReport({ data }: { data: AnalysisResult }) {
  const sentimentAvailable = data.sentiment_available !== false && data.overall !== null;
  const overall = data.overall;

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-6">
        <p className="text-xs uppercase tracking-[.18em] text-cyan-400">Article intelligence report</p>
        <h3 className="mt-2 text-xl font-semibold text-white">{data.title}</h3>
        <p className="mt-4 max-w-4xl leading-7 text-slate-300">{data.summary}</p>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">What happened</p>
            <p className="mt-2 text-sm text-slate-300">{data.what_happened}</p>
          </div>
          <div>
            <p className="text-xs font-medium uppercase text-slate-500">Why it matters</p>
            <p className="mt-2 text-sm text-slate-300">{data.why_it_matters}</p>
          </div>
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-2">
        <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
          <h3 className="font-semibold text-white">Overall sentiment</h3>
          {sentimentAvailable && overall ? (
            <div className="mt-4 flex flex-col gap-4 sm:flex-row">
              <div className="relative h-48 w-full sm:w-52">
                <ResponsiveContainer>
                  <PieChart>
                    <Pie data={data.chart} dataKey="value" innerRadius={50} outerRadius={74} stroke="none">
                      {data.chart.map((x) => (
                        <Cell key={x.name} fill={x.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex-1">
                <span className={`rounded-full px-3 py-1 text-sm font-medium capitalize ${badge(overall.sentiment)}`}>
                  {overall.sentiment}
                </span>
                <p className="mt-3 text-2xl font-semibold text-white">{(overall.confidence * 100).toFixed(1)}%</p>
                <p className="text-xs text-slate-500">Model confidence</p>
                {Object.entries(overall.scores).map(([name, value]) => (
                  <div key={name} className="mt-3">
                    <div className="flex justify-between text-xs text-slate-400">
                      <span className="capitalize">{name}</span>
                      <span>{(value * 100).toFixed(1)}%</span>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-slate-800">
                      <div
                        className="h-2 rounded-full"
                        style={{
                          width: `${value * 100}%`,
                          backgroundColor: name === "positive" ? "#22C55E" : name === "negative" ? "#F87171" : "#64748B",
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="mt-4 rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-sm text-amber-300">
              <p className="flex items-center gap-2 font-medium">
                <AlertTriangle size={16} className="shrink-0" />
                Sentiment unavailable
              </p>
              <p className="mt-2 text-xs leading-5 text-slate-400">
                {data.sentiment_error || "Remote FinBERT inference is currently unavailable. No sentiment scores or charts were fabricated."}
              </p>
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
          <h3 className="font-semibold text-white">Key takeaways</h3>
          <ul className="mt-4 space-y-3">
            {data.takeaways.map((item, i) => (
              <li key={i} className="flex gap-3 text-sm leading-6 text-slate-300">
                <Lightbulb size={16} className="mt-1 shrink-0 text-cyan-400" />
                {item}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
          <h3 className="font-semibold text-white">Financial figures mentioned</h3>
          {data.metrics.length ? (
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {data.metrics.map((x, i) => (
                <div key={i} className="rounded-xl border border-slate-800 bg-[#0D1420] p-3">
                  <p className="font-semibold text-cyan-400">{x.value}</p>
                  <p className="mt-1 line-clamp-3 text-xs leading-5 text-slate-500">{x.context}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-500">No explicit financial figures were found; no numeric chart was generated.</p>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
          <h3 className="font-semibold text-white">Companies and entities</h3>
          {data.entities.length ? (
            <div className="mt-4 space-y-3">
              {data.entities.map((x) => (
                <div key={x.ticker} className="rounded-xl border border-slate-800 p-3">
                  <p className="flex items-center gap-2 font-medium text-white">
                    <Building2 size={15} className="text-cyan-400" />
                    {x.name} <span className="text-xs text-cyan-400">{x.ticker}</span>
                  </p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">{x.context}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-500">No companies from SignalScope’s supported ticker universe were identified.</p>
          )}
        </section>
      </div>

      <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
        <h3 className="font-semibold text-white">Sentence-level sentiment</h3>
        <div className="mt-4 space-y-2">
          {data.sentences.map((x, i) => (
            <details key={i} className="rounded-xl border border-slate-800 bg-[#0D1420] p-4">
              <summary className="cursor-pointer list-none text-sm text-slate-300">
                <span className={`mr-2 rounded-full px-2 py-1 text-xs capitalize ${badge(x.sentiment)}`}>
                  {x.sentiment ?? "Unavailable"}
                </span>
                {x.text}
              </summary>
              {x.scores ? (
                <div className="mt-3 grid grid-cols-3 gap-2 text-xs text-slate-500">
                  {Object.entries(x.scores).map(([k, v]) => (
                    <span key={k} className="capitalize">
                      {k}: {(v * 100).toFixed(1)}%
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-xs text-slate-500">Sentiment scores were unavailable for this sentence.</p>
              )}
            </details>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-800/80 bg-[#0B121D] p-5">
        <h3 className="font-semibold text-white">Market implications and risks</h3>
        <p className="mt-1 text-xs text-slate-500">AI-generated interpretation from the article; not investment advice.</p>
        <div className="mt-4 grid gap-5 md:grid-cols-2">
          <div>
            <p className="flex gap-2 font-medium text-green-400">
              <TrendingUp size={17} />
              Positive developments
            </p>
            {!sentimentAvailable ? (
              <p className="mt-3 text-sm text-slate-500">Unavailable while remote FinBERT inference is offline.</p>
            ) : data.positive_factors.length ? (
              <ul className="mt-3 space-y-2 text-sm text-slate-400">
                {data.positive_factors.map((x, i) => (
                  <li key={i}>{x}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-slate-500">No positively classified developments identified.</p>
            )}
          </div>
          <div>
            <p className="flex gap-2 font-medium text-red-400">
              <TrendingDown size={17} />
              Risks and uncertainties
            </p>
            {!sentimentAvailable ? (
              <p className="mt-3 text-sm text-slate-500">Unavailable while remote FinBERT inference is offline.</p>
            ) : data.risks.length ? (
              <ul className="mt-3 space-y-2 text-sm text-slate-400">
                {data.risks.map((x, i) => (
                  <li key={i}>{x}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-slate-500">No negatively classified developments identified.</p>
            )}
          </div>
        </div>
        <div className="mt-5 border-t border-slate-800 pt-4">
          <p className="text-xs text-slate-500">{data.limitations.join(" ")}</p>
        </div>
      </section>
    </div>
  );
}
