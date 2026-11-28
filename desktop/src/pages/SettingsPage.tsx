// Réglages : ce qui est imprimé sur les reçus (nom, contact, signature)
import { useEffect, useRef, useState } from "react";
import type { PointerEvent } from "react";
import { API_URL, deleteSignature, fetchProfile, fetchSignatureUrl, saveProfile, uploadSignature } from "../api";
import { Field, LoadState, attempt, notify, useLoad } from "../components/ui";

export default function SettingsPage() {
  const profile = useLoad(fetchProfile, []);
  const [nom, setNom] = useState("");
  const [telephone, setTelephone] = useState("");
  const [adresse, setAdresse] = useState("");
  const [saving, setSaving] = useState(false);
  const [signatureUrl, setSignatureUrl] = useState<string | null>(null);

  useEffect(() => {
    const p = profile.data;
    if (!p) return;
    setNom(p.nom_recu ?? "");
    setTelephone(p.telephone ?? "");
    setAdresse(p.adresse ?? "");
  }, [profile.data]);

  // Aperçu de la signature enregistrée (elle n'est pas publique : on la charge avec la connexion)
  const hasSignature = profile.data?.has_signature ?? false;
  useEffect(() => {
    let url: string | null = null;
    if (hasSignature) {
      fetchSignatureUrl()
        .then((u) => {
          url = u;
          setSignatureUrl(u);
        })
        .catch(() => setSignatureUrl(null));
    } else {
      setSignatureUrl(null);
    }
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [hasSignature, profile.data]);

  const save = async () => {
    setSaving(true);
    await attempt(
      () => saveProfile({ nom_recu: nom.trim() || null, telephone: telephone.trim() || null, adresse: adresse.trim() || null }),
      "Informations des reçus enregistrées"
    );
    setSaving(false);
  };

  const sendSignature = async (blob: Blob) => {
    if (await attempt(() => uploadSignature(blob), "Signature enregistrée")) profile.reload();
  };

  return (
    <div className="page page-narrow">
      <header className="page-head">
        <div>
          <h1>Réglages</h1>
          <p className="page-sub">Ce qui apparaît sur les reçus envoyés à vos locataires.</p>
        </div>
      </header>

      <LoadState loading={profile.loading && !profile.data} error={profile.error} onRetry={profile.reload} />

      {profile.data ? (
        <>
          <section className="panel">
            <h2 className="panel-title">En-tête des reçus</h2>
            <div className="form-grid">
              <Field label="Nom affiché" hint="ex. M. Kouadio Jean" wide>
                <input className="input" maxLength={120} value={nom} onChange={(e) => setNom(e.target.value)} />
              </Field>
              <Field label="Téléphone">
                <input className="input" maxLength={30} value={telephone} onChange={(e) => setTelephone(e.target.value)} />
              </Field>
              <Field label="Adresse">
                <input className="input" maxLength={255} value={adresse} onChange={(e) => setAdresse(e.target.value)} />
              </Field>
            </div>
            <div className="form-actions">
              <button className="btn btn-primary" disabled={saving} onClick={save}>
                {saving ? "Enregistrement…" : "Enregistrer"}
              </button>
            </div>
          </section>

          <section className="panel">
            <h2 className="panel-title">Signature</h2>
            <p className="muted small">Elle est imprimée en bas de chaque reçu. Elle reste privée : elle n'est visible que sur vos reçus.</p>
            {signatureUrl ? (
              <div className="signature-current">
                <img src={signatureUrl} alt="Votre signature" />
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={async () => {
                    if (await attempt(deleteSignature, "Signature retirée")) profile.reload();
                  }}
                >
                  Retirer
                </button>
              </div>
            ) : null}
            <SignaturePad onSave={sendSignature} />
            <label className="btn btn-ghost btn-sm file-button">
              Ou importer une image (PNG ou JPG, 1 Mo maximum)
              <input
                type="file"
                accept="image/png,image/jpeg"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (!file) return;
                  if (file.size > 1024 * 1024) return notify("Image trop lourde (1 Mo maximum).", "error");
                  void sendSignature(file);
                }}
              />
            </label>
          </section>

          <section className="panel">
            <h2 className="panel-title">Serveur</h2>
            <p className="muted small">
              L'application utilise le serveur <span className="mono">{API_URL}</span>, le même que l'application mobile et le site.
              Les liens de reçus envoyés par WhatsApp ne s'ouvrent sur le téléphone du locataire que si ce serveur est en ligne.
            </p>
          </section>
        </>
      ) : null}
    </div>
  );
}

// Zone où l'on signe à la souris (ou au doigt sur un écran tactile)
function SignaturePad({ onSave }: { onSave: (blob: Blob) => Promise<void> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const [empty, setEmpty] = useState(true);

  useEffect(() => {
    const c = canvas.current!;
    const ratio = window.devicePixelRatio || 1;
    c.width = c.clientWidth * ratio;
    c.height = c.clientHeight * ratio;
    const ctx = c.getContext("2d")!;
    ctx.scale(ratio, ratio);
    ctx.lineWidth = 2.4;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#0B2A6F"; // encre bleue
  }, []);

  const point = (e: PointerEvent<HTMLCanvasElement>) => {
    const r = canvas.current!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top] as const;
  };
  const down = (e: PointerEvent<HTMLCanvasElement>) => {
    canvas.current!.setPointerCapture(e.pointerId);
    drawing.current = true;
    const ctx = canvas.current!.getContext("2d")!;
    ctx.beginPath();
    ctx.moveTo(...point(e));
  };
  const move = (e: PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current) return;
    const ctx = canvas.current!.getContext("2d")!;
    ctx.lineTo(...point(e));
    ctx.stroke();
    setEmpty(false);
  };
  const up = () => {
    drawing.current = false;
  };
  const clear = () => {
    const c = canvas.current!;
    c.getContext("2d")!.clearRect(0, 0, c.width, c.height);
    setEmpty(true);
  };
  const save = () =>
    canvas.current!.toBlob(async (blob) => {
      if (blob) {
        await onSave(blob);
        clear();
      }
    }, "image/png");

  return (
    <div className="signature-pad">
      <canvas ref={canvas} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up} aria-label="Zone de signature" />
      <div className="form-actions">
        <span className="muted small">Signez dans le cadre avec la souris.</span>
        <button className="btn btn-ghost btn-sm" onClick={clear} disabled={empty}>
          Effacer
        </button>
        <button className="btn btn-primary btn-sm" onClick={save} disabled={empty}>
          Utiliser cette signature
        </button>
      </div>
    </div>
  );
}
