import os, sys, subprocess, html
OUT = sys.argv[1]
FONT = "Carlito, 'Liberation Sans', Arial, sans-serif"
OL = "#556B2F"; OLL = "#EEF3E2"; GR = "#444"; BL = "#E8F0FB"; RD = "#FBE8E8"; YE = "#FFF6DD"; TE = "#E3F2EF"

def esc(s): return html.escape(s)

class S:
    def __init__(s, w, h): s.w, s.h, s.p = w, h, []
    def add(s, x): s.p.append(x)
    def text(s, x, y, txt, size=15, bold=False, color="#222", anchor="middle", italic=False):
        lines = txt.split("\n")
        y0 = y - (len(lines) - 1) * size * 0.6
        for i, l in enumerate(lines):
            s.add(f'<text x="{x}" y="{y0 + i*size*1.2 + size*0.35:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{"bold" if bold else "normal"}" font-style="{"italic" if italic else "normal"}">{esc(l)}</text>')
    def box(s, x, y, w, h, title, sub=None, fill=OLL, stroke=OL, tcolor="#222", size=16, r=10, dash=False):
        d = ' stroke-dasharray="6 4"' if dash else ''
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"{d}/>')
        if sub:
            nl = title.count("\n") + 1; ns = sub.count("\n") + 1
            tot = nl*size*1.2 + ns*13*1.25 + 4
            ty = y + h/2 - tot/2 + nl*size*1.2/2
            s.text(x+w/2, ty, title, size, True, tcolor)
            s.text(x+w/2, ty + nl*size*1.2/2 + 4 + ns*13*1.25/2, sub, 13, False, tcolor if tcolor != "#222" else "#555")
        else:
            s.text(x+w/2, y+h/2, title, size, True, tcolor)
    def group(s, x, y, w, h, label, fill="#FAFAF7", stroke="#999"):
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-dasharray="7 5"/>')
        s.text(x+12, y+18, label, 14, True, "#555", "start")
    def arrow(s, x1, y1, x2, y2, label=None, dash=False, color=GR, lx=None, ly=None, size=13, both=False, la="middle"):
        d = ' stroke-dasharray="7 5"' if dash else ''
        ms = ' marker-start="url(#as)"' if both else ''
        ln = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2"{d} marker-end="url(#a)"{ms}/>'
        if not label: s.add(ln)
        if label:
            lx = (x1+x2)/2 if lx is None else lx; ly = (y1+y2)/2 - 9 if ly is None else ly
            lines = label.split("\n"); wmax = max(len(l) for l in lines)*size*0.56 + 12
            hh = len(lines)*size*1.2 + 4
            bx = lx - wmax/2 if la == "middle" else (lx - 5 if la == "start" else lx - wmax + 5)
            s.add(f'<rect x="{bx}" y="{ly-hh/2}" width="{wmax}" height="{hh}" fill="white" opacity="0.9"/>')
            s.text(lx, ly, label, size, False, "#333", la)
            s.add(ln)
    def cyl(s, x, y, w, h, title, sub=None, fill=YE, stroke="#B8860B"):
        e = 12
        s.add(f'<path d="M{x},{y+e} a{w/2},{e} 0 0,1 {w},0 v{h-2*e} a{w/2},{e} 0 0,1 {-w},0 z" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        s.add(f'<path d="M{x},{y+e} a{w/2},{e} 0 0,0 {w},0" fill="none" stroke="{stroke}" stroke-width="2"/>')
        s.text(x+w/2, y+h/2+ (0 if not sub else -6) + 5, title, 15, True)
        if sub: s.text(x+w/2, y+h/2+16, sub, 12, False, "#555")
    def actor(s, cx, y, label, color=GR):
        s.add(f'<circle cx="{cx}" cy="{y+10}" r="10" fill="white" stroke="{color}" stroke-width="2"/>')
        s.add(f'<line x1="{cx}" y1="{y+20}" x2="{cx}" y2="{y+45}" stroke="{color}" stroke-width="2"/>')
        s.add(f'<line x1="{cx-16}" y1="{y+29}" x2="{cx+16}" y2="{y+29}" stroke="{color}" stroke-width="2"/>')
        s.add(f'<line x1="{cx}" y1="{y+45}" x2="{cx-13}" y2="{y+64}" stroke="{color}" stroke-width="2"/>')
        s.add(f'<line x1="{cx}" y1="{y+45}" x2="{cx+13}" y2="{y+64}" stroke="{color}" stroke-width="2"/>')
        s.text(cx, y+82, label, 15, True)
    def oval(s, cx, cy, rx, ry, label, fill=OLL, stroke=OL):
        s.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        s.text(cx, cy, label, 14, False)
    def title(s, txt):
        s.text(s.w/2, 26, txt, 20, True, OL)
    def svg(s):
        defs = (f'<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{GR}"/></marker>'
                f'<marker id="as" markerWidth="10" markerHeight="8" refX="1" refY="4" orient="auto"><path d="M10,0 L0,4 L10,8 z" fill="{GR}"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}" font-family="{FONT}">'
                f'<rect width="100%" height="100%" fill="white"/>{defs}{"".join(s.p)}</svg>')

def render(name, s):
    svgp = os.path.join(OUT, name + ".svg"); open(svgp, "w").write(s.svg())
    hp = f"/tmp/{name}.html"
    open(hp, "w").write(f'<html><body style="margin:0">{s.svg()}</body></html>')
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    f"--screenshot={os.path.join(OUT, name + '.png')}", f"--window-size={s.w},{s.h}",
                    "--force-device-scale-factor=2", "file://" + hp], check=True, capture_output=True)

