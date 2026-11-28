import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchPropertyStats } from "../api";
import type { DailyPoint } from "../api";
import BarChart from "../components/BarChart";
import Funnel from "../components/Funnel";
import PropertiesTable from "../components/PropertiesTable";
import { PeriodSwitch, StatStrip } from "../components/ui";
import { useOwnerData } from "../data";
import { formatNumber, formatPercent } from "../format";

// Additionne les chiffres de tous les biens, jour par jour
function mergeDaily(series: DailyPoint[][]): DailyPoint[] {
  const byDate = new Map<string, DailyPoint>();
  series.flat().forEach((d) => {
    const cur = byDate.get(d.date) ?? { date: d.date, views: 0, contacts: 0 };
    cur.views += d.views;
    cur.contacts += d.contacts;
    byDate.set(d.date, cur);
  });
  return [...byDate.values()].sort((a, b) => a.date.localeCompare(b.date));
}

export default function DashboardPage() {
  const { properties, stats, byId, error } = useOwnerData();
  const [days, setDays] = useState(30);
  const [daily, setDaily] = useState<DailyPoint[] | null>(null);

  useEffect(() => {
    if (!properties) return;
    let cancelled = false;
    setDaily(null);
    Promise.all(properties.map((p) => fetchPropertyStats(p.id, days).then((s) => s.daily)))
      .then((series) => !cancelled && setDaily(mergeDaily(series)))
      .catch(() => !cancelled && setDaily([]));
    return () => {
      cancelled = true;
    };
  }, [properties, days]);

  if (error) {
    return (
      <div className="empty">
        <h2>Impossible de charger vos chiffres</h2>
        <p>{error}</p>
        <button className="btn btn-primary" onClick={() => window.location.reload()}>
          Réessayer
        </button>
      </div>
    );
  }
  if (!properties || !stats) return <p className="loading">Chargement…</p>;

  if (properties.length === 0) {
    return (
      <div className="page">
        <header className="page-head">
          <h1>Vue d'ensemble</h1>
        </header>
        <div className="empty">
          <h2>Aucun bien publié</h2>
          <p>Ajoutez votre premier bien pour voir ici ses vues, ses favoris et ses contacts.</p>
          <Link to="/biens/nouveau" className="btn btn-primary">
            Ajouter un bien
          </Link>
        </div>
      </div>
    );
  }

  const t = stats.totals;
  const online = properties.filter((p) => p.disponible).length;
  const periodViews = daily?.reduce((s, d) => s + d.views, 0) ?? 0;
  const periodContacts = daily?.reduce((s, d) => s + d.contacts, 0) ?? 0;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Vue d'ensemble</h1>
          <p className="page-sub">
            {online} bien{online > 1 ? "s" : ""} en ligne sur {properties.length}
          </p>
        </div>
      </header>

      <section>
        <h2 className="section-title">Depuis la publication de vos annonces</h2>
        <StatStrip
          items={[
            { label: "Vues", value: formatNumber(t.views), hint: "Ouvertures de vos annonces" },
            { label: "Visiteurs", value: formatNumber(t.unique_views), hint: "Personnes différentes" },
            { label: "Favoris", value: formatNumber(t.favorites), hint: "Mises en favori" },
            { label: "Contacts", value: formatNumber(t.contacts), hint: "Appuis sur Appeler ou WhatsApp" },
            { label: "Conversion", value: formatPercent(t.conversion_rate), hint: "Visiteurs qui vous ont contacté" },
          ]}
        />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Activité par jour</h2>
          <PeriodSwitch value={days} onChange={setDays} />
        </div>
        {daily ? (
          <div className="charts">
            <div>
              <h3>
                Vues <span>{formatNumber(periodViews)} sur {days} jours</span>
              </h3>
              <BarChart data={daily.map((d) => ({ date: d.date, value: d.views }))} unit={["vue", "vues"]} tone="views" />
            </div>
            <div>
              <h3>
                Contacts <span>{formatNumber(periodContacts)} sur {days} jours</span>
              </h3>
              <BarChart
                data={daily.map((d) => ({ date: d.date, value: d.contacts }))}
                unit={["contact", "contacts"]}
                tone="contacts"
                height={130}
              />
            </div>
          </div>
        ) : (
          <p className="loading">Chargement…</p>
        )}
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>De la vue au contact</h2>
        </div>
        <Funnel stats={t} />
      </section>

      <section>
        <div className="panel-head">
          <h2 className="section-title">Chiffres par bien</h2>
          <Link to="/biens">Gérer mes biens</Link>
        </div>
        <PropertiesTable properties={properties} stats={byId} />
      </section>
    </div>
  );
}
