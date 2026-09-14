import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import math

df = pd.read_csv("vectors_store.csv")

# 1. Ampliata la copertura di ciascun settore a 25 gradi per coprire bene l'arco
def get_angles(center_deg, width_deg=6, n=20):
    start = center_deg - width_deg / 2
    end = center_deg + width_deg / 2
    return np.deg2rad(np.linspace(start, end, n))

# Generazione dei settori angolari
ema_0 = get_angles(25)
ema_1 = get_angles(50)
ema_2 = get_angles(70)
ema_3 = get_angles(90)
ema_4 = get_angles(110)
ema_5 = get_angles(130)
ema_6 = get_angles(155)

n_frames = len(df)

colors = {
    'front': '#00c3ffcc',
    'left': '#00ff88cc',
    'right': '#ffa600cc',
    'arrow': '#ff1744',
    'bg': '#000000',
    'hud_text': '#ffffff',
}

fig, ax = plt.subplots(figsize=(7, 7), subplot_kw={'polar': True})
fig.patch.set_facecolor(colors['bg'])

def polar(deg):
    return deg * (math.pi / 180)

def update(frame):
    ax.clear()

    # Impostazioni layout radar
    ax.set_ylim(0, 3)
    ax.set_xticks([])
    ax.set_facecolor(colors['bg'])
    ax.spines['polar'].set_visible(False)
    ax.grid(True, color='gray', linestyle='--', linewidth=0.3, alpha=0.3)

    # Leggi il comando originale (stringa o intero)
    command = str(df.loc[frame, 'Command'])

    # Tracciamento dei laser vettorializzato (più nitido e veloce)
    def draw_lasers(angles, value, color):
        values = np.full_like(angles, value)
        ax.vlines(angles, 0, values * 10, colors=color, linewidth=3, alpha=0.7)

    draw_lasers(ema_0, df.loc[frame, 'Ema_sensor0'], colors['left'])
    draw_lasers(ema_1, df.loc[frame, 'Ema_sensor1'], colors['left'])
    draw_lasers(ema_2, df.loc[frame, 'Ema_sensor2'], colors['left'])
    draw_lasers(ema_3, df.loc[frame, 'Ema_sensor3'], colors['front'])
    draw_lasers(ema_4, df.loc[frame, 'Ema_sensor4'], colors['right'])
    draw_lasers(ema_5, df.loc[frame, 'Ema_sensor5'], colors['right'])
    draw_lasers(ema_6, df.loc[frame, 'Ema_sensor6'], colors['right'])
    
    dir_map = { 
        '0': 25,
        '1': 50,
        '2': 70,
        '3': 90,
        '4': 110,    
        '5': 130,
        '6': 155,
    }

    # FIX HUD: Visualizza il nome/ID del comando e NON i radianti
    ax.text(0, 0, f"CMD: {dir_map.get(command)}", fontsize=16, ha='center', va='center',
            color=colors['hud_text'], fontweight='bold', alpha=0.9,
            bbox=dict(facecolor='#0d0d0d', boxstyle='round,pad=0.4', edgecolor='cyan'))

    angle = polar(dir_map.get(command))
    if angle is not None:
        ax.arrow(angle, 0, 0, 1.8,
                 width=0.06,
                 head_width=0.25,
                 head_length=0.35,
                 color=colors['arrow'],
                 alpha=0.9,
                 zorder=5,
                 length_includes_head=True)

ani = animation.FuncAnimation(fig, update, frames=n_frames, interval=50)

writer = animation.FFMpegWriter(fps=20, bitrate=2000)
ani.save("pepper_stylish_laser_compass.mp4", writer=writer)
print("✅ Video salvato correttamente!")