BEGIN;
SET LOCAL lock_timeout='5s';

CREATE TABLE public.echipamente (
    id_echipament integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    categorie text NOT NULL CHECK (categorie IN ('APARAT','GANTERA','DISC','BARA','ACCESORIU')),
    denumire varchar(100) NOT NULL CHECK (btrim(denumire)<>''),
    greutate_kg numeric(8,2) CHECK (greutate_kg BETWEEN 0 AND 999999.99),
    cantitate integer NOT NULL CHECK (cantitate>0),
    stare text NOT NULL CHECK (stare IN ('DISPONIBIL','DEFECT','MENTENANTA')),
    locatie varchar(100) NOT NULL CHECK (btrim(locatie)<>'')
);
CREATE TABLE public.mentenanta (
    id_interventie integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_echipament integer NOT NULL REFERENCES public.echipamente,
    data_interventie date NOT NULL DEFAULT CURRENT_DATE,
    descriere varchar(1000) NOT NULL CHECK (btrim(descriere)<>'')
);
CREATE INDEX mentenanta_echipament ON public.mentenanta(id_echipament,data_interventie);
CREATE TABLE public.inghetari (
    id_cerere integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_abonament integer NOT NULL REFERENCES public.abonamente,
    inceput date NOT NULL,
    sfarsit date NOT NULL CHECK (sfarsit>inceput),
    activata_la timestamptz NOT NULL DEFAULT now(),
    id_utilizator integer NOT NULL REFERENCES public.utilizatori,
    CHECK (sfarsit-inceput <= 5),
    -- Intervalul întreg singleton permite folosirea GiST fără extensii pe Neon.
    EXCLUDE USING gist (int8range(id_abonament::bigint,id_abonament::bigint,'[]') WITH &&,
                        daterange(inceput,sfarsit,'[)') WITH &&)
);
CREATE INDEX inghetari_abonament ON public.inghetari(id_abonament);

-- O plată confirmată califică întregul contract; plățile multiple nu multiplică durata.
CREATE VIEW public.istoric_contracte AS
SELECT a.*, t.denumire, EXISTS (SELECT FROM public.plati p WHERE p.id_abonament=a.id_abonament
       AND p.status_plata='EFECTUATA') AS are_plata,
       a.data_sfarsit-a.data_start-coalesce((SELECT sum(f.sfarsit-f.inceput)
       FROM public.inghetari f WHERE f.id_abonament=a.id_abonament),0) AS zile_contractate
FROM public.abonamente a JOIN public.tipuri_abonamente t USING(id_tip);
COMMIT;
