import { SectionCard, Empty } from './ui'
import { SOURCE } from '../lib/sources'
import { fmtMW, fmtNum, fmtPct } from '../lib/format'

const GEN_MIX = [
  { name: 'Coal', key: 'gen_coal_mu', color: SOURCE.coal },
  { name: 'Lignite', key: 'gen_lignite_mu', color: SOURCE.lignite },
  { name: 'Hydro', key: 'gen_hydro_mu', color: SOURCE.hydro },
  { name: 'Nuclear', key: 'gen_nuclear_mu', color: SOURCE.nuclear },
  { name: 'Gas', key: 'gen_gas_mu', color: SOURCE.gas },
  { name: 'Wind, solar and other renewables', key: 'gen_res_mu', color: SOURCE.solar },
]

function Figures({ rows }) {
  return (
    <dl className="divide-y divide-slate-700">
      {rows.map(([label, value, note]) => (
        <div key={label} className="flex items-baseline justify-between gap-6 py-2.5 first:pt-0">
          <dt className="text-[15px] text-slate-300">
            {label}
            {note && <span className="block text-sm text-slate-400">{note}</span>}
          </dt>
          <dd className="whitespace-nowrap font-display text-xl font-semibold tabular-nums text-slate-50">
            {value}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Mix({ latest }) {
  const total = latest.gen_total_mu || GEN_MIX.reduce((a, m) => a + (latest[m.key] || 0), 0)
  const parts = GEN_MIX.map((m) => ({
    ...m,
    mu: latest[m.key] || 0,
    pct: total ? ((latest[m.key] || 0) / total) * 100 : 0,
  })).filter((p) => p.pct > 0)
  return (
    <div className="flex gap-6">
      <div className="flex w-16 shrink-0 flex-col overflow-hidden rounded-lg" aria-hidden="true">
        {parts.map((p) => (
          <span key={p.key} style={{ flexGrow: p.pct, flexBasis: 0, background: p.color }} />
        ))}
      </div>
      <table className="w-full text-[15px]">
        <caption className="pb-2 text-left font-semibold text-slate-100">
          What generated it, in MU
        </caption>
        <tbody>
          {parts.map((p) => (
            <tr key={p.key} className="border-t border-slate-700">
              <th scope="row" className="py-2 text-left font-normal text-slate-300">
                <span
                  className="mr-2 inline-block h-2.5 w-2.5 rounded-sm"
                  style={{ background: p.color }}
                />
                {p.name}
              </th>
              <td className="py-2 text-right tabular-nums text-slate-100">{fmtNum(p.mu)}</td>
              <td className="w-20 py-2 text-right tabular-nums text-slate-400">
                {p.pct.toFixed(1)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function LiveStatus({ dailySlim, summary }) {
  if (!dailySlim.length) {
    return (
      <SectionCard title="The latest report" subtitle="NLDC's daily figures.">
        <Empty>No data available.</Empty>
      </SectionCard>
    )
  }

  const latest = dailySlim[dailySlim.length - 1]
  const prev = dailySlim.length > 1 ? dailySlim[dailySlim.length - 2] : null
  const demand = latest.max_demand_met_total_mw
  const change = prev ? Math.round(demand - prev.max_demand_met_total_mw) : null
  const inBand = 100 - (latest.freq_pct_below_499 ?? 0) - (latest.freq_pct_above_5005 ?? 0)
  const changeNote =
    change === null
      ? null
      : `${fmtNum(Math.abs(change))} MW ${change < 0 ? 'less' : 'more'} than the day before`
  const sentences = summary?.sentences ?? []

  return (
    <SectionCard
      title="The latest report"
      subtitle="NLDC's published figures for the day. They arrive once a day, not in real time."
    >
      <div className="grid gap-x-14 gap-y-9 lg:grid-cols-2 2xl:grid-cols-[1.15fr_1fr_1fr]">
        {sentences.length > 0 && (
          // A plain-English reading of the day (Pipeline/dashboard_insights.py).
          <div className="lg:col-span-2 2xl:col-span-1">
            <p className="font-display text-2xl font-medium leading-snug text-slate-50">
              {sentences[0]}
            </p>
            <p className="mt-3 max-w-3xl text-base leading-relaxed text-slate-300">
              {sentences.slice(1).join(' ')}
            </p>
          </div>
        )}
        <Figures
          rows={[
            ['Peak demand met', fmtMW(demand), changeNote],
            ['Renewable share of generation', fmtPct(latest.share_res_pct)],
            ['Time in the normal frequency band', fmtPct(inBand), '49.9 to 50.05 Hz'],
            [
              'Energy met in an average hour',
              fmtMW((latest.energy_met_total_mu * 1000) / 24),
              'Approximate',
            ],
          ]}
        />
        <Mix latest={latest} />
      </div>
    </SectionCard>
  )
}
