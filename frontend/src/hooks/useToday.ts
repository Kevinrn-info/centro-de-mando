import { useEffect, useState } from 'react';
import { todayISO } from '../lib/dates';

/** Fecha de hoy ('AAAA-MM-DD', hora local) que se actualiza sola al pasar la medianoche. */
export function useToday(): string {
  const [today, setToday] = useState(todayISO);
  useEffect(() => {
    let id: number;
    const schedule = () => {
      const now = new Date();
      const next = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 1);
      id = window.setTimeout(() => {
        setToday(todayISO());
        schedule();
      }, next.getTime() - now.getTime());
    };
    schedule();
    return () => window.clearTimeout(id);
  }, []);
  return today;
}