def seq(name, title, parts, msgs, w=None, step=54, top=70):
    n = len(parts); w = w or max(900, 170*n); gap = (w-60)/n
    xs = [30 + gap*(i+0.5) for i in range(n)]
    h = top + 100 + step*len(msgs) + 40
    s = S(w, h); s.title(title)
    y0 = top
    for x, (lab, kind, fill) in zip(xs, parts):
        if kind == "actor": s.actor(x, y0-12, lab)
        else: s.box(x-gap*0.46, y0-10, gap*0.92, 72, lab, fill=fill, size=16)
    yl = y0 + 100
    for x in xs: s.add(f'<line x1="{x}" y1="{y0+60}" x2="{x}" y2="{h-20}" stroke="#AAA" stroke-width="1.5" stroke-dasharray="5 5"/>')
    y = yl + 20
    for k, m in enumerate(msgs):
        a, b, lab = m[0], m[1], m[2]; dash = len(m) > 3 and m[3]
        num = f"{k+1}. "
        if a == b:
            x = xs[a]
            s.add(f'<path d="M{x},{y-8} h40 v22 h-36" fill="none" stroke="{GR}" stroke-width="2" marker-end="url(#a)"/>')
            tw = len(num+lab)*8.6 + 10
            s.add(f'<rect x="{x+44}" y="{y-10}" width="{tw}" height="24" fill="white"/>')
            s.text(x+48, y+3, num+lab, 17, False, "#B22" if "fraude" in lab.lower() else "#333", "start")
            y += step + 6; continue
        x1, x2 = xs[a], xs[b]; d = 1 if x2 > x1 else -1
        s.arrow(x1+d*2, y, x2-d*4, y, num+lab, dash=dash, ly=y-14, size=17)
        y += step
    render(name, s)

# 1. Contexte
s = S(980, 560); s.title("Diagramme de contexte")
s.box(355, 205, 270, 140, "OliveChain", "CRM cloud native de la\nfilière oléicole : clients,\nboutique, traçabilité", fill=OL, stroke=OL, tcolor="white", size=22)
s.box(30, 150, 230, 150, "Acteurs de la filière", "Agriculteur, Moulin,\nLaboratoire, Embouteilleur,\nExportateur", fill=BL, stroke="#4A6FA5")
s.box(30, 380, 230, 100, "Service client", "fiches clients, fidélité,\nrappels produits", fill=YE, stroke="#B8860B")
s.arrow(262, 420, 368, 320, "gère les\nclients (CRM)", lx=300, ly=345)
s.box(720, 80, 230, 100, "Client", "achète, vérifie sa\nbouteille, cumule des points", fill=TE, stroke="#2E7D6B")
s.box(720, 380, 230, 100, "Autorité de contrôle", "(ONH)", fill=RD, stroke="#B03A2E")
s.box(375, 440, 230, 90, "Administrateur", "déploie et supervise", fill="#F2F2F2", stroke="#777")
s.arrow(262, 225, 353, 245, "déclarent\nles étapes", ly=200)
s.arrow(718, 140, 627, 235, "commande en ligne,\nscanne le QR code", lx=612, ly=168)
s.arrow(627, 320, 718, 420, "alertes de fraude", lx=690, ly=350, la="start")
s.arrow(490, 438, 490, 348, "Kubernetes, Grafana", lx=500, ly=395, la="start")
render("01-contexte", s)

