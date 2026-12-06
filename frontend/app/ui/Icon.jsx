const paths={
  logo: <><path d="M3 18h4c4 0 4-13 9-13h5M3 12h5c5 0 5 7 10 7h3"/><circle cx="3" cy="18" r="1"/><circle cx="21" cy="5" r="1"/></>,
  overview: <><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></>,
  playground: <><path d="m8 4 12 8-12 8z"/></>,
  compare: <><path d="M3 7h16m-4-4 4 4-4 4M21 17H5m4-4-4 4 4 4"/></>,
  documents: <><path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8M8 17h6"/></>,
  analytics: <><path d="M3 4v16h18M7 16v-4m5 4V7m5 9v-7"/></>,
  benchmarks: <><path d="M5 22V3m0 1c5-5 9 5 15 0v10c-6 5-10-5-15 0"/></>,
  history: <><circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/></>,
  architecture: <><rect x="8" y="2" width="8" height="5"/><path d="M12 7v5H5v4m7-4h7v4"/><rect x="2" y="16" width="6" height="5"/><rect x="16" y="16" width="6" height="5"/></>,
  settings: <><path d="M3 6h8m5 0h5M3 12h2m5 0h11M3 18h11m5 0h2"/><circle cx="13.5" cy="6" r="2.5"/><circle cx="7.5" cy="12" r="2.5"/><circle cx="16.5" cy="18" r="2.5"/></>,
  sun: <><circle cx="12" cy="12" r="4"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2"/></>,
  moon: <><path d="M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z"/></>,
  system: <><rect x="2" y="4" width="20" height="13" rx="1"/><path d="M8 21h8m-4-4v4"/></>,
  menu: <><path d="M3 6h18M3 12h18M3 18h18"/></>,
  rail: <><rect x="3" y="4" width="18" height="16" rx="1"/><path d="M9 4v16"/></>,
  arrow: <><path d="M4 12h15m-6-6 6 6-6 6"/></>,
};
export default function Icon({name}){
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}
