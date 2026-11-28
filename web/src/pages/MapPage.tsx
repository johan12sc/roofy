// Carte : où sont vos biens, commune par commune
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { OwnerMap } from "../components/MapView";
import type { CommuneArea, PropertyDot } from "../components/MapView";
import { useOwnerData } from "../data";
import { capitalize, formatNumber, formatPrice } from "../format";
import { COMMUNE_CENTERS } from "../places";

type CommuneRow = {
  commune: string;
  count: number;
  online: number;
  views: number;
  contacts: number;
};

export default function MapPage() {
  const { properties, byId, error } = useOwnerData();
  const [selected, setSelected] = useState<string | null>(null);

  const rows = useMemo<CommuneRow[]>(() => {
    const map = new Map<string, CommuneRow>();
    (properties ?? []).forEach((p) => {
      const commune = p.commune || "Commune non précisée";
      const row = map.get(commune) ?? { commune, count: 0, online: 0, views: 0, contacts: 0 };
      const s = byId.get(p.id);
      row.count += 1;
      row.online += p.disponible ? 1 : 0;
      row.views += s?.views ?? 0;
      row.contacts += s?.contacts ?? 0;
      map.set(commune, row);
    });
    return [...map.values()].sort((a, b) => b.count - a.count || a.commune.localeCompare(b.commune));
  }, [properties, byId]);

  const areas = useMemo<CommuneArea[]>(
    () =>
      rows
        .filter((r) => COMMUNE_CENTERS[r.commune])
        .map((r) => ({
          commune: r.commune,
          center: COMMUNE_CENTERS[r.commune],
          count: r.count,
          detail: `${r.count} bien${r.count > 1 ? "s" : ""}, ${formatNumber(r.views)} vue${r.views > 1 ? "s" : ""}, ${formatNumber(r.contacts)} contact${r.contacts > 1 ? "s" : ""}`,
        })),
    [rows]
  );

  const dots = useMemo<PropertyDot[]>(
    () =>
      (properties ?? [])
        .filter((p) => p.latitude != null && p.longitude != null)
        .map((p) => ({
          id: p.id,
          position: [p.latitude as number, p.longitude as number],
          title: p.titre || capitalize(p.type_bien) || "Bien",
          detail: [p.prix != null ? `${formatPrice(p.prix)} / mois` : null, p.disponible ? "En ligne" : "Loué"].filter(Boolean).join(" · "),
          online: p.disponible,
        })),
    [properties]
  );

  if (error) {
    return (
      <div className="empty">
        <h2>Impossible de charger la carte</h2>
        <p>{error}</p>
        <button className="btn btn-primary" onClick={() => window.location.reload()}>
          Réessayer
        </button>
      </div>
    );
  }
  if (!properties) return <p className="loading">Chargement…</p>;

  const total = properties.length;
  const unplaced = total - dots.length;
  const inSelected = selected ? properties.filter((p) => (p.commune || "Commune non précisée") === selected) : [];

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Carte</h1>
          <p className="page-sub">
            {total} bien{total > 1 ? "s" : ""} dans {rows.length} commune{rows.length > 1 ? "s" : ""}
          </p>
        </div>
      </header>

      {total === 0 ? (
        <div className="empty">
          <h2>Aucun bien à afficher</h2>
          <p>Vos biens apparaîtront sur la carte dès que vous en aurez publié un.</p>
          <Link to="/biens/nouveau" className="btn btn-primary">
            Ajouter un bien
          </Link>
        </div>
      ) : (
        <div className="map-layout">
          <div>
            <OwnerMap areas={areas} dots={dots} selected={selected} onSelect={setSelected} />
            <p className="map-legend muted small">
              <span>
                <i className="legend-area" /> Commune : la taille du cercle suit le nombre de biens
              </span>
              <span>
                <i className="legend-dot" /> Bien placé sur la carte
              </span>
            </p>
            {unplaced > 0 ? (
              <p className="muted small">
                {unplaced} bien{unplaced > 1 ? "s n'ont" : " n'a"} pas de position exacte : {unplaced > 1 ? "ils sont comptés" : "il est compté"} dans
                le cercle de {unplaced > 1 ? "leur" : "sa"} commune. Ouvrez « Modifier » sur un bien pour le placer.
              </p>
            ) : null}
          </div>

          <div className="map-side">
            <h2 className="section-title">Répartition par commune</h2>
            <div className="table-wrap">
              <table className="table table-compact">
                <thead>
                  <tr>
                    <th>Commune</th>
                    <th className="num">Biens</th>
                    <th className="num">Part</th>
                    <th className="num">Vues</th>
                    <th className="num">Contacts</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr
                      key={r.commune}
                      className={r.commune === selected ? "row-selected" : undefined}
                      onClick={() => setSelected(r.commune === selected ? null : r.commune)}
                    >
                      <td>
                        <button type="button" className="row-button" aria-pressed={r.commune === selected}>
                          {r.commune}
                        </button>
                      </td>
                      <td className="num">{r.count}</td>
                      <td className="num">{Math.round((r.count / total) * 100)} %</td>
                      <td className="num">{formatNumber(r.views)}</td>
                      <td className="num">{formatNumber(r.contacts)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {selected ? (
              <>
                <h2 className="section-title">Vos biens à {selected}</h2>
                <ul className="map-list">
                  {inSelected.map((p) => (
                    <li key={p.id}>
                      <Link to={`/biens/${p.id}`}>{p.titre || capitalize(p.type_bien) || "Bien"}</Link>
                      <span className="muted small">
                        {[p.quartier, p.prix != null ? formatPrice(p.prix) : null, p.disponible ? "En ligne" : "Loué"]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="muted small">Cliquez sur une commune pour voir les biens que vous y avez.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
