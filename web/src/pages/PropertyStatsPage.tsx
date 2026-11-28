import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage, fetchMyProperty, fetchPropertyStats, updateProperty } from "../api";
import type { MyPropertyDetail, PropertyStatsDetail } from "../api";
import BarChart from "../components/BarChart";
import Funnel from "../components/Funnel";
import { AvailabilitySwitch, InlineEdit, PeriodSwitch, StatStrip } from "../components/ui";
import { capitalize, formatNumber, formatPercent, formatPrice, imageUrl } from "../format";

export default function PropertyStatsPage() {
  const { id } = useParams();
  const propertyId = Number(id);

  const [property, setProperty] = useState<MyPropertyDetail | null>(null);
  const [stats, setStats] = useState<PropertyStatsDetail | null>(null);
  const [days, setDays] = useState(30);
  const [error, setError] = useState<string | null>(null);
  const [switching, setSwitching] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isInteger(propertyId)) return;
    let cancelled = false;
    fetchMyProperty(propertyId)
      .then((p) => !cancelled && setProperty(p))
      .catch((e) => !cancelled && setError(errorMessage(e)));
    return () => {
      cancelled = true;
    };
  }, [propertyId]);

  useEffect(() => {
    if (!Number.isInteger(propertyId)) return;
    let cancelled = false;
    fetchPropertyStats(propertyId, days)
      .then((s) => !cancelled && setStats(s))
      .catch((e) => !cancelled && setError(errorMessage(e)));
    return () => {
      cancelled = true;
    };
  }, [propertyId, days]);

  if (!Number.isInteger(propertyId) || error) {
    return (
      <div className="empty">
        <h2>Ce bien est introuvable</h2>
        <p>{error ?? "L'adresse de la page ne correspond à aucun de vos biens."}</p>
        <Link to="/biens" className="btn btn-primary">
          Revenir à mes biens
        </Link>
      </div>
    );
  }
  if (!property || !stats) return <p className="loading">Chargement…</p>;

  const place = [property.quartier, property.commune].filter(Boolean).join(", ");
  const photos = property.photos.map((p) => imageUrl(p.url)).filter((u): u is string => Boolean(u));
  const facts = [
    property.nombre_chambres != null ? `${property.nombre_chambres} chambre${property.nombre_chambres > 1 ? "s" : ""}` : null,
    property.nombre_pieces != null ? `${property.nombre_pieces} pièce${property.nombre_pieces > 1 ? "s" : ""}` : null,
    property.surface_m2 != null ? `${property.surface_m2} m²` : null,
    property.parking ? "Parking" : null,
  ].filter(Boolean);
  const periodViews = stats.daily.reduce((s, d) => s + d.views, 0);
  const periodContacts = stats.daily.reduce((s, d) => s + d.contacts, 0);

  const toggle = async (next: boolean) => {
    setSwitching(true);
    setSwitchError(null);
    try {
      setProperty(await updateProperty(property.id, { disponible: next }));
    } catch (e) {
      setSwitchError(errorMessage(e));
    } finally {
      setSwitching(false);
    }
  };

  const savePrice = async (value: string) => {
    const prix = Number(value);
    if (!Number.isInteger(prix) || prix <= 0) throw new Error("Entrez un loyer en FCFA.");
    setProperty(await updateProperty(property.id, { prix }));
  };

  const saveDescription = async (value: string) => {
    setProperty(await updateProperty(property.id, { description: value || null }));
  };

  return (
    <div className="page">
      <Link to="/biens" className="back-link">
        Mes biens
      </Link>

      <header className="page-head">
        <div>
          <h1>{property.titre || capitalize(property.type_bien) || "Bien"}</h1>
          <p className="page-sub">
            {[capitalize(property.type_bien), place, ...facts].filter(Boolean).join(" · ")}
          </p>
        </div>
        <Link to={`/biens/${property.id}/modifier`} className="btn btn-ghost">
          Modifier l'annonce
        </Link>
      </header>

      <section className="panel property-summary">
        <div className="property-photos">
          {photos.length === 0 ? (
            <Link to={`/biens/${property.id}/modifier`} className="photo-none">
              Aucune photo. Cliquez pour en ajouter.
            </Link>
          ) : (
            photos.slice(0, 4).map((src, i) => <img key={src} src={src} alt={i === 0 ? "Photo principale du bien" : ""} />)
          )}
        </div>
        <dl className="property-fields">
          <div>
            <dt>Loyer par mois</dt>
            <dd>
              <InlineEdit value={String(property.prix ?? "")} label="le loyer" numeric onSave={savePrice}>
                <span className="price">{property.prix != null ? formatPrice(property.prix) : "Non renseigné"}</span>
              </InlineEdit>
            </dd>
          </div>
          <div>
            <dt>Disponibilité</dt>
            <dd>
              <AvailabilitySwitch on={property.disponible} disabled={switching} onChange={toggle} />
              <p className="muted small">
                {property.disponible
                  ? "Visible par les chercheurs."
                  : "Retiré des recherches. L'annonce et ses chiffres sont conservés."}
              </p>
              {switchError ? (
                <p className="field-error" role="alert">
                  {switchError}
                </p>
              ) : null}
            </dd>
          </div>
          <div className="property-description">
            <dt>Description</dt>
            <dd>
              <InlineEdit
                value={property.description ?? ""}
                label="la description"
                multiline
                maxLength={2000}
                onSave={saveDescription}
              >
                <span className={property.description ? "description" : "description muted"}>
                  {property.description || "Aucune description."}
                </span>
              </InlineEdit>
            </dd>
          </div>
        </dl>
      </section>

      <section>
        <h2 className="section-title">Depuis la publication</h2>
        <StatStrip
          items={[
            { label: "Vues", value: formatNumber(stats.views), hint: "Ouvertures de l'annonce" },
            { label: "Visiteurs", value: formatNumber(stats.unique_views), hint: "Personnes différentes" },
            { label: "Favoris", value: formatNumber(stats.favorites), hint: "Mises en favori" },
            { label: "Contacts", value: formatNumber(stats.contacts), hint: "Appuis sur Appeler ou WhatsApp" },
            { label: "Conversion", value: formatPercent(stats.conversion_rate), hint: "Visiteurs qui vous ont contacté" },
          ]}
        />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Activité par jour</h2>
          <PeriodSwitch value={days} onChange={setDays} />
        </div>
        <div className="charts">
          <div>
            <h3>
              Vues <span>{formatNumber(periodViews)} sur {days} jours</span>
            </h3>
            <BarChart data={stats.daily.map((d) => ({ date: d.date, value: d.views }))} unit={["vue", "vues"]} tone="views" />
          </div>
          <div>
            <h3>
              Contacts <span>{formatNumber(periodContacts)} sur {days} jours</span>
            </h3>
            <BarChart
              data={stats.daily.map((d) => ({ date: d.date, value: d.contacts }))}
              unit={["contact", "contacts"]}
              tone="contacts"
              height={130}
            />
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>De la vue au contact</h2>
        </div>
        <Funnel stats={stats} />
      </section>
    </div>
  );
}
