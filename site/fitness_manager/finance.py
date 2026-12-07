import csv
from io import StringIO

from flask import Blueprint, Response, g

from .auth import admin_required, roles_required
from .db import get_db
from .responses import render_template

bp = Blueprint('finance', __name__)
PAYMENTS = '''SELECT p.id_plata,p.suma,p.data_plata,p.metoda_plata,p.status_plata,
    a.id_membru,t.denumire,m.nume,m.prenume FROM public.plati p
    JOIN public.abonamente a ON a.id_abonament=p.id_abonament
    JOIN public.tipuri_abonamente t ON t.id_tip=a.id_tip
    JOIN public.membri m ON m.id_membru=a.id_membru'''


@bp.get('/plati')
@roles_required('ADMIN', 'MEMBRU')
def payments():
    query, params = PAYMENTS, ()
    if g.user['rol'] == 'MEMBRU':
        query += ' WHERE a.id_membru=%s'
        params = (g.user['id_membru'],)
    rows = get_db().execute(query + ' ORDER BY p.data_plata DESC,p.id_plata DESC LIMIT 200', params).fetchall()
    return render_template('payments.html', payments=rows)


@bp.get('/rapoarte')
@admin_required
def reports():
    rows = get_db().execute('''SELECT status_plata,count(*) AS numar,coalesce(sum(suma),0) AS total
        FROM public.plati GROUP BY status_plata ORDER BY status_plata''').fetchall()
    monthly = get_db().execute('''SELECT to_char(data_plata,'YYYY-MM') AS luna,count(*) AS numar,sum(suma) AS total
        FROM public.plati WHERE status_plata='EFECTUATA' GROUP BY to_char(data_plata,'YYYY-MM')
        ORDER BY luna DESC LIMIT 24''').fetchall()
    return render_template('reports.html', totals=rows, monthly=monthly)


def csv_cell(value):
    text = '' if value is None else str(value)
    # Împiedică interpretarea numelor introduse de utilizatori ca formule Excel.
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')) else text


@bp.get('/rapoarte/plati.csv')
@admin_required
def payments_csv():
    output = StringIO(newline='')
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['ID plată', 'Nume', 'Prenume', 'Abonament', 'Sumă RON', 'Data plății', 'Metodă', 'Status'])
    # Citire în loturi: export complet, fără încărcarea tuturor plăților în fetchall.
    cursor = get_db().execute(PAYMENTS + ' ORDER BY p.id_plata')
    while rows := cursor.fetchmany(500):
        for row in rows:
            writer.writerow([csv_cell(row[key]) for key in
                ('id_plata', 'nume', 'prenume', 'denumire', 'suma', 'data_plata', 'metoda_plata', 'status_plata')])
    return Response('\ufeff' + output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment; filename="fitness-manager-plati.csv"'})
