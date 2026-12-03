export function KpiCard({ title, value, subtitle, icon: Icon, trend }) {
  return (
    <div className="glass-card-hover p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-white">{value}</p>
        </div>
        {Icon && (
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/25 bg-cyan-500/15 text-cyan-300 backdrop-blur-sm">
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      {(subtitle || trend !== undefined) && (
        <div className="mt-3 flex items-center gap-2 text-xs text-slate-400">
          {trend !== undefined && (
            <span
              className={`font-semibold ${
                Number(trend) >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {Number(trend) >= 0 ? "+" : ""}
              {Number(trend).toFixed(1)}%
            </span>
          )}
          {subtitle && <span>{subtitle}</span>}
        </div>
      )}
    </div>
  );
}
