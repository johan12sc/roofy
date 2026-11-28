// src/data.ts : les biens du propriétaire et leurs chiffres, chargés ensemble
import { useEffect, useMemo, useState } from "react";
import { errorMessage, fetchMyProperties, fetchOwnerStats } from "./api";
import type { MyProperty, OwnerStats, PropertyStats } from "./api";

export function useOwnerData() {
  const [properties, setProperties] = useState<MyProperty[] | null>(null);
  const [stats, setStats] = useState<OwnerStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchMyProperties(), fetchOwnerStats()])
      .then(([p, s]) => {
        if (cancelled) return;
        setProperties(p);
        setStats(s);
      })
      .catch((e) => !cancelled && setError(errorMessage(e)));
    return () => {
      cancelled = true;
    };
  }, []);

  const byId = useMemo(
    () => new Map<number, PropertyStats>(stats?.items.map((s) => [s.property_id, s]) ?? []),
    [stats]
  );

  // Après une modification sur place (loyer, disponibilité) : on remplace la ligne
  const replace = (updated: MyProperty) =>
    setProperties((list) => list?.map((p) => (p.id === updated.id ? updated : p)) ?? list);

  return { properties, stats, byId, error, replace };
}
