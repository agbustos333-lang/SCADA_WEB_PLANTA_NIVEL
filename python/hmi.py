from pycomm3 import SLCDriver
import sys
import pygame

pygame.init()

DIMENSIONES_PANTALLA = (1200, 700)
pantalla = pygame.display.set_mode(DIMENSIONES_PANTALLA)
pygame.display.set_caption("UMSA - ETN-902: Laboratorio PID")
reloj = pygame.time.Clock()

C = {
    "bg": (8, 10, 14),
    "panel": (16, 18, 24),
    "panel2": (22, 25, 32),
    "panel3": (28, 32, 40),
    "borde": (58, 66, 78),
    "texto": (235, 238, 242),
    "muted": (160, 170, 184),
    "grid": (40, 46, 56),
    "agua": (0, 188, 255),
    "agua2": (110, 225, 255),
    "setpoint": (255, 82, 82),
    "control": (76, 217, 100),
    "ok": (50, 205, 120),
    "warn": (245, 180, 60),
    "stop": (240, 80, 80),
    "linea": (90, 98, 112),
    "shadow": (0, 0, 0),
}

fuente_pequena = pygame.font.SysFont("Arial", 14)
fuente_mediana = pygame.font.SysFont("Arial", 16, bold=True)
fuente_titulo = pygame.font.SysFont("Arial", 20, bold=True)
fuente_panel = pygame.font.SysFont("Arial", 15, bold=True)

ALTO_MAX = 400.0  # mm

# ---------------------------
# Estado del proceso
# ---------------------------
nivel_actual = 300.0
setpoint = 200.0

sistema_activo = False
valvula1_abierta = False
valvula2_abierta = False
descarga1_abierta = False
descarga2_abierta = False

sensor_activo = True
nivel_sensor = nivel_actual
error = 0.0
u_actual = 0.0

MAX_PUNTOS = 1500
historial_nivel = [nivel_actual]
historial_setpoint = [setpoint]
historial_control = [u_actual]

# ---------------------------
# Utilidades visuales
# ---------------------------
def map_value(v, in_min, in_max, out_min, out_max):
    if in_max - in_min == 0:
        return out_min
    v = max(in_min, min(in_max, v))
    return out_min + (v - in_min) * (out_max - out_min) / (in_max - in_min)

def draw_text(surface, text, font, color, x, y):
    surface.blit(font.render(str(text), True, color), (x, y))

def draw_card(surface, rect, title=None):
    pygame.draw.rect(surface, C["shadow"], rect.move(4, 4), border_radius=12)
    pygame.draw.rect(surface, C["panel"], rect, border_radius=12)
    pygame.draw.rect(surface, C["borde"], rect, width=1, border_radius=12)
    if title:
        draw_text(surface, title, fuente_panel, C["texto"], rect.x + 12, rect.y + 10)

def draw_status_pill(surface, x, y, text, active=True):
    color = C["ok"] if active else C["stop"]
    rect = pygame.Rect(x, y, 110, 24)
    pygame.draw.rect(surface, color, rect, border_radius=12)
    draw_text(surface, text, fuente_pequena, (255, 255, 255), x + 12, y + 4)

class BotonPygame:
    def __init__(self, x, y, ancho, alto, texto, color_base, color_hover):
        self.rect = pygame.Rect(x, y, ancho, alto)
        self.texto = texto
        self.color_base = color_base
        self.color_hover = color_hover
        self.color_actual = color_base

    def dibujar(self, superficie):
        pygame.draw.rect(superficie, self.color_actual, self.rect, border_radius=8)
        pygame.draw.rect(superficie, C["borde"], self.rect, width=1, border_radius=8)
        txt_surface = fuente_pequena.render(self.texto, True, (255, 255, 255))
        txt_rect = txt_surface.get_rect(center=self.rect.center)
        superficie.blit(txt_surface, txt_rect)

    def chequear_hover(self, pos_mouse):
        if self.rect.collidepoint(pos_mouse):
            self.color_actual = self.color_hover
            return True
        self.color_actual = self.color_base
        return False

