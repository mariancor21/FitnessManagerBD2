-- Rulați înainte și după migrarea 06 pe ramura Neon de test aleasă în consolă.
BEGIN READ ONLY;
SELECT current_database() AS baza, count(*) AS conturi,
       count(*) FILTER (WHERE activ) AS active,
       count(*) FILTER (WHERE NOT activ) AS inactive,
       count(*) - count(DISTINCT lower(email)) AS conflicte_email,
       count(*) - count(DISTINCT lower(username)) AS conflicte_username
FROM public.utilizatori;

SELECT count(*) AS coloane_noi_din_6
FROM information_schema.columns WHERE table_schema='public' AND table_name='utilizatori'
AND column_name IN ('asteapta_email','email_verificat_la','versiune_sesiune',
                    'token_hash','token_scop','token_expira');
SELECT to_regclass('public.limite_autentificare') IS NOT NULL AS tabel_limite,
       to_regclass('public.utilizatori_email_ci') IS NOT NULL AS index_email,
       to_regclass('public.utilizatori_username_ci') IS NOT NULL AS index_username,
       to_regclass('public.utilizatori_token_unic') IS NOT NULL AS index_token,
       EXISTS (SELECT FROM pg_trigger WHERE tgrelid='public.utilizatori'::regclass
               AND tgname='utilizatori_invalideaza_acces' AND tgenabled='O') AS trigger_activ;
COMMIT;
