from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
import fitparse
import gpxpy
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import io
from typing import Optional
from datetime import datetime

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- FONCTIONS UTILITAIRES ---
def formater_temps(secondes):
    if not secondes: return ""
    m, s = divmod(int(secondes), 60)
    h, m = divmod(m, 60)
    if h > 0: return f"{h}h {m}min"
    return f"{m}min {s}s"

def calculer_allure(dist_m, temps_s):
    if not dist_m or not temps_s: return ""
    dist_km = dist_m / 1000
    if dist_km == 0: return ""
    temps_min = temps_s / 60
    allure = temps_min / dist_km
    mins = int(allure)
    secs = int((allure - mins) * 60)
    return f"{mins}:{secs:02d} min/km"

# --- MOTEUR GRAPHIQUE ---
def generer_mockup(file_content, filename, titre_user, date_user, stats_user):
    # 1. Lecture INTELLIGENTE
    lats, lons = [], []
    dist, time, date_obj = 0, 0, None
    
    try:
        if filename.lower().endswith('.fit'):
            fitfile = fitparse.FitFile(io.BytesIO(file_content))
            for record in fitfile.get_messages("record"):
                lat = record.get_value("position_lat")
                lon = record.get_value("position_long")
                if lat and lon:
                    lats.append(lat * (180 / 2**31))
                    lons.append(lon * (180 / 2**31))
            # Récupération des stats auto
            for session in fitfile.get_messages("session"):
                if session.get_value("total_distance"): dist = session.get_value("total_distance")
                if session.get_value("total_timer_time"): time = session.get_value("total_timer_time")
                if session.get_value("start_time"): date_obj = session.get_value("start_time")

        else: # GPX
            gpx = gpxpy.parse(io.BytesIO(file_content))
            for track in gpx.tracks:
                for segment in track.segments:
                    for point in segment.points:
                        lats.append(point.latitude)
                        lons.append(point.longitude)
    except:
        return None

    if not lats: return None

    # 2. Logique de Remplissage
    # Si l'utilisateur n'a rien mis, on utilise les données du fichier
    titre_final = titre_user if titre_user else "VOTRE COURSE"
    
    date_final = date_user
    if not date_final and date_obj:
        date_final = date_obj.strftime("%d/%m/%Y")
        
    stats_final = stats_user
    if not stats_final and dist > 0:
        # Construction auto : "42.2 km | 3h30 | 5:00 min/km"
        txt_dist = f"{dist/1000:.2f} km"
        txt_time = formater_temps(time)
        txt_allure = calculer_allure(dist, time)
        stats_final = f"{txt_dist}  |  {txt_time}  |  {txt_allure}"

    # 3. Dessin
    fig, ax = plt.subplots(figsize=(10, 14), facecolor='white')
    rect = patches.Rectangle((0.05, 0.05), 0.90, 0.90, linewidth=4, edgecolor='black', facecolor='none', transform=fig.transFigure)
    fig.add_artist(rect)

    center_lat = (min(lats) + max(lats)) / 2
    center_lon = (min(lons) + max(lons)) / 2
    max_range = max(max(lats)-min(lats), max(lons)-min(lons)) * 0.6
    
    ax.set_xlim(center_lon - max_range, center_lon + max_range)
    ax.set_ylim(center_lat - max_range, center_lat + max_range)
    ax.plot(lons, lats, color='#fc4c02', linewidth=9, solid_capstyle='round')
    ax.axis('off')
    ax.set_aspect('equal')

    plt.figtext(0.5, 0.22, titre_final.upper(), fontsize=28, fontweight='bold', ha='center', fontname='Arial', color='black')
    plt.figtext(0.5, 0.18, date_final, fontsize=18, ha='center', fontname='Arial', color='black')
    plt.figtext(0.5, 0.12, stats_final, fontsize=22, ha='center', fontname='Arial', color='black')

    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    plt.close()
    buf.seek(0)
    return buf.getvalue()

@app.post("/render")
async def render_trophy(
    file: UploadFile = File(...), 
    titre: Optional[str] = Form(None), 
    date: Optional[str] = Form(None), 
    stats: Optional[str] = Form(None)
):
    # Lecture sécurisée du contenu
    content = await file.read()
    
    # On s'assure que les textes ne sont pas "None"
    t = titre if titre else ""
    d = date if date else ""
    s = stats if stats else ""

    image_bytes = generer_mockup(content, file.filename, t, d, s)
    
    if image_bytes:
        return Response(content=image_bytes, media_type="image/png")
    return {"error": "Erreur lecture"}
