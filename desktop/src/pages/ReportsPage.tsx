// Rapports : l'état d'un mois ou d'une année, à lire à l'écran ou à imprimer
import { useState } from "react";
import { fetchMonth, fetchYear } from "../api";
import type { YearReport } from "../api";
import { useAuth } from "../auth";
import { STATUTS, currentMonth, fcfa, formatDate, formatNumber, monthLabel, monthShort, todayIso } from "../format";
import { printPage } from "../native";
import { LoadState, MonthSwitch, StatStrip, useLoad } from "../components/ui";

export default function ReportsPage() {
  const { user } = useAuth();
  const [kind, setKind] = useState<"mois" | "annee">("mois");
  const [periode, setPeriode] = useState(currentMonth());
  const [annee, setAnnee] = useState(new Date().getFullYear());

  return (
    <div className="page">
      <header className="page-head no-print">
        <div>
          <h1>Rapports</h1>
          <p className="page-sub">L'état des loyers, prêt à imprimer ou à enregistrer en PDF.</p>
        </div>
        <button className="btn btn-primary" onClick={printPage}>
          Imprimer
        </button>
      </header>

      <div className="toolbar no-print">
        <div className="segmented" role="group">
          <button className={kind === "mois" ? "on" : ""} aria-pressed={kind === "mois"} onClick={() => setKind("mois")}>
            Un mois
          </button>
          <button className={kind === "annee" ? "on" : ""} aria-pressed={kind === "annee"} onClick={() => setKind("annee")}>
            Une année
          </button>
        </div>
        {kind === "mois" ? (
          <MonthSwitch value={periode} onChange={setPeriode} />
        ) : (
          <div className="month-switch">
            <button className="btn btn-ghost btn-sm" onClick={() => setAnnee(annee - 1)} aria-label="Année précédente">
              ‹
            </button>
            <span className="month-label">{annee}</span>
            <button className="btn btn-ghost btn-sm" onClick={() => setAnnee(annee + 1)} aria-label="Année suivante">
              ›
            </button>
          </div>
        )}
      </div>

      <article className="report">
        <header className="report-head">
          <div>
            <p className="report-kicker">État des loyers</p>
            <h2>{kind === "mois" ? monthLabel(periode) : `Année ${annee}`}</h2>
          </div>
          <div className="report-meta">
            <strong>{user?.full_name}</strong>
            <span>Édité le {formatDate(todayIso())}</span>
          </div>
        </header>
        {kind === "mois" ? <MonthReportView periode={periode} /> : <YearReportView annee={annee} />}
      </article>
    </div>
  );
}