# 2. Architecture simplifiée
s = S(1060, 700); s.title("Architecture simplifiée")
s.box(330, 50, 300, 60, "Utilisateurs", "navigateur, téléphone (QR code)", fill="#F2F2F2", stroke="#777")
s.arrow(480, 112, 480, 145)
s.box(130, 147, 700, 46, "Istio Ingress Gateway  (point d'entrée unique, mTLS)", fill="#E9E4F5", stroke="#6A4C9C", size=15)
for gx in (250, 540, 760): s.arrow(gx, 195, gx, 228)
s.group(110, 230, 290, 190, "Chaîne de production")
for i, n in enumerate(["Harvest", "Mill", "Lab", "Batch"]):
    s.box(130 + (i%2)*135, 262 + (i//2)*75, 120, 58, n, ["récolte", "pressage", "analyse", "lots + QR"][i], size=15)
s.group(420, 230, 240, 190, "Contrôle")
s.box(440, 262, 200, 58, "Fraud", "détecte les fraudes", fill=RD, stroke="#B03A2E", size=15)
s.box(440, 337, 200, 58, "Notification", "prévient les acteurs", size=15)
s.group(680, 230, 170, 212, "Relation client")
s.box(695, 262, 140, 50, "Customer", "CRM clients", fill=YE, stroke="#B8860B", size=15)
s.box(695, 318, 140, 50, "Shop", "boutique", fill=TE, stroke="#2E7D6B", size=15)
s.box(695, 374, 140, 50, "Trace", "historique", fill=TE, stroke="#2E7D6B", size=15)
for gx in (250, 540, 740): s.add(f'<line x1="{gx}" y1="{444 if gx == 740 else 422}" x2="{gx}" y2="460" stroke="{GR}" stroke-width="3"/>')
s.box(110, 460, 690, 52, "Dapr (sidecar de chaque service) : Pub/Sub, appels entre services, état", fill=YE, stroke="#B8860B", size=15)
s.add(f'<line x1="380" y1="512" x2="380" y2="556" stroke="{GR}" stroke-width="3"/>')
s.cyl(290, 554, 180, 86, "Redis", "événements + état clients")
s.arrow(820, 444, 820, 552, "SQL", lx=845, ly=535)
s.cyl(730, 554, 180, 86, "PostgreSQL", "base de la boutique")
s.box(890, 230, 150, 282, "Observabilité", "Prometheus\nGrafana\nKiali\nJaeger / Zipkin", fill="#F2F2F2", stroke="#777", dash=True)
render("02-architecture", s)

# 3. Cas d'utilisation
s = S(1000, 740); s.title("Diagramme de cas d'utilisation")
s.add(f'<rect x="250" y="55" width="500" height="665" rx="14" fill="#FBFCF8" stroke="{OL}" stroke-width="2"/>')
s.text(500, 78, "OliveChain : CRM cloud native", 16, True, OL)
uc = {"dec": (500, 130, "Déclarer une étape\n(récolte, pressage, analyse, lot)"),
      "fra": (500, 215, "Détecter une fraude"),
      "ale": (500, 290, "Recevoir une alerte"),
      "scan": (500, 360, "Scanner le QR code"),
      "achat": (500, 430, "Acheter en ligne"),
      "fid": (500, 500, "Consulter sa fidélité"),
      "crm": (500, 580, "Gérer la relation client\n(fiches, segments, rappels)"),
      "sup": (500, 670, "Superviser la plateforme")}
for k, (x, y, l) in uc.items():
    big = k in ("dec", "crm")
    fill, stroke = (RD, "#B03A2E") if k == "fra" else ((YE, "#B8860B") if k in ("crm", "fid") else (OLL, OL))
    s.oval(x, y, 165 if big else 140, 34 if big else 26, l, fill=fill, stroke=stroke)
s.actor(110, 90, "Acteurs de\nla filière")
s.actor(110, 520, "Service client")
s.actor(110, 630, "Administrateur")
s.actor(890, 230, "Autorité (ONH)")
s.actor(890, 400, "Client")
s.add(f'<line x1="135" y1="130" x2="333" y2="130" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="135" y1="560" x2="336" y2="578" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="135" y1="555" x2="362" y2="295" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="135" y1="670" x2="358" y2="670" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="866" y1="270" x2="642" y2="290" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="866" y1="430" x2="642" y2="362" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="866" y1="440" x2="642" y2="430" stroke="{GR}" stroke-width="2"/>')
s.add(f'<line x1="866" y1="450" x2="642" y2="498" stroke="{GR}" stroke-width="2"/>')
s.arrow(500, 165, 500, 187, None, dash=True)
s.text(585, 175, "« déclenche »", 13, False, "#333")
s.arrow(500, 242, 500, 262, None, dash=True)
s.text(570, 252, "« inclut »", 13, False, "#333")
s.arrow(500, 458, 500, 472, None, dash=True)
s.arrow(500, 528, 500, 544, None, dash=True)
s.text(608, 536, "« alimente » (OrderPlaced)", 13, False, "#333")
render("03-cas-utilisation", s)

# 4. Séquence principale
seq("04-sequence-parcours", "Séquence : parcours normal d'une bouteille", [
    ("Acteurs filière", "actor", None), ("Services de la chaîne\nHarvest, Mill,\nLab, Batch", "box", OLL),
    ("Bus d'événements\n(Dapr + Redis)", "box", YE), ("Fraud", "box", RD), ("Trace", "box", TE), ("Consommateur", "actor", None)], [
    (0, 1, "déclare récolte, pressage, analyse, lot"),
    (1, 2, "publie l'événement"),
    (2, 3, "livre l'événement"),
    (3, 3, "vérifie les volumes : OK"),
    (1, 0, "lot créé + QR code", True),
    (5, 4, "scanne le QR code"),
    (4, 1, "demande l'historique (Dapr)"),
    (1, 4, "étapes du lot", True),
    (4, 3, "y a-t-il une alerte ?"),
    (3, 4, "aucune alerte", True),
    (4, 5, "« Huile authentique » + parcours", True)], w=1080)

# 5. Séquence fraude
seq("05-sequence-fraude", "Séquence : détection d'un moulin fraudeur", [
    ("Moulin", "actor", None), ("Mill", "box", OLL), ("Bus d'événements\n(Dapr + Redis)", "box", YE),
    ("Fraud", "box", RD), ("Batch + Shop", "box", OLL), ("Notification", "box", OLL)], [
    (0, 1, "déclare 300 L pour 500 kg"),
    (1, 2, "OilPressed"),
    (2, 3, "OilPressed"),
    (3, 3, "300 / 500 = 0,60 L/kg > 0,25 : fraude"),
    (3, 2, "FraudSuspected"),
    (2, 4, "bloque les lots, retire de la vente"),
    (2, 5, "alerte l'autorité (ONH)")], w=1080)

# 6. Séquence boutique
seq("06-sequence-commande", "Séquence : commande sur la boutique", [
    ("Client", "actor", None), ("Shop", "box", TE), ("Fraud", "box", RD), ("PostgreSQL", "box", YE), ("Notification\n+ CRM (Customer)", "box", OLL)], [
    (0, 1, "valide le panier"),
    (1, 2, "le lot a-t-il une alerte ?"),
    (2, 1, "non", True),
    (1, 3, "transaction : stock − n, commande"),
    (3, 1, "OK", True),
    (1, 4, "OrderPlaced (Pub/Sub)"),
    (1, 0, "commande confirmée + points de fidélité", True)], w=960)

# 7. Classes simplifié
s = S(1000, 470); s.title("Modèle de données simplifié")
def cls(x, y, name, attrs, fill=OLL, stroke=OL, w=190):
    h = 36 + 20*len(attrs) + 8
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="white" stroke="{stroke}" stroke-width="2"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    s.text(x+w/2, y+17, name, 16, True)
    for i, a in enumerate(attrs): s.text(x+12, y+52+20*i, a, 13, False, "#333", "start")
    return h
cls(40, 70, "Récolte", ["région, variété", "kg d'olives", "date"])
cls(400, 70, "Pressage", ["moulin", "litres d'huile", "statut (OK / suspect)"])
cls(770, 70, "Analyse", ["acidité", "catégorie"])
cls(400, 280, "Lot", ["nombre de bouteilles", "QR code", "statut (bloqué ?)"])
cls(40, 280, "Alerte de fraude", ["règle", "raison"], fill=RD, stroke="#B03A2E")
cls(770, 280, "Produit (boutique)", ["prix, stock", "statut (en vente / retiré)"], fill=TE, stroke="#2E7D6B", w=200)
s.arrow(398, 115, 232, 115, "1 récolte → n pressages", ly=100)
s.arrow(768, 115, 592, 115, "certifie", ly=100)
s.arrow(495, 176, 495, 278, "1 pressage → n lots", lx=575, ly=230)
s.arrow(592, 330, 768, 330, "1 lot = 1 produit", ly=315)
s.arrow(232, 320, 398, 165, "concerne", lx=300, ly=245, dash=True)
render("07-donnees", s)

# 8. Déploiement simplifié
s = S(1060, 640); s.title("Déploiement sur Kubernetes (simplifié)")
s.actor(80, 60, "Utilisateur")
s.add(f'<rect x="190" y="50" width="850" height="570" rx="14" fill="#F7F9FC" stroke="#326CE5" stroke-width="2.5"/>')
s.text(210, 72, "Cluster Kubernetes (minikube)", 16, True, "#326CE5", "start")
s.group(215, 90, 250, 250, "namespace istio-system")
s.box(235, 120, 210, 56, "Istio Gateway", "entrée HTTP :80", fill="#E9E4F5", stroke="#6A4C9C", size=15)
s.box(235, 195, 210, 130, "Observabilité", "Prometheus\nGrafana\nKiali, Jaeger", fill="#F2F2F2", stroke="#777", size=15)
s.group(215, 360, 250, 240, "Plans de contrôle")
s.box(235, 395, 210, 80, "Dapr (dapr-system)", "injecte le sidecar daprd", fill=YE, stroke="#B8860B", size=15)
s.box(235, 495, 210, 80, "istiod (istio-system)", "injecte istio-proxy,\ncertificats mTLS", fill="#E9E4F5", stroke="#6A4C9C", size=15)
s.group(490, 90, 530, 510, "namespace olivechain")
s.add(f'<rect x="515" y="125" width="480" height="190" rx="10" fill="white" stroke="{OL}" stroke-width="2"/>')
s.text(530, 145, "Pod d'un service (exemple : fraud, 2 à 4 copies avec l'HPA)", 14, True, OL, "start")
s.box(530, 165, 140, 120, "Application", "FastAPI\n:8000", size=15)
s.box(685, 165, 140, 120, "daprd", "sidecar Dapr\n:3500", fill=YE, stroke="#B8860B", size=15)
s.box(840, 165, 140, 120, "istio-proxy", "Envoy\n(mTLS)", fill="#E9E4F5", stroke="#6A4C9C", size=15)
s.box(515, 335, 480, 70, "9 services de ce type", "harvest, mill, lab, batch, fraud, trace,\nnotification, shop, customer (CRM)", size=15)
s.cyl(530, 440, 200, 90, "Redis", "PVC 1 Gi")
s.cyl(780, 440, 200, 90, "PostgreSQL", "PVC 1 Gi (boutique)")
s.text(755, 575, "ConfigMap, Secrets, HPA", 14, False, "#555")
s.arrow(105, 100, 233, 145, "HTTP", lx=165, ly=110)
s.arrow(447, 148, 513, 190, "routage", lx=480, ly=150)
s.add(f'<line x1="630" y1="405" x2="630" y2="442" stroke="{GR}" stroke-width="3"/>')
s.add(f'<line x1="880" y1="405" x2="880" y2="442" stroke="{GR}" stroke-width="3"/>')
render("08-deploiement", s)
print("done")

# ======================= Diagrammes v2 =======================
PU = "#E9E4F5"; PUS = "#6A4C9C"; YS = "#B8860B"; K8 = "#326CE5"

def pod(s, x, y, name, w=150, h=92, sub=None):
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="white" stroke="{OL}" stroke-width="2"/>')
    s.text(x+w/2, y+14, name, 14, True, OL)
    cw = (w-16)/3
    for i, (lab, f, st) in enumerate([("app", OLL, OL), ("daprd", YE, YS), ("envoy", PU, PUS)]):
        cx = x+5+i*(cw+3)
        s.add(f'<rect x="{cx}" y="{y+28}" width="{cw}" height="{h-36}" rx="4" fill="{f}" stroke="{st}" stroke-width="1.5"/>')
        s.text(cx+cw/2, y+28+(h-36)/2, lab, 11, False, "#333")

# 9. Schéma global
s = S(1500, 1040); s.title("Schéma global : de Docker au cluster Kubernetes")
# chaîne de construction
s.group(20, 50, 230, 460, "Construction (développeur)")
s.box(40, 85, 190, 70, "Code Python", "FastAPI, un dossier\npar microservice", size=15)
s.box(40, 190, 190, 70, "Dockerfile", "recette de l'image", fill="#E3EEF9", stroke="#2496ED", size=15)
s.box(40, 295, 190, 70, "Image Docker", "olivechain/fraud:1.0 …", fill="#E3EEF9", stroke="#2496ED", size=15)
s.box(40, 400, 190, 85, "Docker Compose", "même images, tout\nsur un PC (test local)", fill="#F2F2F2", stroke="#777", size=15)
s.arrow(135, 157, 135, 188); s.arrow(135, 262, 135, 293); s.arrow(135, 367, 135, 398)
s.actor(130, 600, "Utilisateur\n(navigateur, QR)")
# cluster
s.add(f'<rect x="280" y="50" width="1200" height="970" rx="16" fill="#F7F9FC" stroke="{K8}" stroke-width="3"/>')
s.text(300, 74, "Cluster Kubernetes", 18, True, K8, "start")
s.add(f'<rect x="300" y="90" width="1160" height="910" rx="12" fill="#FDFDFD" stroke="#888" stroke-width="2"/>')
s.text(318, 112, "Nœud (machine minikube, moteur de conteneurs)", 15, True, "#555", "start")
# istio-system
s.group(320, 130, 360, 330, "namespace istio-system")
s.box(340, 165, 320, 60, "Istio Ingress Gateway", "seule porte d'entrée (HTTP :80)", fill=PU, stroke=PUS, size=15)
s.box(340, 240, 150, 60, "istiod", "injecte envoy, mTLS", fill=PU, stroke=PUS, size=14)
s.box(510, 240, 150, 60, "Prometheus", "lit /metrics des Pods", fill="#F2F2F2", stroke="#777", size=14)
s.box(340, 315, 150, 60, "Grafana", "tableaux de bord", fill="#F2F2F2", stroke="#777", size=14)
s.box(510, 315, 150, 60, "Kiali", "graphe du trafic", fill="#F2F2F2", stroke="#777", size=14)
s.box(340, 390, 320, 55, "Jaeger / Zipkin", "traces des requêtes", fill="#F2F2F2", stroke="#777", size=14)
# dapr-system
s.group(320, 480, 360, 150, "namespace dapr-system")
s.box(340, 515, 320, 95, "Plan de contrôle Dapr", "injecte le sidecar daprd\ndans chaque Pod", fill=YE, stroke=YS, size=15)
# olivechain
s.group(700, 130, 740, 850, "namespace olivechain (injection Istio activée)")
names = ["harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer"]
subs = ["2 à 5 Pods", "2 à 4 Pods", "", "", "2 à 4 Pods", "v1 + v2", "", "1 à 3 Pods", "CRM, 1 à 3 Pods"]
for i, n in enumerate(names):
    x = 720 + (i % 5)*142; y = 170 + (i//5)*120
    pod(s, x, y, f"Pod {n}", w=135, h=100)
    if subs[i]: s.text(x+67, y+112, subs[i], 12, False, "#555")
s.text(1070, 425, "Chaque Pod = 3 conteneurs : l'application (image Docker), le sidecar Dapr et le proxy Istio (Envoy)", 13, True, "#333")
s.box(720, 450, 340, 60, "Services Kubernetes", "nom DNS stable + répartition de charge", fill="#E3EEF9", stroke=K8, size=14)
s.box(1080, 450, 340, 60, "HPA", "ajoute / retire des Pods selon le CPU", fill="#E3EEF9", stroke=K8, size=14)
s.box(720, 530, 340, 60, "ConfigMap + Secrets", "configuration et mots de passe", fill="#E3EEF9", stroke=K8, size=14)
s.box(1080, 530, 340, 60, "Composants Dapr", "pubsub, statestore, résilience", fill=YE, stroke=YS, size=14)
s.add(f'<rect x="720" y="620" width="330" height="190" rx="8" fill="white" stroke="{YS}" stroke-width="2"/>')
s.text(885, 640, "Pod redis", 14, True, YS)
s.cyl(760, 660, 250, 110, "Redis", "événements (Streams) + état")
s.add(f'<rect x="1090" y="620" width="330" height="190" rx="8" fill="white" stroke="{YS}" stroke-width="2"/>')
s.text(1255, 640, "Pod postgres", 14, True, YS)
s.cyl(1130, 660, 250, 110, "PostgreSQL", "commandes et stock (boutique)")
s.box(720, 840, 330, 55, "Volume persistant (PVC 1 Gi)", fill="#F2F2F2", stroke="#777", size=14)
s.box(1090, 840, 330, 55, "Volume persistant (PVC 1 Gi)", fill="#F2F2F2", stroke="#777", size=14)
s.add(f'<line x1="885" y1="812" x2="885" y2="838" stroke="{GR}" stroke-width="2.5"/>')
s.add(f'<line x1="1255" y1="812" x2="1255" y2="838" stroke="{GR}" stroke-width="2.5"/>')
s.text(1070, 935, "Les sidecars daprd parlent à Redis (customer y garde les fiches clients) ; seul shop parle à PostgreSQL ; trafic chiffré (mTLS)", 13, False, "#444")
# flèches
s.add(f'<path d="M165,628 H310 V195 H336" fill="none" stroke="{GR}" stroke-width="2" marker-end="url(#a)"/>')
s.text(235, 615, "HTTP", 14, False, "#333")
s.arrow(662, 195, 718, 210, "routage")
s.arrow(232, 330, 296, 330, dash=True)
s.text(265, 312, "déployée", 12, False, "#555")
# légende
for i, (lab, f, st) in enumerate([("conteneur applicatif", OLL, OL), ("sidecar Dapr", YE, YS), ("proxy Istio (Envoy)", PU, PUS), ("objet Kubernetes", "#E3EEF9", K8)]):
    x = 340; yy = 680 + i*30
    s.add(f'<rect x="{x}" y="{yy}" width="24" height="18" fill="{f}" stroke="{st}" stroke-width="1.5"/>')
    s.text(x+32, yy+9, lab, 14, False, "#333", "start")
s.text(330, 660, "Légende", 14, True, "#555", "start")
render("09-schema-global", s)

# 10. De l'image au Service
s = S(1300, 330); s.title("Du code au service accessible : les briques Docker et Kubernetes")
steps = [("Code + Dockerfile", "ce que le développeur écrit", "#E3EEF9", "#2496ED"), ("Image Docker", "paquet figé : code +\ndépendances", "#E3EEF9", "#2496ED"),
         ("Conteneur", "une image en cours\nd'exécution", "#E3EEF9", "#2496ED"), ("Pod", "app + daprd + envoy,\nmême adresse IP", OLL, OL),
         ("Deployment", "garde N copies du Pod,\nles remplace si besoin", "#E3EEF9", K8), ("Service", "adresse stable,\nrépartit la charge", "#E3EEF9", K8)]
for i, (a, b, f, st) in enumerate(steps):
    x = 25 + i*212
    s.box(x, 110, 180, 110, a, b, fill=f, stroke=st, size=16)
    if i: s.arrow(x-30, 165, x-2, 165)
s.text(330, 260, "Docker", 15, True, "#2496ED"); s.add(f'<line x1="25" y1="245" x2="625" y2="245" stroke="#2496ED" stroke-width="3"/>')
s.text(965, 260, "Kubernetes", 15, True, K8); s.add(f'<line x1="661" y1="245" x2="1265" y2="245" stroke="{K8}" stroke-width="3"/>')
s.text(650, 300, "Dapr et Istio ajoutent automatiquement leurs conteneurs (sidecars) dans chaque Pod", 14, False, "#444")
render("10-image-pod-service", s)

# 11. Pub/Sub
s = S(1200, 620); s.title("Communication asynchrone : qui publie, qui écoute (Dapr Pub/Sub)")
s.text(150, 70, "Producteur", 16, True, "#555"); s.text(600, 70, "Topic (Redis Streams)", 16, True, "#555"); s.text(1000, 70, "Abonnés", 16, True, "#555")
rows = [("harvest", "harvest", "HarvestRecorded", "fraud, notification"), ("mill", "oil", "OilPressed", "fraud, notification"),
        ("lab", "quality", "QualityCertified", "fraud, notification"), ("batch", "batch", "BatchBottled", "fraud, shop, notification"),
        ("batch", "shipment", "ShipmentSent", "shop, notification"), ("fraud", "fraud", "FraudSuspected", "batch, mill, shop, customer, notif."),
        ("shop", "order", "OrderPlaced", "notification, customer"),
        ("customer", "customer", "Client créé / segment / rappel", "notification")]
for i, (p, t, e, c) in enumerate(rows):
    y = 95 + i*64
    red = t == "fraud"
    s.box(70, y, 160, 46, p, fill=RD if p == "fraud" else (TE if p == "shop" else (YE if p == "customer" else OLL)), stroke="#B03A2E" if p == "fraud" else ("#2E7D6B" if p == "shop" else ("#B8860B" if p == "customer" else OL)), size=15)
    s.box(470, y, 260, 46, t, e, fill=RD if red else YE, stroke="#B03A2E" if red else YS, size=14)
    s.box(870, y, 270, 46, c, fill="#F7F7F7", stroke="#888", size=14)
    s.arrow(232, y+23, 468, y+23, "publie" if i == 0 else None)
    s.arrow(732, y+23, 868, y+23, "livre" if i == 0 else None)
render("11-pubsub", s)

# 12. Invocation
s = S(1250, 360); s.title("Communication synchrone : appel d'un service par Dapr (Service Invocation)")
s.add(f'<rect x="30" y="70" width="420" height="190" rx="12" fill="white" stroke="{OL}" stroke-width="2"/>'); s.text(240, 92, "Pod mill", 15, True, OL)
s.box(50, 110, 180, 120, "Mill (app)", "« la récolte H-12\nexiste-t-elle ? »", size=15)
s.box(250, 110, 180, 120, "daprd", "trouve harvest\npar son nom,\nretries, circuit breaker", fill=YE, stroke=YS, size=15)
s.add(f'<rect x="800" y="70" width="420" height="190" rx="12" fill="white" stroke="{OL}" stroke-width="2"/>'); s.text(1010, 92, "Pod harvest", 15, True, OL)
s.box(820, 110, 180, 120, "daprd", "reçoit l'appel", fill=YE, stroke=YS, size=15)
s.box(1020, 110, 180, 120, "Harvest (app)", "répond avec\nla récolte", size=15)
s.arrow(232, 150, 248, 150); s.arrow(1002, 150, 1018, 150)
s.arrow(432, 150, 818, 150, "1. appel via localhost:3500 puis réseau chiffré (mTLS)", ly=135)
s.arrow(818, 200, 432, 200, "2. réponse (récolte trouvée ou 404)", dash=True, ly=185)
s.text(625, 300, "Le code de Mill ne connaît ni l'adresse IP ni le port de Harvest : il donne seulement son nom (« harvest »).", 14, False, "#444")
s.text(625, 325, "Utilisé quand la réponse est nécessaire tout de suite : vérifier une récolte, reconstruire l'historique, valider une commande.", 14, False, "#444")
render("12-invocation", s)

# 13. HPA
s = S(1100, 430); s.title("Mise à l'échelle automatique (HPA)")
s.box(60, 90, 260, 90, "metrics-server", "mesure le CPU de chaque Pod", fill="#E3EEF9", stroke=K8)
s.box(420, 90, 260, 90, "HPA", "compare à la cible : 60 % CPU", fill="#E3EEF9", stroke=K8)
s.box(780, 90, 260, 90, "Deployment harvest", "change le nombre de copies", fill="#E3EEF9", stroke=K8)
s.arrow(322, 135, 418, 135, "CPU moyen"); s.arrow(682, 135, 778, 135, "replicas = n")
for i in range(5):
    x = 560 + i*95; f = OLL if i < 2 else "#DDEFC9"
    s.box(x, 280, 80, 60, "Pod", "copie " + str(i+1), fill=f, stroke=OL, size=14, dash=i >= 2)
s.arrow(910, 182, 800, 276)
s.text(300, 300, "Saison de récolte : beaucoup de déclarations", 14, True, "#333")
s.text(300, 325, "→ CPU > 60 % → on passe de 2 à 5 Pods", 14, False, "#333")
s.text(300, 355, "Fin du pic : retour à 2 Pods après 1 minute", 14, False, "#333")
s.text(560+2*95+40, 360, "Pods ajoutés (pointillés)", 12, False, "#555")
render("13-hpa", s)

# 14. Rolling update
s = S(1200, 330); s.title("Mise à jour progressive (rolling update) du service Fraud")
labels = [("Départ", ["v1", "v1"]), ("Un Pod v1.1 démarre", ["v1", "v1", "v1.1*"]), ("v1.1 prêt : un v1 s'arrête", ["v1", "v1.1"]), ("Fin", ["v1.1", "v1.1"])]
for i, (t, pods) in enumerate(labels):
    x = 30 + i*295
    s.group(x, 70, 260, 170, f"{i+1}. {t}")
    for j, p in enumerate(pods):
        new = p.startswith("v1.1"); ready = not p.endswith("*")
        s.box(x+15+j*82, 120, 72, 80, p.rstrip("*"), "prêt" if ready else "démarre", fill="#DDEFC9" if new else OLL, stroke=OL, size=16, dash=not ready)
    if i: s.arrow(x-32, 155, x-4, 155)
s.text(600, 280, "maxUnavailable = 0 et readiness probe : il y a toujours au moins 2 Pods prêts, donc aucune coupure.", 14, False, "#444")
s.text(600, 305, "En cas de problème, Kubernetes revient à la version précédente (rollback).", 14, False, "#444")
render("14-rolling-update", s)

# 15. Canary
s = S(1100, 420); s.title("Déploiement canary avec Istio (service Trace)")
s.actor(80, 150, "Consommateurs")
s.box(220, 165, 230, 80, "Istio Gateway", "+ VirtualService (poids)", fill=PU, stroke=PUS)
s.box(700, 80, 330, 100, "Trace v1 (version stable)", "2 Pods", fill=TE, stroke="#2E7D6B")
s.box(700, 240, 330, 100, "Trace v2 (nouvelle version)", "1 Pod, badge doré « Nouveau »", fill="#FFF1C9", stroke=YS)
s.arrow(120, 205, 218, 205)
s.arrow(452, 190, 698, 130, "90 %  →  50 %  →  0 %", lx=575, ly=140)
s.arrow(452, 220, 698, 290, "10 %  →  50 %  →  100 %", lx=575, ly=285)
s.text(550, 385, "On augmente la part de la v2 seulement si elle fonctionne bien (vu dans Kiali et Grafana). Retour arrière immédiat.", 14, False, "#444")
render("15-canary", s)

# 16. Sécurité
s = S(1100, 420); s.title("Sécurité réseau : mTLS STRICT avec Istio")
s.box(60, 90, 260, 100, "Pod batch", "envoy présente\nson certificat", fill=OLL)
s.box(780, 90, 260, 100, "Pod fraud", "envoy vérifie\nle certificat", fill=OLL)
s.arrow(322, 140, 778, 140, "trafic chiffré et authentifié (TLS mutuel)", ly=122)
s.box(420, 230, 260, 60, "istiod", "délivre et renouvelle les certificats", fill=PU, stroke=PUS, size=15)
s.arrow(500, 228, 300, 192, dash=True); s.arrow(600, 228, 800, 192, dash=True)
s.box(60, 300, 260, 90, "Pod « intrus »", "hors du mesh,\nsans certificat", fill="#F2F2F2", stroke="#777")
s.add(f'<line x1="322" y1="345" x2="760" y2="345" stroke="#B03A2E" stroke-width="2.5" stroke-dasharray="7 5"/>')
s.text(790, 345, "✕  connexion refusée", 16, True, "#B03A2E", "start")
render("16-securite", s)

# 17. Observabilité
s = S(1200, 470); s.title("Observabilité : métriques, traces et graphe du trafic")
s.group(30, 60, 300, 380, "Dans chaque Pod")
s.box(50, 95, 260, 80, "Application", "/metrics : requêtes, latence,\nkg récoltés, alertes…", size=15)
s.box(50, 200, 260, 80, "daprd", "métriques Dapr +\ntraces des appels", fill=YE, stroke=YS, size=15)
s.box(50, 305, 260, 80, "envoy (Istio)", "télémétrie du trafic", fill=PU, stroke=PUS, size=15)
s.box(450, 120, 230, 70, "Prometheus", "stocke les métriques", fill="#F2F2F2", stroke="#777")
s.box(450, 240, 230, 70, "Jaeger / Zipkin", "stocke les traces", fill="#F2F2F2", stroke="#777")
s.box(800, 70, 330, 80, "Grafana", "tableau de bord : trafic, erreurs,\nfraudes, ventes", fill=OLL)
s.box(800, 190, 330, 80, "Kiali", "graphe des services, mTLS,\nrépartition canary", fill=PU, stroke=PUS)
s.box(800, 310, 330, 80, "Interface Jaeger", "suivre une requête à travers\nles services", fill="#F2F2F2", stroke="#777")
s.arrow(312, 135, 448, 150); s.arrow(312, 240, 448, 160); s.arrow(312, 345, 448, 175)
s.arrow(312, 250, 448, 270)
s.arrow(682, 150, 798, 110); s.arrow(682, 160, 798, 225); s.arrow(682, 280, 798, 345)
s.text(600, 450, "Les journaux (logs) de chaque conteneur sont aussi consultables à tout moment depuis Kubernetes.", 14, False, "#444")
render("17-observabilite", s)

# 18. Résilience
s = S(1200, 330); s.title("Résilience : aucun événement perdu quand un service tombe")
st = [("1. Fraud est arrêté", "les événements continuent\nd'être publiés", RD, "#B03A2E"),
      ("2. Redis Streams garde tout", "messages en attente dans le\ngroupe de consommateurs de Fraud", YE, YS),
      ("3. Fraud redémarre", "Dapr lui relivre les\névénements en attente", OLL, OL),
      ("4. Le lot suspect est bloqué", "même avec du retard,\nrien n'est perdu", TE, "#2E7D6B")]
for i, (a, b, f, c) in enumerate(st):
    x = 25 + i*295
    s.box(x, 90, 260, 120, a, b, fill=f, stroke=c, size=16)
    if i: s.arrow(x-32, 150, x-4, 150)
s.text(600, 260, "En plus : Kubernetes recrée un Pod qui plante, Dapr réessaie les appels (3 fois) et coupe un service en panne (circuit breaker),", 14, False, "#444")
s.text(600, 285, "et l'expédition vérifie toujours auprès de Fraud avant de laisser partir un lot.", 14, False, "#444")
render("18-resilience", s)

# 19. Démarche
s = S(1300, 470); s.title("Démarche du projet : une étape, un choix")
st = [("Analyse", "acteurs, besoins,\nfraudes à détecter"), ("Conception", "1 microservice\npar acteur"), ("Développement", "Python + FastAPI"),
      ("Conteneurisation", "Docker : 1 image\npar service"), ("Test local", "Docker Compose"), ("Orchestration", "Kubernetes\n(minikube)"),
      ("Communication", "Dapr : événements\net appels"), ("Réseau et sécurité", "Istio : mTLS,\nroutage, canary"), ("Supervision", "Prometheus, Grafana,\nKiali, Jaeger"), ("Tests", "scénarios, panne,\ncharge, mise à jour")]
for i, (a, b) in enumerate(st):
    r, c = divmod(i, 5)
    x = 30 + c*252; y = 80 + r*190
    s.box(x, y, 215, 120, f"{i+1}. {a}", b, fill=OLL if i % 2 == 0 else "#F7F9F1", size=16)
    if c: s.arrow(x-35, y+60, x-3, y+60)
s.add(f'<path d="M1145,202 v40 H140 v32" fill="none" stroke="{GR}" stroke-width="2" marker-end="url(#a)"/>')
render("19-demarche", s)

# 20. Stratégie de tests
s = S(1200, 470); s.title("Stratégie de tests : du plus simple au plus complet")
lv = [("Tests de chaque API", "Swagger (/docs) : une requête à la fois, données valides et invalides", OLL, OL, 980),
      ("Scénarios de bout en bout", "script de démonstration : parcours normal, fraude, sur-embouteillage, boutique", TE, "#2E7D6B", 820),
      ("Tests d'exploitation", "panne d'un service, charge (HPA), rolling update, canary, sécurité mTLS", YE, YS, 660),
      ("Vérification par la supervision", "Grafana, Kiali, Jaeger : on regarde que tout se passe comme prévu", PU, PUS, 500)]
for i, (a, b, f, c, w) in enumerate(lv):
    y = 70 + i*95; x = 600 - w/2
    s.box(x, y, w, 80, a, b, fill=f, stroke=c, size=17)
render("20-tests", s)
print("v2 done")


# ======================= Diagrammes v3 (CRM) =======================
# 21. Séquence commande -> CRM -> rappel produit
seq("21-sequence-crm", "Séquence : de la commande à la fiche client (CRM)", [
    ("Client", "actor", None), ("Shop", "box", TE), ("Bus d'événements\n(Dapr + Redis)", "box", YE),
    ("Customer\n(CRM)", "box", YE), ("Notification", "box", OLL), ("Service client", "actor", None)], [
    (0, 1, "passe une commande"),
    (1, 2, "OrderPlaced (client, articles)"),
    (2, 3, "livre OrderPlaced"),
    (3, 3, "fiche, historique, points, segment"),
    (3, 2, "CustomerSegmentChanged"),
    (2, 4, "prévient le marketing"),
    (2, 3, "FraudSuspected (pressage P)"),
    (3, 3, "retrouve les acheteurs de P"),
    (3, 2, "CustomerRecallRequired"),
    (2, 4, "alerte le service client"),
    (5, 3, "ouvre le CRM, appelle le client")], w=1150)

# 22. Le microservice Customer
s = S(1200, 520); s.title("Le microservice Customer (CRM) : entrées, données, sorties")
s.box(40, 80, 280, 80, "OrderPlaced", "topic order (Shop)", fill=TE, stroke="#2E7D6B", size=16)
s.box(40, 190, 280, 80, "FraudSuspected", "topic fraud (Fraud)", fill=RD, stroke="#B03A2E", size=16)
s.box(40, 300, 280, 80, "Service client", "API REST + pages /crm", fill="#F2F2F2", stroke="#777", size=16)
s.box(420, 80, 360, 300, "Customer (CRM)", "fiche client (id stable par e-mail)\nhistorique d'achats\npoints de fidélité (1 DT = 1 point)\nsegment : prospect, nouveau,\nrégulier, fidèle, VIP\nrappels produits\ninteractions (appel, e-mail…)", fill=YE, stroke="#B8860B", size=20)
s.cyl(480, 410, 240, 90, "Redis (State Store Dapr)", "clés customer:<id>")
s.box(880, 80, 280, 80, "CustomerCreated", "CustomerSegmentChanged", fill=YE, stroke="#B8860B", size=16)
s.box(880, 190, 280, 80, "CustomerRecallRequired", "-> Notification", fill=RD, stroke="#B03A2E", size=16)
s.box(880, 300, 280, 80, "Shop (espace fidélité)", "Tableau de bord Trace", fill=TE, stroke="#2E7D6B", size=16)
s.arrow(322, 120, 418, 150); s.arrow(322, 230, 418, 230); s.arrow(322, 340, 418, 320, both=True)
s.arrow(782, 150, 878, 120, "publie"); s.arrow(782, 230, 878, 230)
s.arrow(878, 340, 782, 320, "appelle (Dapr)", ly=350)
s.add(f'<line x1="600" y1="382" x2="600" y2="412" stroke="{GR}" stroke-width="3"/>')
render("22-customer-crm", s)
print("v3 done")
