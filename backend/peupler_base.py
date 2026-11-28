# peupler_base.py
# Remplit une base VIDE avec des données de démonstration pour la soutenance :
#   - 15 propriétaires, 5 chercheurs (code de connexion : 1234 pour tous) ;
#   - 100 biens répartis sur les 10 communes et les 4 types, avec photos et descriptions ;
#   - une cour de 9 logements suivie dans Roofy Gestion (locataires, avances, paiements) ;
#   - des favoris et une activité SIMULÉE (vues, contacts) sur 30 jours pour les statistiques.
#
# Les photos viennent de seed/photos/ (Pexels et Wikimedia Commons, voir seed/photos/credits.json).
# Elles sont copiées dans uploads/properties/<id>/ comme si le propriétaire les avait envoyées.
#
# Utilisation (dans backend/) :
#   python vider_base.py --oui      (si la base contient déjà des données)
#   python peupler_base.py
import asyncio
import random
import secrets
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import hash_password
from app.core.storage import UPLOADS_DIR
from app.models.favorite import Favorite
from app.models.gestion import Building, Lease, OwnerProfile, Payment, Tenant, Unit
from app.models.property import Property
from app.models.property_event import PropertyEvent
from app.models.property_image import PropertyImage
from app.models.user import User

PHOTOS = Path("seed") / "photos"
CODE = "1234"  # code à 4 chiffres de tous les comptes de démonstration
AUJOURDHUI = date.today()
rng = random.Random(2026)  # graine fixe : on obtient toujours les mêmes données

# ---------------------------------------------------------------------------
# Personnes (inventées)
# ---------------------------------------------------------------------------
PROPRIETAIRES = [
    "N'Golo Herman", "Niango Marcel", "Fatou Diabaté", "Konan Koffi Serge",
    "Aya Nathalie N'Guessan", "Moussa Traoré", "Akissi Brou Pélagie", "Ibrahim Ouattara",
    "Amenan Christelle Kouassi", "Didier Gnahoré", "Mariam Koné", "Jean-Baptiste Aké",
    "Rokia Bamba", "Sylvain Zadi", "Emmanuel Dosso",
]
CHERCHEURS = ["Mariam Drissa", "Grâce Koffi", "Awa Sangaré", "Junior Kouakou", "Ruth Adou"]
LOCATAIRES = [
    "Ange Kouassi", "Salimata Coulibaly", "Hervé Tanoh", "Mireille Ehui",
    "Abdoulaye Sylla", "Prisca Yapi", "Cédric Lago", "Esther Ahoua",
]

# ---------------------------------------------------------------------------
# Où sont les biens
# ---------------------------------------------------------------------------
REPARTITION = {  # commune: (studios, appartements, maisons, villas)
    "Cocody": (4, 8, 2, 4), "Yopougon": (5, 6, 4, 0), "Abobo": (4, 4, 4, 0),
    "Marcory": (2, 5, 1, 2), "Koumassi": (3, 4, 2, 0), "Bingerville": (1, 3, 3, 2),
    "Adjamé": (3, 3, 1, 0), "Port-Bouët": (2, 3, 2, 0), "Treichville": (2, 4, 1, 0),
    "Plateau": (2, 4, 0, 0),
}
QUARTIERS = {
    "Cocody": ["Angré 8e tranche", "Riviera 2", "Riviera Palmeraie", "Deux-Plateaux Vallon", "Blockhauss", "Saint-Jean"],
    "Yopougon": ["Niangon Nord", "Selmer", "Maroc", "Sideci", "Toits Rouges", "Ananeraie"],
    "Abobo": ["Abobo Baoulé", "PK 18", "Avocatier", "Anador", "Belleville"],
    "Marcory": ["Zone 4", "Biétry", "Marcory Résidentiel", "Anoumabo", "Remblais"],
    "Koumassi": ["Sicogi", "Grand Campement", "Koumassi Centre", "Remblais"],
    "Bingerville": ["Bingerville Centre", "Fêtê", "Akandjé", "Santé"],
    "Adjamé": ["Williamsville", "220 Logements", "Adjamé Liberté", "Bracodi"],
    "Port-Bouët": ["Gonzagueville", "Vridi", "Jean Folly", "Adjouffou"],
    "Treichville": ["Arras", "Biafra", "Avenue 21", "Belleville"],
    "Plateau": ["Plateau Centre", "Indénié"],
}
CENTRES = {  # coordonnées approximatives du centre de chaque commune
    "Cocody": (5.3600, -3.9900), "Yopougon": (5.3450, -4.0800), "Abobo": (5.4200, -4.0200),
    "Marcory": (5.3030, -3.9800), "Koumassi": (5.2950, -3.9500), "Bingerville": (5.3550, -3.8850),
    "Adjamé": (5.3650, -4.0250), "Port-Bouët": (5.2550, -3.9300), "Treichville": (5.2950, -4.0050),
    "Plateau": (5.3240, -4.0200),
}
GAMME = {  # A : communes chères, B : intermédiaires, C : populaires
    "Cocody": "A", "Plateau": "A", "Marcory": "A",
    "Bingerville": "B", "Treichville": "B", "Koumassi": "B", "Port-Bouët": "B",
    "Yopougon": "C", "Abobo": "C", "Adjamé": "C",
}
# Loyer mensuel (FCFA) : fourchette par gamme, type et nombre de chambres
LOYERS = {
    "A": {"studio": (100_000, 180_000), 1: (180_000, 250_000), 2: (250_000, 400_000), 3: (400_000, 650_000),
          "maison": (300_000, 550_000), "villa": (700_000, 1_500_000)},
    "B": {"studio": (60_000, 90_000), 1: (100_000, 150_000), 2: (150_000, 230_000), 3: (230_000, 350_000),
          "maison": (150_000, 300_000), "villa": (400_000, 800_000)},
    "C": {"studio": (40_000, 70_000), 1: (70_000, 110_000), 2: (110_000, 170_000), 3: (160_000, 250_000),
          "maison": (100_000, 200_000), "villa": (300_000, 500_000)},
}

