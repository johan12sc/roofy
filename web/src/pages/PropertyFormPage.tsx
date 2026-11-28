// Ajouter un bien (/biens/nouveau) ou modifier une annonce (/biens/:id/modifier)
import { useEffect, useState } from "react";
import type { SyntheticEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  createProperty,
  deletePhoto,
  deleteProperty,
  errorMessage,
  fetchMyProperty,
  updateProperty,
  uploadPhoto,
} from "../api";
import type { PropertyInput, PropertyPhoto } from "../api";
import { LocationPicker } from "../components/MapView";
import PhotoDropzone from "../components/PhotoDropzone";
import { capitalize } from "../format";
import { ABIDJAN_CENTER, COMMUNE_CENTERS, COMMUNES, TYPES } from "../places";

type Fields = {
  titre: string;
  type_bien: string;
  commune: string;
  quartier: string;
  prix: string;
  surface_m2: string;
  nombre_pieces: string;
  nombre_chambres: string;
  parking: boolean;
  description: string;
};

const EMPTY: Fields = {
  titre: "",
  type_bien: "",
  commune: "",
  quartier: "",
  prix: "",
  surface_m2: "",
  nombre_pieces: "",
  nombre_chambres: "",
  parking: false,
  description: "",
};

const text = (v: string | number | null | undefined) => (v == null ? "" : String(v));
const numberOrNull = (v: string) => (v.trim() === "" ? null : Number(v));

