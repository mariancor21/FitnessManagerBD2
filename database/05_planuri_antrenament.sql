BEGIN;

CREATE TABLE IF NOT EXISTS public.planuri_antrenament (
    id_plan integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_membru integer NOT NULL REFERENCES public.membri (id_membru),
    nume varchar(100) NOT NULL CHECK (btrim(nume) <> ''),
    descriere varchar(1000) NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS planuri_antrenament_membru_idx
    ON public.planuri_antrenament (id_membru, id_plan);

CREATE TABLE IF NOT EXISTS public.exercitii_plan (
    id_exercitiu integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_plan integer NOT NULL REFERENCES public.planuri_antrenament (id_plan) ON DELETE CASCADE,
    ordine smallint NOT NULL CHECK (ordine BETWEEN 1 AND 40),
    nume varchar(100) NOT NULL CHECK (btrim(nume) <> ''),
    serii smallint NOT NULL CHECK (serii BETWEEN 1 AND 100),
    repetari smallint NOT NULL CHECK (repetari BETWEEN 1 AND 1000),
    greutate_kg numeric(6,2) CHECK (greutate_kg BETWEEN 0 AND 9999.99),
    pauza_secunde smallint CHECK (pauza_secunde BETWEEN 0 AND 3600),
    UNIQUE (id_plan, ordine)
);

COMMIT;
