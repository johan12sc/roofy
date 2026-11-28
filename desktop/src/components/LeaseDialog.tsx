// Installer un locataire dans un logement libre (= créer une location)
import { useState } from "react";
import { createLease, createTenant, fetchTenants } from "../api";
import type { Unit } from "../api";
import { fcfa, todayIso } from "../format";
import { Field, FormBody, Modal, MoneyInput, useLoad } from "./ui";

export default function LeaseDialog({ unit, onClose, onSaved }: { unit: Unit; onClose: () => void; onSaved: () => void }) {
  const tenants = useLoad(fetchTenants, []);
  const free = (tenants.data ?? []).filter((t) => t.lease_id === null);
  const [choice, setChoice] = useState<number | "new">("new");
  const [nom, setNom] = useState("");
  const [telephone, setTelephone] = useState("");
  const [debut, setDebut] = useState(todayIso());
  const [loyer, setLoyer] = useState(String(unit.loyer));
  const [avance, setAvance] = useState("2");
  const [caution, setCaution] = useState(String(unit.loyer * 2));

  return (
    <Modal title={`Installer un locataire · ${unit.building_nom} ${unit.nom}`} onClose={onClose}>
      <FormBody
        submitLabel="Enregistrer la location"
        onCancel={onClose}
        onSubmit={async () => {
          let tenantId: number;
          if (choice === "new") {
            if (nom.trim().length < 2) throw new Error("Entrez le nom du locataire.");
            if (!telephone.trim()) throw new Error("Entrez son numéro WhatsApp : il sert à envoyer les reçus.");
            tenantId = (await createTenant({ nom, telephone, notes: null })).id;
          } else {
            tenantId = choice;
          }
          const months = Number(avance || 0);
          if (months > 24) throw new Error("L'avance ne peut pas dépasser 24 mois.");
          await createLease({
            unit_id: unit.id,
            tenant_id: tenantId,
            date_debut: debut,
            loyer: Number(loyer) || null,
            avance_mois: months,
            caution: Number(caution || 0),
          });
          onSaved();
          onClose();
        }}
      >
        <Field label="Locataire" wide>
          <select
            className="input"
            value={choice}
            onChange={(e) => setChoice(e.target.value === "new" ? "new" : Number(e.target.value))}
          >
            <option value="new">Nouveau locataire…</option>
            {free.map((t) => (
              <option key={t.id} value={t.id}>
                {t.nom} · {t.telephone}
              </option>
            ))}
          </select>
        </Field>
        {choice === "new" ? (
          <>
            <Field label="Nom complet">
              <input className="input" autoFocus value={nom} onChange={(e) => setNom(e.target.value)} />
            </Field>
            <Field label="Numéro WhatsApp">
              <input className="input" type="tel" placeholder="07 00 00 00 00" value={telephone} onChange={(e) => setTelephone(e.target.value)} />
            </Field>
          </>
        ) : null}
        <Field label="Date d'entrée">
          <input type="date" className="input" value={debut} onChange={(e) => setDebut(e.target.value)} />
        </Field>
        <Field label="Loyer mensuel" hint={`logement : ${fcfa(unit.loyer)}`}>
          <MoneyInput value={loyer} onChange={setLoyer} />
        </Field>
        <Field label="Mois d'avance versés" hint="ils couvrent les premiers mois">
          <input
            className="input"
            inputMode="numeric"
            value={avance}
            onChange={(e) => setAvance(e.target.value.replace(/\D/g, "").slice(0, 2))}
          />
        </Field>
        <Field label="Caution versée" hint="rendue au départ">
          <MoneyInput value={caution} onChange={setCaution} />
        </Field>
        <p className="field-wide muted small">
          Si le logement a une annonce dans l'application Roofy, elle est retirée automatiquement : il n'est plus à louer.
        </p>
      </FormBody>
    </Modal>
  );
}
