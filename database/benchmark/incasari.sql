SELECT coalesce(sum(suma), 0) AS total
FROM public.plati
WHERE status_plata = 'EFECTUATA'
  AND data_plata >= TIMESTAMP '2025-06-01'
  AND data_plata <  TIMESTAMP '2025-07-01';
