// Immeubles et logements : la liste des immeubles à gauche, les logements de l'immeuble choisi à droite
import { useEffect, useState } from "react";
import {
  COMMUNES,
  TYPES,
  createBuilding,
  createUnit,
  deleteBuilding,
  deleteUnit,
  endLease,
  fetchBuildings,
  fetchUnits,
  publishUnit,
  updateBuilding,
  updateUnit,
} from "../api";
import type { Building, Commune, TypeBien, Unit } from "../api";
import { capitalize, fcfa, formatDate, todayIso } from "../format";
import LeaseDialog from "../components/LeaseDialog";
import { Empty, Field, FormBody, LoadState, Modal, MoneyInput, attempt, useLoad } from "../components/ui";

export default function BuildingsPage() {
  const buildings = useLoad(fetchBuildings, []);
  const [selected, setSelected] = useState<number | null>(null);
  const [editBuilding, setEditBuilding] = useState<Building | "new" | null>(null);

  const list = buildings.data ?? [];
  useEffect(() => {
    if (list.length && (selected === null || !list.some((b) => b.id === selected))) setSelected(list[0].id);
  }, [list, selected]);
  const current = list.find((b) => b.id === selected) ?? null;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Immeubles et logements</h1>
          <p className="page-sub">Vos immeubles, leurs logements, et qui occupe chacun.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setEditBuilding("new")}>
          Ajouter un immeuble
        </button>
      </header>

      <LoadState loading={buildings.loading && !buildings.data} error={buildings.error} onRetry={buildings.reload} />
      {buildings.data && list.length === 0 ? (
        <Empty title="Aucun immeuble pour l'instant">
          <p>Commencez par ajouter votre immeuble (ou votre cour), puis ses logements.</p>
          <button className="btn btn-primary" onClick={() => setEditBuilding("new")}>
            Ajouter un immeuble
          </button>
        </Empty>
      ) : null}

      {list.length > 0 ? (
        <div className="split">
          <ul className="building-list">
            {list.map((b) => (
              <li key={b.id}>
                <button className={b.id === selected ? "building on" : "building"} onClick={() => setSelected(b.id)}>
                  <strong>{b.nom}</strong>
                  <small>{[b.quartier, b.commune].filter(Boolean).join(", ") || "Adresse non renseignée"}</small>
                  <span className="building-meta">
                    {b.nb_occupes}/{b.nb_logements} occupés · {fcfa(b.loyers_mensuels)} / mois
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {current ? (
            <UnitsPanel building={current} onEdit={() => setEditBuilding(current)} onChanged={buildings.reload} />
          ) : null}
        </div>
      ) : null}

      {editBuilding ? (
        <BuildingDialog
          building={editBuilding === "new" ? null : editBuilding}
          onClose={() => setEditBuilding(null)}
          onSaved={(id) => {
            if (id) setSelected(id);
            buildings.reload();
          }}
        />
      ) : null}
    </div>
  );
}

function UnitsPanel({ building, onEdit, onChanged }: { building: Building; onEdit: () => void; onChanged: () => void }) {
  const units = useLoad(() => fetchUnits(building.id), [building.id]);
  const [editUnit, setEditUnit] = useState<Unit | "new" | null>(null);
  const [leasing, setLeasing] = useState<Unit | null>(null);
  const [ending, setEnding] = useState<Unit | null>(null);
  const refresh = () => {
    units.reload();
    onChanged();
  };

  const publish = async (u: Unit) => {
    if (await attempt(() => publishUnit(u.id), "Annonce en ligne dans l'application Roofy")) refresh();
  };

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>{building.nom}</h2>
          <p className="muted small">{[building.adresse, building.quartier, building.commune].filter(Boolean).join(", ")}</p>
        </div>
        <div className="head-actions">
          <button className="btn btn-ghost btn-sm" onClick={onEdit}>
            Modifier l'immeuble
          </button>
          <button className="btn btn-primary btn-sm" onClick={() => setEditUnit("new")}>
            Ajouter un logement
          </button>
        </div>
      </div>

      <LoadState loading={units.loading && !units.data} error={units.error} onRetry={units.reload} />
      {units.data && units.data.length === 0 ? (
        <Empty title="Aucun logement dans cet immeuble">
          <p>Ajoutez chaque logement avec son loyer : studio, 1 chambre salon, 2 chambres salon…</p>
        </Empty>
      ) : null}
      {units.data && units.data.length > 0 ? (
        <div className="panel-scroll">
        <table className="table">
          <thead>
            <tr>
              <th>Logement</th>
              <th>Type</th>
              <th className="num">Loyer</th>
              <th>Occupant</th>
              <th>Annonce</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {units.data.map((u) => (
              <tr key={u.id}>
                <td>
                  <button className="row-button" onClick={() => setEditUnit(u)} title="Modifier">
                    {u.nom}
                  </button>
                </td>
                <td>
                  {capitalize(u.type_bien)}
                  {u.nombre_chambres ? <small className="cell-sub">{u.nombre_chambres} chambre(s)</small> : null}
                </td>
                <td className="num">{fcfa(u.loyer)}</td>
                <td>
                  {u.location ? (
                    <>
                      <strong className="occupant">{u.location.tenant_nom}</strong>
                      <small className="cell-sub">depuis le {formatDate(u.location.date_debut)}</small>
                    </>
                  ) : (
                    <span className="badge badge-libre">Libre</span>
                  )}
                </td>
                <td>{u.annonce_en_ligne ? <span className="status status-on">En ligne</span> : <span className="status">—</span>}</td>
                <td className="cell-actions">
                  {u.location ? (
                    <button className="btn btn-ghost btn-sm" onClick={() => setEnding(u)}>
                      Départ du locataire
                    </button>
                  ) : (
                    <>
                      <button className="btn btn-primary btn-sm" onClick={() => setLeasing(u)}>
                        Installer un locataire
                      </button>
                      {!u.annonce_en_ligne ? (
                        <button className="btn btn-ghost btn-sm" onClick={() => publish(u)} title="Le logement apparaîtra dans l'application mobile Roofy">
                          Publier une annonce
                        </button>
                      ) : null}
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      ) : null}

      {editUnit ? (
        <UnitDialog buildingId={building.id} unit={editUnit === "new" ? null : editUnit} onClose={() => setEditUnit(null)} onSaved={refresh} />
      ) : null}
      {leasing ? <LeaseDialog unit={leasing} onClose={() => setLeasing(null)} onSaved={refresh} /> : null}
      {ending ? <EndLeaseDialog unit={ending} onClose={() => setEnding(null)} onSaved={refresh} /> : null}
    </section>
  );
}

function BuildingDialog({
  building,
  onClose,
  onSaved,
}: {
  building: Building | null;
  onClose: () => void;
  onSaved: (id?: number) => void;
}) {
  const [nom, setNom] = useState(building?.nom ?? "");
  const [commune, setCommune] = useState<Commune | "">(building?.commune ?? "");
  const [quartier, setQuartier] = useState(building?.quartier ?? "");
  const [adresse, setAdresse] = useState(building?.adresse ?? "");

  const remove = async () => {
    if (!building || !window.confirm(`Supprimer l'immeuble « ${building.nom} » et ses logements ?`)) return;
    if (await attempt(() => deleteBuilding(building.id), "Immeuble supprimé")) {
      onSaved();
      onClose();
    }
  };

  return (
    <Modal title={building ? "Modifier l'immeuble" : "Nouvel immeuble"} onClose={onClose}>
      <FormBody
        submitLabel="Enregistrer"
        onCancel={onClose}
        danger={
          building ? (
            <button type="button" className="btn btn-danger" onClick={remove}>
              Supprimer
            </button>
          ) : undefined
        }
        onSubmit={async () => {
          if (nom.trim().length < 2) throw new Error("Donnez un nom à l'immeuble (ex. Résidence Les Palmiers).");
          const data = { nom, commune: commune || null, quartier: quartier || null, adresse: adresse || null };
          const saved = building ? await updateBuilding(building.id, data) : await createBuilding(data);
          onSaved(saved.id);
          onClose();
        }}
      >
        <Field label="Nom" wide>
          <input className="input" autoFocus placeholder="Résidence Les Palmiers" value={nom} onChange={(e) => setNom(e.target.value)} />
        </Field>
        <Field label="Commune" hint="utile pour publier une annonce">
          <select className="input" value={commune} onChange={(e) => setCommune(e.target.value as Commune | "")}>
            <option value="">—</option>
            {COMMUNES.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </Field>
        <Field label="Quartier">
          <input className="input" placeholder="Angré 8e tranche" value={quartier} onChange={(e) => setQuartier(e.target.value)} />
        </Field>
        <Field label="Adresse ou repère" wide>
          <input className="input" placeholder="Derrière la pharmacie…" value={adresse} onChange={(e) => setAdresse(e.target.value)} />
        </Field>
      </FormBody>
    </Modal>
  );
}

function UnitDialog({
  buildingId,
  unit,
  onClose,
  onSaved,
}: {
  buildingId: number;
  unit: Unit | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [nom, setNom] = useState(unit?.nom ?? "");
  const [type, setType] = useState<TypeBien>(unit?.type_bien ?? "appartement");
  const [chambres, setChambres] = useState(unit?.nombre_chambres != null ? String(unit.nombre_chambres) : "");
  const [loyer, setLoyer] = useState(unit ? String(unit.loyer) : "");

  const remove = async () => {
    if (!unit || !window.confirm(`Supprimer le logement « ${unit.nom} » ?`)) return;
    if (await attempt(() => deleteUnit(unit.id), "Logement supprimé")) {
      onSaved();
      onClose();
    }
  };

  return (
    <Modal title={unit ? `Modifier ${unit.nom}` : "Nouveau logement"} onClose={onClose}>
      <FormBody
        submitLabel="Enregistrer"
        onCancel={onClose}
        danger={
          unit ? (
            <button type="button" className="btn btn-danger" onClick={remove}>
              Supprimer
            </button>
          ) : undefined
        }
        onSubmit={async () => {
          if (!nom.trim()) throw new Error("Donnez un nom au logement (ex. Porte A3).");
          if (!Number(loyer)) throw new Error("Indiquez le loyer mensuel.");
          const data = {
            nom,
            type_bien: type,
            nombre_chambres: chambres === "" ? null : Number(chambres),
            loyer: Number(loyer),
          };
          if (unit) await updateUnit(unit.id, data);
          else await createUnit({ ...data, building_id: buildingId });
          onSaved();
          onClose();
        }}
      >
        <Field label="Nom ou numéro" wide>
          <input className="input" autoFocus placeholder="Porte A3" value={nom} onChange={(e) => setNom(e.target.value)} />
        </Field>
        <Field label="Type">
          <select className="input" value={type} onChange={(e) => setType(e.target.value as TypeBien)}>
            {TYPES.map((t) => (
              <option key={t} value={t}>
                {capitalize(t)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Chambres" hint="0 pour un studio">
          <input className="input" inputMode="numeric" value={chambres} onChange={(e) => setChambres(e.target.value.replace(/\D/g, "").slice(0, 2))} />
        </Field>
        <Field label="Loyer mensuel" wide>
          <MoneyInput value={loyer} onChange={setLoyer} />
        </Field>
        {unit?.location ? (
          <p className="field-wide muted small">
            Le loyer du locataire actuel ne change pas ({fcfa(unit.location.loyer)}) : le nouveau loyer s'appliquera au prochain locataire.
          </p>
        ) : null}
      </FormBody>
    </Modal>
  );
}

function EndLeaseDialog({ unit, onClose, onSaved }: { unit: Unit; onClose: () => void; onSaved: () => void }) {
  const [date, setDate] = useState(todayIso());
  const location = unit.location!;
  return (
    <Modal title={`Départ de ${location.tenant_nom}`} onClose={onClose}>
      <FormBody
        submitLabel="Confirmer le départ"
        onCancel={onClose}
        onSubmit={async () => {
          await endLease(location.lease_id, date);
          onSaved();
          onClose();
        }}
      >
        <Field label="Date de départ" wide>
          <input type="date" className="input" value={date} min={location.date_debut} onChange={(e) => setDate(e.target.value)} />
        </Field>
        <p className="field-wide muted small">
          Le logement {unit.nom} redevient libre. L'historique des paiements de {location.tenant_nom} est conservé, et ce qu'il doit
          encore reste visible dans sa fiche. Pensez à lui rendre sa caution.
        </p>
      </FormBody>
    </Modal>
  );
}
