# -*- coding: utf-8 -*-
"""
Created on Wed Dec 17 21:36:24 2025

@author: chapu
"""

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware
import fitparse
import gpxpy
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import io

app = FastAPI()

# IMPORTANT : Autoriser Shopify à discuter avec ce serveur
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # On autorise tout le monde pour l'instant
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- MOTEUR GRAPHIQUE ---
def generer_mockup(file_content, filename, titre, date_txt, stats_txt):
    # 1. Lecture du tracé (FIT ou GPX)
    lats, lons = [], []
    
    try:
        # Si c'est un FIT
        if filename.lower().endswith('.fit'):
            fitfile = fitparse.FitFile(io.BytesIO(file_content))
            for record in fitfile.get_messages("record"):
                lat = record.get_value("position_lat")
                lon = record.get_value("position_long")
                if lat and lon:
                    lats.append(lat * (180 / 2**31))
                    lons.append(lon * (180 / 2**31))
        
        # Si c'est un GPX
        else: 
            gpx = gpxpy.parse(io.BytesIO(file_content))
            for track in gpx.tracks:
                for segment in track.segments:
                    for point in segment.points:
                        lats.append(point.latitude)
                        lons.append(point.longitude)
    except:
        return None

    if not lats: return None

    # 2. Dessin du Mockup
    fig, ax = plt.subplots(figsize=(10, 14), facecolor='white')
    
    # Cadre Noir
    rect = patches.Rectangle((0.05, 0.05), 0.90, 0.90, linewidth=4, edgecolor='black', facecolor='none', transform=fig.transFigure)
    fig.add_artist(rect)

    # Tracé Orange
    center_lat = (min(lats) + max(lats)) / 2
    center_lon = (min(lons) + max(lons)) / 2
    max_range = max(max(lats)-min(lats), max(lons)-min(lons)) * 0.6
    
    ax.set_xlim(center_lon - max_range, center_lon + max_range)
    ax.set_ylim(center_lat - max_range, center_lat + max_range)
    ax.plot(lons, lats, color='#fc4c02', linewidth=9, solid_capstyle='round')
    ax.axis('off')
    ax.set_aspect('equal')

    # Textes (ceux envoyés par le client)
    plt.figtext(0.5, 0.22, titre.upper(), fontsize=28, fontweight='bold', ha='center', fontname='Arial', color='black')
    plt.figtext(0.5, 0.18, date_txt, fontsize=18, ha='center', fontname='Arial', color='black')
    plt.figtext(0.5, 0.12, stats_txt, fontsize=22, ha='center', fontname='Arial', color='black')

    # Export
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    plt.close()
    buf.seek(0)
    return buf.getvalue()

# --- POINT D'ENTRÉE ---
@app.post("/render")
async def render_trophy(
    file: UploadFile = File(...), 
    titre: str = Form(...), 
    date: str = Form(...), 
    stats: str = Form(...)
):
    content = await file.read()
    image_bytes = generer_mockup(content, file.filename, titre, date, stats)
    
    if image_bytes:
        return Response(content=image_bytes, media_type="image/png")
    return {"error": "Impossible de lire le fichier"}