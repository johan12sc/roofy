// Locataires : la liste, ce que chacun doit, et sa fiche (locations et paiements)
import { useState } from "react";
import {
  MODES,
  createTenant,
  deleteTenant,
  fetchLeases,
  fetchPayments,
  fetchTenants,
  reminderLink,
  updateTenant,
} from "../api";
import type { Tenant } from "../api";
import { currentMonth, fcfa, formatDate, formatPhone, monthLabel } from "../format";
import { openExternal } from "../native";
import PaymentDialog from "../components/PaymentDialog";
import ReceiptActions from "../components/ReceiptActions";
import { Empty, Field, FormBody, LoadState, Modal, attempt, useLoad } from "../components/ui";

export default function TenantsPage() {
  const { data, error, loading, reload } = useLoad(fetchTenants, []);
  const [search, setSearch] = useState("");
  const [show, setShow] = useState<"actuels" | "anciens" | "tous">("actuels");
  const [editing, setEditing] = useState<Tenant | "new" | null>(null);
  const [opened, setOpened] = useState<Tenant | null>(null);

  const q = search.trim().toLowerCase();
  const rows = (data ?? []).filter((t) => {
    if (show === "actuels" && t.lease_id === null) return false;
    if (show === "anciens" && t.lease_id !== null) return false;
    return !q || `${t.nom} ${t.telephone} ${t.logement ?? ""}`.toLowerCase().includes(q);
  });
  const totalDu = (data ?? []).reduce((s, t) => s + t.reste_du, 0);

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Locataires</h1>
          <p className="page-sub">
            {data ? `${data.filter((t) => t.lease_id).length} locataire(s) en place` : ""}
            {totalDu > 0 ? ` · ${fcfa(totalDu)} à recevoir au total` : ""}
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setEditing("new")}>
          Ajouter un locataire
        </button>
      </header>

      <div className="toolbar">
        <div className="segmented" role="group">
          {(["actuels", "anciens", "tous"] as const).map((s) => (
            <button key={s} className={show === s ? "on" : ""} aria-pressed={show === s} onClick={() => setShow(s)}>
              {s === "actuels" ? "En place" : s === "anciens" ? "Partis" : "Tous"}
            </button>
          ))}
        </div>
        <input className="input input-search" type="search" placeholder="Chercher un nom, un numéro, un logement" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>

      <LoadState loading={loading && !data} error={error} onRetry={reload} />
      {data && rows.length === 0 ? (
        <Empty title={data.length === 0 ? "Aucun locataire" : "Aucun locataire pour ce filtre"}>
          {data.length === 0 ? <p>Ajoutez vos locataires ici, ou directement depuis un logement libre (« Installer un locataire »).</p> : null}
        </Empty>
      ) : null}
      {rows.length > 0 ? (
        <div className="table-wrap">
          <table className="table table-click">
            <thead>
              <tr>
                <th>Nom</th>
                <th>WhatsApp</th>
                <th>Logement</th>
                <th className="num">Reste dû</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((t) => (
                <tr key={t.id} onClick={() => setOpened(t)}>
                  <td>
                    <button className="row-button">{t.nom}</button>
                  </td>
                  <td className="mono">{formatPhone(t.telephone)}</td>
                  <td>{t.logement ?? <span className="muted">Parti</span>}</td>
                  <td className={t.reste_du ? "num tone-red" : "num muted"}>{t.reste_du ? fcfa(t.reste_du) : "À jour"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {editing ? (
        <TenantDialog tenant={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={reload} />
      ) : null}
      {opened ? (
        <TenantSheet
          tenant={opened}
          onClose={() => setOpened(null)}
          onEdit={() => {
            setEditing(opened);
            setOpened(null);
          }}
          onChanged={reload}
        />
      ) : null}
    </div>
  );
}

function TenantDialog({ tenant, onClose, onSaved }: { tenant: Tenant | null; onClose: () => void; onSaved: () => void }) {
  const [nom, setNom] = useState(tenant?.nom ?? "");
  const [telephone, setTelephone] = useState(tenant?.telephone ?? "");
  const [notes, setNotes] = useState(tenant?.notes ?? "");

  const remove = async () => {
    if (!tenant || !window.confirm(`Supprimer ${tenant.nom} ?`)) return;
    if (await attempt(() => deleteTenant(tenant.id), "Locataire supprimé")) {
      onSaved();
      onClose();
    }
  };

  return (
    <Modal title={tenant ? `Modifier ${tenant.nom}` : "Nouveau locataire"} onClose={onClose}>
      <FormBody
        submitLabel="Enregistrer"
        onCancel={onClose}
        danger={
          tenant ? (
            <button type="button" className="btn btn-danger" onClick={remove}>
              Supprimer
            </button>
          ) : undefined
        }
        onSubmit={async () => {
          if (nom.trim().length < 2) throw new Error("Entrez le nom complet.");
          if (!telephone.trim()) throw new Error("Entrez le numéro WhatsApp.");
          const data = { nom, telephone, notes: notes.trim() || null };
          if (tenant) await updateTenant(tenant.id, data);
          else await createTenant(data);
          onSaved();
          onClose();
        }}
      >
        <Field label="Nom complet" wide>
          <input className="input" autoFocus value={nom} onChange={(e) => setNom(e.target.value)} />
        </Field>
        <Field label="Numéro WhatsApp" hint="pour les reçus et les rappels" wide>
          <input className="input" type="tel" placeholder="07 00 00 00 00" value={telephone} onChange={(e) => setTelephone(e.target.value)} />
        </Field>
        <Field label="Notes" hint="facultatif" wide>
          <textarea className="input" rows={3} maxLength={1000} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
      </FormBody>
    </Modal>
  );
}

function TenantSheet({
  tenant,
  onClose,
  onEdit,
  onChanged,
}: {
  tenant: Tenant;
  onClose: () => void;
  onEdit: () => void;
  onChanged: () => void;
}) {
  const leases = useLoad(() => fetchLeases({ tenant_id: tenant.id }), [tenant.id]);
  const payments = useLoad(() => fetchPayments({ tenant_id: tenant.id }), [tenant.id]);
  const [paying, setPaying] = useState(false);
  const total = (payments.data ?? []).reduce((s, p) => s + p.montant, 0);

  return (
    <Modal title={tenant.nom} onClose={onClose} wide>
      <div className="modal-body sheet">
        <div className="sheet-head">
          <div>
            <p className="mono">{formatPhone(tenant.telephone)}</p>
            <p className="muted">{tenant.logement ?? "N'occupe plus de logement"}</p>
            {tenant.notes ? <p className="sheet-notes">{tenant.notes}</p> : null}
          </div>
          <div className="sheet-due">
            <span>Reste dû</span>
            <strong className={tenant.reste_du ? "tone-red" : "tone-green"}>{tenant.reste_du ? fcfa(tenant.reste_du) : "À jour"}</strong>
          </div>
        </div>
        <div className="head-actions">
          {tenant.lease_id ? (
            <button className="btn btn-primary btn-sm" onClick={() => setPaying(true)}>
              Encaisser un loyer
            </button>
          ) : null}
          {tenant.lease_id && tenant.reste_du > 0 ? (
            <button
              className="btn btn-whatsapp btn-sm"
              onClick={() =>
                attempt(async () => {
                  const link = await reminderLink(tenant.lease_id!);
                  await openExternal(link.url);
                })
              }
            >
              Relancer sur WhatsApp
            </button>
          ) : null}
          <button className="btn btn-ghost btn-sm" onClick={onEdit}>
            Modifier
          </button>
        </div>

        <h3 className="section-title">Locations</h3>
        {leases.data?.length ? (
          <ul className="lease-list">
            {leases.data.map((l) => (
              <li key={l.id}>
                <strong>{l.logement}</strong>
                <span>
                  du {formatDate(l.date_debut)} {l.date_fin ? `au ${formatDate(l.date_fin)}` : "· en cours"}
                </span>
                <span className="muted">
                  {fcfa(l.loyer)} / mois · avance {l.avance_mois} mois · caution {fcfa(l.caution)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{leases.loading ? "Chargement…" : "Aucune location."}</p>
        )}

        <h3 className="section-title">
          Paiements {payments.data?.length ? <span className="muted">· {fcfa(total)} au total</span> : null}
        </h3>
        {payments.data?.length ? (
          <table className="table">
            <tbody>
              {payments.data.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.numero_recu}</td>
                  <td>{formatDate(p.date_paiement)}</td>
                  <td>{monthLabel(p.periode)}</td>
                  <td>{MODES[p.mode]}</td>
                  <td className="num">{fcfa(p.montant)}</td>
                  <td className="cell-actions">
                    <ReceiptActions payment={p} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="muted">{payments.loading ? "Chargement…" : "Aucun paiement."}</p>
        )}
      </div>
      {paying && tenant.lease_id ? (
        <PaymentDialog
          periode={currentMonth()}
          leaseId={tenant.lease_id}
          onClose={() => setPaying(false)}
          onSaved={() => {
            payments.reload();
            onChanged();
          }}
        />
      ) : null}
    </Modal>
  );
}