# Photos de villas qui montrent une piscine (la description doit le dire)
VILLAS_AVEC_PISCINE = {"pexels_34378030.jpg", "pexels_26859026.jpg", "pexels_6032280.jpg"}

# Vraies photos de rues d'Abidjan (Wikimedia Commons), ajoutées aux biens du quartier montré
VUES_DE_QUARTIER = {
    "Angré 8e tranche": "quartier_cocody/wikimedia_57.jpg",      # boulevard Latrille à Angré
    "Deux-Plateaux Vallon": "quartier_cocody/wikimedia_132.jpg",  # une rue des Deux-Plateaux
    "Indénié": "quartier_plateau/wikimedia_3.jpg",               # rue de l'Indénié
}


def photos(categorie: str) -> list[Path]:
    return sorted((PHOTOS / categorie).glob("*.jpg"))


def arrondi(montant: float, pas: int = 5000) -> int:
    return int(round(montant / pas) * pas)


@dataclass
class Bien:
    commune: str
    type_bien: str
    quartier: str = ""
    chambres: int = 1
    pieces: int = 1
    surface: int = 0
    prix: int = 0
    parking: int = 0
    etage: int = 0
    titre: str = ""
    description: str = ""
    photos: list[Path] = field(default_factory=list)
    disponible: bool = True


# ---------------------------------------------------------------------------
# Caractéristiques, titre et description d'un bien
# ---------------------------------------------------------------------------
def caracteristiques(b: Bien) -> None:
    g = GAMME[b.commune]
    if b.type_bien == "studio":
        b.chambres, b.pieces = 1, 1
        b.surface = rng.randint(20, 35)
        lo, hi = LOYERS[g]["studio"]
        b.parking = 1 if g == "A" and rng.random() < 0.4 else 0
    elif b.type_bien == "appartement":
        b.chambres = rng.choice([1, 2, 2, 3] if g != "C" else [1, 1, 2, 3])
        b.pieces = b.chambres + 1
        b.surface = {1: rng.randint(45, 60), 2: rng.randint(65, 95), 3: rng.randint(100, 140)}[b.chambres]
        lo, hi = LOYERS[g][b.chambres]
        b.parking = 1 if (g == "A" or rng.random() < 0.4) else 0
        b.etage = rng.randint(1, 4)
    elif b.type_bien == "maison":
        b.chambres = rng.choice([2, 3, 3, 4])
        b.pieces = b.chambres + 1
        b.surface = rng.randint(80, 100) + 20 * (b.chambres - 2)
        lo, hi = LOYERS[g]["maison"]
        lo, hi = lo + (b.chambres - 2) * (hi - lo) // 4, hi
        b.parking = 1 if rng.random() < 0.6 else 0
    else:  # villa
        b.chambres = rng.choice([4, 4, 5])
        b.pieces = b.chambres + 2
        b.surface = rng.randint(250, 520)
        lo, hi = LOYERS[g]["villa"]
        b.parking = 1
    b.prix = arrondi(rng.uniform(lo, hi))


