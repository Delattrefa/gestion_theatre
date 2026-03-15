from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Max, Count
from django.http import HttpResponse
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm


from .models import Representation, Siege

@login_required
def index(request):
    """Page de création et liste des représentations."""
    if request.method == "POST":
        nom = request.POST.get('nom')
        date = request.POST.get('date')
        prix = request.POST.get('prix')
        if nom and date:
            Representation.objects.create(nom=nom, date=date, prix_unitaire=prix)
        return redirect('index')

    reps = Representation.objects.all().order_by('date')
    return render(request, 'theatre/index.html', {'reps': reps})

@login_required
def plan_salle(request, rep_id):
    """Gère l'affichage et les actions sur la grille 12x14."""
    rep = get_object_or_404(Representation, id=rep_id)

    if not rep.sieges.exists():
        sieges_a_creer = [Siege(representation=rep, ligne=l, colonne=c)
                          for l in range(1, 13) for c in range(1, 15)]
        Siege.objects.bulk_create(sieges_a_creer)

    if request.method == "POST":
        action = request.POST.get('action')
        selected_ids = request.POST.getlist('selected_seats')

        if action == "configurer":
            max_num = rep.sieges.aggregate(Max('numero_place'))['numero_place__max'] or 0
            for s_id in selected_ids:
                s = Siege.objects.get(id=s_id)
                if not s.est_actif:
                    max_num += 1
                    s.est_actif = True
                    s.numero_place = max_num
                    s.save()
        elif action == "deconfigurer":
            Siege.objects.filter(id__in=selected_ids, nom_client__isnull=True).update(est_actif=False,
                                                                                      numero_place=None)
        elif action == "reserver":
            nom = request.POST.get('nom')
            prenom = request.POST.get('prenom')
            if nom and prenom:
                Siege.objects.filter(id__in=selected_ids, est_actif=True).update(nom_client=nom, prenom_client=prenom)
        elif action == "supprimer":
            Siege.objects.filter(id__in=selected_ids).update(nom_client=None, prenom_client=None, est_paye=False,
                                                             est_present=False)
        elif action == "deplacer":
            source = Siege.objects.filter(id__in=selected_ids).exclude(nom_client=None).first()
            cible = Siege.objects.filter(id__in=selected_ids, est_actif=True, nom_client=None).first()
            if source and cible:
                cible.nom_client, cible.prenom_client = source.nom_client, source.prenom_client
                source.nom_client, source.prenom_client = None, None
                cible.save()
                source.save()
        return redirect('plan_salle', rep_id=rep.id)

    sieges = rep.sieges.all().order_by('ligne', 'colonne')
    grille = [list(sieges[i:i + 14]) for i in range(0, 168, 14)]
    return render(request, 'theatre/plan_salle.html', {'rep': rep, 'grille': grille})


@login_required
def pointage_salle(request, rep_id):
    """
    Vue de pointage : gère la validation des présences, les ventes flash
    et prépare l'impression des tickets pour toute sélection validée.
    """
    rep = get_object_or_404(Representation, id=rep_id)
    print_ids = None

    if request.method == "POST":
        action = request.POST.get('action')
        selected_ids = request.POST.getlist('selected_seats')
        nom_last_minute = request.POST.get('nom_last_minute')
        prenom_last_minute = request.POST.get('prenom_last_minute')

        if action == "valider_presence" and selected_ids:
            sieges = Siege.objects.filter(id__in=selected_ids)

            for s in sieges:
                # 1. Logique Vente Flash : Si la place est libre et qu'on saisit un nom
                if not s.nom_client and nom_last_minute and prenom_last_minute:
                    s.nom_client = nom_last_minute
                    s.prenom_client = prenom_last_minute
                    # Activation automatique du siège s'il était éteint
                    if not s.est_actif:
                        max_num = rep.sieges.aggregate(Max('numero_place'))['numero_place__max'] or 0
                        s.est_actif = True
                        s.numero_place = max_num + 1

                # 2. Validation systématique (pour les anciens réservés ET les nouveaux flash)
                if s.nom_client:
                    s.est_present = True
                    s.est_paye = True
                    s.save()

            # 3. Préparation de l'impression pour TOUTE la sélection validée
            # On transforme la liste d'IDs en chaîne de caractères pour l'URL thermique
            print_ids = ",".join(selected_ids)

            # Note : On ne fait PAS de redirect ici.
            # En laissant le code continuer vers le render final,
            # on permet au template d'afficher le bouton d'impression.

    # --- Préparation des données pour le template (Calculs financiers et Grille) ---

    # On recalcule les totaux basés sur les changements effectués ci-dessus
    sieges_reserves = rep.sieges.exclude(nom_client__isnull=True)
    total_a_payer = sieges_reserves.filter(est_paye=False).count() * rep.prix_unitaire
    total_deja_paye = sieges_reserves.filter(est_paye=True).count() * rep.prix_unitaire

    # Reconstruction de la grille 12x14
    tous_les_sieges = rep.sieges.all().order_by('ligne', 'colonne')
    grille = [list(tous_les_sieges[i:i + 14]) for i in range(0, 168, 14)]

    return render(request, 'theatre/pointage.html', {
        'rep': rep,
        'grille': grille,
        'total_a_payer': total_a_payer,
        'total_deja_paye': total_deja_paye,
        'print_ids': print_ids  # Sera non-nul juste après une validation
    })