def dibujar_pid_valvula(surface, x, y, abierta=True, tipo="ball"):
    col = C["ok"] if abierta else (170, 60, 60)
    pygame.draw.circle(surface, (245, 245, 245), (x, y), 12)
    pygame.draw.circle(surface, col, (x, y), 8)
    if tipo == "control":
        pygame.draw.rect(surface, (160, 160, 160), (x - 6, y - 24, 12, 10))
    elif tipo == "gate":
        pts = [(x - 10, y), (x + 10, y), (x, y - 14)]
        pygame.draw.polygon(surface, (180, 180, 180), pts)
    pygame.draw.circle(surface, C["linea"], (x, y), 12, width=1)

def dibujar_pid_bomba(surface, x, y, encendida=False):
    col = C["ok"] if encendida else (120, 120, 120)
    pygame.draw.circle(surface, (245, 245, 245), (x, y), 20)
    pygame.draw.circle(surface, col, (x, y), 16)
    pts = [(x - 6, y - 8), (x - 6, y + 8), (x + 8, y)]
    pygame.draw.polygon(surface, (255, 255, 255), pts)
    pygame.draw.circle(surface, C["linea"], (x, y), 20, width=1)

def dibujar_instrumento(surface, x, y, tag="LT"):
    pygame.draw.circle(surface, (245, 245, 245), (x, y), 12)
    pygame.draw.circle(surface, (90, 90, 90), (x, y), 12, width=2)
    txt = fuente_pequena.render(tag, True, (30, 30, 30))
    txt_rect = txt.get_rect(center=(x, y))
    surface.blit(txt, txt_rect)

def dibujar_gota(surface, x, y, r=10, color=C["agua"]):
    pygame.draw.circle(surface, color, (x, y), r)
    pygame.draw.polygon(surface, color, [(x - r, y), (x + r, y), (x, y - int(r * 1.5))])
    pygame.draw.circle(surface, (255, 255, 255), (x, y - int(r * 0.3)), max(1, int(r * 0.35)))

def draw_flow_arrows(surface, start, end, color=C["agua"]):
    t = pygame.time.get_ticks() / 1000.0
    sx, sy = start
    ex, ey = end
    length = ((ex - sx) ** 2 + (ey - sy) ** 2) ** 0.5
    if length < 12:
        return
    nx = (ex - sx) / length
    ny = (ey - sy) / length
    spacing = 26
    offset = int((t * 90) % spacing)
    for pos in range(-spacing + offset, int(length), spacing):
        cx = sx + nx * pos
        cy = sy + ny * pos
        pts = [(cx, cy), (cx - ny * 6, cy + nx * 6), (cx + ny * 6, cy - nx * 6)]
        pygame.draw.polygon(surface, color, pts)

def dibujar_grafica(surface, rect, serie, color, y_min, y_max, titulo, etiqueta_min, etiqueta_max, serie_extra=None, color_extra=None):
    draw_card(surface, rect)
    draw_text(surface, titulo, fuente_mediana, C["texto"], rect.x + 10, rect.y - 22)

    pad_x = 10
    pad_y = 12
    area = pygame.Rect(rect.x + pad_x, rect.y + pad_y, rect.width - 2 * pad_x, rect.height - 2 * pad_y)

    for frac in (0.25, 0.5, 0.75):
        y = int(area.y + area.height * frac)
        pygame.draw.line(surface, C["grid"], (area.x, y), (area.right, y), 1)

    pygame.draw.rect(surface, C["linea"], area, width=1, border_radius=8)

    draw_text(surface, etiqueta_max, fuente_pequena, C["muted"], rect.x - 4, rect.y + 6)
    draw_text(surface, etiqueta_min, fuente_pequena, C["muted"], rect.x + 2, rect.bottom - 18)

    if len(serie) > 1:
        pts = []
        n = len(serie)
        for i, v in enumerate(serie):
            x = area.x + int(i * (area.width - 1) / (n - 1))
            yy = map_value(v, y_min, y_max, area.bottom - 1, area.y + 1)
            pts.append((x, int(yy)))
        pygame.draw.lines(surface, color, False, pts, 2)

    if serie_extra is not None and len(serie_extra) > 1:
        pts2 = []
        n2 = len(serie_extra)
        for i, v in enumerate(serie_extra):
            x = area.x + int(i * (area.width - 1) / (n2 - 1))
            yy = map_value(v, y_min, y_max, area.bottom - 1, area.y + 1)
            pts2.append((x, int(yy)))
        pygame.draw.lines(surface, color_extra or C["setpoint"], False, pts2, 2)