def rediger(b: Bien) -> None:
    lieu = f"{b.commune} {b.quartier}"
    piscine = b.photos and b.photos[0].name in VILLAS_AVEC_PISCINE
    acces = rng.choice([
        "à quelques minutes de la voie principale",
        "dans une rue calme et bitumée",
        "proche des commerces, des écoles et des transports",
        "facile d'accès en taxi et en gbaka",
    ])
    compteurs = "Compteurs d'eau et d'électricité individuels."
    if b.type_bien == "studio":
        b.titre = f"Studio à {lieu}"
        # La photo de façade d'un studio est toujours celle d'un immeuble
        parking = " Parking dans la cour." if b.parking else ""
        b.description = (
            f"Studio de {b.surface} m² dans un petit immeuble sécurisé, {acces}. Une grande pièce lumineuse "
            f"avec coin cuisine (évier et plan de travail), douche et WC intérieurs.{parking} {compteurs} "
            f"Idéal pour une personne seule ou un étudiant. Logement vide, disponible immédiatement."
        )
    elif b.type_bien == "appartement":
        etage = "au rez-de-chaussée" if b.etage == 0 else f"au {b.etage}{'er' if b.etage == 1 else 'e'} étage"
        chambres = "1 chambre" if b.chambres == 1 else f"{b.chambres} chambres avec placards"
        b.titre = f"Appartement {b.pieces} pièces à {lieu}"
        parking = " Parking dans la cour." if b.parking else ""
        gardien = " Gardien jour et nuit." if GAMME[b.commune] == "A" else ""
        b.description = (
            f"Appartement de {b.pieces} pièces ({b.surface} m²) {etage} d'une résidence calme, {acces}. "
            f"Séjour lumineux, {chambres}, cuisine avec placards et évier, salle d'eau avec douche et WC"
            f"{', balcon' if b.etage else ''}.{parking}{gardien} {compteurs} Logement vide, disponible immédiatement."
        )
    elif b.type_bien == "maison":
        b.titre = f"Maison {b.pieces} pièces à {lieu}"
        cour = "avec cour et parking" if b.parking else "avec petite cour"
        b.description = (
            f"Maison de {b.pieces} pièces ({b.surface} m²) {cour}, fermée par un portail, {acces}. "
            f"Grand salon, {b.chambres} chambres dont une avec salle d'eau, cuisine avec placards, "
            f"salle d'eau commune avec douche et WC. {compteurs} Idéale pour une famille. "
            f"Logement vide, disponible immédiatement."
        )
    else:
        b.titre = f"Villa {b.chambres} chambres à {lieu}"
        exterieur = "piscine, terrasse et jardin" if piscine else "grand jardin et terrasse"
        b.description = (
            f"Villa de {b.pieces} pièces sur {b.surface} m² avec {exterieur}, {acces}. "
            f"Double séjour, {b.chambres} chambres toutes avec salle d'eau, cuisine équipée de placards, "
            f"buanderie. Garage et parking pour plusieurs véhicules, portail et gardiennage. "
            f"{compteurs} Logement vide, disponible immédiatement."
        )


# ---------------------------------------------------------------------------
# Photos d'un bien (la façade est partagée par les logements d'un même immeuble)
# ---------------------------------------------------------------------------
def choisir_photos(b: Bien, facade: Path) -> None:
    def tirer(cat: str, n: int = 1) -> list[Path]:
        return rng.sample(photos(cat), n)

    if b.type_bien == "studio":
        # pexels_10847197 montre un escalier intérieur : réservée aux maisons
        piece = rng.choice(photos("studio") + [PHOTOS / "piece_carrelee" / "pexels_803908.jpg"])
        b.photos = [facade, piece, *tirer("salle_eau")]
    elif b.type_bien == "appartement":
        b.photos = [facade, *tirer("piece_vide", 2), *tirer("cuisine"), *tirer("salle_eau")]
    elif b.type_bien == "maison":
        b.photos = [facade, rng.choice(photos("piece_carrelee")), *tirer("piece_vide"),
                    *tirer("cuisine"), *tirer("salle_eau")]
    else:
        b.photos = [facade, *tirer("piece_vide", 2), *tirer("cuisine"), *tirer("salle_eau", 2)]
    # Une vraie photo du quartier, seulement quand elle montre CE quartier
    vue = VUES_DE_QUARTIER.get(b.quartier)
    if vue:
        b.photos.append(PHOTOS / vue)


