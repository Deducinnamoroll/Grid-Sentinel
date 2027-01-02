// One colour per power source, used on every tab: gold is always solar, teal
// is always hydro. Mid-toned so each still shows on the dark panels.
export const SOURCE = {
  coal: '#85756b',
  lignite: '#a8988b',
  nuclear: '#b5638f',
  gas: '#8f74b8',
  hydro: '#3a8fa3',
  wind: '#9fd0c4',
  solar: '#f2b632',
  other: '#6f7f88',
  storage: '#e58a5b',
}

// The 15-minute SCADA series, stacked bottom to top: the steady sources first,
// then the ones that follow the weather.
export const DAY_SOURCES = [
  { key: 'thermal', label: 'Coal and lignite', color: SOURCE.coal },
  { key: 'nuclear', label: 'Nuclear', color: SOURCE.nuclear },
  { key: 'gas', label: 'Gas', color: SOURCE.gas },
  { key: 'others', label: 'Other', color: SOURCE.other },
  { key: 'hydro', label: 'Hydro', color: SOURCE.hydro },
  { key: 'wind', label: 'Wind', color: SOURCE.wind },
  { key: 'solar', label: 'Solar', color: SOURCE.solar },
  // Pumped hydro and batteries giving back stored energy. NLDC reports it from
  // 6 May 2026; a day without it has no such key and the band is left out.
  { key: 'storageOut', label: 'Storage', color: SOURCE.storage, optional: true },
]
