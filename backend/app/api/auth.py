from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse, normalize_phone
from app.schemas.auth import Token
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token

router = APIRouter(prefix="/auth", tags=["Authentification"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    # Le numéro (déjà normalisé par le schéma) est l'identifiant : il doit être unique
    result = await db.execute(select(User).where(User.telephone == user_in.telephone))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Ce numéro est déjà utilisé")

    user = User(
        email=None,
        full_name=user_in.full_name,
        role=user_in.role,
        telephone=user_in.telephone,
        hashed_password=hash_password(user_in.password),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Ce numéro est déjà utilisé")
    await db.refresh(user)
    return user


# Le formulaire OAuth2 s'appelle « username » : on y met le numéro de téléphone
@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    phone = normalize_phone(form_data.username)
    user = None
    if phone:
        result = await db.execute(select(User).where(User.telephone == phone))
        user = result.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Numéro ou code incorrect")

    # Le token identifie la personne par son numéro d'identifiant interne
    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {"access_token": token, "token_type": "bearer"}


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = decode_access_token(token)
    sub = payload.get("sub") if payload else None
    if not sub or not str(sub).isdigit():
        raise HTTPException(status_code=401, detail="Token invalide")
    result = await db.execute(select(User).where(User.id == int(sub)))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user