# ---------------------------------------------------------------------------
# Construction de la liste des 100 biens et répartition entre propriétaires
# ---------------------------------------------------------------------------
def construire_biens() -> list[list[Bien]]:
    # Propriétaire 1 (Adjoua Marie Kouamé) : l'exemple vu ensemble
    appart = Bien("Cocody", "appartement", quartier="Angré 8e tranche", chambres=2, pieces=3,
                  surface=90, prix=300_000, parking=1, etage=2)
    appart.titre = "Appartement 3 pièces à Cocody Angré 8e tranche"
    appart.description = (
        "Appartement de 3 pièces au 2e étage d'une résidence calme et sécurisée, à 5 minutes du "
        "carrefour Angré Château. Grand séjour lumineux, 2 chambres avec placards, cuisine avec "
        "évier et rangements, salle d'eau avec douche, balcon. Parking dans la cour, gardien jour "
        "et nuit, eau et électricité au compteur individuel. Disponible immédiatement, logement vide."
    )
    appart.photos = [PHOTOS / "facade_immeuble" / "wikimedia_34.jpg",
                     PHOTOS / "piece_vide" / "pexels_7865621.jpg",
                     PHOTOS / "piece_vide" / "pexels_34446576.jpg",
                     PHOTOS / "cuisine" / "pexels_7587380.jpg",
                     PHOTOS / "salle_eau" / "pexels_4194867.jpg",
                     PHOTOS / "quartier_cocody" / "wikimedia_57.jpg"]
    studio = Bien("Yopougon", "studio", quartier="Niangon Nord", chambres=1, pieces=1,
                  surface=28, prix=60_000, parking=0)
    studio.titre = "Studio à Yopougon Niangon Nord"
    studio.description = (
        "Studio au rez-de-chaussée de la Cour Kouamé (9 logements), à 300 m de la voie principale "
        "de Niangon Nord. Une grande pièce carrelée avec coin cuisine (évier et plan de travail), "
        "douche et WC intérieurs, compteur d'électricité individuel. Idéal pour une personne seule "
        "ou un étudiant. Logement vide, disponible le 1er du mois."
    )
    studio.photos = [PHOTOS / "facade_cour" / "pexels_15824791.jpg",  # réservée à la Cour Kouamé
                     PHOTOS / "studio" / "pexels_33893215.jpg",
                     PHOTOS / "salle_eau" / "pexels_5825561.jpg"]

    # Les 98 autres biens, d'après le tableau de répartition
    a_faire: list[Bien] = []
    for commune, nombres in REPARTITION.items():
        for type_bien, n in zip(("studio", "appartement", "maison", "villa"), nombres):
            a_faire += [Bien(commune, type_bien) for _ in range(n)]
    a_faire.remove(next(b for b in a_faire if b.commune == "Cocody" and b.type_bien == "appartement"))
    a_faire.remove(next(b for b in a_faire if b.commune == "Yopougon" and b.type_bien == "studio"))

    # Chaque propriétaire possède des biens dans une ou deux communes voisines dans la liste
    tailles = [12, 10, 9, 8, 8, 7, 7, 6, 6, 6, 5, 5, 5, 4]
    portefeuilles: list[list[Bien]] = [[appart, studio]]
    i = 0
    facades = {"immeuble": photos("facade_immeuble"), "maison": photos("facade_maison"),
               "villa": photos("facade_villa")}
    compteur = {"immeuble": 1, "maison": 0, "villa": 0}  # immeuble : décale après l'exemple
    for taille in tailles:
        lot = a_faire[i:i + taille]
        i += taille
        # Les appartements et studios d'un propriétaire dans un même quartier = un même immeuble
        immeubles: dict[tuple[str, str], Path] = {}
        for b in lot:
            caracteristiques(b)
            if b.type_bien in ("studio", "appartement"):
                cle = (b.commune, rng.choice(QUARTIERS[b.commune][:2]))
                b.quartier = cle[1]
                if cle not in immeubles:
                    liste = facades["immeuble"]
                    immeubles[cle] = liste[compteur["immeuble"] % len(liste)]
                    compteur["immeuble"] += 1
                facade = immeubles[cle]
            else:
                b.quartier = rng.choice(QUARTIERS[b.commune])
                genre = "villa" if b.type_bien == "villa" else "maison"
                liste = facades[genre]
                facade = liste[compteur[genre] % len(liste)]
                compteur[genre] += 1
            choisir_photos(b, facade)
            rediger(b)
        portefeuilles.append(lot)
    assert sum(len(p) for p in portefeuilles) == 100
    return portefeuilles