def safe_read(plc_obj, tag, default):
    if plc_obj is None:
        return default
    try:
        resp = plc_obj.read(tag)
        if resp is None or not hasattr(resp, "value"):
            return default
        return resp.value if resp.value is not None else default
    except Exception:
        return default

def safe_write(plc_obj, tag, value):
    try:
        r = plc_obj.write((tag, value))
        #print("Resultado:", r)
        return True
    except Exception as e:
        print(type(plc_obj))
        print(plc_obj)
        print("ERROR:", repr(e))
        return False

btn_iniciar = BotonPygame(46, 588, 120, 28, "INICIAR", (42, 175, 90), (28, 140, 72))
btn_parar = BotonPygame(176, 588, 120, 28, "PARAR", (220, 72, 72), (190, 50, 50))

btn_setPoint_minus = BotonPygame(920, 88, 52, 28, "SetPoint-", (110, 110, 110), (85, 85, 85))
btn_setPoint_plus = BotonPygame(980, 88, 52, 28, "SetPoint+", (42, 175, 90), (28, 140, 72))

# ---------------------------
# Conexión al PLC
# ---------------------------
plc = None
try:
    plc = SLCDriver("192.168.1.30")
    plc.open()
except Exception as e:
    print(f"No se pudo conectar al PLC: {e}")
    plc = None

# ---------------------------
# Bucle principal
# ---------------------------
ejecutando = True