@login_required
def ticket_thermique(request, siege_ids):
    """Génère un PDF format 80mm pour imprimante thermique."""
    ids = siege_ids.split(',')
    sieges = Siege.objects.filter(id__in=ids)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'inline; filename="ticket.pdf"'

    # Taille standard thermique : 80mm de large, hauteur adaptée
    custom_size = (80 * mm, 140 * mm)
    p = canvas.Canvas(response, pagesize=custom_size)

    for s in sieges:
        p.setFont("Helvetica-Bold", 12)
        p.drawCentredString(40 * mm, 130 * mm, "TICKET DE CAISSE")
        p.line(10 * mm, 125 * mm, 70 * mm, 125 * mm)

        p.setFont("Helvetica", 10)
        p.drawCentredString(40 * mm, 115 * mm, f"{s.representation.nom}")
        p.drawCentredString(40 * mm, 108 * mm, s.representation.date.strftime('%d/%m/%Y %H:%M'))

        p.setFont("Helvetica-Bold", 11)
        p.drawCentredString(40 * mm, 95 * mm, f"{s.prenom_client} {s.nom_client.upper()}")

        # Numéro de place mis en évidence
        p.rect(20 * mm, 55 * mm, 40 * mm, 25 * mm, stroke=1, fill=0)
        p.setFont("Helvetica-Bold", 28)
        p.drawCentredString(40 * mm, 63 * mm, f"{s.numero_place}")
        p.setFont("Helvetica", 9)
        p.drawCentredString(40 * mm, 58 * mm, "PLACE N°")

        p.setFont("Helvetica-Oblique", 8)
        p.drawCentredString(40 * mm, 20 * mm, "Bon spectacle !")
        p.showPage()

    p.save()
    return response

@login_required
def liste_reservations_view(request):
    """Affiche la page de choix pour l'export PDF."""
    reps = Representation.objects.all().order_by('date')
    return render(request, 'theatre/liste_reservations.html', {'reps': reps})

@login_required
def export_pdf_reservation(request, rep_id):
    """Génère le PDF des réservations pour une représentation."""
    rep = get_object_or_404(Representation, id=rep_id)

    # Création de la réponse HTTP avec le type MIME approprié
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="reservations_{rep.id}.pdf"'

    # Création du document PDF
    p = canvas.Canvas(response, pagesize=A4)
    width, height = A4

    # Entête
    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, height - 50, f"Liste des Réservations : {rep.nom}")
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 70, f"Date : {rep.date.strftime('%d/%m/%Y %H:%M')}")
    p.drawString(50, height - 85, f"Prix unitaire : {rep.prix_unitaire} €")
    p.line(50, height - 95, 550, height - 95)

    # Corps du tableau
    y = height - 120
    p.setFont("Helvetica-Bold", 11)
    p.drawString(50, y, "Client")
    p.drawString(250, y, "Places (N°)")
    p.drawString(450, y, "Total à payer")
    y -= 20
    p.setFont("Helvetica", 10)

    # Logique de regroupement : on groupe par nom/prenom pour calculer le total
    reservations = (
        Siege.objects.filter(representation=rep)
        .exclude(nom_client__isnull=True)
        .values('nom_client', 'prenom_client')
        .annotate(nb_places=Count('id'))
        .order_by('nom_client')
    )

    total_general = 0
    for res in reservations:
        # Récupération des numéros de sièges pour ce client
        numeros = list(Siege.objects.filter(
            representation=rep,
            nom_client=res['nom_client'],
            prenom_client=res['prenom_client']
        ).values_list('numero_place', flat=True).order_by('numero_place'))

        prix_total = res['nb_places'] * rep.prix_unitaire
        total_general += prix_total

        p.drawString(50, y, f"{res['nom_client']} {res['prenom_client']}")
        n_start_y = y  # Mémorise la hauteur de départ pour le prix
        idx = 0
        while idx < len(numeros):
            # On prend un segment de 7 numéros
            segment = numeros[idx: idx + 7]
            str_segment = ", ".join(map(str, segment))
            if (idx + 7) < len(numeros): str_segment += ","  # Ajoute virgule si suite

            p.drawString(200, y, str_segment)
            idx += 7
            if idx < len(numeros):
                y -= 12  # Espace entre les lignes de numéros

        # Écriture du prix sur la ligne de départ du client
        p.drawString(450, y, f"{prix_total:.2f} €")

        y -= 20
        # Gestion du saut de page simple
        if y < 50:
            p.showPage()
            y = height - 50

    # Pied de page
    p.line(50, y, 550, y)
    p.setFont("Helvetica-Bold", 12)
    p.drawString(350, y - 25, f"TOTAL GÉNÉRAL : {total_general:.2f} €")

    p.showPage()
    p.save()
    return response