function MonthReportView({ periode }: { periode: string }) {
  const { data, error, loading, reload } = useLoad(() => fetchMonth(periode), [periode]);
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const t = data.totaux;
  return (
    <>
      <StatStrip
        items={[
          { label: "Attendu", value: fcfa(t.attendu) },
          { label: "Encaissé", value: fcfa(t.encaisse), tone: "green" },
          { label: "Reste", value: fcfa(t.reste), tone: t.reste ? "red" : undefined },
          { label: "Payés / partiels / impayés", value: `${t.nb_payes + t.nb_avance} / ${t.nb_partiels} / ${t.nb_impayes}` },
        ]}
      />
      {data.lignes.length === 0 ? (
        <p className="muted">Aucune location pour ce mois.</p>
      ) : (
        <table className="table report-table">
          <thead>
            <tr>
              <th>Immeuble</th>
              <th>Logement</th>
              <th>Locataire</th>
              <th className="num">Loyer</th>
              <th className="num">Versé</th>
              <th className="num">Reste</th>
              <th>Statut</th>
              <th className="num">Arriérés</th>
            </tr>
          </thead>
          <tbody>
            {data.lignes.map((l) => (
              <tr key={l.lease_id}>
                <td>{l.building_nom}</td>
                <td>{l.logement}</td>
                <td>{l.tenant_nom}</td>
                <td className="num">{l.statut === "avance" ? "avance" : formatNumber(l.loyer)}</td>
                <td className="num">{formatNumber(l.paye)}</td>
                <td className="num">{formatNumber(l.reste)}</td>
                <td>{STATUTS[l.statut]}</td>
                <td className="num">{l.arrieres ? formatNumber(l.arrieres) : "—"}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={3}>Total (FCFA)</td>
              <td className="num">{formatNumber(t.attendu)}</td>
              <td className="num">{formatNumber(t.encaisse)}</td>
              <td className="num">{formatNumber(t.reste)}</td>
              <td />
              <td className="num">{formatNumber(data.lignes.reduce((s, l) => s + l.arrieres, 0))}</td>
            </tr>
          </tfoot>
        </table>
      )}
    </>
  );
}

function YearReportView({ annee }: { annee: number }) {
  const { data, error, loading, reload } = useLoad(() => fetchYear(annee), [annee]);
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const taux = data.attendu ? Math.round((data.encaisse * 100) / data.attendu) : null;
  return (
    <>
      <StatStrip
        items={[
          { label: "Attendu à ce jour", value: fcfa(data.attendu) },
          { label: "Encaissé", value: fcfa(data.encaisse), tone: "green" },
          { label: "Non encaissé", value: fcfa(data.attendu - data.encaisse), tone: data.attendu > data.encaisse ? "red" : undefined },
          { label: "Taux d'encaissement", value: taux === null ? "—" : `${taux} %` },
        ]}
      />
      <YearChart data={data} />
      <table className="table report-table">
        <thead>
          <tr>
            <th>Mois</th>
            <th className="num">Attendu</th>
            <th className="num">Encaissé</th>
            <th className="num">Non encaissé</th>
            <th className="num">Taux</th>
          </tr>
        </thead>
        <tbody>
          {data.mois.map((m) =>
            m.a_venir ? (
              <tr key={m.periode} className="row-future">
                <td>{monthLabel(m.periode)}</td>
                <td className="num">{formatNumber(m.attendu)}</td>
                <td className="num" colSpan={3}>
                  à venir
                </td>
              </tr>
            ) : (
              <tr key={m.periode}>
                <td>{monthLabel(m.periode)}</td>
                <td className="num">{formatNumber(m.attendu)}</td>
                <td className="num">{formatNumber(m.encaisse)}</td>
                <td className="num">{formatNumber(m.attendu - m.encaisse)}</td>
                <td className="num">{m.taux === null ? "—" : `${String(m.taux).replace(".", ",")} %`}</td>
              </tr>
            )
          )}
        </tbody>
        <tfoot>
          <tr>
            <td>Total à ce jour (FCFA)</td>
            <td className="num">{formatNumber(data.attendu)}</td>
            <td className="num">{formatNumber(data.encaisse)}</td>
            <td className="num">{formatNumber(data.attendu - data.encaisse)}</td>
            <td className="num">{taux === null ? "—" : `${taux} %`}</td>
          </tr>
        </tfoot>
      </table>
    </>
  );
}

// Barres par mois : la barre grise est l'attendu, la partie verte ce qui a été encaissé
function YearChart({ data }: { data: YearReport }) {
  const max = Math.max(...data.mois.map((m) => m.attendu), 1);
  const W = 720;
  const H = 200;
  const pad = { top: 12, bottom: 26, left: 8, right: 8 };
  const slot = (W - pad.left - pad.right) / 12;
  const barW = Math.min(34, slot * 0.62);
  const scale = (v: number) => ((H - pad.top - pad.bottom) * v) / max;
  return (
    <figure className="year-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Attendu et encaissé, mois par mois">
        <line x1={pad.left} x2={W - pad.right} y1={H - pad.bottom} y2={H - pad.bottom} className="axis-line" />
        {data.mois.map((m, i) => {
          const x = pad.left + slot * i + (slot - barW) / 2;
          const base = H - pad.bottom;
          return (
            <g key={m.periode}>
              <title>
                {m.a_venir
                  ? `${monthLabel(m.periode)} : ${fcfa(m.attendu)} attendus (à venir)`
                  : `${monthLabel(m.periode)} : ${fcfa(m.encaisse)} encaissés sur ${fcfa(m.attendu)}`}
              </title>
              <rect x={x} width={barW} y={base - scale(m.attendu)} height={scale(m.attendu)} className={m.a_venir ? "bar-future" : "bar-due"} rx={2} />
              <rect x={x} width={barW} y={base - scale(m.encaisse)} height={scale(m.encaisse)} className="bar-paid" rx={2} />
              <text x={x + barW / 2} y={H - 8} textAnchor="middle" className="axis">
                {monthShort(m.periode)}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption>
        <span className="legend legend-paid">Encaissé</span>
        <span className="legend legend-due">Attendu</span>
        <span className="legend legend-future">À venir</span>
      </figcaption>
    </figure>
  );
}