try:
    while ejecutando:
        pos_mouse = pygame.mouse.get_pos()

        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                ejecutando = False

            elif evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1:
                if btn_iniciar.rect.collidepoint(pos_mouse):
                    sistema_activo = True
                    safe_write(plc, "B3:0/0", True)                
                    safe_write(plc, "O:3", True)
                    print(safe_read(plc, "O:3",1))

                elif btn_parar.rect.collidepoint(pos_mouse):
                    sistema_activo = False
                    safe_write(plc, "B3:0/0", False)       

                elif btn_setPoint_minus.rect.collidepoint(pos_mouse):
                    setpoint = max(0.0, setpoint - 1.0)
                    safe_write(plc, "N7:3", int(setpoint))

                elif btn_setPoint_plus.rect.collidepoint(pos_mouse):
                    setpoint += 1.0
                    safe_write(plc, "N7:3", int(setpoint))

        for b in [btn_iniciar, btn_parar, btn_setPoint_minus, btn_setPoint_plus]:
            b.chequear_hover(pos_mouse)

        # ---------------------------
        # Actualización de variables
        # ---------------------------
        plc_setpoint = safe_read(plc, "N7:3", setpoint)
        plc_nivel = safe_read(plc, "N7:1", nivel_actual)
        plc_u = safe_read(plc, "F8:5", u_actual)

        try:
            setpoint = float(plc_setpoint)
        except (TypeError, ValueError):
            pass

        try:
            nivel_actual = float(plc_nivel)
        except (TypeError, ValueError):
            pass

        try:
            u_actual = float(plc_u)
        except (TypeError, ValueError):
            pass

        error = setpoint - nivel_actual

        historial_nivel.append(nivel_actual)
        historial_setpoint.append(setpoint)
        historial_control.append(u_actual)

        if len(historial_nivel) > MAX_PUNTOS:
            historial_nivel.pop(0)
        if len(historial_setpoint) > MAX_PUNTOS:
            historial_setpoint.pop(0)
        if len(historial_control) > MAX_PUNTOS:
            historial_control.pop(0)

        # ---------------------------
        # RENDER
        # ---------------------------
        pantalla.fill(C["bg"])

        # PANEL IZQUIERDO
        panel_left = pygame.Rect(20, 20, 420, 660)
        draw_card(pantalla, panel_left)
        draw_text(pantalla, "INTERFAZ SCADA PROCESO UMSA", fuente_titulo, C["texto"], panel_left.x + 16, panel_left.y + 14)
        pygame.draw.line(pantalla, C["borde"], (panel_left.x + 16, panel_left.y + 46), (panel_left.right - 16, panel_left.y + 46), 1)

        draw_status_pill(pantalla, panel_left.x + 286, panel_left.y + 12, "ACTIVO" if sistema_activo else "DETENIDO", sistema_activo)
        draw_status_pill(pantalla, panel_left.x + 286, panel_left.y + 40, "SENSOR", sensor_activo)

        tank_x = panel_left.x + (panel_left.width - 250) // 2
        tank_y = panel_left.y + 78
        tank_w, tank_h = 250, 255
        rect_tanque = pygame.Rect(tank_x, tank_y, tank_w, tank_h)
        sombra = pygame.Rect(rect_tanque.x + 8, rect_tanque.y + 8, rect_tanque.width, rect_tanque.height)

        pygame.draw.rect(pantalla, (12, 14, 18), (rect_tanque.x - 12, rect_tanque.y - 10, rect_tanque.width + 24, rect_tanque.height + 18), border_radius=16)
        pygame.draw.ellipse(pantalla, (20, 24, 30), (sombra.x, sombra.y - 14, sombra.width, 40))
        pygame.draw.rect(pantalla, (18, 21, 26), sombra, border_radius=10)
        pygame.draw.ellipse(pantalla, (26, 29, 36), (rect_tanque.x, rect_tanque.y - 14, rect_tanque.width, 40))
        pygame.draw.rect(pantalla, (24, 28, 35), rect_tanque, border_radius=12)
        pygame.draw.ellipse(pantalla, (75, 83, 95), (rect_tanque.x + 8, rect_tanque.y - 8, rect_tanque.width - 16, 28), width=2)
        pygame.draw.rect(pantalla, C["borde"], rect_tanque, width=2, border_radius=12)
        draw_text(pantalla, "T-101", fuente_panel, C["texto"], rect_tanque.centerx - 18, rect_tanque.y + 10)

        alto_agua_px = int((nivel_actual / ALTO_MAX) * (tank_h - 24))
        if alto_agua_px > 0:
            agua_rect = pygame.Rect(
                rect_tanque.x + 10,
                rect_tanque.y + rect_tanque.height - alto_agua_px - 8,
                rect_tanque.width - 20,
                alto_agua_px
            )
            pygame.draw.rect(pantalla, C["agua"], agua_rect, border_radius=8)
            pygame.draw.ellipse(pantalla, C["agua2"], (agua_rect.x, agua_rect.y - 6, agua_rect.width, 12))

        y_setpoint_px = int(rect_tanque.y + rect_tanque.height - (setpoint / ALTO_MAX) * (rect_tanque.height - 24) - 8)
        pygame.draw.line(pantalla, C["setpoint"], (rect_tanque.x + 10, y_setpoint_px), (rect_tanque.right - 10, y_setpoint_px), 2)
        draw_text(pantalla, f"SP: {setpoint:.0f} mm", fuente_pequena, C["setpoint"], rect_tanque.right + 8, y_setpoint_px - 8)

        for i in range(5):
            val_mm = i * 100
            y_grad = int(rect_tanque.y + rect_tanque.height - (val_mm / ALTO_MAX) * (rect_tanque.height - 24) - 8)
            pygame.draw.line(pantalla, C["texto"], (rect_tanque.x - 12, y_grad), (rect_tanque.x, y_grad), 2)
            draw_text(pantalla, f"{val_mm}", fuente_pequena, C["muted"], rect_tanque.x - 40, y_grad - 8)

        bomba_x = rect_tanque.x - 70
        bomba_y = rect_tanque.y + rect_tanque.height - 48
        encendida = u_actual > 4.5
        dibujar_pid_bomba(pantalla, bomba_x, bomba_y, encendida)

        pipe_color = C["agua"] if encendida else (120, 130, 145)
        inlet_y = rect_tanque.y + rect_tanque.height - 72

        pygame.draw.line(pantalla, pipe_color, (bomba_x + 18, bomba_y), (rect_tanque.x + rect_tanque.width * 0.5, bomba_y), 6)
        pygame.draw.line(pantalla, pipe_color, (rect_tanque.x + rect_tanque.width * 0.5, bomba_y), (rect_tanque.x + 100, inlet_y), 5)
        pygame.draw.line(pantalla, pipe_color, (rect_tanque.x + rect_tanque.width * 0.5, bomba_y), (rect_tanque.x + 170, inlet_y), 5)
        pygame.draw.line(pantalla, pipe_color, (rect_tanque.x + 100, inlet_y), (rect_tanque.x + 100, rect_tanque.y + 38), 4)
        pygame.draw.line(pantalla, pipe_color, (rect_tanque.x + 170, inlet_y), (rect_tanque.x + 170, rect_tanque.y + 38), 4)

        draw_text(pantalla, "P-101", fuente_pequena, C["texto"], bomba_x - 14, bomba_y + 28)
        draw_text(pantalla, "V-101", fuente_pequena, C["texto"], rect_tanque.x + 88, inlet_y - 44)
        draw_text(pantalla, "V-102", fuente_pequena, C["texto"], rect_tanque.x + 158, inlet_y - 44)

        if encendida:
            if valvula1_abierta:
                draw_flow_arrows(pantalla, (bomba_x + 18, bomba_y), (rect_tanque.x + 100, rect_tanque.y + 38))
            if valvula2_abierta:
                draw_flow_arrows(pantalla, (bomba_x + 18, bomba_y), (rect_tanque.x + 170, rect_tanque.y + 38))

        dibujar_pid_valvula(pantalla, int(rect_tanque.x + 100), inlet_y - 10, valvula1_abierta, tipo="control")
        dibujar_pid_valvula(pantalla, int(rect_tanque.x + 170), inlet_y - 10, valvula2_abierta, tipo="control")
        dibujar_pid_valvula(pantalla, rect_tanque.x + 28, rect_tanque.y + rect_tanque.height - 20, descarga1_abierta, tipo="gate")
        dibujar_pid_valvula(pantalla, rect_tanque.x + rect_tanque.width - 28, rect_tanque.y + rect_tanque.height - 20, descarga2_abierta, tipo="gate")

        draw_text(pantalla, "D-101", fuente_pequena, C["texto"], rect_tanque.x + 8, rect_tanque.y + rect_tanque.height - 46)
        draw_text(pantalla, "D-102", fuente_pequena, C["texto"], rect_tanque.x + rect_tanque.width - 48, rect_tanque.y + rect_tanque.height - 46)

        s_x = rect_tanque.right + 30
        s_y = rect_tanque.y + 40
        pygame.draw.line(pantalla, (120, 120, 120), (s_x, s_y), (s_x, rect_tanque.bottom - 20), 3)
        dibujar_instrumento(pantalla, s_x, s_y - 10, tag="LT")
        draw_text(pantalla, "LT-101", fuente_pequena, C["texto"], s_x - 18, s_y + 20)

        pygame.draw.line(pantalla, C["borde"], (panel_left.x + 16, rect_tanque.bottom + 14), (panel_left.right - 16, rect_tanque.bottom + 14), 1)
        draw_text(pantalla, "Diagrama de la Planta / P&ID", fuente_panel, C["texto"], panel_left.x + 20, rect_tanque.bottom + 22)
        dibujar_gota(pantalla, rect_tanque.x + 70, rect_tanque.y + 65, 10)

        botones_box = pygame.Rect(panel_left.x + 20, panel_left.bottom - 240, panel_left.width - 40, 220)
        draw_card(pantalla, botones_box, "Panel de Botones")
        draw_text(pantalla, "Válvulas / Descargas / Arranque", fuente_pequena, C["muted"], botones_box.x + 12, botones_box.y + 32)

        btn_iniciar.dibujar(pantalla)
        btn_parar.dibujar(pantalla)

        # PANEL DERECHO
        panel_right = pygame.Rect(460, 20, 720, 660)
        draw_card(pantalla, panel_right)
        draw_text(pantalla, "Panel PID y Tendencias", fuente_titulo, C["texto"], panel_right.x + 18, panel_right.y + 14)

        pid_panel = pygame.Rect(panel_right.x + 20, panel_right.y + 54, panel_right.width - 40, 128)
        draw_card(pantalla, pid_panel, "Parámetros PID")

        draw_text(pantalla, f"Control (mA): {u_actual:.1f}", fuente_pequena, C["texto"], pid_panel.x + 12, pid_panel.y + 108)
        draw_text(pantalla, f"Setpoint: {setpoint:.0f} mm", fuente_pequena, C["texto"], pid_panel.x + 170, pid_panel.y + 38)
        draw_text(pantalla, f"Nivel: {nivel_actual:.1f} mm", fuente_pequena, C["texto"], pid_panel.x + 170, pid_panel.y + 62)
        draw_text(pantalla, f"Error: {error:.1f} mm", fuente_pequena, C["texto"], pid_panel.x + 170, pid_panel.y + 86)
        draw_text(pantalla, "Leyenda:", fuente_pequena, C["muted"], pid_panel.x + 170, pid_panel.y + 108)

        pygame.draw.rect(pantalla, C["setpoint"], (pid_panel.x + 232, pid_panel.y + 113, 12, 6), border_radius=2)
        draw_text(pantalla, "SP", fuente_pequena, C["texto"], pid_panel.x + 250, pid_panel.y + 108)
        pygame.draw.rect(pantalla, (0, 150, 255), (pid_panel.x + 290, pid_panel.y + 113, 12, 6), border_radius=2)
        draw_text(pantalla, "Nivel", fuente_pequena, C["texto"], pid_panel.x + 308, pid_panel.y + 108)
        pygame.draw.rect(pantalla, C["control"], (pid_panel.x + 370, pid_panel.y + 113, 12, 6), border_radius=2)
        draw_text(pantalla, "Control", fuente_pequena, C["texto"], pid_panel.x + 388, pid_panel.y + 108)

        btn_setPoint_minus.dibujar(pantalla)
        btn_setPoint_plus.dibujar(pantalla)

        grafica_nivel = pygame.Rect(panel_right.x + 20, pid_panel.bottom + 16, panel_right.width - 40, 190)
        grafica_control = pygame.Rect(panel_right.x + 20, grafica_nivel.bottom + 20, panel_right.width - 40, 190)

        dibujar_grafica(
            pantalla,
            grafica_nivel,
            historial_nivel,
            (0, 150, 255),
            0.0,
            ALTO_MAX,
            "Tendencia Temporal de Nivel (mm)",
            "0",
            "400",
            serie_extra=historial_setpoint,
            color_extra=C["setpoint"]
        )

        dibujar_grafica(
            pantalla,
            grafica_control,
            historial_control,
            C["control"],
            0.0,
            30000.0,
            "Esfuerzo de Control de la Bomba (Resolucion)",
            "0",
            "30000"
        )
        

        pygame.display.flip()
        reloj.tick(20)

finally:
    try:
        if plc is not None:
            plc.close()
    except Exception:
        pass
    pygame.quit()
    sys.exit()
