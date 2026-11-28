// src/auth.tsx : qui est connecté
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { ApiError, clearToken, fetchMe, getToken, login, setUnauthorizedHandler } from "./api";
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

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    (async () => {
      try {
        if (getToken()) setUser(await fetchMe());
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) clearToken();
      } finally {
        setLoading(false);
      }
    })();
    return () => setUnauthorizedHandler(null);
  }, []);

  const value = useMemo<AuthValue>(
    () => ({
      user,
      loading,
      signIn: async (telephone, code) => {
        await login(telephone, code);
        const me = await fetchMe();
        // L'application de gestion est réservée aux propriétaires
        if (me.role !== "proprietaire") {
          clearToken();
          throw new Error("Cette application est réservée aux comptes propriétaire.");
        }
        setUser(me);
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
