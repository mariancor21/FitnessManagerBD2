-- Se execută exclusiv prin runner, într-un cluster nou.
DO $$
BEGIN
    IF current_setting('fitness.benchmark', true) IS DISTINCT FROM 'izolat' THEN
        RAISE EXCEPTION 'Acest script necesită clusterul temporar de benchmark.';
    END IF;
END $$;

BEGIN;
INSERT INTO public.membri (nume, prenume, email, data_inscriere)
SELECT 'Test', 'Membru ' || m, 'membru' || m || '@example.invalid', DATE '2023-12-01'
FROM generate_series(1, 12000) AS m ORDER BY m;

INSERT INTO public.tipuri_abonamente (denumire, durata_zile, pret)
SELECT 'Tip ' || t, 28, 100 + 10 * t FROM generate_series(1, 4) AS t ORDER BY t;

-- 24 de cicluri lunare. Datele de start sunt decalate în primele 27 de zile.
INSERT INTO public.abonamente (id_membru, id_tip, data_start, data_sfarsit, status)
SELECT m, 1 + (m + luna) % 4, inceput, inceput + 28, 'EXPIRAT'
FROM generate_series(0, 23) AS luna CROSS JOIN generate_series(1, 12000) AS m
CROSS JOIN LATERAL (
    SELECT (DATE '2024-01-01' + luna * INTERVAL '1 month')::date + (m % 27) AS inceput
) AS calendar
ORDER BY luna, m;

INSERT INTO public.plati (id_abonament, suma, data_plata, metoda_plata, status_plata)
SELECT a.id_abonament, t.pret, a.data_start + TIME '12:00', 'CARD',
       CASE a.id_membru % 10 WHEN 0 THEN 'RESPINSA' WHEN 1 THEN 'IN_ASTEPTARE' ELSE 'EFECTUATA' END
FROM public.abonamente a JOIN public.tipuri_abonamente t USING (id_tip)
ORDER BY a.id_abonament;
COMMIT;

VACUUM (ANALYZE) public.membri;
VACUUM (ANALYZE) public.tipuri_abonamente;
VACUUM (ANALYZE) public.abonamente;
VACUUM (ANALYZE) public.plati;