export default function PropertyFormPage() {
  const { id } = useParams();
  const editing = id !== undefined;
  const propertyId = Number(id);
  const navigate = useNavigate();
  const location = useLocation();

  const [fields, setFields] = useState<Fields>(EMPTY);
  const [position, setPosition] = useState<[number, number] | null>(null);
  const [photos, setPhotos] = useState<PropertyPhoto[]>([]);
  const [pending, setPending] = useState<File[]>([]);
  const [loaded, setLoaded] = useState(!editing);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  // Message laissé par la page précédente (ex. photos non envoyées après la création)
  const [error, setError] = useState<string | null>((location.state as { notice?: string } | null)?.notice ?? null);

  useEffect(() => {
    if (!editing) return;
    let cancelled = false;
    fetchMyProperty(propertyId)
      .then((p) => {
        if (cancelled) return;
        setFields({
          titre: text(p.titre),
          type_bien: text(p.type_bien),
          commune: text(p.commune),
          quartier: text(p.quartier),
          prix: text(p.prix),
          surface_m2: text(p.surface_m2),
          nombre_pieces: text(p.nombre_pieces),
          nombre_chambres: text(p.nombre_chambres),
          parking: Boolean(p.parking),
          description: text(p.description),
        });
        setPosition(p.latitude != null && p.longitude != null ? [p.latitude, p.longitude] : null);
        setPhotos(p.photos);
        setLoaded(true);
      })
      .catch((e) => !cancelled && setLoadError(errorMessage(e)));
    return () => {
      cancelled = true;
    };
  }, [editing, propertyId]);

  const set = <K extends keyof Fields>(key: K, value: Fields[K]) => setFields((f) => ({ ...f, [key]: value }));
  const digits = (key: keyof Fields) => (e: React.ChangeEvent<HTMLInputElement>) =>
    set(key, e.target.value.replace(/\D/g, "") as never);

  // Envoie les photos une par une. Renvoie le nombre de photos refusées.
  const sendPhotos = async (targetId: number, files: File[]): Promise<number> => {
    let failed = 0;
    setUploading(true);
    for (const file of files) {
      try {
        const photo = await uploadPhoto(targetId, file);
        setPhotos((list) => [...list, photo]);
      } catch {
        failed += 1;
      }
    }
    setUploading(false);
    return failed;
  };

  const addPhotos = async (files: File[]) => {
    if (!editing) return setPending((list) => [...list, ...files]);
    // Annonce existante : les photos partent tout de suite
    setError(null);
    setPending(files);
    const failed = await sendPhotos(propertyId, files);
    setPending([]);
    if (failed > 0) setError(`${failed} photo(s) n'ont pas pu être envoyées. Réessayez.`);
  };

  const removePhoto = async (photo: PropertyPhoto) => {
    setError(null);
    try {
      await deletePhoto(propertyId, photo.id);
      setPhotos((list) => list.filter((p) => p.id !== photo.id));
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const submit = async (e: SyntheticEvent) => {
    e.preventDefault();
    if (saving || uploading) return;

    if (fields.titre.trim().length < 3) return setError("Donnez un titre d'au moins 3 lettres.");
    if (!fields.type_bien) return setError("Choisissez le type de bien.");
    if (!fields.commune) return setError("Choisissez la commune.");
    if (!fields.prix || Number(fields.prix) <= 0) return setError("Indiquez le loyer par mois en FCFA.");

    const input: PropertyInput = {
      titre: fields.titre.trim(),
      type_bien: fields.type_bien,
      commune: fields.commune,
      quartier: fields.quartier.trim() || null,
      prix: Number(fields.prix),
      surface_m2: numberOrNull(fields.surface_m2),
      nombre_pieces: numberOrNull(fields.nombre_pieces),
      nombre_chambres: numberOrNull(fields.nombre_chambres),
      parking: fields.parking,
      description: fields.description.trim() || null,
      latitude: position ? position[0] : null,
      longitude: position ? position[1] : null,
    };

    setSaving(true);
    setError(null);
    try {
      if (editing) {
        await updateProperty(propertyId, input);
        navigate(`/biens/${propertyId}`);
        return;
      }
      const created = await createProperty(input);
      const failed = pending.length > 0 ? await sendPhotos(created.id, pending) : 0;
      if (failed > 0) {
        navigate(`/biens/${created.id}/modifier`, {
          replace: true,
          state: { notice: `Le bien est publié, mais ${failed} photo(s) n'ont pas pu être envoyées. Ajoutez-les à nouveau.` },
        });
      } else {
        navigate(`/biens/${created.id}`, { replace: true });
      }
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!window.confirm("Supprimer définitivement ce bien, ses photos et ses chiffres ? Pour le retirer de la location sans le supprimer, marquez-le « Loué ».")) return;
    setSaving(true);
    setError(null);
    try {
      await deleteProperty(propertyId);
      navigate("/biens", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
      setSaving(false);
    }
  };

  if (loadError || (editing && !Number.isInteger(propertyId))) {
    return (
      <div className="empty">
        <h2>Ce bien est introuvable</h2>
        <p>{loadError ?? "L'adresse de la page ne correspond à aucun de vos biens."}</p>
        <Link to="/biens" className="btn btn-primary">
          Revenir à mes biens
        </Link>
      </div>
    );
  }
  if (!loaded) return <p className="loading">Chargement…</p>;

  const focus = COMMUNE_CENTERS[fields.commune] ?? ABIDJAN_CENTER;

  return (
    <form className="page page-narrow" onSubmit={submit} noValidate>
      <Link to={editing ? `/biens/${propertyId}` : "/biens"} className="back-link">
        {editing ? "Retour au bien" : "Mes biens"}
      </Link>
      <header className="page-head">
        <h1>{editing ? "Modifier l'annonce" : "Ajouter un bien"}</h1>
      </header>

      <section className="panel form-section"><h2 className="form-wide">Le bien</h2>
        <label className="form-field form-wide">
          <span>Titre de l'annonce</span>
          <input className="input" value={fields.titre} maxLength={120} onChange={(e) => set("titre", e.target.value)} placeholder="Ex : 2 chambres salon avec balcon" />
        </label>
        <label className="form-field">
          <span>Type de bien</span>
          <select className="input" value={fields.type_bien} onChange={(e) => set("type_bien", e.target.value)}>
            <option value="">Choisir</option>
            {TYPES.map((t) => (
              <option key={t} value={t}>
                {capitalize(t)}
              </option>
            ))}
          </select>
        </label>
        <label className="form-field">
          <span>Loyer par mois (FCFA)</span>
          <input className="input" inputMode="numeric" value={fields.prix} onChange={digits("prix")} placeholder="Ex : 150000" />
        </label>
        <label className="form-field">
          <span>Chambres <em>facultatif</em></span>
          <input className="input" inputMode="numeric" value={fields.nombre_chambres} onChange={digits("nombre_chambres")} />
        </label>
        <label className="form-field">
          <span>Pièces <em>facultatif</em></span>
          <input className="input" inputMode="numeric" value={fields.nombre_pieces} onChange={digits("nombre_pieces")} />
        </label>
        <label className="form-field">
          <span>Surface en m² <em>facultatif</em></span>
          <input className="input" inputMode="numeric" value={fields.surface_m2} onChange={digits("surface_m2")} />
        </label>
        <label className="form-check">
          <input type="checkbox" checked={fields.parking} onChange={(e) => set("parking", e.target.checked)} />
          <span>Parking</span>
        </label>
        <label className="form-field form-wide">
          <span>Description <em>facultatif</em></span>
          <textarea
            className="input"
            rows={5}
            maxLength={2000}
            value={fields.description}
            onChange={(e) => set("description", e.target.value)}
            placeholder="Eau, courant, accès, sécurité, commerces à proximité…"
          />
        </label>
      </section>

      <section className="panel form-section"><h2 className="form-wide">Emplacement</h2>
        <label className="form-field">
          <span>Commune</span>
          <select className="input" value={fields.commune} onChange={(e) => set("commune", e.target.value)}>
            <option value="">Choisir</option>
            {COMMUNES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <label className="form-field">
          <span>Quartier <em>facultatif</em></span>
          <input className="input" value={fields.quartier} maxLength={80} onChange={(e) => set("quartier", e.target.value)} placeholder="Ex : Riviera 2" />
        </label>
        <div className="form-wide">
          <div className="map-head">
            <p>
              <strong>Position sur la carte</strong> <em>facultatif</em>
              <br />
              <span className="muted small">
                {position
                  ? "Cliquez ailleurs sur la carte pour déplacer le point."
                  : "Cliquez sur la carte à l'endroit du bien. Sans position, il est rattaché au centre de sa commune."}
              </span>
            </p>
            {position ? (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setPosition(null)}>
                Retirer la position
              </button>
            ) : null}
          </div>
          <LocationPicker value={position} onChange={setPosition} focus={focus} />
        </div>
      </section>

      <section className="panel form-section"><h2 className="form-wide">Photos</h2>
        <div className="form-wide">
          <PhotoDropzone
            photos={photos}
            pending={pending}
            uploading={uploading}
            onAdd={addPhotos}
            onRemovePhoto={removePhoto}
            onRemovePending={(i) => setPending((list) => list.filter((_, index) => index !== i))}
          />
        </div>
      </section>

      {error ? (
        <p className="form-error" role="alert">
          {error}
        </p>
      ) : null}

      <div className="form-actions">
        <button className="btn btn-primary" disabled={saving || uploading}>
          {saving ? "Enregistrement…" : editing ? "Enregistrer" : "Publier le bien"}
        </button>
        <Link to={editing ? `/biens/${propertyId}` : "/biens"} className="btn btn-ghost">
          Annuler
        </Link>
        {editing ? (
          <button type="button" className="btn btn-danger" onClick={remove} disabled={saving || uploading}>
            Supprimer le bien
          </button>
        ) : null}
      </div>
    </form>
  );
}
