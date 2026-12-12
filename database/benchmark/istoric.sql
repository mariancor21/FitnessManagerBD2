SELECT a.*, t.denumire
FROM public.abonamente a JOIN public.tipuri_abonamente t ON t.id_tip = a.id_tip
WHERE a.id_membru = 4242
ORDER BY a.data_start DESC
LIMIT 100;
