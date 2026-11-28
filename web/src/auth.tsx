// src/auth.tsx : qui est connecté, pour tout le site
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { ApiError, clearToken, fetchMe, getToken, login } from "./api";
import type { User } from "./api";

type AuthValue = {
  user: User | null;
  loading: boolean;
  signIn: (telephone: string, code: string) => Promise<void>;
  signOut: () => void;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Au chargement de la page : si un token existe, on retrouve la personne connectée
  useEffect(() => {
    (async () => {
      try {
        if (getToken()) setUser(await fetchMe());
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) clearToken();
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const value = useMemo<AuthValue>(
    () => ({
      user,
      loading,
      signIn: async (telephone, code) => {
        await login(telephone, code);
        setUser(await fetchMe());
      },
      signOut: () => {
        clearToken();
        setUser(null);
      },
    }),
    [user, loading]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth doit être utilisé dans AuthProvider");
  return ctx;
}