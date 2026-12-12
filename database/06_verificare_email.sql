-- Rulați o singură dată pe baza aplicației, înainte de publicarea codului nou.
BEGIN;
SET LOCAL lock_timeout = '5s';

-- Un conflict istoric oprește tranzacția fără a redenumi conturi existente.
CREATE UNIQUE INDEX utilizatori_email_ci ON public.utilizatori (lower(email));
CREATE UNIQUE INDEX utilizatori_username_ci ON public.utilizatori (lower(username));
ALTER TABLE public.utilizatori
    ADD COLUMN asteapta_email boolean NOT NULL DEFAULT false,
    ADD COLUMN email_verificat_la timestamptz,
    ADD COLUMN versiune_sesiune bigint NOT NULL DEFAULT 0,
    ADD COLUMN token_hash bytea,
    ADD COLUMN token_scop text,
    ADD COLUMN token_expira timestamptz,
    ADD CONSTRAINT ck_membru_neconfirmat CHECK (NOT asteapta_email OR
        (NOT activ AND id_membru IS NOT NULL AND id_antrenor IS NULL AND email_verificat_la IS NULL)),
    ADD CONSTRAINT ck_token_email CHECK (
        (token_hash IS NULL AND token_scop IS NULL AND token_expira IS NULL) OR
        (token_hash IS NOT NULL AND octet_length(token_hash)=32 AND token_scop IS NOT NULL
         AND token_scop IN ('confirmare','resetare') AND token_expira IS NOT NULL));
CREATE UNIQUE INDEX utilizatori_token_unic ON public.utilizatori (token_hash) WHERE token_hash IS NOT NULL;

CREATE FUNCTION public.invalideaza_acces_email() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF lower(NEW.email) IS DISTINCT FROM lower(OLD.email) THEN
        NEW.email_verificat_la := NULL;
    END IF;
    IF lower(NEW.email) IS DISTINCT FROM lower(OLD.email)
       OR NEW.parola_hash IS DISTINCT FROM OLD.parola_hash OR NEW.activ <> OLD.activ
       OR NEW.asteapta_email <> OLD.asteapta_email OR NEW.id_rol <> OLD.id_rol THEN
        NEW.token_hash := NULL;
        NEW.token_scop := NULL;
        NEW.token_expira := NULL;
        NEW.versiune_sesiune := OLD.versiune_sesiune + 1;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER utilizatori_invalideaza_acces BEFORE UPDATE ON public.utilizatori
    FOR EACH ROW EXECUTE FUNCTION public.invalideaza_acces_email();

CREATE TABLE public.limite_autentificare (
    cheie bytea PRIMARY KEY,
    expira timestamptz NOT NULL,
    cereri integer NOT NULL CHECK (cereri > 0)
);
CREATE INDEX limite_autentificare_expira ON public.limite_autentificare(expira);
COMMIT;
