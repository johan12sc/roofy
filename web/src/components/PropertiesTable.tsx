// Tableau des biens : une ligne par bien, avec ses chiffres. Un clic sur un titre de colonne trie.
// Avec « editable », le loyer se modifie sur place et l'interrupteur retire le bien de la location.
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage, updateProperty } from "../api";
import type { MyProperty, PropertyStats } from "../api";
import { capitalize, formatNumber, formatPercent, formatPrice, imageUrl } from "../format";
import { AvailabilitySwitch, InlineEdit } from "./ui";

type SortKey = "titre" | "prix" | "views" | "favorites" | "contacts" | "rate";
type Row = { p: MyProperty; s?: PropertyStats };

const VALUE: Record<SortKey, (r: Row) => number | string> = {
  titre: (r) => (r.p.titre ?? "").toLowerCase(),
  prix: (r) => r.p.prix ?? -1,
  views: (r) => r.s?.views ?? 0,
  favorites: (r) => r.s?.favorites ?? 0,
  contacts: (r) => r.s?.contacts ?? 0,
  rate: (r) => r.s?.conversion_rate ?? -1,
};

type Props = {
  properties: MyProperty[];
  stats: Map<number, PropertyStats>;
  editable?: boolean;
  onChange?: (updated: MyProperty) => void;
};

export default function PropertiesTable({ properties, stats, editable = false, onChange }: Props) {
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "views", desc: true });
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const rows = useMemo(() => {
    const list: Row[] = properties.map((p) => ({ p, s: stats.get(p.id) }));
    const get = VALUE[sort.key];
    list.sort((a, b) => {
      const va = get(a);
      const vb = get(b);
      const order = va < vb ? -1 : va > vb ? 1 : 0;
      return sort.desc ? -order : order;
    });
    return list;
  }, [properties, stats, sort]);

  const header = (key: SortKey, label: string, numeric = true) => {
    const active = sort.key === key;
    return (
      <th className={numeric ? "num" : undefined} aria-sort={active ? (sort.desc ? "descending" : "ascending") : undefined}>
        <button
          type="button"
          className={active ? "th-sort on" : "th-sort"}
          onClick={() => setSort({ key, desc: active ? !sort.desc : key !== "titre" })}
        >
          {label}
          <span aria-hidden="true">{active ? (sort.desc ? " ↓" : " ↑") : ""}</span>
        </button>
      </th>
    );
  };

  const toggle = async (p: MyProperty, next: boolean) => {
    setBusy(p.id);
    setError(null);
    try {
      await updateProperty(p.id, { disponible: next });
      onChange?.({ ...p, disponible: next });
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  };

  const savePrice = async (p: MyProperty, value: string) => {
    const prix = Number(value);
    if (!Number.isInteger(prix) || prix <= 0) throw new Error("Entrez un loyer en FCFA.");
    await updateProperty(p.id, { prix });
    onChange?.({ ...p, prix });
  };

  return (
    <>
      {error ? (
        <p className="form-error" role="alert">
          {error}
        </p>
      ) : null}
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              {header("titre", "Bien", false)}
              {header("prix", "Loyer / mois")}
              <th>Statut</th>
              {header("views", "Vues")}
              {header("favorites", "Favoris")}
              {header("contacts", "Contacts")}
              {header("rate", "Conversion")}
              {editable ? <th aria-label="Actions" /> : null}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ p, s }) => {
              const photo = imageUrl(p.image_url);
              const place = [p.quartier, p.commune].filter(Boolean).join(", ") || "Lieu non précisé";
              return (
                <tr key={p.id} className={p.disponible ? undefined : "row-off"}>
                  <td>
                    <Link to={`/biens/${p.id}`} className="cell-property">
                      {photo ? <img src={photo} alt="" loading="lazy" /> : <span className="thumb-empty" aria-hidden="true" />}
                      <span>
                        <strong>{p.titre || capitalize(p.type_bien) || "Bien"}</strong>
                        <small>
                          {capitalize(p.type_bien)} · {place}
                        </small>
                      </span>
                    </Link>
                  </td>
                  <td className="num">
                    {editable ? (
                      <InlineEdit value={String(p.prix ?? "")} label="le loyer" numeric onSave={(v) => savePrice(p, v)}>
                        {p.prix != null ? formatPrice(p.prix) : "—"}
                      </InlineEdit>
                    ) : p.prix != null ? (
                      formatPrice(p.prix)
                    ) : (
                      "—"
                    )}
                  </td>
                  <td>
                    {editable ? (
                      <AvailabilitySwitch on={p.disponible} disabled={busy === p.id} onChange={(next) => toggle(p, next)} />
                    ) : (
                      <span className={p.disponible ? "status status-on" : "status"}>{p.disponible ? "En ligne" : "Loué"}</span>
                    )}
                  </td>
                  <td className="num">{formatNumber(s?.views ?? 0)}</td>
                  <td className="num">{formatNumber(s?.favorites ?? 0)}</td>
                  <td className="num">{formatNumber(s?.contacts ?? 0)}</td>
                  <td className="num">{formatPercent(s?.conversion_rate ?? null)}</td>
                  {editable ? (
                    <td className="cell-actions">
                      <Link to={`/biens/${p.id}/modifier`}>Modifier</Link>
                    </td>
                  ) : null}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
