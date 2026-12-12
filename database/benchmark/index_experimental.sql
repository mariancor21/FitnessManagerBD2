-- Candidat pentru studiu, exclus din migrările aplicației.
BEGIN;
DO $$
BEGIN
    IF current_setting('fitness.benchmark', true) IS DISTINCT FROM 'izolat' THEN
        RAISE EXCEPTION 'Acest script necesită clusterul temporar de benchmark.';
    END IF;
END $$;

CREATE INDEX bench_plati_efectuate_data ON public.plati (data_plata)
    INCLUDE (suma) WHERE status_plata = 'EFECTUATA';
COMMIT;
