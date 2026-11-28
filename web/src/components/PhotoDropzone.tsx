// Photos d'un bien : on glisse les fichiers dans la zone, ou on clique pour les choisir.
import { useEffect, useRef, useState } from "react";
import type { PropertyPhoto } from "../api";
import { imageUrl } from "../format";
import { MAX_PHOTOS, MAX_PHOTO_BYTES, PHOTO_TYPES } from "../places";

type Props = {
  photos: PropertyPhoto[]; // déjà sur le serveur
  pending: File[]; // en attente d'envoi
  uploading: boolean;
  onAdd: (files: File[]) => void;
  onRemovePhoto: (photo: PropertyPhoto) => void;
  onRemovePending: (index: number) => void;
};

export default function PhotoDropzone({ photos, pending, uploading, onAdd, onRemovePhoto, onRemovePending }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  // Aperçu des fichiers pas encore envoyés
  const [previews, setPreviews] = useState<string[]>([]);
  useEffect(() => {
    const urls = pending.map((f) => URL.createObjectURL(f));
    setPreviews(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [pending]);

  const total = photos.length + pending.length;
  const room = MAX_PHOTOS - total;

  const add = (list: FileList | null) => {
    if (!list || list.length === 0) return;
    const files = [...list];
    const good = files.filter((f) => PHOTO_TYPES.includes(f.type) && f.size <= MAX_PHOTO_BYTES);
    const kept = good.slice(0, Math.max(0, room));

    const problems: string[] = [];
    if (good.length < files.length) {
      problems.push(`${files.length - good.length} fichier(s) refusé(s) : JPG, PNG ou WEBP, 5 Mo maximum.`);
    }
    if (kept.length < good.length) problems.push(`Maximum ${MAX_PHOTOS} photos par bien.`);
    setNotice(problems.join(" ") || null);

    if (kept.length > 0) onAdd(kept);
  };

  return (
    <div className="photos">
      <div
        className={over ? "dropzone over" : "dropzone"}
        role="button"
        tabIndex={0}
        aria-disabled={room <= 0}
        onClick={() => room > 0 && input.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && room > 0) {
            e.preventDefault();
            input.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          add(e.dataTransfer.files);
        }}
      >
        <strong>{room > 0 ? "Glissez vos photos ici" : `Maximum atteint : ${MAX_PHOTOS} photos`}</strong>
        {room > 0 ? (
          <span>
            ou cliquez pour les choisir. JPG, PNG ou WEBP, 5 Mo par photo. {total} sur {MAX_PHOTOS}.
          </span>
        ) : null}
        <input
          ref={input}
          type="file"
          accept={PHOTO_TYPES.join(",")}
          multiple
          hidden
          onChange={(e) => {
            add(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {notice ? (
        <p className="field-error" role="alert">
          {notice}
        </p>
      ) : null}
      {uploading ? <p className="muted small">Envoi des photos…</p> : null}

      {total > 0 ? (
        <ul className="photo-grid">
          {photos.map((photo, i) => (
            <li key={photo.id}>
              <img src={imageUrl(photo.url) ?? ""} alt={`Photo ${i + 1}`} />
              {i === 0 ? <span className="photo-tag">Photo principale</span> : null}
              <button type="button" className="photo-remove" onClick={() => onRemovePhoto(photo)} aria-label={`Supprimer la photo ${i + 1}`}>
                Supprimer
              </button>
            </li>
          ))}
          {pending.map((file, i) => (
            <li key={`${file.name}-${file.size}-${i}`} className="photo-pending">
              {previews[i] ? <img src={previews[i]} alt={file.name} /> : null}
              <span className="photo-tag">{uploading ? "Envoi…" : "À envoyer"}</span>
              {uploading ? null : (
                <button type="button" className="photo-remove" onClick={() => onRemovePending(i)} aria-label={`Retirer ${file.name}`}>
                  Retirer
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
