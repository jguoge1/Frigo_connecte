import { useCallback, useEffect, useState } from 'react';
import { API_BASE_URL, DEFAULT_HOUSEHOLD_ID } from '../constants/api';
import { getItemIcon } from '../constants/itemIcon';

const resolveIcon = (icon: string | undefined, name: string): string => {
  if (icon && icon !== '📦') return icon;
  const matched = getItemIcon(name);
  return matched !== '📦' ? matched : icon || '📦';
};

export interface FridgeItem {
  id: string;
  name: string;
  icon: string;
  days_left: number;
  expiry_date?: string | null;
}

interface InventoryItemApi {
  id: string;
  name: string;
  icon?: string | null;
  expiry_date?: string | null;
  days_left?: number | null;
}

const computeDaysLeft = (expiryDate?: string | null): number => {
  if (!expiryDate) return 7;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(expiryDate);
  target.setHours(0, 0, 0, 0);
  return Math.round((target.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
};

const daysToIsoDate = (daysLeft: number): string => {
  const date = new Date();
  date.setDate(date.getDate() + daysLeft);
  return date.toISOString().split('T')[0];
};

const mapApiItemToFridgeItem = (item: InventoryItemApi): FridgeItem => ({
  id: item.id,
  name: item.name,
  icon: resolveIcon(item.icon ?? undefined, item.name),
  expiry_date: item.expiry_date ?? null,
  days_left:
    typeof item.days_left === 'number'
      ? item.days_left
      : computeDaysLeft(item.expiry_date),
});

export function useFridge(
  sortByExpiry: boolean,
  householdId: string = DEFAULT_HOUSEHOLD_ID
) {
  const [items, setItems] = useState<FridgeItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const baseUrl = `${API_BASE_URL}/households/${householdId}/inventory`;

  const loadItems = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(baseUrl);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data: InventoryItemApi[] = await response.json();
      const mapped = data.map(mapApiItemToFridgeItem);

      const sorted = [...mapped].sort((a, b) =>
        sortByExpiry ? a.days_left - b.days_left : 0
      );
      setItems(sorted);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur réseau');
    } finally {
      setLoading(false);
    }
  }, [baseUrl, sortByExpiry]);

  useEffect(() => {
    loadItems();
  }, [loadItems]);

  const addItem = async (
    name: string,
    icon: string = '📦',
    daysLeft: number = 7
  ): Promise<void> => {
    if (!name.trim()) return;
    setError(null);
    try {
      const response = await fetch(baseUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: name.trim(),
          expiry_date: daysToIsoDate(daysLeft),
        }),
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      await loadItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur ajout');
    }
  };

  // Adds several articles (receipt scan) with one reload at the end instead of one per article.
  const addItems = async (
    entries: Array<{ name: string; icon?: string; daysLeft?: number }>
  ): Promise<{ added: number; failed: number }> => {
    setError(null);
    let added = 0;
    let failed = 0;
    for (const entry of entries) {
      const name = entry.name.trim();
      if (!name) continue;
      try {
        const response = await fetch(baseUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            name,
            expiry_date: daysToIsoDate(entry.daysLeft ?? 7),
          }),
        });
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        added += 1;
      } catch (err) {
        failed += 1;
        setError(err instanceof Error ? err.message : 'Erreur ajout');
      }
    }
    await loadItems();
    return { added, failed };
  };

  const updateDays = async (itemId: string, newDays: number): Promise<void> => {
    setError(null);
    try {
      const response = await fetch(`${baseUrl}/${itemId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          expiry_date: daysToIsoDate(newDays),
        }),
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      await loadItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur mise à jour');
    }
  };

  const removeItem = async (
    itemId: string,
    discarded: boolean = false
  ): Promise<void> => {
    setError(null);
    try {
      const response = await fetch(`${baseUrl}/${itemId}?discarded=${discarded}`, {
        method: 'DELETE',
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      await loadItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur suppression');
    }
  };

  const expiringSoonItems = items.filter((item) => item.days_left <= 3);
  const inFridgeItems = items.filter((item) => item.days_left > 3);

  return {
    items,
    expiringSoonItems,
    inFridgeItems,
    loading,
    error,
    addItem,
    addItems,
    updateDays,
    removeItem,
    reloadItems: loadItems,
  };
}