def position(commune: str) -> tuple[float, float]:
    lat, lon = CENTRES[commune]
    return round(lat + rng.uniform(-0.008, 0.008), 6), round(lon + rng.uniform(-0.008, 0.008), 6)


def mois(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


# ---------------------------------------------------------------------------
# Écriture en base
# ---------------------------------------------------------------------------
async def main() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as db:
        if (await db.scalar(select(func.count()).select_from(User))) or \
           (await db.scalar(select(func.count()).select_from(Property))):
            raise SystemExit("La base n'est pas vide. Lancez d'abord :  python vider_base.py --oui")

        code = hash_password(CODE)
        proprietaires = [
            User(full_name=nom, role="proprietaire", telephone=f"07000000{k:02d}", hashed_password=code)
            for k, nom in enumerate(PROPRIETAIRES, start=1)
        ]
        chercheurs = [
            User(full_name=nom, role="chercheur", telephone=f"05000000{k:02d}", hashed_password=code)
            for k, nom in enumerate(CHERCHEURS, start=1)
        ]
        db.add_all(proprietaires + chercheurs)
        await db.flush()

        # --- Les 100 biens et leurs photos
        tous: list[Property] = []
        nb_photos = 0
        for owner, lot in zip(proprietaires, construire_biens()):
            for b in lot:
                lat, lon = position(b.commune)
                p = Property(
                    transaction="location", frequence_prix="mois", type_bien=b.type_bien,
                    commune=b.commune, quartier=b.quartier, prix=b.prix, surface_m2=b.surface,
                    nombre_pieces=b.pieces, nombre_chambres=b.chambres, parking=b.parking,
                    titre=b.titre, description=b.description, owner_id=owner.id,
                    disponible=b.disponible, latitude=lat, longitude=lon,
                )
                db.add(p)
                await db.flush()
                dossier = UPLOADS_DIR / "properties" / str(p.id)
                dossier.mkdir(parents=True, exist_ok=True)
                for pos, src in enumerate(b.photos):
                    nom = f"{uuid.uuid4().hex}.jpg"
                    shutil.copyfile(src, dossier / nom)
                    db.add(PropertyImage(property_id=p.id, url=f"/uploads/properties/{p.id}/{nom}", position=pos))
                    nb_photos += 1
                tous.append(p)

        # --- Roofy Gestion : la Cour Kouamé (9 logements) d'Adjoua Marie Kouamé
        adjoua = proprietaires[0]
        db.add(OwnerProfile(user_id=adjoua.id, nom_recu="N'Golo Herman",
                            telephone=adjoua.telephone, adresse="Cocody Angré, 8e tranche"))
        cour = Building(owner_id=adjoua.id, nom="Cour Kouamé", commune="Yopougon",
                        quartier="Niangon Nord", adresse="À 300 m de la voie principale de Niangon Nord")
        db.add(cour)
        await db.flush()
        studio_publie = next(p for p in tous if p.owner_id == adjoua.id and p.type_bien == "studio")
        logements = [  # nom, type, chambres, loyer
            ("Porte 1", "studio", 1, 60_000), ("Porte 2", "studio", 1, 60_000),
            ("Porte 3", "studio", 1, 60_000), ("Porte 4", "studio", 1, 60_000),
            ("Porte 5", "appartement", 1, 100_000), ("Porte 6", "appartement", 1, 100_000),
            ("Porte 7", "appartement", 1, 100_000), ("Porte 8", "appartement", 2, 150_000),
            ("Porte 9", "appartement", 2, 150_000),
        ]
        units = []
        for nom, t, ch, loyer in logements:
            u = Unit(owner_id=adjoua.id, building_id=cour.id, nom=nom, type_bien=t,
                     nombre_chambres=ch, loyer=loyer,
                     property_id=studio_publie.id if nom == "Porte 4" else None)  # le logement libre
            db.add(u)
            units.append(u)
        await db.flush()

        # Chaque locataire : (logement, mois d'entrée, mois d'avance, situation actuelle)
        #   "a_jour" : tout payé ; "partiel" : ce mois payé en partie ;
        #   "retard" : ni le mois dernier ni ce mois ; "ce_mois" : seul ce mois reste à payer
        situations = [
            (0, 1, 2, "a_jour"), (1, 3, 2, "partiel"), (2, 6, 2, "ce_mois"),
            (4, 2, 3, "a_jour"), (5, 4, 2, "retard"), (6, 7, 2, "a_jour"),
            (7, 1, 3, "partiel"), (8, 5, 2, "ce_mois"),
        ]
        ce_mois = date(AUJOURDHUI.year, AUJOURDHUI.month, 1)
        payes: list[tuple[date, Payment]] = []
        for k, ((idx, debut_m, avance, situation), nom) in enumerate(zip(situations, LOCATAIRES)):
            u = units[idx]
            t = Tenant(owner_id=adjoua.id, nom=nom, telephone=f"01000000{k + 1:02d}")
            db.add(t)
            await db.flush()
            debut = date(AUJOURDHUI.year, debut_m, 1)
            bail = Lease(owner_id=adjoua.id, unit_id=u.id, tenant_id=t.id, date_debut=debut,
                         loyer=u.loyer, avance_mois=avance, caution=2 * u.loyer)
            db.add(bail)
            await db.flush()
            m = mois(debut, avance)  # premier mois à payer après l'avance
            while m <= ce_mois:
                dernier = m == ce_mois
                avant_dernier = m == mois(ce_mois, -1)
                if (situation == "retard" and (dernier or avant_dernier)) or \
                   (situation == "ce_mois" and dernier):
                    m = mois(m, 1)
                    continue
                montants = [bail.loyer]
                if situation == "partiel" and dernier:
                    montants = [bail.loyer // 2]
                elif rng.random() < 0.15 and not dernier:
                    montants = [bail.loyer // 2, bail.loyer - bail.loyer // 2]  # payé en 2 fois
                for j, montant in enumerate(montants):
                    jour = min(rng.randint(1, 8) + 10 * j, 28)
                    quand = date(m.year, m.month, jour)
                    if quand > AUJOURDHUI:
                        quand = AUJOURDHUI
                    payes.append((quand, Payment(
                        owner_id=adjoua.id, lease_id=bail.id, periode=m, montant=montant,
                        date_paiement=quand, mode=rng.choice(["especes", "especes", "mobile_money", "virement"]),
                        numero_recu="", token=secrets.token_urlsafe(24),
                    )))
                m = mois(m, 1)
        # Numéros de reçus dans l'ordre des dates, par année
        payes.sort(key=lambda x: x[0])
        par_annee: dict[int, int] = {}
        for quand, pay in payes:
            par_annee[quand.year] = par_annee.get(quand.year, 0) + 1
            pay.numero_recu = f"R-{quand.year}-{par_annee[quand.year]:04d}"
            db.add(pay)

        # --- Favoris des chercheurs
        for c in chercheurs:
            for p in rng.sample(tous, rng.randint(3, 7)):
                db.add(Favorite(user_id=c.id, property_id=p.id))

        # --- Activité SIMULÉE sur 30 jours (vues et contacts) pour les statistiques
        maintenant = datetime.now(timezone.utc)
        nb_evts = 0
        for p in tous:
            for _ in range(rng.randint(3, 45)):
                visiteur = f"d:demo-{rng.randint(1, 400):04d}"
                quand = maintenant - timedelta(days=rng.uniform(0, 30))
                db.add(PropertyEvent(property_id=p.id, kind="view", viewer_key=visiteur, created_at=quand))
                nb_evts += 1
                if rng.random() < 0.12:
                    db.add(PropertyEvent(property_id=p.id, kind=rng.choice(["call", "whatsapp"]),
                                         viewer_key=visiteur, created_at=quand + timedelta(minutes=3)))
                    nb_evts += 1

        await db.commit()
    await engine.dispose()

    print(f"Comptes : {len(PROPRIETAIRES)} propriétaires (07 00 00 00 01 à 15), "
          f"{len(CHERCHEURS)} chercheurs (05 00 00 00 01 à 05). Code : {CODE}")
    print(f"Biens : {len(tous)}, photos : {nb_photos}")
    print(f"Roofy Gestion : Cour Kouamé, 9 logements, {len(situations)} locataires, {len(payes)} paiements")
    print(f"Activité simulée : {nb_evts} évènements")


if __name__ == "__main__":
    asyncio.run(main())
