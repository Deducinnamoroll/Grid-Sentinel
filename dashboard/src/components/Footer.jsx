const REPO = 'https://github.com/Deducinnamoroll/Grid-Sentinel'

function Link({ href, children }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="text-slate-300 underline decoration-white/20 underline-offset-2 hover:text-sky-300 hover:decoration-sky-300/50"
    >
      {children}
    </a>
  )
}

function Column({ title, children }) {
  return (
    <div className="min-w-0">
      <div className="mb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
        {title}
      </div>
      <div className="space-y-1.5">{children}</div>
    </div>
  )
}

export default function Footer() {
  return (
    <footer className="mt-4 rounded-3xl border border-white/5 bg-[#0d1016]/60 px-6 py-5 text-xs leading-relaxed text-slate-500 sm:px-8">
      <div className="grid gap-5 sm:grid-cols-3 sm:gap-8">
        <Column title="About">
          <p>
            Tracks India's national grid from NLDC's daily reports, with forecasts scored against
            what actually happened. An independent student project, not affiliated with Grid-India;
            figures are as reported and can be revised.
          </p>
          <p>
            <Link href={REPO}>Source code on GitHub</Link>
          </p>
        </Column>
        <Column title="Data">
          <p>
            <Link href="https://grid-india.in/en/reports/daily-psp-report">
              NLDC / Grid-India daily PSP reports
            </Link>
            : daily, 15-minute and state-level figures behind every chart.
          </p>
          <p>
            Weather data by <Link href="https://open-meteo.com/">Open-Meteo.com</Link> (CC BY 4.0):
            daily weather and day-ahead weather forecasts for 23 states, used by the demand
            forecast.
          </p>
          <p>
            <Link href="https://npp.gov.in/publishedReports">
              CEA reports on the National Power Portal
            </Link>
            : coal stock, forced outages and hydro reservoir levels, for what goes with unserved
            energy.
          </p>
          <p>
            <Link href="https://grid-india.in/en/operations/demand-forecast-error-daily">
              Grid-India forecast error notes
            </Link>
            : the operator's own day-ahead forecast error, the benchmark for ours.
          </p>
          <p>
            <Link href="https://github.com/vacanza/holidays">python-holidays</Link>: India's
            gazetted holidays for the forecast's holiday correction.
          </p>
          <p>
            <Link href="https://github.com/VictorCazanave/svg-maps/tree/master/packages/india">
              @svg-maps/india
            </Link>{' '}
            by Victor Cazanave (CC BY 4.0): state outlines for the map.
          </p>
          <p>
            <Link href="https://www.kaggle.com/datasets/halcyonvector/india-power-grid-nldc-daily-psp-reports">
              Kaggle dataset
            </Link>
            : the cleaned data this page is built from, updated daily.
          </p>
        </Column>
        <Column title="References">
          <p>
            <Link href="https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html">
              Ke et al. (2017), LightGBM
            </Link>
            : the model behind the demand forecasts and risk scores.
          </p>
          <p>
            <Link href="https://scikit-learn.org/stable/modules/calibration.html">
              Probability calibration (Platt scaling)
            </Link>
            : how risk scores are turned into event rates.
          </p>
          <p>
            <Link href="https://arxiv.org/abs/2107.07511">
              Angelopoulos and Bates (2021), conformal prediction
            </Link>
            : how the forecast's 80% range is set.
          </p>
        </Column>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-y-1 border-t border-white/5 pt-4 text-slate-500">
        <span>
          Built by <strong className="font-semibold text-slate-300">Sagnik</strong> (
          <Link href="https://github.com/HalcyonVector">@HalcyonVector</Link>) and{' '}
          <strong className="font-semibold text-slate-300">Abhirami</strong> (
          <Link href="https://github.com/menaegerie">@menaegerie</Link>)
        </span>
        {/* On a phone the links take their own line, so no separator dot is
            left dangling at the start of it. */}
        <span className="mx-2.5 hidden text-slate-600 sm:inline" aria-hidden="true">
          ·
        </span>
        <span className="w-full sm:w-auto">
          <Link href={REPO}>Repository</Link>
          <span className="mx-2.5 text-slate-600" aria-hidden="true">
            ·
          </span>
          <Link href={`${REPO}/blob/main/LICENSE`}>MIT License</Link>
        </span>
      </div>
    </footer>
  )
}
