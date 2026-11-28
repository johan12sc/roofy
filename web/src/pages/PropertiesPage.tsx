import { Link } from "react-router-dom";
import PropertiesTable from "../components/PropertiesTable";
import { useOwnerData } from "../data";

export default function PropertiesPage() {
  const { properties, byId, error, replace } = useOwnerData();

  if (error) {
    return (
      <div className="empty">
        <h2>Impossible de charger vos biens</h2>
        <p>{error}</p>
        <button className="btn btn-primary" onClick={() => window.location.reload()}>
          Réessayer
        </button>
      </div>
    );
  }
  if (!properties) return <p className="loading">Chargement…</p>;

  const online = properties.filter((p) => p.disponible).length;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Mes biens</h1>
          <p className="page-sub">
            {properties.length} annonce{properties.length > 1 ? "s" : ""}, dont {online} en ligne
          </p>
        </div>
        <Link to="/biens/nouveau" className="btn btn-primary">
          Ajouter un bien
        </Link>
      </header>

      {properties.length === 0 ? (
        <div className="empty">
          <h2>Aucun bien publié</h2>
          <p>Ajoutez un bien avec ses photos : il sera visible par les chercheurs dès l'enregistrement.</p>
          <Link to="/biens/nouveau" className="btn btn-primary">
            Ajouter un bien
          </Link>
        </div>
      ) : (
        <>
          <PropertiesTable properties={properties} stats={byId} editable onChange={replace} />
          <p className="muted small">
            Cliquez sur un loyer pour le modifier. Un bien marqué « Loué » disparaît des recherches, mais reste ici avec ses chiffres.
          </p>
        </>
      )}
    </div>
  );
}
